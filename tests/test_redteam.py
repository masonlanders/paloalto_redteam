import argparse
import contextlib
import http.server
import io
import os
import socket
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import redteam
import report_pdf


def options(**kw):
    base = dict(firewall=None, blocked=[], egress=[], eicar_url=None, allow_public=False)
    base.update(kw)
    return argparse.Namespace(**base)


def run(argv):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
        code = redteam.main(argv)
    return code, out.getvalue()


class Guardrails(unittest.TestCase):
    def test_public_address_needs_flag(self):
        with self.assertRaises(redteam.TargetError):
            redteam.build_plan(options(blocked=["8.8.8.8:443"]))
        self.assertEqual(len(redteam.build_plan(options(blocked=["8.8.8.8:443"], allow_public=True))), 1)

    def test_name_pointing_to_public_address_is_refused(self):
        with mock.patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("8.8.8.8", 0))]):
            with self.assertRaises(redteam.TargetError):
                redteam.resolve("printer.home", False)

    def test_bad_targets(self):
        for bad in ("10.0.0.1", "10.0.0.0/24:80", "10.0.0.1:0", "10.0.0.1:70000", "10.0.0.1:1-99", ":80"):
            with self.assertRaises(redteam.TargetError, msg=bad):
                redteam.parse_target(bad)

    def test_check_limit(self):
        with self.assertRaises(redteam.TargetError):
            redteam.build_plan(options(blocked=["10.0.0.1:%d" % p for p in range(1, 60)]))

    def test_nothing_sent_without_yes(self):
        for answer in ("", "no", "y"):
            with mock.patch("builtins.input", return_value=answer), mock.patch("redteam.probe") as probe:
                self.assertEqual(run(["--blocked", "127.0.0.1:9"])[0], 2)
                probe.assert_not_called()


class Results(unittest.TestCase):
    def test_open_and_refused_ports(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            port = server.getsockname()[1]
            code, out = run(["--blocked", "127.0.0.1:%d" % port, "--yes"])
            self.assertEqual(code, 1)
            self.assertIn("[FAIL ]", out)
        code, out = run(["--blocked", "127.0.0.1:%d" % port, "--yes"])
        self.assertEqual(code, 0)
        self.assertIn("[CHECK]", out)

    def test_silence_is_reported_as_unconfirmed_pass(self):
        with mock.patch("socket.create_connection", side_effect=socket.timeout):
            code, out = run(["--blocked", "10.0.0.1:445", "--yes"])
        self.assertEqual(code, 0)
        self.assertIn("Confirm in the Traffic log", out)

    def test_eicar(self):
        body = {"value": redteam.EICAR_MARK}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body["value"])

            def log_message(self, *a):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = "http://127.0.0.1:%d/eicar.com" % server.server_port
            self.assertEqual(run(["--eicar-url", url, "--yes"])[0], 1)
            body["value"] = b"blocked page"
            self.assertEqual(run(["--eicar-url", url, "--yes"])[0], 0)
        finally:
            server.shutdown()
            server.server_close()


class Pdf(unittest.TestCase):
    def build(self, items):
        return report_pdf.build("App", "redteam", "T", [("Name", "x")], [("High", 1, "red")], ["note"], [("Findings", "", items)])

    def item(self, text):
        return {"tag": "high", "color": "red", "ref": text, "title": text, "rows": [("Where", text)]}

    def test_file_structure(self):
        data = self.build([self.item("rule (a) \\ b")] * 30)
        start = int(data.rsplit(b"startxref\n", 1)[1].split()[0])
        self.assertTrue(data[start:].startswith(b"xref"))
        offsets = [int(line[:10]) for line in data[start:].split(b"\n") if line.endswith(b" n ")]
        for number, offset in enumerate(offsets, 1):
            self.assertTrue(data[offset:].startswith(b"%d 0 obj" % number))
        self.assertGreater(data.count(b"/Type /Page "), 1)

    def test_awkward_text(self):
        for text in ("", "x" * 9000, "word " * 6000, "\u9632\u706b\u5899 caf\u00e9 \U0001f525"):
            self.assertTrue(self.build([self.item(text)]).endswith(b"%%EOF\n"))

    def test_long_table(self):
        row = [[("PAN-ID-01", "ink", True)], [("word " * 60, "ink2", False)]]
        data = self.build([{"columns": [("ID", 70), ("Action", 454)], "rows": [row] * 40}])
        self.assertGreater(data.count(b"/Type /Page "), 2)

    def test_lines_fit(self):
        for line in report_pdf.wrap("W" * 500 + " some words " * 40, 9, False, 300):
            self.assertLessEqual(report_pdf.text_width(line, 9), 300)

    def test_saved_after_a_run(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("socket.create_connection", side_effect=socket.timeout):
            path = os.path.join(folder, "r.pdf")
            self.assertEqual(run(["--blocked", "10.0.0.1:445", "--yes", "--pdf", path])[0], 0)
            with open(path, "rb") as handle:
                self.assertTrue(handle.read().startswith(b"%PDF-"))
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)

    def test_wrong_file_type_stops_before_testing(self):
        with mock.patch("redteam.probe") as probe, self.assertRaises(SystemExit):
            run(["--blocked", "10.0.0.1:445", "--yes", "--pdf", "notes.txt"])
        probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
