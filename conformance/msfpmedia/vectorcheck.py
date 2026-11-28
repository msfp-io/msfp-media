"""MSFP Media's readers against MSFP Media's vectors (vectors/v0/): the
encodings and JSON of base (base64url, hex, decimals, json, integers),
language codes and open values, listing (titleRequests, opaqueKeyParts,
localImages), playing (answers, refusals, restarts), fetching (media
names, names, ranges, the file's answers, relayed types, HLS), video
(titles, copies, keys, previews, codecs, answers, font sets, WebVTT,
ASS, PGS, fonts) and music. What a source decides is checked live,
through a carrier (checks.py); these are what a caller keeps."""

import os

from . import VECTORS, copies, media
from .base import NotIJSON, decimal, is_hex, is_int, parse_ijson, unb64u, check_media_name
from .listing import vectors_ok as listing_vectors_ok
from .media import Refused, check_pgs, check_playlist, rebuild_vtt
from .music import music_vectors_ok
from .playback import playback_vectors_ok


def vectors_ok(vec=VECTORS):
    """Every group of vectors/v0/*.json the readers decide: a list of
    mismatches."""
    import json
    bad = []

    def expect(group, name, want, got):
        if want != got:
            bad.append("%s / %s: expected %s, got %s" % (group, name, want, got))

    load = lambda name: json.load(open(os.path.join(vec, name + ".json")))

    base = load("base")
    for c in base["base64url"]:
        expect("base64url", c["name"], c["valid"], unb64u(c.get("text", ""), c["bytes"]) is not None)
    for c in base["hex"]:
        expect("hex", c["name"], c["valid"], is_hex(c.get("text", "")))
    for c in base["decimals"]:
        expect("decimals", c["name"], c["valid"], decimal(c.get("text", "")) is not None)
    for c in base["json"]:
        raw = bytes.fromhex(c["hex"]) if "hex" in c else c.get("text", "").encode("utf-8", "surrogatepass")
        try:
            parse_ijson(raw)
            ok = True
        except NotIJSON:
            ok = False
        expect("json", c["name"], c["valid"], ok)
    for c in base["integers"]:
        try:
            ok = is_int(parse_ijson(('{"n":%s}' % c["text"]).encode())["n"])
        except NotIJSON:
            ok = False
        expect("integers", c["text"], c["valid"], ok)
    for c in base["openTokens"]:
        expect("openTokens", c.get("text", ""), c["valid"], copies.token(c.get("text")) is not None)
    for c in base["languageCodes"]:
        expect("languageCodes", c["text"], c.get("output") if c["valid"] else None, copies.sent_tag(c["text"]))
    for c in base["openMediaTypes"]:
        expect("openMediaTypes", c.get("text", ""), c["valid"], copies.media_type(c.get("text")) is not None)

    fetching = load("fetching")
    video = load("video")
    listing = load("listing")
    for c in video["webvtt"]:
        raw = bytes.fromhex(c["hex"]) if "hex" in c else c.get("text", "").encode("utf-8", "surrogatepass")
        try:
            out, ok = rebuild_vtt(raw).decode(), True
        except Refused:
            out, ok = None, False
        expect("webvtt", c["name"], (c["valid"], c.get("output")), (ok, out if ok else None))
    for c in video["ass"]:
        raw = bytes.fromhex(c["hex"]) if "hex" in c else c.get("text", "").encode("utf-8", "surrogatepass")
        try:
            out, ok = media.rebuild_ass(raw).decode(), True
        except Refused:
            out, ok = None, False
        expect("ass", c["name"], (c["valid"], c.get("output")), (ok, out if ok else None))
    audio_ids = ["a%d" % i for i in range(1, 41)]
    for c in fetching["hls"]:
        expect("hls", c["name"], c["valid"], check_playlist(c.get("text", "").encode(), audio_ids)[0] is None)
    for c in video["pgs"]:
        try:
            check_pgs(bytes.fromhex(c.get("hex", "")))
            ok = True
        except Refused:
            ok = False
        expect("pgs", c["name"], c["valid"], ok)
    for c in video["fonts"]:
        try:
            got = media.check_font(bytes.fromhex(c["hex"]))
        except Refused:
            got = None
        expect("fonts", c["name"], c.get("type") if c["valid"] else None, got)
    for c in fetching["ranges"]:
        try:
            got = media.check_range(c["text"], c["size"])
        except Refused:
            got = None
        expect("ranges", c["name"], (c["start"], c["end"]) if c["valid"] else None, got)
    for c in fetching["fileAnswers"]:
        why = media.check_file_answer(c.get("range"), c["size"], c["etag"], c["status"], c.get("etagHeader"),
                                           c.get("contentRange"), c.get("contentLength"))
        expect("fileAnswers", c["name"], c["valid"], why is None)
    for c in fetching["names"]:
        expect("names", c["name"], c["valid"], media.serves(c["ticket"], c["text"]) is None)
    for c in fetching["relayTypes"]:
        expect("relayTypes", c["name"], c["output"], media.relay_type(c["what"], c["value"]))
    for c in listing["localImages"]:
        if c["side"] == "answer":
            try:
                t = media.image_answer(parse_ijson(c["body"].encode()))
                got = (True, t, media.image_url(c["streamRoot"], t))
            except (Refused, ValueError, NotIJSON):
                got = (False, None, None)
            expect("localImages", c["name"], (c["valid"], c.get("ticket"), c.get("url")), got)
        elif c["side"] == "image":
            try:
                got = media.image_kind(bytes.fromhex(c.get("hex", "")), c.get("size", 0))[0]
            except Refused:
                got = None
            expect("localImages", c["name"], c.get("format") if c["valid"] else None, got)
    for group in ("titles", "extras", "localTitles"):
        for c in video[group]:
            try:
                out, ok = copies.dumps(copies.keep_video_title(copies.loads(c["text"]), video["libraries"])), True
            except ValueError:
                out, ok = None, False
            expect("video " + group, c["name"], (c["valid"], c.get("output")), (ok, out))
    for c in video["copies"]:
        try:
            out, ok = copies.dumps(copies.keep_video_copy(copies.loads(c["text"]))), True
        except ValueError:
            out, ok = None, False
        expect("video copies", c["name"], (c["valid"], c.get("output")), (ok, out))
    for group in ("localKeys", "tvdbKeys"):
        for c in video[group]:
            k = copies.video_key(c["text"])
            expect("video " + group, c["name"], c.get("kind") if c["valid"] else None, k.kind if k else None)
    for c in video["previews"]:
        if c["side"] == "request":
            try:
                o = copies.loads(c["text"])
            except ValueError:
                o = None
            expect("video previews", c["name"], c["valid"], copies.check_previews_request(o) is None)
            continue
        try:
            out, ok = copies.dumps(copies.keep_previews_answer(copies.loads(c["text"]))), True
        except ValueError:
            out, ok = None, False
        expect("video previews", c["name"], (c["valid"], c.get("output")), (ok, out))
    for c in video["codecs"]:
        try:
            out, ok = copies.dumps(copies.read_codecs(copies.loads(c["text"]))), True
        except ValueError:
            out, ok = None, False
        expect("video codecs", c["name"], (c["valid"], c.get("output")), (ok, out))
    answer_copy = copies.keep_video_copy(copies.loads(video["answerCopy"]))
    for c in video["answers"]:
        try:
            out, ok = copies.dumps(copies.keep_video_answer(copies.loads(c["text"]), answer_copy, video["streamRoot"])), True
        except ValueError:
            out, ok = None, False
        expect("video answers", c["name"], (c["valid"], c.get("output")), (ok, out))
    for c in video["fontSets"]:
        try:
            n, total = copies.check_font_set(copies.loads(c["text"]))
            out, ok = '{"fonts":%d,"bytes":%d}' % (n, total), True
        except ValueError:
            out, ok = None, False
        expect("video fontSets", c["name"], (c["valid"], c.get("output")), (ok, out))
    for c in listing["opaqueKeyParts"]:
        expect("opaqueKeyParts", c.get("text", ""), c["valid"], copies.OPAQUE.fullmatch(c.get("text", "")) is not None)
    for c in fetching["mediaNames"]:
        expect("mediaNames", c.get("text", ""), c["valid"], check_media_name(c.get("text", "")) is None)
    bad += playback_vectors_ok(os.path.join(vec, "playing.json"))
    bad += listing_vectors_ok(os.path.join(vec, "listing.json"))
    bad += music_vectors_ok(os.path.join(vec, "music.json"))
    return bad
