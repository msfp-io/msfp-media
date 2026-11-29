"""What a viewer's server keeps of a play answer (MSFP Media playing 2.3,
as a carrier, MSFP's playback part, carries it) and the URLs it builds
from the answer's ticket (MSFP Media fetching 1), what it does with a
play refused (MSFP Media playing 2.5, base 4), and what it does on a
restart (MSFP Media playing 2.7), verified against vectors/v0/playing.json
(answers, refusals, restarts). The requests, replaces, deliveries,
baseline, queueEntries, downloads and reports are a source's decisions,
which the live checks test (and MSFP's fake makes).

A carrier's own purposes (MSFP's scan) come as purposes: {name: {"deliveries":
the deliveries it takes, "keep": a function (answer, kept) adding the
members a caller keeps of its answer}}."""

import json
import re

from .copies import OPAQUE, SERVED_FORM, dumps, int_in, loads

PLAY_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")   # opaque (proposal 17), unguessable
AUDIO_ID = re.compile(r"a(0|[1-9][0-9]{0,2})")
MAX_POSITION = 8640000000
MAX_KBPS = 10000000
METHODS = ("direct", "remux", "transcode")
HLS_TYPE = "application/vnd.apple.mpegurl"
# delivery asked -> the method the answer must give (MSFP Media playing 2.7)
DELIVERY_METHOD = {"file": "direct", "remux": "remux", "transcode": "transcode"}
PROGRESS_LOW, PROGRESS_HIGH, PROGRESS_DEFAULT = 45, 120, 60   # progressSeconds (MSFP Media playing 2.3, 3)
DELIVERIES = ("file", "remux", "transcode")
STREAM_NAME = {"hls": "master.m3u8", "file": "file"}
CAPABILITIES = "capabilities"    # as delivery: a play with a capability list (MSFP Media playing 2.8)


class Refused(ValueError):
    """The viewer's server sends stop and gives up (MSFP Media playing 2.3)."""


def _show(v):
    return json.dumps(v) if isinstance(v, str) else repr(v)


def _int(v):
    """An MSFP integer (core 2.3) of any size within 2^53, or None."""
    return int_in(v, -2**53 + 1, 2**53 - 1)


def keep_play_answer(o, root, delivery=None, catalog_etag=None, purpose=None, part="video", catalog_subtitles=(),
                     purposes=None):
    """MSFP Media playing 2.3 and MSFP Media video 5.3: what the viewer's server keeps of a play
    answer, and urls, the URLs it builds from the stream root and the
    ticket (the stream; each subtitle track's subtitles/, ass/ or
    pictures/ base; each font), a dict in the vectors' order, with
    readTitleAgain when the etag isn't the catalog's; raises Refused when
    it sends stop and gives up. Answers carry no URL (proposal 17): any
    member it doesn't define, a url among them, is ignored. delivery
    CAPABILITIES: the request carried a capability list (playing 2.8),
    and the source picked the delivery its method says. catalog_subtitles:
    the copy's subtitle track IDs, or a dict of each ID to its catalog
    format (MSFP Media video 5.4's table then applies: an entry of
    another form than its format's is dropped alone); at most 64 entries
    are kept (video 5.3)."""
    if not isinstance(o, dict):
        raise Refused("not a JSON object")

    def text(name):
        if name not in o:
            raise Refused("no %s" % name)
        if not isinstance(o[name], str):
            raise Refused("%s isn't a string" % name)
        return o[name]

    def formed(name):
        v = text(name)
        if not OPAQUE.fullmatch(v):
            raise Refused("%s doesn't match ^[A-Za-z0-9_-]{1,64}$" % name)
        return v
    out = {"id": formed("id"), "ticket": formed("ticket")}
    proto = text("protocol")
    if proto not in ("hls", "file"):
        raise Refused("protocol %s isn't hls or file" % _show(proto))
    want = {None: "hls", "": "hls", "file": "file", "remux": "hls", "transcode": "hls"}.get(delivery, "hls")
    if delivery == CAPABILITIES:
        want = "file" if o.get("method") == "direct" else "hls"     # with capabilities: file with direct, else hls
    if proto != want:
        raise Refused("protocol %s for delivery %s: %s only" % (proto, _show(delivery or ""), want))
    out["protocol"] = proto
    m = text("method")
    if m not in METHODS:
        raise Refused("method %s" % _show(m))
    if delivery in DELIVERY_METHOD and m != DELIVERY_METHOD[delivery]:
        raise Refused("method %s for delivery %s" % (m, delivery))
    out["method"] = m
    et = text("etag")
    if not OPAQUE.fullmatch(et):
        raise Refused("etag isn't 1 to 64 characters of A-Z a-z 0-9 - _")
    out["etag"] = et
    if "positionMs" not in o:
        raise Refused("no positionMs")
    pos = _int(o["positionMs"])
    if pos is None:
        raise Refused("positionMs isn't an integer")
    if not 0 <= pos <= MAX_POSITION:
        raise Refused("positionMs out of 0 to 100 days")
    out["positionMs"] = pos
    out["versionId"] = formed("versionId")
    if "audioTrack" in o:
        if not isinstance(o["audioTrack"], str):
            raise Refused("audioTrack isn't a string")
        if AUDIO_ID.fullmatch(o["audioTrack"]):
            out["audioTrack"] = o["audioTrack"]
    if "audioRenditions" in o:
        if not isinstance(o["audioRenditions"], bool):
            raise Refused("audioRenditions isn't a boolean")
        if o["audioRenditions"] and proto == "hls":
            out["audioRenditions"] = True
    if "maxBitrateKbps" in o:
        b = _int(o["maxBitrateKbps"])
        if b is None:
            raise Refused("maxBitrateKbps isn't an integer")
        if 0 <= b <= MAX_KBPS:
            out["maxBitrateKbps"] = b
    n = _int(o.get("progressSeconds"))
    out["progressSeconds"] = n if n is not None and PROGRESS_LOW <= n <= PROGRESS_HIGH else PROGRESS_DEFAULT
    own = (purposes or {}).get(purpose)
    if own and own.get("keep"):
        own["keep"](o, out)
    base = root + out["ticket"] + "/"
    urls = [base + STREAM_NAME[proto]]
    if part == "video":
        subs = []
        formats = catalog_subtitles if isinstance(catalog_subtitles, dict) else {}
        for e in o.get("subtitles") if isinstance(o.get("subtitles"), list) else []:
            if len(subs) == 64:
                break
            if not isinstance(e, dict):
                continue
            sid, form = e.get("id"), e.get("form")
            if not isinstance(sid, str) or sid not in catalog_subtitles or any(x["id"] == sid for x in subs) \
                    or form not in ("text", "picture"):
                continue
            ass = e.get("ass") is True and form == "text"
            want = SERVED_FORM.get(formats.get(sid) or "")
            if want and (want[0] != form or want[1] != ass):
                continue
            x = {"id": sid, "form": form}
            if ass:
                x["ass"] = True
            subs.append(x)
        if subs:
            out["subtitles"] = subs
        n = _int(o.get("fontCount"))
        if n is not None and 0 < n <= 64:
            out["fontCount"] = n
        for x in subs:
            if x["form"] == "picture":
                urls.append(base + "pictures/" + x["id"])
                continue
            urls.append(base + "subtitles/" + x["id"])
            if x.get("ass"):
                urls.append(base + "ass/" + x["id"])
        urls += [base + "fonts/%d" % i for i in range(out.get("fontCount", 0))]
    out["urls"] = urls
    if catalog_etag and et != catalog_etag:
        out["readTitleAgain"] = True
    return out


def progress_seconds(o):
    """The interval a caller sends progress at, from a play answer
    (MSFP Media playing 2.3): 45 to 120, else 60. The idle limit is twice it."""
    n = _int(o.get("progressSeconds")) if isinstance(o, dict) else None
    return n if n is not None and PROGRESS_LOW <= n <= PROGRESS_HIGH else PROGRESS_DEFAULT


# ---- refusals of play (MSFP Media playing 2.5, base 4; playback 2) -----------------

def _targets_formed(t):
    """A transcode object of the forms of play's step 1 (MSFP Media
    playing 2.7) and burnSubtitle's of step 4."""
    from .copies import token
    if not isinstance(t, dict):
        return False
    for f in ("videoCodec", "audioCodec", "range"):
        if f in t and (not isinstance(t[f], str) or token(t[f]) is None):
            return False
    for f, ok in (("maxHeight", lambda v: v in (480, 720, 1080, 1440, 2160, 4320)),
                  ("maxBitrateKbps", lambda v: 1000 <= v <= MAX_KBPS and v % 1000 == 0),
                  ("audioChannels", lambda v: v in (2, 6, 8))):
        if f in t:
            n = _int(t[f])
            if n is None or not ok(n):
                return False
    if "burnSubtitle" in t and not (isinstance(t["burnSubtitle"], str)
                                    and re.fullmatch(r"s(0|[1-9][0-9]{0,2})", t["burnSubtitle"])):
        return False
    return True


def keep_instead(v, purpose="play", purposes=None):
    """MSFP Media base 4: the entries of instead a caller may ask for: of
    the first 4, each object with a delivery whose delivery, mediaType and
    transcode keep the forms of a play request of that purpose, with only
    those members."""
    from .copies import media_type, token
    if not isinstance(v, list):
        return []
    out = []
    for e in v[:4]:
        if not isinstance(e, dict):
            continue
        d = e.get("delivery")
        if not isinstance(d, str) or token(d) is None:
            continue
        if ("mediaType" in e) != (d == "remux"):
            continue
        keep = {"delivery": d}
        if "mediaType" in e:
            if not isinstance(e["mediaType"], str) or media_type(e["mediaType"]) is None:
                continue
            keep["mediaType"] = e["mediaType"]
        t = None
        if "transcode" in e:
            if d != "transcode" or not _targets_formed(e["transcode"]):
                continue
            t = e["transcode"]
            keep["transcode"] = dict(sorted(t.items()))
        elif d == "transcode":
            t = {}
        if d in DELIVERIES and purpose == "download" and not (
                d == "file" or d == "transcode" and ("maxHeight" in t or "maxBitrateKbps" in t)):
            continue
        own = (purposes or {}).get(purpose)
        if d in DELIVERIES and own and d not in own["deliveries"]:
            continue
        out.append(keep)
    return out


def read_refusal(status, signed, body, purpose="play", purposes=None):
    """What a viewer's server does with a play refused (MSFP Media playing
    2.5, base 4; playback 2): tells (asks again, not playable, busy now),
    instead, retryAfter, dropTitle, in the vectors' member order."""
    if not signed:
        return {"tells": "busy now"}
    try:
        o = loads(body) if isinstance(body, (str, bytes)) else body
    except ValueError:
        o = None
    o = o if isinstance(o, dict) else {}
    typ = o.get("type") if isinstance(o.get("type"), str) else ""
    r = _int(o.get("retryAfter"))
    busy = {"tells": "busy now"}
    if r is not None and 1 <= r <= 3600:
        busy["retryAfter"] = r
    if status in (429, 503):
        return busy
    if status == 409:
        if typ in ("delivery-refused", "target-refused"):
            out = {"tells": "asks again"}
            inst = keep_instead(o.get("instead"), purpose or "play", purposes)
            if inst:
                out["instead"] = inst
            return out
        if typ == "not-playable":
            return {"tells": "not playable"}
        return busy
    out = {"tells": "not playable"}
    if status == 404 and typ == "gone":
        out["dropTitle"] = True
    return out


# ---- restarts (MSFP Media playing 2.7) --------------------------------------------------------

def restart(reading, request, status, answer, root):
    """What a viewer's server reading reading's file does with the answer
    to a new play: {"join": True, "offset": n} to go on at the same byte,
    else join false with stopNew, failRead, readTitles as they apply."""
    fail = {"join": False, "failRead": True, "readTitles": True}
    rp = reading.get("purpose") or "play"
    if reading.get("delivery") != "file" or not isinstance(request, dict):
        return fail
    purpose = request.get("purpose") if isinstance(request.get("purpose"), str) and request.get("purpose") else "play"
    if request.get("versionId") != reading.get("versionId") or purpose != rp or request.get("delivery") != "file":
        return fail
    if status != 200:
        return fail
    stop = {"join": False, "stopNew": True, "failRead": True, "readTitles": True}
    try:
        kept = keep_play_answer(answer, root, delivery="file", purpose=rp)
    except Refused:
        return stop
    if kept["etag"] != reading.get("etag"):
        return stop
    return {"join": True, "offset": reading["offset"]}


def playback_vectors_ok(path, purposes=None):
    """Checks keep_play_answer, read_refusal and restart against a file of
    play's cases (vectors/v0/playing.json, or a carrier's, with its own
    purposes): a list of mismatches. Groups the file lacks are skipped."""
    v = json.load(open(path))
    root = v["context"]["streamRoot"]
    bad = []
    for c in v.get("answers", []):
        ask = c.get("asked", {})
        try:
            subs = ask.get("catalogSubtitles") or ()
            if ask.get("catalogFormats"):
                subs = {x: ask["catalogFormats"].get(x, "") for x in subs}
            out, ok = dumps(keep_play_answer(loads(c["text"]), root, ask.get("delivery"), ask.get("catalogEtag"),
                                             ask.get("purpose"), ask.get("part"), subs, purposes)), True
        except (Refused, ValueError) as e:
            out, ok = str(e), False
        if ok != c["valid"] or (ok and out != c["output"]):
            bad.append("playback answers %s: %s %s" % (c["name"], ok, out))
    for c in v.get("refusals", []):
        got = dumps(read_refusal(c["status"], c["signed"], c.get("body", ""), c.get("purpose") or "play", purposes))
        if got != c["output"]:
            bad.append("playback refusals %s: %s, not %s" % (c["name"], got, c["output"]))
    for c in v.get("restarts", []):
        ans = loads(c["answer"]) if c.get("answer") else None
        got = restart(c["reading"], loads(c["request"]), c["status"], ans, root)
        if got["join"] != c["valid"] or dumps(got) != c["output"]:
            bad.append("playback restarts %s: %s" % (c["name"], dumps(got)))
    return bad
