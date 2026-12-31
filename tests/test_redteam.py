import argparse
import contextlib
import http.server
import io
import os
import socket
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import redteam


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


if __name__ == "__main__":
    unittest.main()
