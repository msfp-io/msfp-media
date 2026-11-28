"""MSFP Media's base (spec/v0/base.md) as the suite reads it: the text
encodings of section 2.1 (base64url, hex, decimal integers, names) and
bodies as section 2.2 judges them (I-JSON, an object at the top, at most
64 levels, numbers within a double's range; integers). A carrier's own
rules build on these (MSFP's core 2.2 and 2.3 name them)."""

import base64
import json
import math
import re
import unicodedata

MAX_INT = 2**53 - 1

# Unicode's White_Space property (section 2.1, names).
WHITE_SPACE = set("\t\n\x0b\x0c\r \x85\xa0\u1680\u2028\u2029\u202f\u205f\u3000") | {chr(c) for c in range(0x2000, 0x200B)}


# ---- Text encodings (section 2.1) --------------------------------------------------

_B64U = re.compile(r"[A-Za-z0-9_-]*")


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def unb64u(text, size=None):
    """Strict base64url (section 2.1): the URL-safe alphabet only, no padding,
    unused bits zero. None when invalid, or not `size` bytes."""
    if not isinstance(text, str) or not _B64U.fullmatch(text) or len(text) % 4 == 1:
        return None
    try:
        b = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (ValueError, TypeError):
        return None
    if b64u(b) != text or (size is not None and len(b) != size):
        return None
    return b



def is_hex(text):
    """Whether text is hex of section 2.1 (bytes or not: "0" is hex)."""
    return isinstance(text, str) and re.fullmatch(r"[0-9a-f]+", text) is not None


def decimal(text):
    """A decimal integer written as text (section 2.1), or None."""
    if not isinstance(text, str) or not re.fullmatch(r"0|[1-9][0-9]*", text) or int(text) > MAX_INT:
        return None
    return int(text)


MAX_LEVEL = 64      # the deepest level of a body's values (section 2.2)


class NotIJSON(ValueError):
    pass


class NonInteger(float):
    """A JSON number with a fraction or an exponent."""


class NegativeZero(int):
    """-0, which section 2.2 doesn't allow as an integer."""


def _clean_text(s):
    for ch in s:
        o = ord(ch)
        if 0xD800 <= o <= 0xDFFF or 0xFDD0 <= o <= 0xFDEF or (o & 0xFFFE) == 0xFFFE:
            return False
    return True


def parse_ijson(raw):
    """A body as section 2.2 reads it: I-JSON (RFC 7493), a JSON object
    at the top, no value deeper than level 64 (the object at level 0),
    no number whose magnitude rounds above the largest double (one too
    small for a double counts as 0). Numbers with a fraction or an
    exponent come back as NonInteger, -0 as NegativeZero; is_int() says
    whether a value is an integer of section 2.2. Raises NotIJSON."""
    if raw.startswith(b"\xef\xbb\xbf"):
        raise NotIJSON("a byte order mark")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise NotIJSON("invalid UTF-8")

    def pairs(ps):
        seen = set()
        for k, _ in ps:
            if k in seen:
                raise NotIJSON("member %r twice" % k)
            if not _clean_text(k):
                raise NotIJSON("a surrogate or noncharacter in a name")
            seen.add(k)
        return dict(ps)

    def integer(t):
        if t == "-0":
            return NegativeZero(0)
        n = int(t)
        try:
            float(n)
        except OverflowError:
            raise NotIJSON("a number outside a double's range")
        return n

    def fraction(t):
        f = NonInteger(t)
        if math.isinf(f):
            raise NotIJSON("a number outside a double's range")
        return f

    def constant(t):
        raise NotIJSON("%s isn't JSON" % t)

    try:
        value = json.loads(text, object_pairs_hook=pairs, parse_int=integer,
                           parse_float=fraction, parse_constant=constant)
    except NotIJSON:
        raise
    except (ValueError, RecursionError) as e:
        raise NotIJSON("not JSON: %s" % e)

    if not isinstance(value, dict):
        raise NotIJSON("not a JSON object")

    def walk(v, level):
        if level > MAX_LEVEL:
            raise NotIJSON("nested deeper than level %d" % MAX_LEVEL)
        if isinstance(v, str):
            if not _clean_text(v):
                raise NotIJSON("a surrogate or noncharacter in a string")
        elif isinstance(v, dict):
            for x in v.values():
                walk(x, level + 1)
        elif isinstance(v, list):
            for x in v:
                walk(x, level + 1)

    walk(value, 0)
    return value


def is_int(v):
    """An integer of section 2.2: no fraction or exponent, not -0, within 2^53 - 1."""
    return isinstance(v, int) and not isinstance(v, (bool, NegativeZero)) and abs(v) <= MAX_INT


def has_null(v):
    if v is None:
        return True
    if isinstance(v, dict):
        return any(has_null(x) for x in v.values())
    if isinstance(v, list):
        return any(has_null(x) for x in v)
    return False


def dumps(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def clean_name(s, limit=80):
    """Core 9.1's cleaning of a name."""
    out, space = [], False
    for ch in s:
        if ch in WHITE_SPACE:
            if not space:
                out.append(" ")
            space = True
            continue
        space = False
        out.append(ch)
    t = "".join(ch for ch in "".join(out) if unicodedata.category(ch) not in ("Cc", "Cf")).strip(" ")
    return t[:limit].strip(" ")



def check_media_name(s):
    """A file or track name of MSFP Media fetching 1, or None when valid."""
    if not isinstance(s, str) or s in (".", "..") or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", s):
        return "not 1 to 64 characters of A-Z a-z 0-9 . _ - (or . or ..)"
    return None