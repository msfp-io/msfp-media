#!/usr/bin/env python3
"""The self-test of MSFP Media's checks, for what needs no carrier: the
readers (msfpmedia/) against this repository's vectors (vectors/v0/:
base, listing, playing, fetching, video, music), as
msfpmedia/vectorcheck.py runs them. The checks of a source need a
carrier: MSFP's suite runs them, and its self-test runs them against
its fake server (msfp-spec, conformance/selftest.py).

    python3 conformance/selftest.py

Exit 0 when every case decides as the files say."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from msfpmedia.vectorcheck import vectors_ok  # noqa: E402


def main():
    bad = vectors_ok()
    if bad:
        print("\n".join(bad))
        print("vectors: %d case(s) wrong" % len(bad))
        return 1
    print("vectors: every case of vectors/v0/ decides as the files say")
    return 0


if __name__ == "__main__":
    sys.exit(main())
