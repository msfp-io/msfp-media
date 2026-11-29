#!/usr/bin/env python3
"""The self-test of MSFP Media's checks.

1. The readers (msfpmedia/) against this repository's vectors
   (vectors/v0/: base, listing, playing, fetching, video, music), as
   msfpmedia/vectorcheck.py runs them.
2. Player mode's binding check: bindings/example.json and
   bindings/fake.json are well formed, and malformed bindings are told
   apart, each with its error.
3. Player mode against an in-process fake product API (msfpmedia/fake.py,
   bound by bindings/fake.json): every check must pass, but those the
   run can't reach by design (ALLOWED_SKIPS).
4. A short run against the fake as a carrier that doesn't take the
   capability list, with libraries over GET (the listing and CP alone):
   CP1 must pass, the other CP checks skip; L1, L4 and T1 pass, L5 (bad
   bodies) skips.
5. The same run as part 3 against the fake with deliberate faults
   (FAULTS), each fault in a run of its own: the checks aimed at it must
   fail, so the suite is seen to catch what it checks.

MSFP's suite runs the same checks in peer mode, through its signed calls,
and its self-test runs them against its fake server (msfp-spec,
conformance/selftest.py).

    python3 conformance/selftest.py [-v] [--vectors-only] [--quick]

--quick skips part 5. Exit 0 when every part passes."""

import argparse
import io
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from msfpmedia.vectorcheck import vectors_ok  # noqa: E402

# The checks a clean run against the fake can't reach by design.
ALLOWED_SKIPS = {
    "CP1": "the fake's binding takes a capability list; CP1 runs for a carrier that doesn't",
}

# Faults put in the fake on purpose (msfpmedia/fake.py), and the checks
# that must then fail. Other checks may fail too, from the same faults.
FAULTS = {
    "capmethod": ["CP4"],           # a capability list the file matches answered with a remux (MSFP Media playing 2.8)
    "capproto": ["CP4", "CP9"],     # a capability list answered direct over hls (MSFP Media playing 2.3)
    "capsloose": ["CP2"],           # capability lists out of 2.8's forms accepted (MSFP Media playing 2.8)
    "capcodecs": ["CP2"],           # an h264 or aac entry without codecs accepted (MSFP Media playing 2.8)
    "capreframes": ["CP2"],         # maxRefFrames on an hevc entry accepted (MSFP Media playing 2.8)
    "cap4cc": ["CP19"],             # fLaC not matched by a list's flac (MSFP Media playing 2.8, video 3.5)
    "malformed404": ["PB5"],        # 404 for a malformed body whose path ID is well formed (MSFP Media playing 3: 400)
    "capvideolimits": ["CP10"],     # a list's video limits ignored, the codec alone matched (MSFP Media playing 2.8)
    "capaudiolimits": ["CP11"],     # a list's audio limits ignored (MSFP Media playing 2.8)
    "capeither": ["CP12"],          # the first entry of a codec alone read, not either of two (MSFP Media playing 2.8)
    "capcontainer": ["CP13"],       # audio/mp4 not the same container as video/mp4 (MSFP Media playing 2.8, video 3.5)
    "capparts": ["CP14"],           # the file of a copy of several parts picked from a list (MSFP Media playing 2.8)
    "capdv": ["CP15"],              # Dolby Vision ignored: a profile unlisted, compatibility 0, matched (MSFP Media playing 2.8)
    "capcap": ["CP4", "CP8"],       # the cap ignored by a list: the file it refuses as delivery file given (MSFP Media playing 2.8)
    "captranscode": ["CP6"],        # a stream converted to a codec the list doesn't name (MSFP Media playing 2.8 step 3)
    "musicbaseline": ["CP16"],      # a track's FLAC left unchanged as the baseline (MSFP Media playing 2.7, music 5)
    "baselinecap": ["PB4"],         # the baseline left unchanged above the cap (MSFP Media playing 2.7)
    "capunknown": ["CP17"],         # a fact the listing leaves out matched to a limit on it (MSFP Media playing 2.8)
    "capbaseline": ["CP7"],         # an empty capability list answered with the file (MSFP Media playing 2.8, 2.7)
    "baselinemp4": ["M2"],          # the baseline served in mp4 segments (MSFP Media playing 2.7: MPEG-TS)
    "capnots": ["CP18"],            # MPEG-TS not played from a list that leaves out segments (MSFP Media playing 2.8)
    "progress": ["PB5"],            # progress of a playback that isn't live answered 200 (MSFP Media playing 5)
    "query": ["M4"],                # a media URL served with a query string (MSFP Media fetching 2)
    "busystreams": ["PB10"],        # past the streams, 503 server-busy instead of the carrier's refusal (MSFP Media playing 2.2 step 5)
    "remuxts": ["PB14"],            # a remux to mp4 served in MPEG-TS segments (MSFP Media playing 2.2 step 7)
    "tsbytes": ["M3"],              # the baseline's .ts segments aren't MPEG-TS (MSFP Media playing 2.7)
    "noqueue": ["MU2"],             # a play's queue ignored, though its tracks play (MSFP Media music 5.2)
    "stopticket": ["PB6"],          # the ticket still works after stop (MSFP Media fetching 4.2)
    "partsfile": ["PB13"],          # the file of a copy of several parts served (MSFP Media playing 2.7)
}
BAD_BINDINGS = [
    ("no version", {"msfpMediaBinding": None}, "msfpMediaBinding"),
    ("a typo", {"stramRoot": "x"}, "stramRoot: not a member"),
    ("fetchHeaders", {"fetchHeaders": True}, "fetchHeaders: removed"),
    ("a base with a query", {"base": "https://media.example.org/api?x=1"}, "base:"),
    ("a stream root without its /", {"streamRoot": "https://media.example.org/stream"}, "streamRoot:"),
    ("a call that isn't one", {"calls": {"playlist": {"method": "POST", "path": "/p"}}}, "calls.playlist"),
    ("GET for play", {"calls": {"play": {"method": "GET", "path": "/play"}}}, "calls.play.method"),
    ("GET for titles", {"calls": {"titles": {"method": "GET", "path": "/titles"}}}, "calls.titles.method"),
    ("DELETE for libraries", {"calls": {"libraries": {"method": "DELETE", "path": "/libraries"}}}, "calls.libraries.method"),
    ("{id} in play", {"calls": {"play": {"method": "POST", "path": "/play/{id}", "idInBody": False}}}, "calls.play.path"),
    ("{id} without idInBody", {"calls": {"stop": {"method": "POST", "path": "/p/{id}/stop"}}}, "calls.stop.idInBody"),
    ("a header for a token not a string", {"headers": {"Authorization": 7}}, "headers: Authorization"),
    ("a part that isn't one", {"parts": ["video", "books"]}, "parts:"),
    ("limits without their refusal", {"limits": {"streams": 2}, "limitRefusal": None}, "limitRefusal"),
    ("a refusal of the language's", {"limitRefusal": {"status": 409, "type": "not-playable"}}, "limitRefusal: type"),
    ("an answer bound too small", {"answerBound": 1000}, "answerBound"),
]


def binding_checks():
    """Part 2: a list of what went wrong."""
    from msfpmedia.player import binding_problems, read_binding
    bad = []
    for name in ("example.json", "fake.json"):
        _, probs = read_binding(os.path.join(HERE, "bindings", name))
        if probs:
            bad.append("bindings/%s: %s" % (name, "; ".join(probs)))
    good = json.load(open(os.path.join(HERE, "bindings", "example.json")))
    for name, change, want in BAD_BINDINGS:
        b = dict(good)
        for k, v in change.items():
            if v is None:
                b.pop(k, None)
            else:
                b[k] = v
        probs = binding_problems(b)
        if not any(p.startswith(want) for p in probs):
            bad.append("the binding with %s: no error starting %r (got %s)" % (name, want, probs))
    get = dict(good, calls=dict(good["calls"], libraries={"method": "GET", "path": "/media/libraries"}))
    if binding_problems(get):
        bad.append("libraries over GET refused: %s" % binding_problems(get))
    return bad


def end_to_end(verbose, faults=(), capabilities=True, skip="", libraries_get=False):
    """A run of player mode against the fake, with these faults: (report, seconds)."""
    import player as run
    from msfpmedia.fake import TOKEN, FakeSource
    from msfpmedia.player import binding_problems, header_values
    from msfpmedia.report import Report
    fake = FakeSource(faults=faults, capabilities=capabilities)
    path = os.path.join(HERE, "bindings", "fake.json")
    binding = fake.binding(json.load(open(path)), libraries_get)
    assert not binding_problems(binding), binding_problems(binding)
    headers, missing = header_values(binding, {"MSFP_MEDIA_FAKE_TOKEN": TOKEN})
    assert not missing, missing
    args = run.parser().parse_args(["--binding", path, "--operator", "--operator-timeout", "20", "--watch-changes", "20",
                                    "--skip", skip])
    out = sys.stdout if verbose else io.StringIO()
    report = Report(out=out, verbose=verbose)
    t0 = time.time()
    try:
        run.run(args, binding, headers, report, operator_hook=fake.operator)
    finally:
        fake.close()
    return report, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description="the self-test of MSFP Media's checks")
    ap.add_argument("-v", action="store_true", help="print the runs' reports")
    ap.add_argument("--vectors-only", action="store_true", help="part 1 only")
    ap.add_argument("--quick", action="store_true", help="skip part 5, the faults")
    o = ap.parse_args()
    bad = vectors_ok()
    if bad:
        print("\n".join(bad))
        print("vectors: %d case(s) wrong" % len(bad))
        return 1
    print("vectors: every case of vectors/v0/ decides as the files say")
    if o.vectors_only:
        return 0
    bad = binding_checks()
    if bad:
        print("\n".join(bad))
        return 1
    print("bindings: the example and the fake's are well formed; %d malformed ones each get their error" % len(BAD_BINDINGS))
    report, took = end_to_end(o.v)
    groups = {}
    bad = []
    for r in report.results:
        g = re.match(r"[A-Z]+", r.id).group(0)
        groups[g] = groups.get(g, 0) + 1
        if r.status == "fail" or (r.status == "skip" and r.id not in ALLOWED_SKIPS):
            bad.append("%s %s: %s: %s" % (r.id, r.title, r.status.upper(), r.detail))
    print("player mode against the fake product API: %d checks in %.0f s (%s)" % (
        len(report.results), took, ", ".join("%s %d" % (k, v) for k, v in sorted(groups.items()))))
    if bad:
        print("\n".join(bad))
        print("%d check(s) didn't pass against the fake" % len(bad))
        return 1
    print("every check passed against the fake (skipped by design: %s)" % ", ".join(sorted(ALLOWED_SKIPS)))
    report, took = end_to_end(o.v, capabilities=False, skip="I,PB,M,F,PV,MU", libraries_get=True)
    status = {r.id: r.status for r in report.results}
    want = dict({"L1": "pass", "L4": "pass", "L5": "skip", "T1": "pass"},
                **{"CP%d" % i: "pass" if i == 1 else "skip" for i in range(1, 20)})
    wrong = [cid for cid in sorted(want) if status.get(cid) != want[cid]]
    if wrong:
        print("the fake as a carrier without the capability list, libraries over GET: %s" % ", ".join(
            "%s %s" % (c, status.get(c)) for c in wrong))
        return 1
    print("as a carrier without the capability list, libraries over GET: CP1 passed, the other CP checks skipped; L1, L4, T1 "
          "passed, L5 skipped (no body over GET) (%.0f s)" % took)
    if o.quick:
        return 0
    missed, took = [], 0.0
    for f, ids in FAULTS.items():       # each fault in a run of its own: no fault hides another
        report, s = end_to_end(o.v, faults=[f])
        took += s
        status = {r.id: r.status for r in report.results}
        missed += ["%s (fault %s): %s" % (cid, f, status.get(cid, "not run")) for cid in ids if status.get(cid) != "fail"]
    if missed:
        print("the fake with deliberate faults: these checks should have failed and didn't:\n" + "\n".join(missed))
        return 1
    print("with %d deliberate faults in the fake, each in a run of its own, the %d checks aimed at them all failed "
          "(%.0f s in all)" % (len(FAULTS), sum(len(v) for v in FAULTS.values()), took))
    return 0


if __name__ == "__main__":
    sys.exit(main())
