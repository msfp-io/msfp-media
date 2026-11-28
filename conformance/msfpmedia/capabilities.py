"""The checks of the capability list (MSFP Media playing 2.8), the one
part of MSFP Media a carrier between servers can't reach: a caller that
plays on a device of its own sends, instead of delivery, everything its
device plays; the source picks the delivery and says which in method.

Only what 2.8 (with 2.2 step 1, 2.3 and 2.5) says a source does is
checked:

- CP1: through a carrier that doesn't take the list, it is refused (400);
- CP2: a list that breaks 2.8's forms or bounds, or comes with delivery,
  mediaType or transcode, or with another purpose than play, is refused
  (400);
- CP3: values of the right form it doesn't know are hints: ignored,
  matching nothing;
- CP4 to CP8, CP10 to CP19: what the source picks, in 2.8's order (file,
  remux, transcode, the baseline), for lists built from the catalog's
  copies: every field matching (the file); no container (remux); an
  audio track no entry matches; nothing at all; the cap below the copy's
  rate; a video or an audio limit below the copy's; two entries of one
  codec; audio/<sub> for video/<sub>; a copy of several parts; Dolby
  Vision; a track's own audio;
- CP9: across every answer to a list, protocol file exactly with method
  direct (2.3), and never delivery-refused or target-refused (2.5).

A pick depends on what the source makes: where 2.8 says "the first it
can make", the check asks first for that delivery explicitly, and
expects the list's answer to pick it only when the source served it, and
never when it refused it. A transcode (step 3) converts each stream no
entry matches to a codec of the list: the checks read the master
playlist's CODECS, which must name only the list's codecs, else be the
baseline (step 4).

CapabilityChecks is mixed into a suite beside checks.MediaChecks; it
needs carrier.capabilities (whether the carrier takes the list)."""

import re
from fractions import Fraction

from .base import dumps, is_int
from .checks import _avc_within, baseline_facts, parts_of
from .copies import video_key
from .media import hls_attributes
from .playback import CAPABILITIES
from .report import PASS

# A codecs string's sample entry, as the registry's codec (MSFP Media video 3.5).
FOURCC = {"avc1": "h264", "avc3": "h264", "hvc1": "hevc", "hev1": "hevc", "av01": "av1", "vp09": "vp9",
          "mp4a": "aac", "ac-3": "ac3", "ec-3": "eac3", "opus": "opus", "Opus": "opus", "fLaC": "flac", "flac": "flac",
          "dtsc": "dts", "dtsh": "dts", "dtsl": "dts", "dtse": "dts"}
PAIRS = ("mp4", "matroska", "webm", "ogg", "3gpp", "3gpp2", "mp2t")    # video 3.5: audio/<sub> and video/<sub> the same


def _x():
    from .report import Fail, Skip
    return Fail, Skip


def _track_of(cp, tid=None):
    """The audio track tid of a video copy (the file's default without one),
    or a music copy's own audio (MSFP Media music 3.3), as a dict."""
    tracks = [t for t in cp.get("audioTracks") or [] if isinstance(t, dict)]
    if tracks:
        return next((t for t in tracks if t.get("id") == tid), None) or next(
            (t for t in tracks if t.get("default") is True), tracks[0])
    if isinstance(cp.get("codec"), str):
        return {k: cp[k] for k in ("codec", "codecs", "channels", "sampleRate", "bitDepth") if k in cp}
    return None


def device_of(cp, track):
    """A capability list that every field of the copy and its audio track
    matches (MSFP Media playing 2.8): its container as a file, its video
    stream's codec and limits exactly, its audio track's. Skip when the
    listing leaves out what no list can match: a track's channels
    (maxChannels always applies), or the codecs its codec requires."""
    _, Skip = _x()
    v = cp.get("video") if isinstance(cp.get("video"), dict) else None
    if track and not is_int(track.get("channels")):
        raise Skip("the listing leaves out the audio's channels: no list matches it (MSFP Media playing 2.8)")
    for s in [x for x in (v, track) if x]:
        if s.get("codec") in ("h264", "hevc", "av1", "vp9", "aac", "dts") and not isinstance(s.get("codecs"), str):
            raise Skip("the listing leaves out the %s codecs: no list matches it (MSFP Media playing 2.8)" % s.get("codec"))
    caps = {}
    if isinstance(cp.get("mediaType"), str):
        caps["files"] = [cp["mediaType"]]
    v = cp.get("video") if isinstance(cp.get("video"), dict) else None
    if v:
        e = {"codec": v["codec"]}
        if isinstance(v.get("codecs"), str):
            e["codecs"] = [v["codecs"]]
        for f, k in (("width", "maxWidth"), ("height", "maxHeight"), ("bitDepth", "maxBitDepth")):
            if is_int(v.get(f)):
                e[k] = v[f]
        if isinstance(v.get("fps"), str):
            e["maxFps"] = v["fps"]
        col = v.get("colour") if isinstance(v.get("colour"), dict) else {}
        e["transfers"] = [col["transfer"] if is_int(col.get("transfer")) else 1]
        if isinstance(v.get("hdr"), list) and v["hdr"]:
            e["hdr"] = list(v["hdr"])
        if isinstance(v.get("dv"), dict) and is_int(v["dv"].get("profile")):
            e["dv"] = [v["dv"]["profile"]]
        if v.get("interlaced") is True:
            e["interlaced"] = True
        if v.get("codec") == "h264" and is_int(v.get("refFrames")):
            e["maxRefFrames"] = v["refFrames"]
        if isinstance(cp.get("threeD"), str):
            e["threeD"] = [cp["threeD"]]
        caps["video"] = [e]
    if track:
        a = {"codec": track["codec"]}
        if isinstance(track.get("codecs"), str):
            a["codecs"] = [track["codecs"]]
        for f, k in (("channels", "maxChannels"), ("sampleRate", "maxSampleRate"), ("bitDepth", "maxBitDepth")):
            if is_int(track.get(f)):
                a[k] = track[f]
        caps["audio"] = [a]
    return caps


def _with(caps, part, drop=(), **change):
    """caps with its first video or audio entry changed (members dropped, others set)."""
    out = dict(caps)
    first = {k: v for k, v in caps[part][0].items() if k not in drop}
    out[part] = [dict(first, **change)] + caps[part][1:]
    return out


def _half_fps(f):
    q = Fraction(f) / 2
    return "%d/%d" % (q.numerator, q.denominator) if q.numerator <= 1000000 and q.denominator <= 1000000 else None


def master_codecs(text):
    """The CODECS strings of a master playlist's variants."""
    out = []
    for line in text.decode("utf-8", "replace").split("\n"):
        if line.startswith("#EXT-X-STREAM-INF:"):
            try:
                a = hls_attributes(line.split(":", 1)[1].strip())
            except ValueError:
                continue
            out += [x.strip() for x in (a.get("CODECS") or "").strip('"').split(",") if x.strip()]
    return out


def converted_problem(codecs, caps):
    """playing 2.8 steps 3 and 4: None when every codec a transcode serves
    is one of the list's, or the whole is the baseline's (H.264 within High
    4.1, AAC-LC); else why not. A sample entry the suite doesn't know
    can't be judged, and passes."""
    if all(_avc_within(s) or s == "mp4a.40.2" for s in codecs):
        return None             # the baseline's codecs (step 4)
    listed = {e.get("codec") for p in ("video", "audio") for e in caps.get(p) or [] if isinstance(e, dict)}
    off = [s for s in codecs if FOURCC.get(s.split(".")[0]) not in (None,) + tuple(listed)]
    if off:
        return "the transcode serves %s, of no codec of the list (%s), and isn't the baseline (MSFP Media playing 2.8 " \
               "step 3: each stream no entry matches converted to a codec of the list; with none, step 4, the " \
               "baseline)" % (", ".join(off), ", ".join(sorted(x for x in listed if x)) or "none")
    return None


class CapabilityChecks:
    def capability_checks(self):
        Fail, Skip = _x()
        c = self.carrier
        st = {"answers": []}
        takes = bool(getattr(c, "capabilities", False))

        def title():
            if "key" not in st:
                st["key"] = self.playable()
                cp = self.copy_of(st["key"])
                if not cp:
                    raise Skip("the title has no copy in the catalog")
                st["copy"], st["track"] = cp, _track_of(cp)
            return st["key"]

        def top(cp):
            return "video" if isinstance(cp.get("video"), dict) else "audio"

        def body_of(key, cp, **extra):
            b = dict({"title": key, "versionId": cp["id"]}, **extra)
            t = _track_of(cp)
            if t and t.get("id"):
                b["audioTrack"] = t["id"]
            return b

        def ask(caps, key=None, cp=None, **extra):
            title()
            return self.play(dict(body_of(key or st["key"], cp or st["copy"], **extra), capabilities=caps))

        def picked(caps, key=None, cp=None, busy_ok=True, **extra):
            """A play with caps: its answer, as a caller keeps it (view), and
            stopped. 503 server-busy is allowed only where the source may
            pick a transcode (busy_ok); anything else but 200 fails."""
            title()
            key, cp = key or st["key"], cp or st["copy"]
            a = ask(caps, key, cp, **extra)
            st["answers"].append(a)
            if a.status == 503 and c.carried(a) and a.problem_type() == "server-busy":
                if busy_ok:
                    raise Skip("503 server-busy: the source's transcodes are all in use")
                raise Fail("503 server-busy where the list picks a delivery that takes no transcode (MSFP Media "
                           "playing 2.8: 503 only when a transcode isn't free)")
            if a.status == 409 and a.problem_type() in ("delivery-refused", "target-refused"):
                raise Fail("%s: with capabilities the source picks only what it makes, never %s (MSFP Media playing 2.5)"
                           % (a.short(), a.problem_type()))
            c.expect(a, 200)
            try:
                bad, pb = self.check_playback(a.json, key, CAPABILITIES)
                if pb is None or bad:
                    raise Fail("\n".join(bad))
                pb["_caps"] = caps
                if pb["method"] == "transcode":     # what it converts to, read while the playback is live
                    s, _, m = c.get(pb["url"])
                    pb["_master"] = (s, m)
            finally:
                self.stop(a.json)
            return pb

        def makes(body, key=None, cp=None):
            """Whether the source serves this explicit delivery of the copy now."""
            title()
            a = self.play(body_of(key or st["key"], cp or st["copy"], **body))
            if a.status == 200 and isinstance(a.json, dict):
                self.stop(a.json)
                return True
            return False

        def baseline_rule(pb, why, key=None, cp=None, over=None):
            """What the baseline allows (MSFP Media playing 2.7): HLS, left
            unchanged only within it and within the cap (over: the cap the
            copy's rate is above); a fact the listing leaves out isn't known
            to be within (a transcode then)."""
            key, cp = key or st["key"], cp or st["copy"]
            out, unknown = baseline_facts(cp, pb.get("audioTrack"), bool(video_key(key)))
            if over:
                out = out + ["its overall rate above the cap of %d kbit/s" % over]
            if pb["protocol"] != "hls":
                raise Fail("%s: %s over %s; the baseline is complete HLS (MSFP Media playing 2.7, 2.8 step 4)" % (
                    why, pb["method"], pb["protocol"]))
            if pb["method"] != "transcode" and out:
                raise Fail("%s: method %s of a copy outside the baseline (%s); 2.8 picks the baseline here, a transcode "
                           "(MSFP Media playing 2.7, 2.8)" % (why, pb["method"], "; ".join(out)))
            if out:
                return "%s over hls (the copy outside the baseline)" % pb["method"]
            if unknown and pb["method"] != "transcode":
                raise Fail("%s: method %s of a copy whose listing leaves out %s; MSFP Media playing 2.7: a fact left out "
                           "isn't known to be within, that stream converted" % (why, pb["method"], ", ".join(unknown)))
            return "%s over hls (the copy within it)" % pb["method"]

        def transcoded(pb):
            """A transcode picked from a list (step 3): the codecs its master playlist names."""
            s, m = pb["_master"]
            if s != 200:
                raise Fail("master.m3u8 of the transcode: %d" % s)
            codecs = master_codecs(m)
            why = converted_problem(codecs, pb["_caps"])
            if why:
                raise Fail(why)
            return "transcode over hls, CODECS %s" % ",".join(codecs)

        def neither(pb, why, key=None, cp=None, over=None):
            """Neither the file nor a remux (but a remux that is the
            baseline, within the cap): a transcode to the list's codecs, or
            the baseline."""
            if pb["method"] == "direct":
                raise Fail("%s: direct over %s; MSFP Media playing 2.8: the file matches only when every field does" % (
                    why, pb["protocol"]))
            if pb["method"] == "transcode":
                return transcoded(pb)
            return baseline_rule(pb, why, key, cp, over)

        def file_case(caps, why, key=None, cp=None, explicit=None):
            """A list the file should match: the file when the source serves
            it as delivery file (asked the same way), never when it refuses
            it; a 503 then fails."""
            extra = dict(explicit or {})
            served = makes(dict(extra, delivery="file"), key, cp)
            pb = picked(caps, key, cp, busy_ok=not served, **extra)
            if not served:
                if pb["method"] == "direct":
                    raise Fail("%s: the source refuses delivery file of this copy%s, yet the list gives direct over file "
                               "(MSFP Media playing 2.8: it picks only what it makes)" % (
                                   why, " with maxBitrateKbps %d" % extra["maxBitrateKbps"] if extra else ""))
                return "%s over %s (delivery file refused%s, and the list doesn't give it)" % (
                    pb["method"], pb["protocol"], " with that cap" if extra else "")
            if (pb["method"], pb["protocol"]) != ("direct", "file"):
                raise Fail("%s (%s), and the source serves the file asked as delivery file: %s over %s; MSFP Media "
                           "playing 2.8 picks file first, method direct" % (
                               why, dumps(caps).decode()[:200], pb["method"], pb["protocol"]))
            return "direct over file"

        def playable_copies(pred):
            return [(t["key"], x) for t in self.whole or [] for x in (t.get("copies") or [])
                    if isinstance(x, dict) and video_key(t["key"]) and video_key(t["key"]).kind in ("movie", "episode", "extra")
                    and pred(x)]

        def refused_here():
            if takes:
                raise Skip("the carrier takes a capability list (the binding says so)")
            title()
            a = ask(device_of(st["copy"], st["track"]))
            if a.status == 200:
                self.stop(a.json)
            c.expect(a, 400, "invalid-request")
            return "a well-formed capability list refused with 400 invalid-request"
        self.check("CP1", "MSFP Media playing 2.2, 2.8", "a carrier that doesn't take a capability list: the list refused "
                   "with 400", refused_here)

        def need():
            if not takes:
                raise Skip("the carrier doesn't take a capability list (the binding says so)")
            return title()

        def malformed():
            need()
            good = device_of(st["copy"], st["track"])
            t = top(st["copy"])
            H = {"codec": "h264", "codecs": ["avc1.640028"]}
            V = {"codec": "hevc", "codecs": ["hvc1.2.4.L153.B0"]}
            A = {"codec": "aac", "codecs": ["mp4a.40.2"]}
            # Each bound as 2.8's tables state it, quoted.
            forms = [("an array", []), ("a string", "all"),
                     ("files not an array", {"files": "video/mp4"}),
                     ("files of 65 media types", {"files": ["video/x-c%d" % i for i in range(65)]}),   # files: "at most 64"
                     ("segments of 5", {"segments": ["video/mp2t", "video/mp4", "audio/mp2t", "audio/mp4",
                                                     "video/x-c"]}),                                    # "at most 4"
                     ("a media type that isn't one", {"files": ["Video/MP4 "]}),
                     ("33 video entries", {"video": [dict(H, maxHeight=100 + i) for i in range(33)]}),   # "at most 32"
                     ("33 audio entries", {"audio": [dict(A, maxChannels=1 + i % 8) for i in range(33)]}),  # "at most 32"
                     ("subtitles of 33", {"subtitles": ["subrip"] * 33}),                                # "at most 32"
                     ("a video entry without codec", {"video": [{"maxHeight": 1080}]}),
                     ("an h264 entry without codecs", {"video": [{"codec": "h264", "maxHeight": 1080}]}),
                     ("an hevc entry without codecs", {"video": [{"codec": "hevc"}]}),
                     ("an h264 entry with no codecs in it", {"video": [{"codec": "h264", "codecs": []}]}),
                     ("an av1 entry without codecs", {"video": [{"codec": "av1"}]}),
                     ("a vp9 entry without codecs", {"video": [{"codec": "vp9"}]}),
                     ("a video entry that isn't an object", {"video": ["h264"]}),
                     ("a codec that isn't a token", {"video": [{"codec": "H.264!"}]}),
                     ("a codecs string out of its form", {"video": [{"codec": "h264", "codecs": ["avc1 64"]}]}),
                     ("codecs not an array", {"video": [{"codec": "h264", "codecs": "avc1.640028"}]}),
                     ("17 video codecs", {"video": [dict(H, codecs=["avc1.6400%02X" % (10 + i) for i in range(17)])]}),
                     ("17 audio codecs", {"audio": [dict(A, codecs=["mp4a.40.%d" % (1 + i) for i in range(17)])]}),  # "at most 16"
                     ("maxHeight 0", {"video": [dict(H, maxHeight=0)]}),                                 # "1 to 100,000"
                     ("maxWidth over 100,000", {"video": [dict(H, maxWidth=100001)]}),
                     ("video maxBitDepth 0", {"video": [dict(H, maxBitDepth=0)]}),                       # "1 to 16"
                     ("video maxBitDepth 17", {"video": [dict(H, maxBitDepth=17)]}),
                     ("maxFps not a fraction", {"video": [dict(H, maxFps="24")]}),
                     ("17 transfers", {"video": [dict(H, transfers=[1] * 17)]}),                         # "at most 16"
                     ("a transfer of 256", {"video": [dict(H, transfers=[256])]}),                       # "each 0 to 255"
                     ("a transfer of -1", {"video": [dict(H, transfers=[-1])]}),
                     ("9 hdr tokens", {"video": [dict(V, hdr=["hdr10plus"] * 9)]}),                     # "at most 8"
                     ("9 threeD layouts", {"video": [dict(H, threeD=["sbs"] * 9)]}),                     # "at most 8"
                     ("dv 128", {"video": [dict(V, dv=[128])]}),                                         # "0 to 127"
                     ("17 dv profiles", {"video": [dict(V, dv=[8] * 17)]}),                              # "at most 16"
                     ("interlaced a string", {"video": [dict(H, interlaced="yes")]}),
                     ("maxRefFrames 17", {"video": [dict(H, maxRefFrames=17)]}),                         # "1 to 16"
                     ("maxRefFrames on an hevc entry", {"video": [dict(V, maxRefFrames=4)]}),            # "on an h264 entry only"
                     ("an audio entry without codec", {"audio": [{"maxChannels": 2}]}),
                     ("an aac entry without codecs", {"audio": [{"codec": "aac", "maxChannels": 2}]}),
                     ("a dts entry without codecs", {"audio": [{"codec": "dts", "maxChannels": 6}]}),
                     ("maxChannels 0", {"audio": [dict(A, maxChannels=0)]}),                             # "1 to 64"
                     ("maxSampleRate 7,999", {"audio": [dict(A, maxSampleRate=7999)]}),                  # "8,000 to 768,000"
                     ("audio maxBitDepth 7", {"audio": [dict(A, maxBitDepth=7)]}),                       # "8 to 32"
                     ("audio maxBitDepth 33", {"audio": [dict(A, maxBitDepth=33)]}),
                     ("9 objects formats", {"audio": [dict(A, objects=["dolby-atmos"] * 9)]}),           # "at most 8"
                     ("maxChannels 2.0", b'{"audio":[{"codec":"aac","codecs":["mp4a.40.2"],"maxChannels":2.0}]}'),
                     ("a subtitle format that isn't a token", {"subtitles": ["Sub Rip"]}),
                     ("files null", b'{"files":null}')]
            bad = []
            for name, caps in forms:
                if isinstance(caps, bytes):
                    body = b'{"title":%s,"versionId":%s,"capabilities":%s}' % (dumps(st["key"]), dumps(st["copy"]["id"]), caps)
                    a = self.play(body)
                else:
                    a = ask(caps)
                self.carrier.seen(a)
                if a.status == 200:
                    self.stop(a.json)
                if not (a.status == 400 and c.carried(a) and a.problem_type() == "invalid-request"):
                    bad.append("%s: %s" % (name, a.short()))
            together = [("with delivery file", {"delivery": "file"}),
                        ("with delivery remux and mediaType", {"delivery": "remux", "mediaType": t + "/mp4"}),
                        ("with mediaType alone", {"mediaType": t + "/mp4"}),
                        ("with transcode", {"transcode": {"audioCodec": "aac"}}),
                        ("with purpose download", {"purpose": "download"})]
            for name, extra in together:
                a = ask(good, **extra)
                self.carrier.seen(a)
                if a.status == 200:
                    self.stop(a.json)
                if not (a.status == 400 and c.carried(a) and a.problem_type() == "invalid-request"):
                    bad.append("a well-formed list %s: %s" % (name, a.short()))
            if bad:
                raise Fail("expected 400 invalid-request for:\n" + "\n".join(bad))
            return "%d lists out of 2.8's forms and bounds and %d with what may not come with one, refused with 400" % (
                len(forms), len(together))
        self.check("CP2", "MSFP Media playing 2.8, 2.2, 6", "a capability list out of its forms or bounds, or with "
                   "delivery, mediaType, transcode or another purpose than play: 400", malformed)

        def hints():
            need()
            t = top(st["copy"])
            caps = {"files": [t + "/x-conformance"], "segments": [t + "/x-conformance"],
                    "video": [{"codec": "conformance-codec", "threeD": ["conformance-layout"], "conformanceMember": 1}],
                    "audio": [{"codec": "conformance-codec", "objects": ["conformance-objects"]}],
                    "subtitles": ["conformance-format"], "conformanceMember": {"x": [1]}}
            pb = picked(caps)
            return "200: unknown values ignored, matching nothing; " + baseline_rule(pb, "a list of values unknown")
        self.check("CP3", "MSFP Media playing 2.8; MSFP Media base 3", "unknown values in a capability list: hints, "
                   "ignored, matching nothing (200, as a list that matches nothing)", hints)

        def the_file():
            need()
            cp = st["copy"]
            if parts_of(cp) > 1:
                raise Skip("the copy is of several parts: no file to match")
            caps = device_of(cp, st["track"])
            out = ["every field matching: " + file_case(caps, "a list the file matches")]
            size, ms = cp.get("size"), cp.get("durationMs")
            if is_int(size) and is_int(ms) and ms > 0 and size * 8 // ms >= 2:
                cap = size * 8 // ms // 2
                out.append("maxBitrateKbps %d: %s" % (cap, file_case(caps, "a list the file matches but for the cap",
                                                                      explicit={"maxBitrateKbps": cap})))
            return "; ".join(out)
        self.check("CP4", "MSFP Media playing 2.8, 2.3, 2.2", "a capability list the file matches: file (direct) when "
                   "the source serves it, never when it refuses it", the_file)

        def the_streams():
            need()
            mt = top(st["copy"]) + "/mp4"
            caps = device_of(st["copy"], st["track"])
            caps.pop("files", None)
            caps["segments"] = [mt]
            served = makes({"delivery": "remux", "mediaType": mt})
            pb = picked(caps, busy_ok=not served)
            if pb["method"] == "direct":
                raise Fail("a list with no container (no files): direct over %s; MSFP Media playing 2.8: the file matches "
                           "only a container of files" % pb["protocol"])
            if not served:
                return (PASS, "%s over hls: the source doesn't remux this copy to %s (delivery remux refused)" % (
                    pb["method"], mt))
            if pb["method"] != "remux":
                raise Fail("the streams match and %s is among segments, and the source remuxes to it when asked: %s; "
                           "MSFP Media playing 2.8 picks remux before a transcode" % (mt, pb["method"]))
            return "streams matching, %s segments, no container: remux over hls" % mt
        self.check("CP5", "MSFP Media playing 2.8", "a capability list the streams match, without the container: remux, "
                   "when the source makes it", the_streams)

        def no_audio():
            need()
            t = st["track"]
            if not t:
                raise Skip("the copy has no audio track")
            other = "eac3" if t.get("codec") != "eac3" else "ac3"
            caps = device_of(st["copy"], t)
            caps["audio"] = [{"codec": other, "maxChannels": 6}]
            caps["segments"] = [top(st["copy"]) + "/mp4"]
            pb = picked(caps)
            return "an audio track no entry matches (%s, the list %s): %s" % (
                t.get("codec"), other, neither(pb, "an audio track no entry matches"))
        self.check("CP6", "MSFP Media playing 2.8", "a capability list the audio track doesn't match: neither the file "
                   "nor a remux; a transcode to the list's codecs, or the baseline", no_audio)

        def nothing():
            need()
            pb = picked({})
            return "an empty list: " + baseline_rule(pb, "an empty list")
        self.check("CP7", "MSFP Media playing 2.8, 2.7", "a capability list that matches nothing: the baseline", nothing)

        def capped():
            need()
            cp = st["copy"]
            size, ms = cp.get("size"), cp.get("durationMs")
            if not (is_int(size) and is_int(ms) and ms > 0):
                raise Skip("the catalog gives no size and durationMs: no overall rate")
            rate = size * 8 // ms
            if rate < 2:
                raise Skip("an overall rate of %d kbit/s: too low to cap below" % rate)
            cap = rate // 2
            caps = device_of(cp, st["track"])
            caps["segments"] = [top(cp) + "/mp4"]
            pb = picked(caps, maxBitrateKbps=cap)
            return "the cap %d kbit/s below the copy's %d: %s" % (cap, rate, neither(pb, "the cap below the copy's rate", over=cap))
        self.check("CP8", "MSFP Media playing 2.8, 2.2", "a capability list with maxBitrateKbps below the copy's overall "
                   "rate: neither the file nor a remux; a transcode to the list's codecs, or the baseline within the cap", capped)

        def video_limits():
            need()
            cp = st["copy"]
            v = cp.get("video") if isinstance(cp.get("video"), dict) else None
            if not v:
                raise Skip("the copy has no video")
            caps = device_of(cp, st["track"])
            caps["segments"] = [top(cp) + "/mp4"]
            cases = []
            if is_int(v.get("height")) and v["height"] > 1:
                cases.append(("maxHeight %d" % (v["height"] - 1), {"maxHeight": v["height"] - 1}))
            if is_int(v.get("width")) and v["width"] > 1:
                cases.append(("maxWidth %d" % (v["width"] - 1), {"maxWidth": v["width"] - 1}))
            if isinstance(v.get("fps"), str) and _half_fps(v["fps"]):
                cases.append(("maxFps %s" % _half_fps(v["fps"]), {"maxFps": _half_fps(v["fps"])}))
            if v.get("bitDepth", 8) > 1:
                cases.append(("maxBitDepth %d" % (v.get("bitDepth", 8) - 1), {"maxBitDepth": v.get("bitDepth", 8) - 1}))
            m = re.fullmatch(r"(avc[13])\.([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})", v.get("codecs") or "")
            if m and int(m.group(4), 16) > 10:
                lower = "%s.%s%s%02X" % (m.group(1), m.group(2), m.group(3), int(m.group(4), 16) - 1)
                cases.append(("codecs %s, a lower level" % lower, {"codecs": [lower]}))
                other = "%s.%s%s%s" % (m.group(1), "4D" if m.group(2).upper() != "4D" else "64", m.group(3), m.group(4))
                cases.append(("codecs %s, another profile" % other, {"codecs": [other]}))
            if not cases:
                raise Skip("the copy's video states no limit to set below")
            out = []
            for name, change in cases:
                pb = picked(_with(caps, "video", **change))
                out.append("%s: %s" % (name, neither(pb, "a video entry with %s, below the copy's" % name)))
            return "; ".join(out)
        self.check("CP10", "MSFP Media playing 2.8", "a video entry whose limit (size, frame rate, bit depth, profile "
                   "or level) is below the copy's: neither the file nor a remux", video_limits)

        def audio_limits():
            need()
            t = st["track"]
            if not t:
                raise Skip("the copy has no audio track")
            caps = device_of(st["copy"], t)
            caps["segments"] = [top(st["copy"]) + "/mp4"]
            cases = []
            if is_int(t.get("channels")) and t["channels"] > 1:
                cases.append(("maxChannels %d" % (t["channels"] - 1), {"maxChannels": t["channels"] - 1}))
            if is_int(t.get("sampleRate")) and t["sampleRate"] > 8000:
                cases.append(("maxSampleRate %d" % (t["sampleRate"] - 1), {"maxSampleRate": t["sampleRate"] - 1}))
            if isinstance(t.get("codecs"), str) and t["codecs"].startswith("mp4a.40."):
                other = "mp4a.40.5" if t["codecs"] != "mp4a.40.5" else "mp4a.40.2"
                cases.append(("codecs %s" % other, {"codecs": [other]}))
            if not cases:
                raise Skip("the audio track states no limit to set below")
            out = []
            for name, change in cases:
                pb = picked(_with(caps, "audio", **change))
                out.append("%s: %s" % (name, neither(pb, "an audio entry with %s, below the track's" % name)))
            return "; ".join(out)
        self.check("CP11", "MSFP Media playing 2.8", "an audio entry whose limit (channels, sample rate, codecs) is "
                   "below the track's: neither the file nor a remux", audio_limits)

        def either():
            need()
            cp, t = st["copy"], st["track"]
            if parts_of(cp) > 1:
                raise Skip("the copy is of several parts")
            caps = device_of(cp, t)
            if caps.get("video") and is_int(cp["video"].get("height")) and cp["video"]["height"] > 1:
                caps["video"] = [dict(caps["video"][0], maxHeight=cp["video"]["height"] - 1)] + caps["video"]
            if caps.get("audio") and t and is_int(t.get("channels")) and t["channels"] > 1:
                caps["audio"] = [dict(caps["audio"][0], maxChannels=t["channels"] - 1)] + caps["audio"]
            if not any(len(caps.get(p) or []) > 1 for p in ("video", "audio")):
                raise Skip("no limit to set below in a first entry")
            return "a first entry too low, a second matching: " + file_case(
                caps, "two entries of one codec, the second matching (either)")
        self.check("CP12", "MSFP Media playing 2.8", "two entries of one codec: a stream matching either matches (the "
                   "file, when the source serves it)", either)

        def container_pair():
            need()
            cp = st["copy"]
            mt = cp.get("mediaType") or ""
            sub = mt.split("/")[-1]
            if parts_of(cp) > 1 or "/" not in mt or sub not in PAIRS:
                raise Skip("the copy's mediaType %r isn't of the registry's pairs (%s)" % (mt, ", ".join(PAIRS)))
            twin = ("audio/" if mt.startswith("video/") else "video/") + sub
            caps = dict(device_of(cp, st["track"]), files=[twin])
            return "files [%s] for a copy of %s: %s" % (twin, mt, file_case(caps, "files naming %s for a %s copy" % (
                twin, mt)))
        self.check("CP13", "MSFP Media playing 2.8; MSFP Media video 3.5", "audio/<sub> and video/<sub> count as one "
                   "container for the registry's pairs: the file matches", container_pair)

        def several_parts():
            need()
            found = playable_copies(lambda x: parts_of(x) > 1)
            if not found:
                raise Skip("no copy of several parts in the catalog")
            key, cp = found[0]
            pb = picked(device_of(cp, _track_of(cp)), key, cp)
            if pb["method"] == "direct":
                raise Fail("%s, copy %s of %d parts, a list every field matches: direct over file; MSFP Media playing "
                           "2.8: the file matches only a copy of one file" % (key, cp["id"], parts_of(cp)))
            return "%s, copy %s of %d parts: %s over %s, not the file" % (key, cp["id"], parts_of(cp), pb["method"],
                                                                          pb["protocol"])
        self.check("CP14", "MSFP Media playing 2.8", "a copy of several parts: never the file from a list", several_parts)

        def dolby_vision():
            need()
            found = playable_copies(lambda x: parts_of(x) < 2 and isinstance(x.get("video"), dict)
                                    and isinstance(x["video"].get("dv"), dict))
            if not found:
                raise Skip("no copy of one file with Dolby Vision in the catalog")
            out = []
            for key, cp in found[:2]:
                dv = cp["video"]["dv"]
                caps = device_of(cp, _track_of(cp))
                out.append("%s, profile %s listed: %s" % (cp["id"], dv.get("profile"), file_case(
                    caps, "%s, its Dolby Vision profile listed" % cp["id"], key, cp)))
                bare = _with(caps, "video", drop=("dv",))
                bare["segments"] = [top(cp) + "/mp4"]
                if dv.get("compatibility", 0) != 0:
                    out.append("%s without dv, compatibility %s: %s" % (cp["id"], dv["compatibility"], file_case(
                        bare, "%s, its profile unlisted, its base compatible and matching" % cp["id"], key, cp)))
                else:
                    pb = picked(bare, key, cp)
                    out.append("%s without dv, compatibility 0: %s" % (cp["id"], neither(
                        pb, "%s, its Dolby Vision profile unlisted and no compatible base" % cp["id"], key, cp)))
            return "; ".join(out)
        self.check("CP15", "MSFP Media playing 2.8", "Dolby Vision: a stream matches with its profile listed, or with a "
                   "compatible base (compatibility not 0) that matches; else not", dolby_vision)

        def track_baseline():
            need()
            if "music" not in self.parts_on():
                raise Skip("music isn't on")
            ts = [(t["key"], x) for t in self.whole or [] if str(t.get("key", "")).startswith("track/")
                  for x in (t.get("copies") or [])[:1] if isinstance(x, dict)]
            if not ts:
                raise Skip("no track with a copy in the catalog")
            key, cp = ts[0]
            pb = picked({}, key, cp)
            return "%s (%s), an empty list: %s" % (key, cp.get("codec"), baseline_rule(pb, "a track, an empty list", key,
                                                                                       cp))
        self.check("CP16", "MSFP Media playing 2.8, 2.7; MSFP Media music 5", "a track with a list that matches nothing: "
                   "the baseline, AAC alone (a track's copy outside it is never left unchanged)", track_baseline)

        # Limits on facts a listing leaves out, each with a value any stream would be within.
        UNKNOWN_V = (("width", "maxWidth", 100000), ("height", "maxHeight", 100000), ("fps", "maxFps", "1000/1"),
                     ("refFrames", "maxRefFrames", 16))
        UNKNOWN_A = (("sampleRate", "maxSampleRate", 768000), ("bitDepth", "maxBitDepth", 32))

        def left_out(cp):
            v = cp.get("video") if isinstance(cp.get("video"), dict) else {}
            t = _track_of(cp) or {}
            return ([(f, m, x) for f, m, x in UNKNOWN_V if v and f not in v and (f != "refFrames" or v.get("codec") == "h264")],
                    [(f, m, x) for f, m, x in UNKNOWN_A if t and f not in t])

        def unknown_facts():
            need()
            found = playable_copies(lambda x: parts_of(x) < 2 and any(left_out(x)))
            if not found:
                raise Skip("no copy of one file whose listing leaves out a fact a list can limit")
            key, cp = found[0]
            vs, aus = left_out(cp)
            caps = device_of(cp, _track_of(cp))
            for f, m, x in vs:
                caps = _with(caps, "video", **{m: x})
            for f, m, x in aus:
                caps = _with(caps, "audio", **{m: x})
            caps["segments"] = [top(cp) + "/mp4"]
            missing = ", ".join([f for f, _, _ in vs] + ["audio " + f for f, _, _ in aus])
            pb = picked(caps, key, cp)
            return "%s, copy %s, its listing without %s, a list limiting them: %s" % (key, cp["id"], missing, neither(
                pb, "copy %s without %s, a list limiting them" % (cp["id"], missing), key, cp))
        self.check("CP17", "MSFP Media playing 2.8", "a fact the listing leaves out never matches a limit on it: neither "
                   "the file nor a remux; a transcode, or the baseline", unknown_facts)

        def ts_without_segments():
            need()
            cp, t = st["copy"], st["track"]
            if parts_of(cp) > 1:
                raise Skip("the copy is of several parts")
            caps = device_of(cp, t)
            caps.pop("files", None)
            caps.pop("segments", None)
            codecs = [x.get("codec") for x in (cp.get("video") if isinstance(cp.get("video"), dict) else None, t) if x]
            if any(x not in ("h264", "hevc", "aac", "ac3", "eac3", "mp3") for x in codecs):
                raise Skip("the copy's codecs (%s) aren't all carried by MPEG-TS" % ", ".join(map(str, codecs)))
            served = makes({"delivery": "remux", "mediaType": top(cp) + "/mp2t"})
            pb = picked(caps, busy_ok=not served)
            if not served:
                return "the source refuses a remux to %s/mp2t of this copy: %s over %s" % (top(cp), pb["method"], pb["protocol"])
            if pb["method"] != "remux":
                raise Fail("a list the streams match, without files or segments, and the source makes a remux to %s/mp2t: "
                           "%s over %s; MSFP Media playing 2.8 step 2: every caller plays MPEG-TS, the baseline's (2.7), "
                           "so a remux" % (top(cp), pb["method"], pb["protocol"]))
            return "a list without files or segments: remux over hls (MPEG-TS, which every caller plays)"
        def lowercase_4cc():
            need()
            found = [(t["key"], x) for t in self.whole or [] for x in (t.get("copies") or [])
                     if isinstance(x, dict) and parts_of(x) < 2 and (lambda a: a and isinstance(a.get("codecs"), str)
                     and re.fullmatch(r"[A-Za-z0-9 -]{4}", a["codecs"]) and a["codecs"] != a["codecs"].lower())(_track_of(x))]
            if not found:
                raise Skip("no copy of one file whose audio codecs is a four-character code with a capital (Opus, fLaC)")
            key, cp = found[0]
            t = _track_of(cp)
            caps = device_of(cp, t)
            caps = _with(caps, "audio", codecs=[t["codecs"].lower()])
            return "%s, copy %s, its audio %s, the list's %s: %s" % (key, cp["id"], t["codecs"], t["codecs"].lower(),
                                                                     file_case(caps, "%s listed in lowercase" % t["codecs"],
                                                                               key, cp))
        self.check("CP19", "MSFP Media playing 2.8; MSFP Media video 3.5", "an audio codecs that is a four-character "
                   "code matches its lowercase form in a list (Opus as opus): the file, when the source serves it",
                   lowercase_4cc)

        self.check("CP18", "MSFP Media playing 2.8, 2.7", "a list the streams match, without files or segments: a remux in "
                   "MPEG-TS, when the source makes it (every caller plays the baseline's segments)", ts_without_segments)

        def all_answers():
            need()
            if not st["answers"]:
                raise Skip("no play with a capability list answered")
            bad = []
            for a in st["answers"]:
                if a.status == 409 and a.problem_type() in ("delivery-refused", "target-refused"):
                    bad.append("%s (MSFP Media playing 2.5: never, with capabilities)" % a.short())
                elif a.status == 200 and isinstance(a.json, dict):
                    m, p = a.json.get("method"), a.json.get("protocol")
                    if (p == "file") != (m == "direct"):
                        bad.append("method %r over %r (MSFP Media playing 2.3: file with direct, hls otherwise)" % (m, p))
            if bad:
                raise Fail("\n".join(bad))
            return "%d answers to a capability list: protocol file exactly with direct; no delivery-refused or " \
                   "target-refused" % len(st["answers"])
        self.check("CP9", "MSFP Media playing 2.3, 2.5", "every answer to a capability list: file exactly with direct, "
                   "never delivery-refused or target-refused", all_answers)
