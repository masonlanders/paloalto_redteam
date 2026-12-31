"""Builds the sample PDF shown on the website from made-up results. Nothing is tested or contacted.

  python3 sample/make_report.py sample-report.pdf
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import redteam
import report_pdf

REACHED = "Reachable. A rule allows this path; find it in the Traffic log."
RESULTS = [
    redteam.result("FAIL", "Firewall admin page", "192.168.20.1:443", "The admin sign-in page loads from this network."),
    redteam.judge("silent", "Firewall admin port", "192.168.20.1:22", ""),
    redteam.judge("silent", "Firewall admin port", "192.168.20.1:23", ""),
    redteam.judge("open", "Network separation", "192.168.10.5:445", REACHED),
    redteam.judge("refused", "Network separation", "192.168.10.5:22", REACHED),
    redteam.judge("silent", "Network separation", "192.168.10.8:3389", REACHED),
]

if __name__ == "__main__":
    report_pdf.write_private(sys.argv[1], redteam.pdf_report("guest (sample)", "2026-01-15T18:30:00", RESULTS))
