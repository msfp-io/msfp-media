#!/usr/bin/env python3
"""Player mode: checks a source (a product's server) against MSFP Media
version 0 through the product's own player API, as one of its players
would, signed in already. The binding file says how each call reaches
it (README.md, "Player mode").

    python3 conformance/player.py --binding my-product.json

Exit 0 when no check failed."""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from msfpmedia import __version__  # noqa: E402
from msfpmedia.player import PlayerSuite, header_values, read_binding  # noqa: E402
from msfpmedia.report import FAIL, PASS, SKIP, Report  # noqa: E402

# How the report groups results (plan B4): the role checked, then what is
# common to the content parts and what each part adds.
GROUPS = (("listing", ("L", "T", "I")), ("playing", ("PB",)), ("fetching", ("M", "F")), ("the capability list", ("CP",)))
PART_GROUPS = (("video", ("PV",)), ("music", ("MU",)))


def parser():
    ap = argparse.ArgumentParser(description="MSFP Media version 0 conformance suite, player mode: checks a source "
                                             "through a product's own player API, as its binding file describes it")
    ap.add_argument("--binding", required=True, help="the binding file (JSON; README.md, \"Player mode\")")
    ap.add_argument("--check-binding", action="store_true", help="only check the binding file, then exit")
    ap.add_argument("--plain-http", action="store_true",
                    help="accept a binding whose base or stream root is plain http:// (a local test only: MSFP Media "
                         "fetching 1 requires https)")
    ap.add_argument("--no-operator", action="store_true", help="skip every check that needs the source's operator")
    ap.add_argument("--operator", action="store_true", help="run the operator steps even when stdin isn't a terminal")
    ap.add_argument("--operator-timeout", type=int, default=300, help="seconds to wait for each operator step (default 300)")
    ap.add_argument("--watch-changes", type=int, default=0,
                    help="seconds to wait for the operator to add and remove a title (T9; 0: skip it)")
    ap.add_argument("--skip", default="", help="check IDs or ID prefixes to skip, comma-separated (for example PB20,CP)")
    ap.add_argument("--json", help="also write the results to this file")
    ap.add_argument("-v", "--verbose", action="store_true", help="show the whole detail of passing checks too")
    return ap


def grouped(report, parts):
    """The results by role and content part, as lines (plan B4)."""
    def count(prefixes):
        rs = [r for r in report.results if r.id.rstrip("0123456789") in prefixes]
        n = {s: sum(1 for r in rs if r.status == s) for s in (PASS, FAIL, SKIP)}
        return "%d passed, %d failed, %d skipped" % (n[PASS], n[FAIL], n[SKIP])
    lines = ["role: source (the suite played the caller)"]
    for name, prefixes in GROUPS:
        lines.append("  %-22s %s" % (name, count(prefixes)))
    for name, prefixes in PART_GROUPS:
        lines.append("  %-22s %s: %s" % ("content part " + name, "on" if name in parts else "off", count(prefixes)))
    return lines


def run(a, binding, headers, report, operator_hook=None):
    parts = binding.get("parts") or []
    report.note("MSFP Media version 0 conformance suite %s, player mode: checks a source, %s (binding %s), %s" % (
        __version__, binding["name"], os.path.basename(a.binding), time.strftime("%Y-%m-%d %H:%M:%S %Z")))
    report.note("the suite plays the caller, signed in with the binding's headers; base %s, stream root %s" % (
        binding["base"], binding["streamRoot"]))
    report.note("content parts: %s; capability list %s; limits %s; answer bound %s" % (
        ", ".join("%s %s" % (p, "on" if p in parts else "off") for p in ("video", "music")),
        "taken" if binding.get("capabilities") else "not taken",
        "stated" if "limits" in binding else "none stated",
        "%d bytes" % binding["answerBound"] if "answerBound" in binding else "none beyond MSFP Media's pages"))
    if binding["base"].startswith("http://") or binding["streamRoot"].startswith("http://"):
        report.note("plain http:// in the binding, accepted by --plain-http: a test install's run, not a product's "
                    "real API (MSFP Media fetching 1 requires https)")
    report.note("sections are MSFP Media's; MSFP's own (a peer mode's carrier) don't apply here and are left out")
    suite = PlayerSuite(a, report, binding, headers, operator_hook=operator_hook)
    try:
        suite.run()
    except KeyboardInterrupt:
        report.note("interrupted")
    for section, text in suite.defaults:
        report.note("a recommended default not followed (%s; not a conformance failure): %s" % (section, text))
    for section, text in suite.unclear:
        report.note("unclear in the specification (%s): %s" % (section, text))
    for line in grouped(report, parts):
        print(line, file=report.out, flush=True)
    return suite


def main():
    ap = parser()
    a = ap.parse_args()
    binding, bad = read_binding(a.binding)
    headers, missing = ([], []) if bad else header_values(binding)
    if bad or missing:
        print("the binding %s can't be used:\n  %s" % (a.binding, "\n  ".join(bad + missing)), file=sys.stderr)
        return 2
    plain = [k for k in ("base", "streamRoot") if binding[k].startswith("http://")]
    if plain and not a.plain_http:
        print("the binding %s uses plain http:// (%s); MSFP Media requires https (fetching 1). For a local test, "
              "run with --plain-http" % (a.binding, ", ".join(plain)), file=sys.stderr)
        return 2
    if a.check_binding:
        print("the binding %s is well formed: %s, %d call(s)" % (a.binding, binding["name"], len(binding["calls"])))
        return 0
    report = Report(verbose=a.verbose)
    run(a, binding, headers, report)
    n, _ = report.summary()
    if a.json:
        report.write_json(a.json, {"version": __version__, "mode": "player", "role": "source", "binding": binding["name"],
                                   "parts": binding.get("parts") or [], "time": time.time()})
    if n["fail"]:
        return 1
    return 3 if report.nothing_served_checked() else 0


if __name__ == "__main__":
    sys.exit(main())
