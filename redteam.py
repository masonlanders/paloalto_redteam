#!/usr/bin/env python3
"""Check from the network whether your PAN-OS firewall blocks what it should.

  python3 redteam.py --from guest --firewall 192.168.20.1 --blocked 192.168.10.5:445

It opens ordinary connections and reports what got through. It does not exploit anything, guess
passwords or scan ranges. Only test networks you own or have written permission to test.
Standard library only. Not affiliated with Palo Alto Networks.
"""
import argparse
import errno
import http.client
import ipaddress
import json
import socket
import ssl
import sys
import time
import urllib.parse
from datetime import datetime, timezone

import report_pdf

ADMIN_PORTS = [22, 23, 80, 443]
MAX_CHECKS = 50
PAUSE = 0.2
TIMEOUT = 4
# EICAR is a harmless string that antivirus products agree to detect. It is split up here so this
# file isn't flagged. The script reads it into memory and never saves it.
EICAR_MARK = b"EICAR-STANDARD-" + b"ANTIVIRUS-TEST-FILE"


class TargetError(Exception):
    """A target this script will not test."""


def resolve(host, allow_public):
    """Return one IP for host. Checks then use that IP, so DNS can't change the target later."""
    try:
        address = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)[0][4][0].split("%")[0]
    except (OSError, UnicodeError) as exc:
        raise TargetError("Can't resolve %s: %s" % (host, exc))
    ip = ipaddress.ip_address(address)
    if ip.is_multicast or ip.is_unspecified or address == "255.255.255.255":
        raise TargetError("%s is not a single device." % host)
    if not ip.is_private and not allow_public:
        raise TargetError("%s (%s) is a public address. If you own it, add --allow-public." % (host, address))
    return address


def parse_target(value):
    host, sep, port = value.rpartition(":")
    host = host.strip("[]")
    if not sep or not host or not port.isdigit() or not 1 <= int(port) <= 65535:
        raise TargetError("Expected HOST:PORT with one port, got '%s'." % value)
    if "/" in host:
        raise TargetError("Ranges are not supported. Name each device you want to test.")
    return host, int(port)


def probe(address, port):
    """Return open, refused, silent or error for one TCP connection."""
    try:
        with socket.create_connection((address, port), timeout=TIMEOUT):
            return "open"
    except socket.timeout:
        return "silent"
    except ConnectionRefusedError:
        return "refused"
    except OSError as exc:
        return "silent" if exc.errno in (errno.EHOSTUNREACH, errno.ENETUNREACH, errno.ETIMEDOUT) else "error"


def page_status(address, path):
    """HTTP status of one page on port 443, or None. Certificates aren't checked: nothing secret is sent."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection(address, 443, timeout=TIMEOUT, context=context)
    try:
        conn.request("GET", path)
        return conn.getresponse().status
    except (OSError, http.client.HTTPException):
        return None
    finally:
        conn.close()


def result(status, check, target, detail):
    return {"status": status, "check": check, "target": target, "detail": detail}


def judge(state, check, target, open_detail):
    if state == "open":
        return result("FAIL", check, target, open_detail)
    if state == "silent":
        return result("PASS", check, target, "No answer. Confirm in the Traffic log that the firewall dropped it, since a device that is off looks the same.")
    if state == "refused":
        return result("CHECK", check, target, "Refused. Either the firewall reset it or it reached a device with that port closed. The Traffic log shows which.")
    return result("CHECK", check, target, "The connection failed on this computer, so nothing was learned.")


def check_firewall(host, address):
    out = []
    for port in ADMIN_PORTS:
        state = probe(address, port)
        time.sleep(PAUSE)
        target = "%s:%d" % (host, port)
        if port != 443 or state != "open":
            out.append(judge(state, "Firewall admin port", target, "Reachable from this network. Limit it to your admin devices."))
            continue
        if page_status(address, "/php/login.php") == 200:
            out.append(result("FAIL", "Firewall admin page", target, "The admin sign-in page loads from this network."))
        else:
            out.append(result("CHECK", "Firewall HTTPS", target, "Open, but no admin sign-in page was recognised. It may be GlobalProtect or another service."))
        if page_status(address, "/global-protect/login.esp") == 200:
            out.append(result("CHECK", "GlobalProtect portal", target, "The VPN sign-in page is visible. Fine if you use it: keep PAN-OS patched and require multi-factor sign-in."))
    return out


def fetch_eicar(address, host, port, path):
    conn = http.client.HTTPConnection(address, port, timeout=10)
    target = "%s:%d" % (host, port)
    try:
        conn.request("GET", path, headers={"Host": host if port == 80 else target})
        response = conn.getresponse()
        body = response.read(65536)
    except (OSError, http.client.HTTPException):
        return result("CHECK", "Test virus download", target, "The connection was cut. Look for an EICAR entry in the Threat log to confirm the firewall did it.")
    finally:
        conn.close()
    if EICAR_MARK in body:
        return result("FAIL", "Test virus download", target, "The EICAR test file arrived intact. Check the antivirus profile on the rule that allowed it.")
    return result("CHECK", "Test virus download", target, "HTTP %d without the test file. Confirm the block in the Threat log, and that the URL works from an unfiltered network." % response.status)


def build_plan(args):
    """Resolve and vet every target before anything is sent. Returns (description, function) pairs."""
    plan = []
    if args.firewall:
        address = resolve(args.firewall, args.allow_public)
        plan.append(("%s (%s): admin ports %s" % (args.firewall, address, ", ".join(map(str, ADMIN_PORTS))),
                     lambda h=args.firewall, a=address: check_firewall(h, a)))
    for values, check, detail in (
            (args.blocked, "Network separation", "Reachable. A rule allows this path; find it in the Traffic log."),
            (args.egress, "Outbound filtering", "This outbound port is open. Limit outbound rules to the applications you use.")):
        for value in values:
            host, port = parse_target(value)
            address = resolve(host, args.allow_public)
            plan.append(("%s:%d (%s)" % (host, port, address),
                         lambda h=host, p=port, a=address, c=check, d=detail: [judge(probe(a, p), c, "%s:%d" % (h, p), d)]))
    if args.eicar_url:
        url = urllib.parse.urlsplit(args.eicar_url)
        if url.scheme != "http" or not url.hostname:
            raise TargetError("--eicar-url must start with http://. Over HTTPS the firewall can't see the file without decryption.")
        try:
            port = url.port or 80
        except ValueError:
            raise TargetError("The port in --eicar-url is not valid.")
        address = resolve(url.hostname, args.allow_public)
        path = (url.path or "/") + ("?" + url.query if url.query else "")
        plan.append(("%s:%d (%s): download the EICAR test file" % (url.hostname, port, address),
                     lambda: [fetch_eicar(address, url.hostname, port, path)]))
    if len(plan) > MAX_CHECKS:
        raise TargetError("That is %d checks; the limit is %d per run." % (len(plan), MAX_CHECKS))
    return plan


def pdf_report(source, started, results, light=False):
    colors = {"FAIL": "red", "CHECK": "yellow", "PASS": "green"}
    labels = {"FAIL": "Got through", "CHECK": "To confirm", "PASS": "No answer"}
    return report_pdf.build(
        app="PAN-OS Red Team Check", icon="redteam", title="Red team report: from " + source,
        facts=[("Tested from", source), ("Started", started[:19].replace("T", " ") + " UTC"), ("Checks", str(len(results)))],
        tiles=[(labels[s], sum(r["status"] == s for r in results), colors[s]) for s in colors],
        notes=["Match each result to the firewall's Traffic and Threat logs, using the start time above."],
        heading="Results",
        items=[{"tag": r["status"], "color": colors[r["status"]], "ref": r["target"], "title": r["check"],
                "rows": [("Result", r["detail"])]} for s in colors for r in results if r["status"] == s],
        closing=["This covers only the targets listed, over TCP. It is not a full penetration test."], light=light)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check whether your PAN-OS firewall blocks what it should.")
    parser.add_argument("--from", dest="source", default="unnamed", metavar="NAME", help="label for the network you are on, such as guest")
    parser.add_argument("--firewall", metavar="HOST", help="firewall address to check for reachable admin access")
    parser.add_argument("--blocked", action="append", default=[], metavar="HOST:PORT", help="should NOT be reachable from here (repeatable)")
    parser.add_argument("--egress", action="append", default=[], metavar="HOST:PORT", help="your own outside server, on a port that should be blocked (repeatable)")
    parser.add_argument("--eicar-url", metavar="URL", help="http:// address of the EICAR test file on a server you control")
    parser.add_argument("--allow-public", action="store_true", help="allow public addresses that you own")
    parser.add_argument("--yes", action="store_true", help="skip the permission question")
    parser.add_argument("--json", metavar="FILE", help="also save the results")
    parser.add_argument("--pdf", metavar="FILE.pdf", help="also save a PDF report")
    parser.add_argument("--pdf-light", action="store_true", help="use a light background in the PDF, better for printing")
    args = parser.parse_args(argv)
    if args.pdf and not args.pdf.lower().endswith(".pdf"):
        parser.error("the --pdf file name must end in .pdf")
    try:
        plan = build_plan(args)
    except TargetError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 2
    if not plan:
        parser.error("nothing to test: use --firewall, --blocked, --egress or --eicar-url")

    print("Testing from network: %s\nThis will connect to:" % args.source)
    for description, _ in plan:
        print("  - " + description)
    if not args.yes:
        try:
            answer = input("Do you own these, or have written permission to test them? Type yes to start: ")
        except EOFError:
            answer = ""
        if answer.strip().lower() != "yes":
            print("Stopped. Nothing was sent.")
            return 2

    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print("Started %s (UTC). Use this time to find the tests in your firewall logs.\n" % started)
    results = []
    for _, run in plan:
        for item in run():
            results.append(item)
            print("[%s] %s  %s\n        %s" % (item["status"].ljust(5), item["check"], item["target"], item["detail"]))
        time.sleep(PAUSE)
    counts = {s: sum(r["status"] == s for r in results) for s in ("FAIL", "CHECK", "PASS")}
    print("\n%(FAIL)d got through, %(CHECK)d to confirm, %(PASS)d with no answer." % counts)
    if args.json:
        try:
            with open(args.json, "w") as handle:
                json.dump({"started": started, "from": args.source, "results": results}, handle, indent=2)
        except OSError as exc:
            print("Could not save the results: %s" % exc, file=sys.stderr)
            return 2
    if args.pdf:
        try:
            report_pdf.write_private(args.pdf, pdf_report(args.source, started, results, args.pdf_light))
        except OSError as exc:
            print("Could not save the PDF: %s" % exc, file=sys.stderr)
            return 2
        print("Saved PDF report: " + args.pdf)
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
