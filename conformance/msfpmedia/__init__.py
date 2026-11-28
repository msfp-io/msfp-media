"""MSFP Media version 0's checks (spec/v0/): the language a source
speaks, checked through a carrier (carrier.py says what a carrier gives
them), and the readers a caller keeps answers with, checked against this
repository's vectors (vectors/v0/). No carrier is here: MSFP's suite
(msfp-spec/conformance) runs these checks through its signed calls."""

import json
import os

__version__ = "1.0.0"

HERE = os.path.dirname(os.path.abspath(__file__))
VECTORS = os.path.normpath(os.path.join(HERE, "..", "..", "vectors", "v0"))


def load_vectors(name):
    """The vector file vectors/v0/<name>.json of MSFP Media, read."""
    with open(os.path.join(VECTORS, name + ".json")) as f:
        return json.load(f)
