"""The checks of the capability list (MSFP Media playing 2.8), the one
part of MSFP Media a carrier between servers can't reach: a caller that
plays on a device of its own sends, instead of delivery, everything its
device plays; the source picks the delivery and says which in method.

Only what 2.8 (with 2.2 step 1, 2.3 and 2.5) says a source does is
checked:

- CP1: through a carrier that doesn't take the list, it is refused (400);
- CP2: a list that breaks 2.8's forms, or comes with delivery, mediaType
  or transcode, or with another purpose than play, is refused (400);
- CP3: values of the right form it doesn't know are hints: ignored,
  matching nothing;
- CP4 to CP8: what the source picks, in 2.8's order (file, remux,
  transcode, the baseline), for lists built from the catalog's copy:
  every field matching (the file), no container (remux), an audio track
  that matches no entry, nothing at all, the cap below the copy's rate;
- CP9: across every answer to a list, protocol file exactly with method
  direct (2.3), and never delivery-refused or target-refused (2.5).

A pick depends on what the source makes: where 2.8 says "the first it
can make", the check asks first for that delivery explicitly, and
expects the list's answer to pick it only when the source served it.

CapabilityChecks is mixed into a suite beside checks.MediaChecks; it
needs carrier.capabilities (whether the carrier takes the list)."""

from .base import dumps, is_int
from .checks import baseline_outside, parts_of
from .copies import video_key
from .playback import CAPABILITIES
from .report import PASS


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
    stream's codec and limits exactly, its audio track's."""
    caps = {}
    if parts_of(cp) < 2 and isinstance(cp.get("mediaType"), str):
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
                track = _track_of(cp)
                st["copy"], st["track"] = cp, track
                st["top"] = "video" if isinstance(cp.get("video"), dict) else "audio"
            return st["key"]

        def ask(caps, **extra):
            k = title()
            body = dict({"title": k, "versionId": st["copy"]["id"]}, **extra)
            if st["track"] and st["track"].get("id"):
                body["audioTrack"] = st["track"]["id"]
            body["capabilities"] = caps
            return self.play(body)

        def picked(caps, **extra):
            """A play with caps: its answer, as a caller keeps it (view), and
            stopped; a failure for anything but 200 (or 503 server-busy)."""
            a = ask(caps, **extra)
            st["answers"].append(a)
            if a.status == 503 and c.carried(a) and a.problem_type() == "server-busy":
                raise Skip("503 server-busy: the source's transcodes are all in use")
            if a.status == 409 and a.problem_type() in ("delivery-refused", "target-refused"):
                raise Fail("%s: with capabilities the source picks only what it makes, never %s (MSFP Media playing 2.5)"
                           % (a.short(), a.problem_type()))
            c.expect(a, 200)
            self.stop(a.json)
            bad, pb = self.check_playback(a.json, st["key"], CAPABILITIES)
            if pb is None or bad:
                raise Fail("\n".join(bad))
            return pb

        def makes(body):
            """Whether the source serves this explicit delivery of the copy now."""
            a = self.play(dict(body, title=st["key"], versionId=st["copy"]["id"]))
            if a.status == 200 and isinstance(a.json, dict):
                self.stop(a.json)
                return True
            return False

        def baseline_rule(pb, why):
            """What the baseline allows (MSFP Media playing 2.7): HLS, left unchanged only within it."""
            out = baseline_outside(st["copy"], pb.get("audioTrack"), bool(video_key(st["key"])))
            if pb["protocol"] != "hls":
                raise Fail("%s: %s over %s; the baseline is complete HLS (MSFP Media playing 2.7, 2.8 step 4)" % (
                    why, pb["method"], pb["protocol"]))
            if pb["method"] != "transcode" and out:
                raise Fail("%s: method %s of a copy outside the baseline (%s); 2.8 picks the baseline here, a transcode "
                           "(MSFP Media playing 2.7, 2.8)" % (why, pb["method"], out))
            return "%s over hls (%s)" % (pb["method"], "the copy outside the baseline" if out else "the copy within it")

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
            top = st["top"]
            forms = [("an array", []), ("a string", "all"),
                     ("files not an array", {"files": "video/mp4"}),
                     ("files of 65 media types", {"files": ["video/x-c%d" % i for i in range(65)]}),
                     ("segments of 5", {"segments": ["video/mp2t", "video/mp4", "audio/mp2t", "audio/mp4", "video/x-c"]}),
                     ("a media type that isn't one", {"files": ["Video/MP4 "]}),
                     ("a video entry without codec", {"video": [{"maxHeight": 1080}]}),
                     ("a video entry that isn't an object", {"video": ["h264"]}),
                     ("a codec that isn't a token", {"video": [{"codec": "H.264!"}]}),
                     ("a codecs string out of its form", {"video": [{"codec": "h264", "codecs": ["avc1 64"]}]}),
                     ("codecs not an array", {"video": [{"codec": "h264", "codecs": "avc1.640028"}]}),
                     ("maxHeight 0", {"video": [{"codec": "h264", "codecs": ["avc1.640028"], "maxHeight": 0}]}),
                     ("maxWidth over 100,000", {"video": [{"codec": "h264", "codecs": ["avc1.640028"], "maxWidth": 100001}]}),
                     ("maxBitDepth 17", {"video": [{"codec": "h264", "codecs": ["avc1.640028"], "maxBitDepth": 17}]}),
                     ("maxFps not a fraction", {"video": [{"codec": "h264", "codecs": ["avc1.640028"], "maxFps": "24"}]}),
                     ("dv 128", {"video": [{"codec": "hevc", "codecs": ["hvc1.2.4.L153.B0"], "dv": [128]}]}),
                     ("interlaced a string", {"video": [{"codec": "h264", "codecs": ["avc1.640028"], "interlaced": "yes"}]}),
                     ("maxRefFrames 17", {"video": [{"codec": "h264", "codecs": ["avc1.640028"], "maxRefFrames": 17}]}),
                     ("an audio entry without codec", {"audio": [{"maxChannels": 2}]}),
                     ("maxChannels 0", {"audio": [{"codec": "aac", "codecs": ["mp4a.40.2"], "maxChannels": 0}]}),
                     ("maxSampleRate 7,999", {"audio": [{"codec": "aac", "codecs": ["mp4a.40.2"], "maxSampleRate": 7999}]}),
                     ("maxChannels 2.0", b'{"audio":[{"codec":"aac","codecs":["mp4a.40.2"],"maxChannels":2.0}]}'),
                     ("subtitles of 33", {"subtitles": ["subrip"] * 33}),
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
                        ("with delivery remux and mediaType", {"delivery": "remux", "mediaType": top + "/mp4"}),
                        ("with mediaType alone", {"mediaType": top + "/mp4"}),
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
            return "%d lists out of 2.8's forms and %d with what may not come with one, refused with 400" % (
                len(forms), len(together))
        self.check("CP2", "MSFP Media playing 2.8, 2.2, 6", "a capability list out of its forms, or with delivery, "
                   "mediaType, transcode or another purpose than play: 400", malformed)

        def hints():
            need()
            top = st["top"]
            caps = {"files": [top + "/x-conformance"], "segments": [top + "/x-conformance"],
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
            pb = picked(caps)
            if not makes({"delivery": "file"}):
                if pb["method"] == "direct":
                    return "direct over file (and the explicit file is refused now)"
                return (PASS, "%s over %s: the source doesn't serve this copy's file (delivery file refused)" % (
                    pb["method"], pb["protocol"]))
            if (pb["method"], pb["protocol"]) != ("direct", "file"):
                raise Fail("a list the file matches (%s), and the source serves the file asked as delivery file: %s over "
                           "%s; MSFP Media playing 2.8 picks file first, method direct" % (
                               dumps(caps).decode()[:200], pb["method"], pb["protocol"]))
            return "a list every field of the copy matches: direct over file"
        self.check("CP4", "MSFP Media playing 2.8, 2.3", "a capability list the file matches: file (direct), when the "
                   "source serves it", the_file)

        def the_streams():
            need()
            mt = st["top"] + "/mp4"
            caps = device_of(st["copy"], st["track"])
            caps.pop("files", None)
            caps["segments"] = [mt]
            pb = picked(caps)
            if pb["method"] == "direct":
                raise Fail("a list with no container (no files): direct over %s; MSFP Media playing 2.8: the file matches "
                           "only a container of files" % pb["protocol"])
            if not makes({"delivery": "remux", "mediaType": mt}):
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
            other = "opus" if t.get("codec") != "opus" else "flac"
            caps = device_of(st["copy"], t)
            caps["audio"] = [{"codec": other}]
            caps["segments"] = [st["top"] + "/mp4"]
            pb = picked(caps)
            if pb["method"] == "direct":
                raise Fail("an audio track (%s) no entry matches: direct over file; MSFP Media playing 2.8: the file "
                           "matches only when the track does" % t.get("codec"))
            if pb["method"] == "transcode":
                return "an audio track no entry matches (%s, the list %s): transcode over hls" % (t.get("codec"), other)
            return "an audio track no entry matches: " + baseline_rule(pb, "an audio track no entry matches")
        self.check("CP6", "MSFP Media playing 2.8", "a capability list the audio track doesn't match: neither the file "
                   "nor a remux (a transcode, or the baseline)", no_audio)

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
            caps["segments"] = [st["top"] + "/mp4"]
            pb = picked(caps, maxBitrateKbps=cap)
            if pb["method"] == "direct":
                raise Fail("maxBitrateKbps %d below the copy's overall rate (%d kbit/s): direct over file; MSFP Media "
                           "playing 2.8: the file only within the cap" % (cap, rate))
            if pb["method"] == "transcode":
                return "the cap %d kbit/s below the copy's %d: transcode over hls" % (cap, rate)
            return "the cap below the copy's rate: " + baseline_rule(pb, "the cap below the copy's rate")
        self.check("CP8", "MSFP Media playing 2.8, 2.2", "a capability list with maxBitrateKbps below the copy's overall "
                   "rate: neither the file nor a remux", capped)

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
