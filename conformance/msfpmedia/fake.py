"""A made-up product's player API, in process, for the self-test of
player mode: an MSFP Media source over plain HTTP, its calls at its own
paths (bindings/fake.json binds them), a bearer token, its own limits and
its own refusal over them, and the capability list (MSFP Media playing
2.8). It serves what the checks need, from MSFP Media's text and this
repository's vectors (its playlists from fetching.json; its subtitles,
PGS and fonts from video.json), with this package's readers of a
source's requests (listing.list_titles, media.serves, music's queue and
lyrics requests, copies' previews request). Test code: never a server
for real use.

faults: deliberate faults for the self-test's second pass (selftest.py
says which checks each must make fail).

MSFP's fake server (msfp-spec, conformance/msfpconf/fake.py) began as
this one. The language's rules both follow are kept once, in the
functions under "shared with MSFP's fake" below, which it imports: the
baseline (within_baseline), the default audio (default_audio), the cap
(over_cap), byte ranges (byte_range), the master playlist
(master_playlist), a local title's image (has_image), the operator's
change and the titles it removes (change_titles, GONE_KEYS), the gone
refusal and the lyrics answer; its methods _copies, _gone, _baseline,
_report_refusal, close and file_bytes are written as this one's. A rule
of the language fixed in one fake is fixed in the other. They differ on
purpose where the two suites test different things:

- the carrier: this one is a product's API (a bearer token, its own
  paths, an {id} in progress's and stop's paths, libraries over GET too,
  its own limit refusal 409 too-many-playbacks, plain http, one caller);
  MSFP's signs its answers, keeps a state per peer (its playbacks,
  downloads, scans and the local switch), refuses a part not on with 404
  not-supported and a browser's fetch, and adds the scan purpose
  (playback 8: scanBytes, reads cut, 416);
- the capability list (MSFP Media playing 2.8): only this one takes it
  (read_capabilities, pick, the codecs a pick serves in the master
  playlist), with the copies its checks need: a Dolby Vision film
  (movie/tmdb/27205) and a local copy whose listing leaves out facts
  (_sparse); MSFP refuses a list, so its fake has neither;
- the faults: each fake honours the faults its own self-test runs. The
  gone faults (nogone, nogoneimage, nogonepreviews, nogonelyrics) are
  honoured by both, and run by MSFP's self-test;
- the titles: MSFP's carry kind and local (the peer's local switch),
  which _shown leaves out of the answer; this one's carry neither (the key
  names the kind, the scheme local)."""

import http.server
import os
import re
import socket
import threading
import time
import urllib.parse
from fractions import Fraction

from . import load_vectors
from .base import NotIJSON, b64u, dumps, has_null, is_int, parse_ijson
from .copies import check_previews_request, fps as fps_form, media_type, token, video_key
from .listing import Malformed, kind_of, list_titles
from .media import serves
from .music import check_lyrics_request, check_queue_request, music_key

TOKEN = "fake-player-token-Hc7wQ2"
API = "/api/v2/"
MEDIA = "/media/"
PARTS = {"catalog", "media", "playback", "video", "music"}
JPEG = (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xff\xc0\x00\x11\x08\x00\x5a\x00\xa0\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01\xff\xd9")
PICTURES = ("hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle")     # MSFP Media video 5.4's table
TEXTS = ("subrip", "webvtt", "mov_text", "ttml", "ass", "ssa")
LIMIT_REFUSAL = (409, "too-many-playbacks")     # its own refusal over its limits (MSFP Media base 4: a carrier's)
_CODECS = re.compile(r"[A-Za-z0-9.+-]{1,64}")
# Codecs whose streams and tracks require codecs (MSFP Media video 3.3, 3.4), so their entries do (playing 2.8).
_NEEDS_CODECS = ("h264", "hevc", "av1", "vp9", "aac", "dts")
_AVC = re.compile(r"(avc1|avc3)\.([0-9A-Fa-f]{2})[0-9A-Fa-f]{2}([0-9A-Fa-f]{2})")
SAME_CONTAINER = ("mp4", "matroska", "mp2t", "webm", "ogg", "3gpp", "3gpp2")   # video 3.5's pairs


def problem(status, typ, title, **extra):
    return dumps(dict({"type": typ, "title": title, "status": status}, **extra)) + b"\n"


NF = problem(404, "not-found", "Not found")
BAD = problem(400, "invalid-request", "Invalid request")


# ---- the capability list as this source reads it (MSFP Media playing 2.8) -----------------------

class CapsRefused(ValueError):
    """A capability list refused with 400."""


def _list(o, name, top, each):
    if name not in o:
        return
    v = o[name]
    if not isinstance(v, list) or len(v) > top:
        raise CapsRefused("%s: an array of at most %d" % (name, top))
    for x in v:
        each(x)


def _int(o, name, lo, hi):
    if name in o and not (is_int(o[name]) and lo <= o[name] <= hi):
        raise CapsRefused("%s out of %d to %d" % (name, lo, hi))


def _formed(rx_or_fn, what):
    def each(x):
        ok = rx_or_fn(x) is not None if callable(rx_or_fn) else isinstance(x, str) and rx_or_fn.fullmatch(x)
        if not ok:
            raise CapsRefused("%s %r" % (what, x))
    return each


def _ints(lo, hi):
    def each(x):
        if not (is_int(x) and lo <= x <= hi):
            raise CapsRefused("%r out of %d to %d" % (x, lo, hi))
    return each


def ts_playlist(body):
    """The vectors' media playlist in MPEG-TS segments: no #EXT-X-MAP, .ts names (playing 2.7: the baseline's)."""
    lines = [x for x in body.decode().split("\n") if not x.startswith("#EXT-X-MAP")]
    return "\n".join(x[:-4] + ".ts" if x.endswith(".mp4") and not x.startswith("#") else x for x in lines).encode()


# ---- shared with MSFP's fake (msfp-spec, conformance/msfpconf/fake.py imports them) ---------------
# The rules of the language both fakes follow alike, kept here once so that a
# fix reaches both.

GONE = problem(404, "gone", "No longer held")
# The titles the operator's change removes (T9): a film, a local film with an
# image and previews, a track with lyrics; the gone checks (PB27, I4, PV4,
# MU5) ask about them.
GONE_KEYS = ("movie/tmdb/603", "movie/local/r7Kx2Mn4", "track/mb/0c000000-0000-4000-8000-000000000005")
LYRICS = dumps({"structuredLyrics": [{"lang": "en", "synced": True, "line": [
    {"start": 0, "value": "I am just a poor boy"}, {"start": 4000, "value": ""}]}]})


def change_titles(fake):
    """The operator's change (T9), under the fake's lock: a film added, the
    titles of GONE_KEYS removed, all at a new seq. The fake held them for
    its callers, no longer: play, image, previews and lyrics answer gone
    (MSFP Media base 4)."""
    fake.seq += 1
    fake.titles["movie/tmdb/680"] = {"library": fake.libraries[0]["id"], "copies": [
        {"id": "v_680", "durationMs": 8340000, "mediaType": "video/matroska", "size": 1000000, "etag": "f680",
         "audioTracks": [{"id": "a0", "language": "en", "codec": "aac", "codecs": "mp4a.40.2"}]}]}
    fake.changes["movie/tmdb/680"] = fake.seq
    for k in GONE_KEYS:
        fake.titles.pop(k, None)
        fake.gone.add(k)
        fake.changes[k] = fake.seq


def within_baseline(cp, track):
    """MSFP Media playing 2.7: the copy's video and the audio track playing are
    within the baseline (H.264 up to High 4.1, 8-bit, progressive, H.273
    1/1/1; AAC-LC, at most 2 channels and 48 kHz)."""
    v = cp.get("video")
    if v:
        m = _AVC.fullmatch(v.get("codecs") or "")
        col = v.get("colour") or {}
        if v.get("codec") != "h264" or not m or int(m.group(2), 16) not in (66, 77, 100) or \
                not 10 <= int(m.group(3), 16) <= 41 or v.get("bitDepth") != 8 or v.get("interlaced") or \
                (col.get("primaries"), col.get("transfer"), col.get("matrix")) != (1, 1, 1):
            return False
    return track is None or (track.get("codec") == "aac" and track.get("codecs") == "mp4a.40.2"
                             and 1 <= track.get("channels", 0) <= 2 and 1 <= track.get("sampleRate", 0) <= 48000)


def default_audio(cp, asked):
    """MSFP Media playing 2.6: the track named, else the file's default audio
    (the track marked default, else the first); an audio-only copy without
    tracks (a music track's) is its own audio."""
    tracks = cp.get("audioTracks") or []
    if not tracks and cp.get("codec"):
        return {k: cp[k] for k in ("codec", "codecs", "channels", "sampleRate", "bitDepth") if k in cp}
    return next((a for a in tracks if a["id"] == asked), None) or next(
        (a for a in tracks if a.get("default")), tracks[0] if tracks else None)


def over_cap(cp, cap):
    """MSFP Media playing 2.2 step 7: the copy's overall rate, size x 8 /
    durationMs, above the cap (0: none); a durationMs of 0 is above any cap."""
    return bool(cap) and (not cp["durationMs"] or cp["size"] * 8 / cp["durationMs"] > cap)


def byte_range(rng, total):
    """MSFP Media fetching 2.1: (start, end) of one well-formed, satisfiable Range, or None (416)."""
    if len(rng) != 1:
        return None
    m = re.fullmatch(r"bytes=([0-9]{1,15})-([0-9]{1,15})?|bytes=-([0-9]{1,15})", rng[0])
    if not m:
        return None
    if m.group(3) is not None:
        cnt = int(m.group(3))
        if cnt < 1 or total == 0:
            return None
        return max(total - cnt, 0), total - 1
    start = int(m.group(1))
    end = int(m.group(2)) if m.group(2) is not None else total - 1
    if (m.group(2) is not None and start > end) or start >= total:
        return None
    return start, min(end, total - 1)


def master_playlist(p):
    """A playback's master playlist: its audio renditions when made, the
    codecs it serves (the copy's own for a list's pick; H.264 and AAC
    otherwise)."""
    lines = ["#EXTM3U", "#EXT-X-VERSION:7", "#EXT-X-INDEPENDENT-SEGMENTS"]
    audio = p["copy"].get("audioTracks") or [] if p.get("renditions") else []
    for i, a in enumerate(audio):
        lines.append('#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="audio",NAME="%s",%sDEFAULT=%s,AUTOSELECT=YES,%sURI="%s.m3u8"' % (
            a["id"], 'LANGUAGE="%s",' % a["language"] if a.get("language") else "", "YES" if i == 0 else "NO",
            'CHANNELS="%d",' % a["channels"] if a.get("channels") else "", a["id"]))
    lines.append('#EXT-X-STREAM-INF:BANDWIDTH=5000000,CODECS="%s",RESOLUTION=1920x1080%s' % (
        ",".join(p.get("codecs") or ("avc1.640028", "mp4a.40.2")), ',AUDIO="audio"' if audio else ""))
    lines.append("v0.m3u8")
    return ("\n".join(lines) + "\n").encode()


def has_image(key, t):
    """MSFP Media listing 4.4: a local film, series, artist or album whose description says image: true."""
    return bool(t) and key.split("/")[1:2] == ["local"] and kind_of(key)[0] in ("movie", "series", "artist", "album") \
        and t.get("image") is True


def _sparse(c):
    """A copy whose listing leaves out facts video 3.3 makes optional (its
    video's fps, its tracks' sampleRate): no list limiting them matches it."""
    c["video"].pop("fps", None)
    for t in c["audioTracks"]:
        t.pop("sampleRate", None)
    return c


def read_capabilities(o, faults=()):
    """Raises CapsRefused for a list out of 2.8's forms; unknown members
    and unknown values of the right form pass (hints)."""
    if not isinstance(o, dict):
        raise CapsRefused("not an object")
    _list(o, "files", 64, _formed(media_type, "media type"))
    _list(o, "segments", 4, _formed(media_type, "media type"))
    _list(o, "subtitles", 32, _formed(token, "token"))

    def video(e):
        if not isinstance(e, dict) or token(e.get("codec")) is None:
            raise CapsRefused("a video entry without codec")
        if e["codec"] in _NEEDS_CODECS and not e.get("codecs") and "capcodecs" not in faults:
            raise CapsRefused("a %s entry without codecs" % e["codec"])
        _list(e, "codecs", 16, _formed(_CODECS, "codecs"))
        _int(e, "maxWidth", 1, 100000)
        _int(e, "maxHeight", 1, 100000)
        if "maxFps" in e and fps_form(e["maxFps"]) is None:
            raise CapsRefused("maxFps")
        _int(e, "maxBitDepth", 1, 16)
        _list(e, "transfers", 16, _ints(0, 255))
        _list(e, "hdr", 8, _formed(token, "token"))
        _list(e, "dv", 16, _ints(0, 127))
        if "interlaced" in e and not isinstance(e["interlaced"], bool):
            raise CapsRefused("interlaced")
        _int(e, "maxRefFrames", 1, 16)
        if "maxRefFrames" in e and e["codec"] != "h264" and "capreframes" not in faults:
            raise CapsRefused("maxRefFrames on an entry that isn't h264")
        _list(e, "threeD", 8, _formed(token, "token"))

    def audio(e):
        if not isinstance(e, dict) or token(e.get("codec")) is None:
            raise CapsRefused("an audio entry without codec")
        if e["codec"] in _NEEDS_CODECS and not e.get("codecs") and "capcodecs" not in faults:
            raise CapsRefused("a %s entry without codecs" % e["codec"])
        _list(e, "codecs", 16, _formed(_CODECS, "codecs"))
        _int(e, "maxChannels", 1, 64)
        _list(e, "objects", 8, _formed(token, "token"))
        _int(e, "maxSampleRate", 8000, 768000)
        _int(e, "maxBitDepth", 8, 32)
    _list(o, "video", 32, video)
    _list(o, "audio", 32, audio)


def _codecs_match(have, entry):
    """A stream's codecs string against an entry's (2.8): AVC by sample
    entry, profile and a level at or above; other codecs exactly (this
    fake holds AVC and AAC only)."""
    m = _AVC.fullmatch(have or "")
    for s in entry:
        n = _AVC.fullmatch(s)
        if m and n:
            if m.group(1) == n.group(1) and m.group(2).lower() == n.group(2).lower() \
                    and int(n.group(3), 16) >= int(m.group(3), 16):
                return True
        elif s == have:
            return True
    return False


def video_matches(cp, caps, faults=()):
    """The copy's video stream against the list's video entries (2.8):
    any entry of its codec it matches (either of two)."""
    v = cp.get("video")
    seen = False
    for e in caps.get("video") or []:
        if e["codec"] != v.get("codec"):
            continue
        if seen and "capeither" in faults:
            break                   # the fault: the first entry of the codec alone decides
        seen = True
        if "capvideolimits" in faults:
            return True             # the fault: the codec alone, no limit read
        if "codecs" in e and not (v.get("codecs") and _codecs_match(v["codecs"], e["codecs"])):
            continue
        if v.get("codec") in ("h264", "hevc", "av1", "vp9") and not v.get("codecs"):
            continue
        # A fact the listing leaves out never matches a limit on it (2.8); with the fault capunknown, it does.
        loose = "capunknown" in faults
        if any(m in e and f not in v and not loose for f, m in (("width", "maxWidth"), ("height", "maxHeight"),
                                                               ("fps", "maxFps"), ("refFrames", "maxRefFrames"))):
            continue
        if v.get("width", 0) > e.get("maxWidth", 10 ** 6) or v.get("height", 0) > e.get("maxHeight", 10 ** 6):
            continue
        if "maxFps" in e and "fps" in v and Fraction(v["fps"]) > Fraction(e["maxFps"]):
            continue
        if v.get("bitDepth", 8) > e.get("maxBitDepth", 8):
            continue
        if (v.get("colour") or {}).get("transfer", 1) not in e.get("transfers", (1, 6, 14, 15)):
            continue
        dv = v.get("dv")
        if dv and "capdv" not in faults and dv.get("profile") not in e.get("dv", ()) and dv.get("compatibility", 0) == 0:
            continue                # Dolby Vision: its profile listed, or a compatible base (matching, as read here)
        if v.get("interlaced") and not e.get("interlaced"):
            continue
        if cp.get("threeD") and cp["threeD"] not in e.get("threeD", ()):
            continue
        if v.get("refFrames", 0) > e.get("maxRefFrames", 16):
            continue
        return True
    return False


def audio_matches(track, caps, faults=()):
    seen = False
    for e in caps.get("audio") or []:
        if e["codec"] != track.get("codec"):
            continue
        if seen and "capeither" in faults:
            break
        seen = True
        if "capaudiolimits" in faults:
            return True
        have = track.get("codecs")
        lower = isinstance(have, str) and len(have) == 4 and "." not in have and "cap4cc" not in faults
        if "codecs" in e and have not in e["codecs"] and not (lower and have.lower() in e["codecs"]):
            continue                # exactly, but a bare 4CC also in lowercase (2.8, video 3.5)
        loose = "capunknown" in faults
        if not loose and ("channels" not in track or any(m in e and f not in track for f, m in (
                ("sampleRate", "maxSampleRate"), ("bitDepth", "maxBitDepth")))):
            continue                # a fact the listing leaves out matches no limit on it (2.8)
        if track.get("channels", 2) > e.get("maxChannels", 2) or track.get("sampleRate", 0) > e.get("maxSampleRate", 10 ** 6) \
                or track.get("bitDepth", 0) > e.get("maxBitDepth", 64):
            continue
        return True
    return False


def _container(mt, faults=()):
    top, sub = mt.split("/")
    return sub if sub in SAME_CONTAINER and "capcontainer" not in faults else mt


ENCODES = {"h264": "avc1.640028", "hevc": "hvc1.1.6.L120.90", "aac": "mp4a.40.2", "ac3": "ac-3", "eac3": "ec-3"}


def _target(entries, faults):
    """The codecs string of the first entry's codec this source encodes, or None."""
    for e in entries or []:
        if e["codec"] in ENCODES:
            got = next((s for s in e.get("codecs") or [] if s.split(".")[0] in ("avc1", "hvc1", "mp4a")), None)
            return got or ENCODES[e["codec"]]
    return None


def pick(caps, cp, track, cap, faults=()):
    """What this source picks (2.8): (delivery, segment format, codecs it
    serves), delivery one of file, remux, transcode, baseline."""
    top = "video" if cp.get("video") else "audio"
    rate = cp["size"] * 8 / cp["durationMs"]
    within = not cap or rate <= cap or "capcap" in faults
    vok = video_matches(cp, caps, faults) if cp.get("video") else True
    aok = audio_matches(track, caps, faults) if track else True
    files = {_container(x, faults) for x in caps.get("files") or []}
    one = cp.get("parts", 1) < 2 or "capparts" in faults
    if one and _container(cp["mediaType"], faults) in files and vok and aok and within:
        return "file", None, None
    # The segment formats it plays: the list's, then the baseline's MPEG-TS, which every caller plays (2.7, 2.8).
    plays = [x for x in caps.get("segments") or [] if x in (top + "/mp4", top + "/mp2t")]
    if "capnots" not in faults:
        plays += [top + "/mp2t"] if top + "/mp2t" not in plays else []
    makes = [x for x in plays if not (x.endswith("mp2t") and track and track.get("codec") in ("flac", "dts"))]
    if vok and aok and makes and within:
        return "remux", makes[0], None
    if makes:
        # Step 3: each stream that matches kept; each that doesn't converted to a codec of the list it encodes.
        codecs = []
        if cp.get("video"):
            # Above the cap the video is converted even when it matches (2.8 step 3: the cap wins).
            vc = cp["video"].get("codecs") if vok and within else _target(caps.get("video"), faults)
            if vc is None:
                return "baseline", None, None
            codecs.append(vc)
        if track:
            keep = aok and (within or cp.get("video"))     # a copy with no video: its audio converted above the cap
            ac = (track.get("codecs") or track.get("codec")) if keep else _target(caps.get("audio"), faults)
            if ac is None:
                return "baseline", None, None
            if not aok and "captranscode" in faults:
                ac = "ac-3" if ac != "ac-3" else "ec-3"     # the fault: a codec the list doesn't name
            codecs.append(ac)
        return "transcode", makes[0], codecs
    return "baseline", None, None


# ---- the source ----------------------------------------------------------------------------

class FakeSource:
    PROGRESS = 45   # the interval its play answers state (MSFP Media playing 2.3, 3)
    TRICKPLAY = {"tileWidth": 160, "tileHeight": 90, "columns": 10, "rows": 10, "intervalMs": 10000, "tileCount": 50}

    def __init__(self, faults=(), capabilities=True):
        self.faults = set(faults)
        self.takes_capabilities = capabilities     # False: a carrier that doesn't take the list (2.2 step 1)
        self.media = load_vectors("fetching")
        self.video = load_vectors("video")
        self.lock = threading.RLock()
        self.playbacks = {}
        self.tickets = {}
        self.gone = set()
        self.seq = 1
        self.downloads = []
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        sock.close()
        self.address = "http://127.0.0.1:%d" % self.port
        self.libraries = [{"id": "Lq3vB9xYpW2kT7mN4rS6aC", "name": "Films"},
                          {"id": "Ze8hJ1uQ5dF0gK3lP7oV2w", "name": "Séries"},
                          {"id": "Mu5c0R4nH8sT2vX6yB9eQa", "name": "Music"}]
        L0, L1, L2 = (x["id"] for x in self.libraries)
        FILE = 4 * 1024 * 1024 + 123

        def copy(cid, height, etag, audio=("en",), subs=(), previews=False, parts=None, duration=7200000, video=True):
            """A copy as MSFP Media video 3.2 to 3.8 say: H.264 High 4.0, 8-bit SDR in
            BT.709, AAC-LC (the default track 5.1, the others stereo), its
            track IDs its streams' indexes in the file (MSFP Media video 3.7)."""
            c = {"id": cid, "durationMs": duration + 417, "mediaType": "video/mp4" if video else "audio/mp4",
                 "size": FILE, "etag": etag}
            if parts:
                c["parts"] = 2
            if video:
                c["video"] = {"codec": "h264", "codecs": "avc1.640028", "width": height * 16 // 9, "height": height,
                              "bitDepth": 8, "colour": {"primaries": 1, "transfer": 1, "matrix": 1}, "fps": "24000/1001",
                              "refFrames": 4}
            first = 1 if video else 0
            c["audioTracks"] = [dict({"id": "a%d" % (first + i), "language": lang, "channels": 6 if i == 0 else 2,
                                      "codec": "aac", "codecs": "mp4a.40.2", "sampleRate": 48000},
                                     **({"default": True} if i == 0 else {}))
                                for i, lang in enumerate(audio)]
            if subs:
                n = first + len(audio)
                c["subtitleTracks"] = [dict({"id": "s%d" % (n + i), "language": lang, "format": fmt},
                                            **({"role": "subtitle"} if i == 0 else {}))
                                       for i, (lang, fmt) in enumerate(subs)]
            if previews:
                c["previewLayout"] = dict(self.TRICKPLAY)
            return c
        def dv_copy(cid, profile, compatibility, etag):
            """A Dolby Vision copy (MSFP Media video 3.6): HEVC Main 10 in PQ, its dv profile and compatibility."""
            c = copy(cid, 2160, etag)
            c["video"] = {"codec": "hevc", "codecs": "hvc1.2.4.L150.90", "width": 3840, "height": 2160, "bitDepth": 10,
                          "colour": {"primaries": 9, "transfer": 16, "matrix": 9}, "fps": "24000/1001",
                          "dv": {"profile": profile, "level": 6, "compatibility": compatibility}}
            return c
        film = [copy("v_Kd8sQ2", 1080, "f550a", ("en", "fr"), (("en", "subrip"), ("fr", "hdmv_pgs_subtitle"), ("en", "ass")),
                     True),
                copy("v_Pz4nW7", 720, "f550b", ("en", "fr")),
                copy("v_Mp3aR9", 480, "f550c", parts=True)]
        self.titles = {
            "movie/tmdb/550": {"library": L0, "copies": film},
            "movie/tmdb/550/x/Tr7aQ1": {"library": L0, "extraType": "trailer",
                                        "copies": [copy("x_1", 1080, "x550", duration=120000)]},
            "movie/tmdb/550/x/Th9sW2": {"library": L0, "extraType": "themesong",
                                        "copies": [copy("x_2", 0, "x550t", duration=60000, video=False)]},
            "movie/tmdb/603": {"library": L0, "copies": [copy("v_Mx1", 1080, "f603")]},
            "movie/tmdb/27205": {"library": L0, "copies": [dv_copy("d_8", 8, 1, "dv8"), dv_copy("d_5", 5, 0, "dv5")]},
            "movie/local/q3Zp0Lw8": {"library": L0, "name": "Summer 2019", "year": 2019, "image": True,
                                     "copies": [_sparse(copy("h_1", 720, "loc1", duration=600000))]},
            # Removed by the operator's change (T9), for the gone checks of image and previews (I4, PV4).
            "movie/local/r7Kx2Mn4": {"library": L0, "name": "Winter 2020", "year": 2020, "image": True,
                                     "copies": [copy("h_2", 720, "loc2", previews=True, duration=600000)]},
            "series/tmdb/1399": {"library": L1},
            "series/tmdb/1399/s1": {"library": L1},
            "series/tmdb/1399/e63056": {"library": L1, "place": {"season": 1, "episode": 1}, "ids": {"tvdb": "3254641"},
                                        "with": ["series/tmdb/1399/e63057"],
                                        "copies": [dict(copy("e_1", 1080, "ep12", duration=3600000), endMs=1800000)]},
            "series/tmdb/1399/e63057": {"library": L1, "place": {"season": 1, "episode": 2},
                                        "with": ["series/tmdb/1399/e63056"],
                                        "copies": [dict(copy("e_1", 1080, "ep12", duration=3600000), startMs=1800000)]},
            "album/mb/0b000000-0000-4000-8000-000000000002": {"library": L2, "name": "Bridge over Troubled Water",
                                                             "artists": ["artist/mb/0a000000-0000-4000-8000-000000000001"],
                                                             "artistNames": "Simon & Garfunkel", "primaryType": "album",
                                                             "secondaryTypes": ["compilation"],
                                                             "ids": {"mbreleasegroup": "0b000000-0000-4000-8000-0000000000ff"}},
            "artist/mb/0a000000-0000-4000-8000-000000000001": {"library": L2, "name": "Simon & Garfunkel"},
        }
        # The third track is removed by the operator's change (T9), for the gone check of lyrics (MU5).
        for n, (name, lyr) in enumerate((("Bridge over Troubled Water", None), ("The Boxer", "synced"), ("Cecilia", "plain"))):
            c = {"id": "t_%d" % n, "durationMs": 308000, "mediaType": "audio/flac", "codec": "flac", "codecs": "fLaC",
                 "size": 2000000 + n,
                 "etag": "tr%d" % n, "sampleRate": 44100, "bitDepth": 16, "channels": 2}
            if lyr:
                c["lyrics"] = lyr
            self.titles["track/mb/0c000000-0000-4000-8000-00000000000%d" % (n + 3)] = {
                "library": L2, "name": name, "album": "album/mb/0b000000-0000-4000-8000-000000000002",
                "disc": 1, "number": n + 1, "copies": [c]}
        self.changes = {k: 1 for k in self.titles}
        self.limits = {"streams": 2, "transcodes": 1, "bitrateKbps": 0, "downloads": 1, "downloadsPerDay": 50,
                       "downloadKbps": 2000}
        self.httpd = self._serve()

    def binding(self, template, libraries_get=False):
        """template (bindings/fake.json, parsed) at this source's address,
        and whether it takes the capability list; libraries_get: libraries
        bound to GET (it answers both)."""
        b = dict(template, capabilities=self.takes_capabilities)
        if libraries_get:
            b["calls"] = dict(b["calls"], libraries={"method": "GET", "path": "/libraries"})
        b["base"] = self.address + API.rstrip("/")
        b["streamRoot"] = self.address + MEDIA
        return b

    # ---- the operator (T9) ----------------------------------------------------------------

    def operator(self, action):
        if action != "change":
            return
        with self.lock:
            change_titles(self)

    # ---- HTTP ----------------------------------------------------------------------------------

    def _serve(self):
        srv = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            timeout = 30

            def log_message(self, *a):
                pass

            def do_POST(self):
                srv.handle_post(self)

            def do_GET(self):
                srv.handle_get(self)

            def do_HEAD(self):
                srv.handle_get(self)

            def do_PUT(self):
                srv.handle_get(self)

            def do_DELETE(self):
                srv.handle_get(self)

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = True

        httpd = Server(("127.0.0.1", self.port), Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return httpd

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def send(self, h, status, body, ctype=None, extra=()):
        try:
            h.send_response(status)
            mt = ctype or ("application/json" if status == 200 else "application/problem+json" if body else "-")
            if mt != "-":
                h.send_header("Content-Type", mt)
            for k, v in extra:
                h.send_header(k, v)
            h.send_header("Content-Length", str(len(body)))
            h.end_headers()
            if h.command != "HEAD":
                h.wfile.write(body)
        except OSError:
            pass

    def handle_post(self, h):
        n = int(h.headers.get("Content-Length") or 0)
        body = h.rfile.read(n) if n else b""
        if h.path.startswith(MEDIA):
            return self.handle_get(h)
        if h.headers.get("Authorization") != "Bearer " + TOKEN:
            return self.send(h, 401, problem(401, "sign-in-required", "Sign in"))
        if not h.path.startswith(API) or "?" in h.path:
            return self.send(h, 404, NF)
        call = h.path[len(API):]
        try:
            j = parse_ijson(body)
        except NotIJSON:
            j = None
        m = re.fullmatch(r"playback/([^/]*)/(progress|stop)", call)
        if m:       # the playback's id in the path (bindings/fake.json: idInBody false)
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", urllib.parse.unquote(m.group(1))):
                return self.send(h, 404, NF)    # no such route, as a product's router answers (the suite allows it)
            call = m.group(2)
            if isinstance(j, dict):
                j = dict(j)
                j.pop("id", None)
                if m.group(1):
                    j["id"] = urllib.parse.unquote(m.group(1))
        elif call in ("progress", "stop"):
            return self.send(h, 404, NF)
        with self.lock:
            status, out = self.route(call, j)
        self.send(h, status, out)

    def route(self, call, j):
        if call in ("libraries", "titles"):
            if not isinstance(j, dict) or has_null(j):
                return 404, NF
            if call == "libraries":
                return 200, dumps({"name": "Fake player API", "libraries": self.libraries})
            return self.titles_call(j)
        if call in ("play", "progress", "stop", "previews", "lyrics", "image"):
            if not isinstance(j, dict) or has_null(j):
                return 400, BAD
            return getattr(self, call)(j)
        return 404, NF

    # ---- listing (MSFP Media listing 3, 4.4) ---------------------------------------------------

    def titles_call(self, j):
        offered = [x["id"] for x in self.libraries]
        held = [{"key": k, "libraries": [t["library"]], "season": (t.get("place") or {}).get("season"),
                 "album": t.get("album"), "artists": t.get("artists")} for k, t in self.titles.items()]
        try:
            whole = dict(j)
            whole.pop("after", None)
            listed, may = list_titles(held, offered, PARTS, whole)
            if not isinstance(j.get("after", ""), str) or len(j.get("after", "").encode()) > 512:
                raise Malformed("after")
        except Malformed:
            return 404, NF
        since, after = j.get("since", 0), j.get("after", "")
        if may and 0 < since <= self.seq:
            shown = {k for k, _ in listed}
            keys = sorted((k for k, s in self.changes.items() if s > since), key=str.encode)
            titles = [self._shown(k, self.titles[k]["library"]) for k in keys if k in shown]
            kind = j.get("kind")
            gone = [k for k in keys if k not in self.titles and (kind is None or kind_of(k)[0] == kind)]
            return 200, dumps({"titles": titles, "gone": gone, "changes": True, "seq": self.seq})
        page = [(k, lib) for k, lib in listed if k.encode() > after.encode()]
        out = {"titles": [self._shown(k, lib) for k, lib in page[:5000]], "seq": self.seq}
        if len(page) > 5000:
            out["next"] = page[4999][0]
        return 200, dumps(out)

    def _shown(self, key, lib):
        t = self.titles[key]
        return dict([("key", key), ("library", lib)] + [(k, v) for k, v in t.items() if k != "library"])

    def _gone(self, key, fault):
        """MSFP Media base 4: a title it held for its peers and no longer holds
        is answered gone, on play, image, previews and lyrics (the fault:
        not-found instead)."""
        return key in self.gone and key not in self.titles and fault not in self.faults

    def image(self, j):
        if not isinstance(j.get("title"), str):
            return 400, BAD
        if self._gone(j["title"], "nogoneimage"):
            return 404, GONE
        if not has_image(j["title"], self.titles.get(j["title"])):
            return 404, NF
        return 200, dumps({"ticket": self._ticket("image")})

    # ---- playing (MSFP Media playing 2 to 6, video 5, music 5) -------------------------------------------

    def _copies(self, key):
        t = self.titles.get(key)
        return t.get("copies", []) if t else []

    def play_refusal(self, j):
        """MSFP Media playing 2.2 step 1 (with 2.7, 2.8, video 5.1, music
        5.2): why the request is a 400, or None."""
        if "capabilities" in j:
            if not self.takes_capabilities:
                return "capabilities through a carrier that doesn't take them"
            if any(f in j for f in ("delivery", "mediaType", "transcode")) or j.get("purpose", "play") != "play":
                return "capabilities with a delivery"
            try:
                read_capabilities(j["capabilities"], self.faults)
            except CapsRefused as e:
                if "capsloose" not in self.faults:
                    return "capabilities: %s" % e
        if "replaces" in j and not (isinstance(j["replaces"], str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", j["replaces"])):
            return "replaces"
        t = j.get("title")
        if not isinstance(t, str):
            return "title"
        vk, mk = video_key(t), music_key(t)
        if not ((vk and vk.kind in ("movie", "episode", "extra")) or mk == "track"):
            return "a key play doesn't take"
        purpose, delivery = j.get("purpose", "play"), j.get("delivery")
        if purpose not in ("play", "download") or ("delivery" in j and token(delivery) is None):
            return "purpose or delivery"
        known = delivery in ("file", "remux", "transcode")
        if "mediaType" in j and (delivery != "remux" or media_type(j["mediaType"]) is None):
            return "mediaType"
        if delivery == "remux" and "mediaType" not in j:
            return "mediaType"
        tr = j.get("transcode")
        if "transcode" in j:
            if delivery != "transcode" or not isinstance(tr, dict):
                return "transcode"
            for f, ok in (("videoCodec", lambda v: token(v) is not None), ("audioCodec", lambda v: token(v) is not None),
                          ("range", lambda v: token(v) is not None),
                          ("maxHeight", lambda v: is_int(v) and v in (480, 720, 1080, 1440, 2160, 4320)),
                          ("maxBitrateKbps", lambda v: is_int(v) and 1000 <= v <= 10000000 and v % 1000 == 0),
                          ("audioChannels", lambda v: is_int(v) and v in (2, 6, 8)),
                          ("burnSubtitle", lambda v: isinstance(v, str))):
                if f == "burnSubtitle" and mk == "track":
                    continue                # ignored on a track: nothing to burn it into (MSFP Media music 5)
                if f in tr and not ok(tr[f]):
                    return "transcode." + f
        if purpose == "download" and (known or delivery is None) and not (
                delivery == "file" or (delivery == "transcode" and isinstance(tr, dict)
                                       and ("maxHeight" in tr or "maxBitrateKbps" in tr))):
            return "download's delivery"
        if "audioRenditions" in j and not isinstance(j["audioRenditions"], bool):
            return "audioRenditions"
        for f, hi in (("startPositionMs", 8640000000), ("maxBitrateKbps", 10000000)):
            if f in j and not (is_int(j[f]) and 0 <= j[f] <= hi):
                return f
        if "versionId" in j and not isinstance(j["versionId"], str):
            return "versionId"
        if "queue" in j and check_queue_request(j) and check_queue_request(j).startswith("400"):
            return "queue"
        return None

    _within = staticmethod(within_baseline)

    def _baseline(self, cp, audio, cap=0):
        """The baseline's method (2.7): left unchanged only within it, and
        within the cap."""
        if "musicbaseline" in self.faults and not cp.get("video"):
            return "remux"                  # the fault: a track's FLAC left as it is
        under = not over_cap(cp, cap) or "baselinecap" in self.faults
        return "remux" if self._within(cp, audio) and under else "transcode"

    _default_audio = staticmethod(default_audio)

    def play(self, j):
        if self.play_refusal(j):
            return 400, BAD
        t, purpose, delivery = j["title"], j.get("purpose", "play"), j.get("delivery")
        lim = self.limits
        busy = problem(LIMIT_REFUSAL[0], LIMIT_REFUSAL[1], "Too many playbacks on this account")
        if {"play": lim["streams"], "download": lim["downloads"]}[purpose] == 0:
            return 409, busy
        copies = self._copies(t)
        if self._gone(t, "nogone"):
            return 404, GONE
        if t not in self.titles or not copies:
            return 404, NF
        cp = next((c for c in copies if c["id"] == j.get("versionId")), None) or copies[0]
        tr = j.get("transcode") or {}
        if music_key(t) == "track":
            tr = {k: v for k, v in tr.items() if k != "burnSubtitle"}     # ignored on a track (MSFP Media music 5)
        if "audioTrack" in j and not (isinstance(j["audioTrack"], str) and re.fullmatch(r"a(0|[1-9][0-9]{0,2})", j["audioTrack"])):
            return 400, BAD
        if "burnSubtitle" in tr and not re.fullmatch(r"s(0|[1-9][0-9]{0,2})", tr["burnSubtitle"]):
            return 400, BAD
        now = time.time()
        old = self.playbacks.get(j.get("replaces"))
        if not (old and old["live"] and old.get("kind") == "playback"):
            old = None
        mine = [p for p in self.playbacks.values() if p["live"] and p.get("kind") == "playback" and p is not old]
        if purpose == "play" and len([p for p in mine if p["purpose"] == "play"]) >= lim["streams"]:
            if "busystreams" in self.faults:     # the fault: past the streams, the transcode budget's 503 (step 5 skipped)
                return 503, problem(503, "server-busy", "The server is busy; try again shortly")
            return 409, busy
        if purpose == "download" and (len([p for p in mine if p["purpose"] == "download"]) >= lim["downloads"] or
                                      len([x for x in self.downloads if x > now - 86400]) >= lim["downloadsPerDay"]):
            return 409, busy
        refused = problem(409, "delivery-refused", "This delivery is refused")
        target = problem(409, "target-refused", "This target is refused")
        if delivery == "file" and cp.get("parts", 1) > 1 and "partsfile" not in self.faults:
            return 409, refused
        subs = cp.get("subtitleTracks") or []
        if "burnSubtitle" in tr and tr["burnSubtitle"] not in [x["id"] for x in subs]:
            return 409, target
        if delivery is not None and delivery not in ("file", "remux", "transcode"):
            return 409, refused
        top = "video" if cp.get("video") else "audio"
        if delivery == "remux" and j["mediaType"] not in (top + "/mp2t", top + "/mp4"):
            return 409, target
        if tr.get("videoCodec", "h264") not in ("h264", "hevc", "copy") or \
                tr.get("audioCodec", "aac") not in ("aac", "ac3", "eac3", "copy"):
            return 409, target
        if tr.get("range", "sdr") not in ("sdr", "keep"):
            return 409, target
        if tr.get("videoCodec") == "copy" and "burnSubtitle" in tr:
            return 409, target
        audio = self._default_audio(cp, j.get("audioTrack"))
        # Step 6's cap, for play only: the lowest non-zero of the request's and
        # the carrier's; a transcode's own besides.
        cap = min([x for x in (j.get("maxBitrateKbps", 0), lim["bitrateKbps"]) if x] or [0]) if purpose == "play" else 0
        served_codecs, seg = None, None
        if delivery in ("file", "remux") and over_cap(cp, cap):
            return 409, refused             # bandwidth: the copy's overall rate above the cap (2.2 step 7)
        tcap = min([x for x in (cap, tr.get("maxBitrateKbps", 0)) if x] or [0])    # step 6: the transcode's cap too
        if purpose == "play" and delivery == "transcode" and tr.get("videoCodec") == "copy" and cp.get("video") \
                and over_cap(cp, tcap):
            return 409, target              # a copied picture can't be brought within the cap (2.7)
        if delivery:
            method = {"file": "direct", "remux": "remux", "transcode": "transcode"}[delivery]
        elif "capabilities" in j:
            try:
                got, seg, served_codecs = pick(j["capabilities"], cp, audio, cap, self.faults)
            except (AttributeError, KeyError, TypeError, ValueError):
                got = "baseline"            # only with the fault capsloose: a list out of its forms, read anyway
            method = {"file": "direct", "remux": "remux", "transcode": "transcode"}.get(got)
            if method is None:
                method = self._baseline(cp, audio, cap)
            if "capmethod" in self.faults and method == "direct":
                method = "remux"            # the file matches, a remux served
            if "capbaseline" in self.faults and not j["capabilities"]:
                method = "direct"           # nothing matches, the file served
        else:
            method = self._baseline(cp, audio, cap)
        # MPEG-TS segments: the baseline's always (2.7), a remux or a list's pick in mp2t; mp4 otherwise.
        if delivery == "remux":
            seg = j.get("mediaType")
            if "remuxts" in self.faults:     # the fault: a remux served in MPEG-TS whatever was asked
                seg = "x/mp2t"
        elif not delivery and seg is None:
            seg = None if "baselinemp4" in self.faults else "x/mp2t"
        ts = bool(seg) and seg.endswith("/mp2t")
        # A transcode that converts nothing takes none (2.6): video copy, or no
        # video; audio copy, or no audio track.
        takes = method == "transcode" and not ((tr.get("videoCodec") == "copy" or not cp.get("video")) and
                                               (tr.get("audioCodec") == "copy" or not audio))
        if purpose == "play" and takes and \
                sum(1 for p in mine if p.get("takes") and p["purpose"] == "play") >= lim["transcodes"]:
            return 503, problem(503, "server-busy", "The server is busy; try again shortly")
        pid = "play_" + "".join("abcdefghijklmnopqrstuvwxyz234567"[b % 32] for b in os.urandom(26))
        ticket = b64u(os.urandom(24))
        proto = "file" if method == "direct" else "hls"
        if "capproto" in self.faults and "capabilities" in j:
            proto = "hls"                   # direct over hls
        out = {"id": pid, "ticket": ticket, "protocol": proto, "method": method, "etag": cp["etag"],
               "positionMs": j.get("startPositionMs", 0) if purpose == "play" else 0, "versionId": cp["id"],
               "progressSeconds": self.PROGRESS}
        if audio and audio.get("id"):
            out["audioTrack"] = audio["id"]
        out["audioRenditions"] = proto == "hls" and j.get("audioRenditions") is True
        served, fonts = [], 0
        if video_key(t) and proto != "file":
            for x in subs:
                if x["format"] in PICTURES:
                    served.append({"id": x["id"], "form": "picture"})
                elif x["format"] in ("ass", "ssa"):
                    served.append({"id": x["id"], "form": "text", "ass": True})
                elif x["format"] in TEXTS:
                    served.append({"id": x["id"], "form": "text"})
            if served:
                out["subtitles"] = served
            if any(x["format"] in ("ass", "ssa") for x in subs):
                fonts = out["fontCount"] = 1
        queue = []
        for e in j.get("queue") or []:
            qc = self._copies(e["title"])
            if not qc:
                queue.append(None)
                continue
            qm = {"file": "direct", "remux": "remux", "transcode": "transcode"}.get(e.get("delivery", delivery), "remux")
            qcp = next((c for c in qc if c["id"] == e.get("versionId")), qc[0])
            queue.append({"title": e["title"], "versionId": qcp["id"], "method": qm,
                          "protocol": "file" if qm == "direct" else "hls"})
        if j.get("queue") is not None:
            out["queue"] = [e for e in queue if e] if "noqueue" not in self.faults else []   # the fault: the queue ignored
        layout = cp.get("previewLayout")
        self.playbacks[pid] = {"live": True, "method": method, "takes": takes, "ticket": ticket, "purpose": purpose,
                               "copy": cp, "title": t, "queue": [e["title"] for e in queue if e],
                               "queueProto": [e["protocol"] if e else "" for e in queue], "proto": proto,
                               "renditions": out["audioRenditions"], "played": now, "kind": "playback",
                               "codecs": served_codecs, "ts": ts,
                               "subtitles": served, "fontCount": fonts,
                               "sheetCount": -(-layout["tileCount"] // (layout["columns"] * layout["rows"])) if layout else 0}
        if old is not None:
            old["live"] = False
            self.tickets.pop(old["ticket"], None)
        if purpose == "download":
            self.downloads.append(now)
        self.tickets[ticket] = pid
        return 200, dumps(out)

    def _report_refusal(self, j):
        pid = j.get("id")
        if not isinstance(pid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", pid):
            return True
        if "positionMs" in j and not (is_int(j["positionMs"]) and 0 <= j["positionMs"] <= 8640000000):
            return True
        now = time.time()
        if "at" in j and not (is_int(j["at"]) and now - 30 * 86400 <= j["at"] <= now + 300):
            return True
        if "title" in j:
            p = self.playbacks.get(pid)
            if not isinstance(j["title"], str) or (p and j["title"] != p["title"] and j["title"] not in p["queue"]):
                return True
        return False

    def progress(self, j):
        if self._report_refusal(j) or ("paused" in j and not isinstance(j["paused"], bool)):
            if "malformed404" in self.faults:
                return 404, NF              # the fault: every malformed body a 404, its id well formed or not
            return 400, BAD
        p = self.playbacks.get(j["id"])
        if p and not p["live"] and p["purpose"] == "download" and "at" in j and time.time() <= p["played"] + 30 * 86400:
            return 200, b"{}"
        if (not p or not p["live"]) and "progress" not in self.faults:
            return 410, problem(410, "playback-stopped", "Playback was stopped")
        return 200, b"{}"

    def stop(self, j):
        if self._report_refusal(j):
            return 400, BAD
        p = self.playbacks.get(j["id"])
        if p:
            p["live"] = False
        return 200, b"{}"

    def _ticket(self, kind, **extra):
        ticket = b64u(os.urandom(24))
        pid = "t_" + ticket
        self.playbacks[pid] = dict({"live": True, "kind": kind, "purpose": kind, "until": time.time() + 600,
                                    "ticket": ticket, "method": None}, **extra)
        self.tickets[ticket] = pid
        return ticket

    def previews(self, j):
        if check_previews_request(j):
            return 400, BAD
        if self._gone(j["title"], "nogonepreviews"):
            return 404, GONE
        cp = next((c for c in self._copies(j["title"]) if c["id"] == j["versionId"]), None)
        if cp is None or not cp.get("previewLayout"):
            return 404, NF
        lay = cp["previewLayout"]
        ticket = self._ticket("previews", sheetCount=-(-lay["tileCount"] // (lay["columns"] * lay["rows"])))
        return 200, dumps({"ticket": ticket, "etag": cp["etag"]})

    def lyrics(self, j):
        if check_lyrics_request(j):
            return 400, BAD
        if self._gone(j["title"], "nogonelyrics"):
            return 404, GONE
        cp = next((c for c in self._copies(j["title"]) if c["id"] == j["versionId"]), None)
        if cp is None or cp.get("lyrics") not in ("plain", "synced"):
            return 404, NF
        return 200, LYRICS

    # ---- media (MSFP Media fetching 2, 3, 4.2; video 6): no browser's headers refused --------------

    def _master(self, p):
        return master_playlist(p)

    def handle_get(self, h):
        u = urllib.parse.urlsplit(h.path)
        if h.command == "GET" and h.path == API + "libraries":     # libraries over GET, without a body
            if h.headers.get("Authorization") != "Bearer " + TOKEN:
                return self.send(h, 401, problem(401, "sign-in-required", "Sign in"))
            return self.send(h, *self.route("libraries", {}))
        if not h.path.startswith(MEDIA):
            return self.send(h, 404, b"")
        if h.command != "GET":
            return self.send(h, 405, b"", extra=[("Allow", "GET")])
        if (u.query or "?" in h.path) and "query" not in self.faults:
            return self.send(h, 404, b"")
        parts = u.path[len(MEDIA):].split("/")
        with self.lock:
            pid = self.tickets.get(parts[0])
            p = self.playbacks.get(pid) if pid else None
            live = p is not None and (p["live"] or ("stopticket" in self.faults and p["kind"] == "playback")) \
                and (p["kind"] == "playback" or p["until"] > time.time())
        if not live:
            return self.send(h, 404, b"")
        name = "/".join(parts[1:])
        kind = p["kind"]
        if kind == "playback" and p["purpose"] == "download":
            kind = "download"
        names = ["v0.m3u8", "init.mp4", "seg0.mp4", "seg-1.mp4", "seg0.ts", "seg-1.ts"] + ["a%d.m3u8" % i for i in range(41)]
        ticket = {"kind": kind, "protocol": p.get("proto"), "subtitles": p.get("subtitles", []),
                  "fontCount": p.get("fontCount", 0), "sheetCount": p.get("sheetCount", 0),
                  "queue": p.get("queueProto", []), "names": names}
        if serves(ticket, name):
            return self.send(h, 404, b"")
        q = re.fullmatch(r"queue/([0-9]+)/(.+)", name)
        if q:
            name = q.group(2)
        vec = {c["name"]: c for c in self.media["hls"]}
        body, ctype, ranged = None, "application/octet-stream", False
        m = re.fullmatch(r"(subtitles|ass|pictures)/(s[0-9]+)/(0|[1-9][0-9]{0,3}|whole)", name)
        if kind in ("image", "previews") or name.startswith("trickplay/"):
            body, ctype = JPEG, "image/jpeg"
        elif name == "master.m3u8":
            body, ctype = self._master(p), "application/vnd.apple.mpegurl"
        elif name.endswith(".m3u8"):
            body, ctype = vec["a media playlist"]["text"].encode(), "application/vnd.apple.mpegurl"
            if p.get("ts"):
                body = ts_playlist(body)
        elif name in ("seg0.ts", "seg-1.ts"):
            body, ctype, ranged = (bytes([0x47]) + bytes(187)) * 20, "video/mp2t", True
            if "tsbytes" in self.faults:        # the fault: .ts segments that aren't MPEG-TS
                body = bytes(range(256)) * 15
        elif name in ("init.mp4", "seg0.mp4", "seg-1.mp4"):
            body, ctype, ranged = (bytes(range(256)) * 40)[:4000], "video/mp4", True
        elif name == "file":
            return self._file(h, p)
        elif m and m.group(1) == "subtitles":
            body, ctype = self.video["webvtt"][0]["output"].encode(), "text/vtt; charset=utf-8"
        elif m and m.group(1) == "ass":
            body, ctype = next(c for c in self.video["ass"] if c["valid"])["output"].encode(), "text/x-ass; charset=utf-8"
        elif m and m.group(1) == "pictures":
            body = bytes.fromhex(self.video["pgs"][0]["hex"])
        elif name.startswith("fonts/"):
            body, ctype = bytes.fromhex(self.video["fonts"][0]["hex"]), "font/ttf"
        if body is None:
            return self.send(h, 404, b"")
        rng = h.headers.get_all("Range") or []
        if ranged and rng:
            got = self._range(rng, len(body))
            if got is None:
                return self.send(h, 416, b"")
            start, end = got
            return self.send(h, 206, body[start:end + 1], ctype=ctype,
                             extra=[("Content-Range", "bytes %d-%d/%d" % (start, end, len(body)))])
        self.send(h, 200, body, ctype=ctype)

    _range = staticmethod(byte_range)

    def _file(self, h, p):
        """MSFP Media fetching 3.2 and 4.3: the copy as it is, by ranges, with its ETag; a download paced."""
        cp = p["copy"]
        size, data = cp["size"], self.file_bytes(cp)
        common = [("Accept-Ranges", "bytes"), ("ETag", '"%s"' % cp["etag"])]
        rng = h.headers.get_all("Range") or []
        if not rng:
            start, end, status = 0, size - 1, 200
        else:
            got = self._range(rng, size)
            if got is None:
                return self.send(h, 416, b"", extra=[("Content-Range", "bytes */%d" % size)])
            (start, end), status = got, 206
        extra = common + ([("Content-Range", "bytes %d-%d/%d" % (start, end, size))] if status == 206 else [])
        kbps = self.limits["downloadKbps"] if p["purpose"] == "download" else 0
        if not kbps:
            return self.send(h, status, data[start:end + 1], ctype="video/mp4", extra=extra)
        try:
            h.send_response(status)
            h.send_header("Content-Type", "video/mp4")
            for k, v in extra:
                h.send_header(k, v)
            h.send_header("Content-Length", str(end - start + 1))
            h.end_headers()
            rate, t0, sent = kbps * 125, time.time(), 0
            for i in range(start, end + 1, 32768):
                chunk = data[i:min(i + 32768, end + 1)]
                h.wfile.write(chunk)
                sent += len(chunk)
                wait = t0 + sent / rate - time.time()
                if wait > 0:
                    time.sleep(wait)
        except OSError:
            pass

    _files = {}

    def file_bytes(self, cp):
        key = (cp["etag"], cp["size"])
        if key not in self._files:
            self._files[key] = (bytes(range(251)) * (cp["size"] // 251 + 1))[:cp["size"]]
        return self._files[key]
