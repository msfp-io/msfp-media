"""The checks of what proposal 16 added to playback, video and music, as a
caller sees them: deliveries (file, remux, transcode, a copy of several
parts), restarts on the same etag, audio renditions, downloads (the
carrier's limits, late reports, the speed cap), the previews call, and
music's tracks, queue and lyrics; with proposal 17's: the answer's
audioRenditions, unknown values in requests (MSFP Media base 3), a transcode's
copy and range, previews on demand (a ticket and the etag; the layout is
the catalog's), queue entries' URLs built from the ticket. A carrier's
own purposes (MSFP's scan) are its checks."""

import re
import time

from .copies import keep_previews_answer, sheet_count, video_key
from .media import check_owner_playlist, hls_attributes
from .music import keep_lyrics, keep_queue, music_key, queue_urls
from .playback import Refused
from .report import PASS
from .base import dumps

NO_LIMITS = {"streams": None, "downloads": 0, "downloadsPerDay": 0, "downloadKbps": 0}


def from_parts_urls(v):
    from .checks import _urls
    return _urls(v)


def _x():
    from .report import Fail, Skip
    return Fail, Skip


def _h(hdrs, name):
    return dict((k.lower(), v) for k, v in hdrs).get(name.lower())


class RevisionChecks:

    def kept_limits(self):
        """The carrier's limits as a caller keeps them, none when it states none."""
        lim = self.carrier.limits()
        return lim if lim is not None else dict(NO_LIMITS)

    def one_file_copy(self, k):
        """The first copy of k that is one file (no parts, or one)."""
        from .checks import parts_of
        return next((c for c in self.copies_of(k) if parts_of(c) < 2), None)

    def started(self, body):
        """A play expected to start: (its answer's JSON, or None, and the answer)."""
        a = self.play(body)
        if a.status != 200 or not self.carrier.carried(a):
            return None, a
        self.carrier.seen(a)
        return a.json, a

    def revision_checks(self, k):
        self.delivery_checks(k)
        self.download_checks(k)
        self.carrier.checks("playing", title=k)
        self.previews_checks()
        self.music_checks()

    # ---- deliveries (MSFP Media playing 2.7, MSFP Media fetching 1, 3.1, 3.2) -----------------------------------

    def delivery_checks(self, k):
        Fail, Skip = _x()
        st = {}

        def file_():
            cp = self.one_file_copy(k)
            if cp is None:
                raise Skip("every copy of %s is of several parts: none plays as file" % k)
            body = {"title": k, "delivery": "file", "versionId": cp["id"]}
            a = self.play(body)
            if a.status == 409 and self.carrier.carried(a) and a.problem_type() == "delivery-refused":
                return (PASS, "409 delivery-refused (allowed: the owning server's choice, MSFP Media playing 2.2 step 7)")
            self.carrier.expect(a, 200)
            bad, pb = self.check_playback(a.json, k, "file")
            if pb is None:
                raise Fail("\n".join(bad))
            if pb["versionId"] != cp["id"]:
                bad.append("versionId %s asked, %r played" % (cp["id"], pb["versionId"]))
            st["pb"], st["copy"] = pb, cp
            if bad:
                raise Fail("\n".join(bad))
            return "%s: method direct, the file at <stream root><ticket>/file, etag %s as the catalog's" % (
                pb["id"], pb["etag"])
        self.check("PB12", "MSFP Media playing 2.7, 2.3; MSFP Media fetching 1", "delivery file: 200 direct, the file, the catalog's etag (or 409 "
                   "delivery-refused)", file_)
        if "pb" in st:
            self.file_checks(st["pb"], st["copy"], "F")

        def restart():
            if "pb" not in st:
                raise Skip("no playback of the file")
            cp, a_pb = st["copy"], st["pb"]
            off = min(cp["size"] // 2, 1024 * 1024)
            rng = [("Range", "bytes=%d-%d" % (off, off + 4095))]
            s1, h1, b1 = self.carrier.get(a_pb["url"], rng)
            self.stop(a_pb)
            time.sleep(0.5)
            j, a = self.started({"title": k, "delivery": "file", "versionId": cp["id"]})
            if j is None:
                raise Fail("the new play of the same copy: %s" % a.short())
            st["pb"] = j
            try:
                j = self.view(j, k, "file")
            except Refused as e:
                raise Fail("the new answer is refused: %s" % e)
            st["pb"] = j
            bad = []
            if j.get("etag") != a_pb.get("etag"):
                bad.append("the new playback's etag %r isn't the first's %r, and the copy didn't change" % (
                    j.get("etag"), a_pb.get("etag")))
            s2, h2, b2 = self.carrier.get(j["url"], rng)
            if (s1, s2) != (206, 206):
                bad.append("bytes %d-%d: %d, then %d under the new ticket" % (off, off + 4095, s1, s2))
            elif b1 != b2:
                bad.append("the same range gives other bytes under the new ticket (MSFP Media fetching 3.2: stable bytes while the "
                           "etag holds)")
            if _h(h1, "etag") != _h(h2, "etag"):
                bad.append("ETag %r, then %r" % (_h(h1, "etag"), _h(h2, "etag")))
            self.stop(j)
            if bad:
                raise Fail("\n".join(bad))
            return "stopped, played again: the same etag %s, and bytes %d-%d the same under the new ticket" % (
                j["etag"], off, off + 4095)
        self.check("PB16", "MSFP Media playing 2.7; MSFP Media fetching 3.2, 3.3", "a restart: a new play of the same copy gives the same etag "
                   "and the same bytes at the same offset", restart)
        self.stop(st.get("pb"))

        def several_parts():
            from .checks import parts_of
            multi = [(t["key"], cp) for t in self.whole or [] for cp in (t.get("copies") or [])
                     if isinstance(cp, dict) and parts_of(cp) >= 2]
            if not multi:
                raise Skip("no copy of several parts in the catalog")
            key, cp = multi[0]
            a = self.play({"title": key, "delivery": "file", "versionId": cp["id"]})
            if a.status == 200:
                self.stop(a.json)
            self.carrier.expect(a, 409, "delivery-refused")
            return "%s, copy %s of %d parts: 409 delivery-refused" % (key, cp["id"], parts_of(cp))
        self.check("PB13", "MSFP Media playing 2.7; MSFP Media fetching 1", "delivery file of a copy of several parts: 409 delivery-refused",
                   several_parts)

        def hls_of(j, keep=None, segments=None):
            """The master and first media playlist of an HLS playback (as
            view keeps it): problems; keep, a dict, gets the master's text.
            segments "mp4" or "mp2t": the media playlist's segments must be
            of that format (#EXT-X-MAP for mp4 only; MSFP Media playing 2.2
            step 7: never another delivery than the one asked)."""
            c = self.carrier
            s, _, m = c.get(j["url"])
            if s != 200:
                return ["master.m3u8: %d" % s]
            if keep is not None:
                keep["master"] = m
            bad, uris = check_owner_playlist(m, True)
            if bad or not uris:
                return bad or ["no media playlist named"]
            base = j["base"]
            s, _, p = c.get(base + uris[0])
            if s != 200:
                return ["%s: %d" % (uris[0], s)]
            bad = check_owner_playlist(p, False)[0]
            has_map = re.search(rb"^#EXT-X-MAP", p, re.M) is not None
            if segments == "mp4" and not has_map:
                bad.append("%s has no #EXT-X-MAP: not mp4 segments, though mp4 was asked (MSFP Media playing 2.2 step 7)" % uris[0])
            if segments == "mp2t" and has_map:
                bad.append("%s has #EXT-X-MAP: mp4 segments, though mp2t was asked (MSFP Media playing 2.2 step 7)" % uris[0])
            return bad

        def remux():
            cp = self.copy_of(k)
            mt = "%s/mp4" % ("video" if cp.get("video") else "audio")
            a = self.play({"title": k, "delivery": "remux", "mediaType": mt, "versionId": cp["id"]})
            if a.status == 409 and self.carrier.carried(a) and a.problem_type() in ("delivery-refused", "target-refused"):
                return (PASS, "409 %s (allowed: the owning server's choice, MSFP Media playing 2.2 step 7)" % a.problem_type())
            self.carrier.expect(a, 200)
            try:
                bad, pb = self.check_playback(a.json, k, "remux")
                if not bad:
                    bad += hls_of(pb, segments="mp4")
            finally:
                self.stop(a.json)
            if bad:
                raise Fail("\n".join(bad))
            return "mediaType %s: method remux, as complete HLS in mp4 segments (#EXT-X-MAP)" % mt
        self.check("PB14", "MSFP Media playing 2.7; MSFP Media fetching 3.1", "delivery remux to mp4 segments (mediaType): 200 remux as complete "
                   "HLS (or 409 delivery-refused or target-refused)", remux)

        def transcode():
            target = {"audioCodec": "aac", "audioChannels": 2}
            if video_key(k):
                target.update({"videoCodec": "h264", "maxHeight": 480})
            a = self.play({"title": k, "delivery": "transcode", "transcode": target})
            if a.status in (409, 503) and self.carrier.carried(a) and a.problem_type() in ("delivery-refused", "target-refused", "server-busy"):
                return (PASS, "%d %s (allowed)" % (a.status, a.problem_type()))
            self.carrier.expect(a, 200)
            try:
                bad, pb = self.check_playback(a.json, k, "transcode")
                if not bad:
                    bad += hls_of(pb)
            finally:
                self.stop(a.json)
            if bad:
                raise Fail("\n".join(bad))
            return "method transcode, as complete HLS, to %s" % dumps(target).decode()
        self.check("PB15", "MSFP Media playing 2.7; MSFP Media fetching 3.1", "delivery transcode to targets: 200 transcode as complete HLS (or "
                   "409 delivery-refused or target-refused, 503 server-busy)", transcode)

        def renditions():
            cp = self.copy_of(k)
            ids = [t.get("id") for t in cp.get("audioTracks") or [] if isinstance(t, dict)]
            if not ids:
                raise Skip("the copy has no audio track")
            a = self.play({"title": k, "audioRenditions": True, "versionId": cp["id"]})
            self.carrier.expect(a, 200)
            try:
                said = a.json.get("audioRenditions")
                if "audioRenditions" in a.json and not isinstance(said, bool):
                    raise Fail("audioRenditions %r isn't a boolean (MSFP Media playing 2.3)" % (said,))
                try:
                    pb = self.view(a.json, k)
                except Refused as e:
                    raise Fail("the answer is refused: %s" % e)
                s, _, m = self.carrier.get(pb["url"])
                if s != 200:
                    raise Fail("master.m3u8: %d" % s)
                names = [x.split('NAME="', 1)[1].split('"', 1)[0] for x in m.decode("utf-8", "replace").split("\n")
                         if x.startswith("#EXT-X-MEDIA:") and "TYPE=AUDIO" in x and 'NAME="' in x]
                if said is True:
                    bad, _ = check_owner_playlist(m, True, ids)
                    if sorted(names) != sorted(ids[:32]):
                        bad.append("audioRenditions true: the master playlist names renditions %s; the copy's audio "
                                   "tracks are %s (MSFP Media fetching 3.1: one #EXT-X-MEDIA per track)" % (names, ids))
                    what = "%d audio rendition(s), named by track ID, as the answer's audioRenditions true says" % len(names)
                else:
                    bad = []
                    if names:
                        bad.append("the answer's audioRenditions is %s, and the master playlist names renditions %s "
                                   "(MSFP Media playing 2.3: false or absent means none made)" % (
                                       "false" if said is False else "absent", names))
                    if said is None:
                        bad.append("no audioRenditions in the answer to a play asking for them (MSFP Media playing 2.3: the "
                                   "answer says whether it made them)")
                    what = "audioRenditions false: none made (allowed: a request for them is never refused), and the " \
                           "playlist has none"
            finally:
                self.stop(a.json)
            if bad:
                raise Fail("\n".join(bad))
            return what
        self.check("PB17", "MSFP Media playing 2.1, 2.3; MSFP Media fetching 3.1", "audioRenditions asked: the answer says whether they were made, "
                   "and the playlist matches (every audio track, or none)", renditions)

        def unknown_values():
            """MSFP Media base 3 in play: an unknown token naming what to serve
            is refused, 409 delivery-refused for the delivery, 409
            target-refused for a target (a remux's media type, a transcode
            codec, a range: MSFP Media playing 2.2 step 7, 2.7); an unknown
            member is ignored. (Values that aren't tokens are PB1's 400s.)"""
            cp = self.copy_of(k)
            top, other = ("video", "audio") if cp.get("video") else ("audio", "video")
            D, T = "delivery-refused", "target-refused"
            cases = [("delivery dash, an unknown token", {"delivery": "dash"}, D),
                     ("remux to %s/matroska, no HLS segment format" % top, {"delivery": "remux", "mediaType": "%s/matroska" % top}, T),
                     ("remux to %s/mp4, the wrong top-level type" % other, {"delivery": "remux", "mediaType": "%s/mp4" % other}, T),
                     ("transcode audioCodec conformance-codec, a token no encoder has",
                      {"delivery": "transcode", "transcode": {"audioCodec": "conformance-codec"}}, T)]
            if video_key(k):
                cases.append(("transcode videoCodec h265, not the registry's token", {"delivery": "transcode",
                                                                                     "transcode": {"videoCodec": "h265"}}, T))
                cases.append(("transcode range hdr, a token not of its list", {"delivery": "transcode",
                                                                               "transcode": {"range": "hdr"}}, T))
            bad, out = [], []
            for name, extra, want in cases:
                a = self.play(dict(extra, title=k, versionId=cp["id"]))
                self.carrier.seen(a)
                if a.status == 200:
                    self.stop(a.json)
                if not (a.status == 409 and self.carrier.carried(a) and a.problem_type() == want):
                    bad.append(self.said("%s: %s, not a signed 409 %s") % (name, a.short(), want))
            out.append("%d unknown tokens refused with 409: the delivery delivery-refused, %d targets target-refused" % (
                len(cases), sum(1 for x in cases if x[2] == T)))
            a = self.play({"title": k, "versionId": cp["id"], "conformanceUnknownMember": {"x": [1]}})
            self.carrier.seen(a)
            if a.status == 200:
                self.stop(a.json)
                out.append("an unknown member ignored (200)")
            else:
                bad.append("a play with an unknown member: %s (MSFP Media base 3: unknown members are ignored)" % a.short())
            if bad:
                raise Fail("\n".join(bad))
            return "; ".join(out)
        self.check("PB24", "MSFP Media base 3, 4; MSFP Media playing 2.1, 2.2, 2.5, 2.7", "unknown values in play: a "
                   "delivery naming what to serve refused with 409 delivery-refused, a target with 409 target-refused; an "
                   "unknown member ignored", unknown_values)

        def copy_and_range():
            """MSFP Media playing 2.7: a transcode with video copy serves the video
            unchanged (the master playlist's CODECS names the copy's own);
            burnSubtitle with video copy is refused; range sdr is SDR (no
            VIDEO-RANGE PQ or HLG); range keep is made or refused."""
            if not video_key(k):
                raise Skip("not a film, an episode or an extra")
            cp = self.copy_of(k)
            v = cp.get("video") if isinstance(cp.get("video"), dict) else None
            if v is None:
                raise Skip("the copy has no video")
            bad, out = [], []
            for name, tr in (("video copy, audio aac", {"videoCodec": "copy", "audioCodec": "aac"}),
                             ("range sdr", {"videoCodec": "h264", "range": "sdr", "audioCodec": "aac"}),
                             ("range keep", {"videoCodec": "hevc", "range": "keep", "audioCodec": "aac"})):
                a = self.play({"title": k, "versionId": cp["id"], "delivery": "transcode", "transcode": tr})
                self.carrier.seen(a)
                if a.status in (409, 503) and self.carrier.carried(a) and a.problem_type() in ("delivery-refused", "target-refused",
                                                                                "server-busy"):
                    out.append("%s: %d %s" % (name, a.status, a.problem_type()))
                    continue
                if a.status != 200 or not self.carrier.carried(a):
                    bad.append(self.said("%s: %s, not a signed 200, 409 delivery-refused or target-refused, or 503 server-busy")
                               % (name, a.short()))
                    continue
                try:
                    b, pb = self.check_playback(a.json, k, "transcode")
                    keep = {}
                    if not b:
                        b += hls_of(pb, keep)
                    text = keep.get("master", b"").decode("utf-8", "replace")
                    infs = [hls_attributes(x.split(":", 1)[1]) for x in text.split("\n") if x.startswith("#EXT-X-STREAM-INF:")]
                    infs = [x for x in infs if isinstance(x, dict)]
                    if not b and tr["videoCodec"] == "copy" and v.get("codecs"):
                        want = v["codecs"]
                        if want.startswith("hev1."):
                            want = "hvc1." + want[5:]   # hvc1 in mp4 segments (MSFP Media playing 2.7)
                        if not any(want in [c.strip() for c in (x.get("CODECS") or "").strip('"').split(",")] for x in infs):
                            b.append("video copy: the master playlist's CODECS %s don't name the copy's own %s (playback "
                                     "2.7: the stream unchanged; MSFP Media fetching 3.1: CODECS describes what is served)"
                                     % ([x.get("CODECS") for x in infs], want))
                    if not b and tr.get("range") == "sdr" and any((x.get("VIDEO-RANGE") or "").strip('"') in ("PQ", "HLG")
                                                                  for x in infs):
                        b.append("range sdr: the master playlist says VIDEO-RANGE %s (MSFP Media playing 2.7: tone-mapped to SDR)"
                                 % [x.get("VIDEO-RANGE") for x in infs])
                    bad += ["%s: %s" % (name, x) for x in b]
                    out.append("%s: 200 transcode" % name)
                finally:
                    self.stop(a.json)
            subs = [t.get("id") for t in cp.get("subtitleTracks") or [] if isinstance(t, dict)]
            if subs:
                a = self.play({"title": k, "versionId": cp["id"], "delivery": "transcode",
                               "transcode": {"videoCodec": "copy", "burnSubtitle": subs[0]}})
                self.carrier.seen(a)
                if a.status == 200:
                    self.stop(a.json)
                if not (a.status == 409 and self.carrier.carried(a) and a.problem_type() == "target-refused"):
                    bad.append(self.said("burnSubtitle %s with video copy: %s, not a signed 409 target-refused (MSFP Media playing 2.7, "
                                         "MSFP Media video 5.1)") % (subs[0], a.short()))
                else:
                    out.append("burnSubtitle with video copy: 409 target-refused")
            if bad:
                raise Fail("\n".join(bad))
            return "; ".join(out)
        self.check("PB8", "MSFP Media playing 2.7; MSFP Media video 5.1; MSFP Media fetching 3.1", "a transcode's copy and range: video copy served unchanged, "
                   "range sdr SDR, keep made or refused; burnSubtitle with video copy refused", copy_and_range)

    # ---- downloads (MSFP Media playing 6, MSFP Media fetching 4.3) ----------------------------------------------

    def download_checks(self, k):
        Fail, Skip = _x()
        lim = self.kept_limits()
        refusal = self.refusal_said()
        st = {}

        def body():
            cp = self.one_file_copy(k)
            if cp is None:
                raise Skip("no copy of one file to download as it is")
            return {"title": k, "purpose": "download", "delivery": "file", "versionId": cp["id"]}, cp

        def limits():
            b, cp = body()
            if self.carrier.limit_refusal is None:
                raise Skip("the carrier states no limits, nor its refusal over them: downloads are its choice (MSFP Media "
                           "playing 6)")
            if lim["downloads"] == 0:
                a = self.play(b)
                if a.status == 200:
                    self.stop(a.json)
                self.carrier.expect(a, *self.carrier.limit_refusal)
                return "downloads 0 (none allowed): %s" % refusal
            live, extra = [], []
            try:
                a = self.play(b)
                self.carrier.expect(a, 200)
                bad, pb = self.check_playback(a.json, k, "file")
                st["pb"], st["copy"] = pb or a.json, cp
                if bad:
                    raise Fail("\n".join(bad))
                out = ["a download: 200, the file"]
                n = lim.get("streams")
                if isinstance(n, int) and 1 <= n <= 4:
                    for _ in range(n):
                        j, a2 = self.started(self.stream_body(k))
                        if j is None:
                            raise Fail("with a download live, play %d of %d streams: %s (MSFP Media playing 6: a download never "
                                       "counts against streams)" % (len(extra) + 1, n, a2.short()))
                        extra.append(j)
                    out.append("the %d streams still free beside it" % n)
                d = lim["downloads"]
                if d <= 4 and (lim["downloadsPerDay"] == 0 or lim["downloadsPerDay"] >= d + 3):
                    for _ in range(d - 1):
                        a2 = self.play(b)
                        self.carrier.expect(a2, 200)
                        live.append(a2.json)
                    a2 = self.play(b)
                    if a2.status == 200:
                        live.append(a2.json)
                        raise Fail(self.said("download %d of a pairing whose downloads is %d was answered 200") % (d + 1, d))
                    self.carrier.expect(a2, *self.carrier.limit_refusal)
                    out.append("download %d: %s" % (d + 1, refusal))
                return "; ".join(out)
            finally:
                for j in live + extra:
                    self.stop(j)
        self.check("PB18", "playback 7, 5; MSFP Media playing 6, 2.2", "downloads: %s when none are allowed; else 200 "
                   "the file, beside the streams, within downloads" % refusal, limits)

        def speed():
            if "pb" not in st:
                raise Skip("no download started")
            kbps = lim["downloadKbps"]
            if not kbps:
                raise Skip("downloadKbps is 0: no speed cap")
            per10 = kbps * 1250
            if st["copy"]["size"] < per10 * 1.3:
                raise Skip("the copy (%d bytes) is under 13 seconds at the cap of %d kbit/s: too small to tell" % (
                    st["copy"]["size"], kbps))
            status, hdrs, marks = self.carrier.get_timed(st["pb"]["url"], [("Range", "bytes=0-")], seconds=11)
            if status != 206:
                raise Fail("bytes=0- of the download: %d" % status)
            in10 = max(n for t, n in marks if t <= 10.0)
            slack = 256 * 1024
            if in10 > per10 * 1.1 + slack:
                raise Fail("%d bytes in the first 10 seconds; the cap of %d kbit/s allows %d (MSFP Media playing 6: paced over any "
                           "10 seconds)" % (in10, kbps, per10))
            if marks[-1][1] == 0:
                raise Fail("no byte in 11 seconds")
            return "%d bytes in the first 10 seconds, within %d kbit/s (%d bytes)" % (in10, kbps, per10)
        self.check("PB20", "playback 7; MSFP Media fetching 4.3", "a download's reads paced at downloadKbps", speed)

        def late():
            if "pb" not in st:
                raise Skip("no download started")
            j, c = st["pb"], self.carrier
            now = int(time.time())
            bad = []
            s, _, _ = c.get(j["url"], [("Range", "bytes=0-99")])
            if s != 206:
                bad.append("the download's file, bytes=0-99: %d" % s)
            self.carrier.expect(c.call("stop", {"id": j["id"], "positionMs": 0}), 200)
            for name, b, want in (("progress with at", {"id": j["id"], "positionMs": 1000, "at": now - 60}, 200),
                                  ("progress without at", {"id": j["id"], "positionMs": 1000}, 410),
                                  ("stop with at", {"id": j["id"], "positionMs": 2000, "at": now - 30}, 200)):
                a = c.call(name.split()[0], b)
                self.carrier.seen(a)
                if a.status != want or not self.carrier.carried(a):
                    bad.append(self.said("%s after the download's stop: %s, not a signed %d (MSFP Media playing 6: late reports)") % (
                        name, a.short(), want))
            s, _, _ = c.get(j["url"], [("Range", "bytes=0-99")])
            if s != 404:
                bad.append("the download's ticket after stop: %d, not 404" % s)
            if bad:
                raise Fail("\n".join(bad))
            return "stopped; then progress with at 200, without at 410, stop with at 200; the ticket 404"
        self.check("PB19", "MSFP Media playing 6, 3, 4", "a download's late reports: progress and stop with at accepted after it "
                   "ended", late)
        self.stop(st.get("pb"))

    # ---- previews (MSFP Media video 5.5, 5.6) -------------------------------------------------------

    def previews_checks(self):
        Fail, Skip = _x()
        c = self.carrier
        st = {}

        def need():
            self.need("video")
            if "playback" not in self.parts_on():
                raise Skip("playback isn't on")

        def copies_with(want):
            return [(t["key"], cp) for t in self.whole or [] if video_key(t.get("key")) for cp in (t.get("copies") or [])
                    if isinstance(cp, dict) and isinstance(cp.get("previewLayout"), dict) == want]

        def previews():
            need()
            found = copies_with(True)
            if not found:
                raise Skip("no copy with a previewLayout in the catalog")
            key, cp = found[0]
            a = self.carrier.expect(c.call("previews", {"title": key, "versionId": cp["id"]}), 200)
            try:
                kept = keep_previews_answer(a.json)
            except ValueError as e:
                raise Fail("the viewer's server refuses the answer, and fetches no sheet: %s (MSFP Media video 5.6)" % e)
            bad = []
            if from_parts_urls(a.json):
                bad.append("the answer carries URLs (MSFP Media video 5.6, MSFP Media fetching 1: answers carry no URLs)")
            if "trickplay" in a.json:
                self.note_default("MSFP Media video 5.6", "previews' answer still sends trickplay, dropped by proposal 17 (the "
                                  "layout is the catalog's; ignored)")
            if kept["etag"] != cp.get("etag"):
                bad.append("etag %r; the catalog's copy has %r, and nothing changed on the server (MSFP Media video 5.6: the "
                           "copy's etag as the owning server holds it)" % (kept["etag"], cp.get("etag")))
            if len(kept["ticket"]) < 22:
                bad.append("a ticket of %d characters can't hold 128 random bits (MSFP Media fetching 1)" % len(kept["ticket"]))
            if bad:
                raise Fail("\n".join(bad))
            st["base"], st["layout"] = self.root + kept["ticket"] + "/", cp["previewLayout"]
            return "%s, copy %s: a ticket and the catalog's etag; %d sheet(s) by the catalog's layout; " % (
                key, cp["id"], sheet_count(cp["previewLayout"])) + self.sheet_check(st["base"], st["layout"])
        self.check("PV1", "MSFP Media video 5.5, 5.6; MSFP Media fetching 3.4", self.said("previews: 200 signed, a ticket and the copy's etag, no URL; the "
                   "sheets of the catalog's previewLayout under that ticket, 404 past the count"), previews)

        def scope():
            if "base" not in st:
                raise Skip("no previews fetched")
            base = st["base"]
            bad = []
            for name in ("file", "master.m3u8", "subtitles/s0/0", "fonts/0", "image"):
                s, _, _ = c.get(base + name)
                if s != 404:
                    bad.append("%s under the previews ticket: %d, not 404 (MSFP Media fetching 4.2: its sheets only)" % (name, s))
            if bad:
                raise Fail("\n".join(bad))
            return "the previews ticket opens its sheets only"
        self.check("PV2", "MSFP Media fetching 4.2; MSFP Media video 5.6", "a previews ticket opens only its sheets", scope)

        def refusals():
            need()
            k = next((t["key"] for t in self.whole or [] if video_key(t.get("key")) and t.get("copies")), None)
            bad = []
            forms = [("an array", b"[]", 400), ("no title", b'{"versionId":"x"}', 400),
                     ("a series, which has no copies", dumps({"title": "series/tmdb/1399", "versionId": "x"}), 400),
                     ("a key in no canonical form", dumps({"title": "movie/tmdb/0949", "versionId": "x"}), 400),
                     ("a film not offered", dumps({"title": "movie/tmdb/9999999999", "versionId": "x"}), 404)]
            if k:
                forms += [("no versionId", dumps({"title": k}), 400),
                          ("a versionId of another form", dumps({"title": k, "versionId": "a b"}), 400),
                          ("a copy it doesn't have", dumps({"title": k, "versionId": "conformance-no-such-copy"}), 404)]
            without = copies_with(False)
            if without:
                forms.append(("a copy without previewLayout", dumps({"title": without[0][0],
                                                                     "versionId": without[0][1]["id"]}), 404))
            for name, b, want in forms:
                a = c.call("previews", b)
                self.carrier.seen(a)
                if a.status != want or not self.carrier.carried(a):
                    bad.append(self.said("%s: %s, not a signed %d") % (name, a.short(), want))
            if bad:
                raise Fail("\n".join(bad))
            return "%d refusals: 400 for malformed requests, 404 for what isn't offered or has no previewLayout" % len(forms)
        self.check("PV3", "MSFP Media video 5.6", self.said("previews refusals: a signed 400 for a malformed request, 404 for a copy without "
                   "previewLayout or not offered"), refusals)

        def gone():
            need()
            seen = [(k, cp) for k, t in self.gone_seen(("movie", "episode", "extra")) for cp in t.get("copies") or []
                    if isinstance(cp, dict) and isinstance(cp.get("id"), str) and isinstance(cp.get("previewLayout"), dict)]
            if not seen:
                raise Skip("no film, episode or extra with a previewLayout seen gone (T9, with --watch-changes, removes one)")
            k, cp = seen[0]
            a = c.call("previews", {"title": k, "versionId": cp["id"]})
            return self.expect_gone(a, "previews", "%s's copy %s" % (k, cp["id"]))
        self.check("PV4", "MSFP Media video 5.6, base 4", "previews of a copy whose title the server no longer holds: 404 gone",
                   gone, level="SHOULD")

    # ---- music (MSFP Media music 5, 5.2, 6) -----------------------------------------------------------

    def music_checks(self):
        Fail, Skip = _x()
        c = self.carrier
        st = {}

        def tracks():
            self.need("music")
            if "playback" not in self.parts_on():
                raise Skip("playback isn't on")
            ts = [t for t in self.whole or [] if music_key(t.get("key")) == "track" and self.copies_of(t["key"])]
            if not ts:
                raise Skip("no track with copies offered")
            return ts

        def play_track():
            t = tracks()[0]
            a = self.play({"title": t["key"]})
            self.carrier.expect(a, 200)
            try:
                bad, pb = self.check_playback(a.json, t["key"])
            finally:
                self.stop(a.json)
            if bad:
                raise Fail("\n".join(bad))
            return "%s: %s over %s, audio only, the catalog's etag" % (t["key"], pb["method"], pb["protocol"])
        self.check("MU1", "MSFP Media music 5; MSFP Media playing 2.3", "a track's play: 200, audio only, its etag the catalog's", play_track)

        def queue():
            ts = tracks()
            if len(ts) < 2:
                raise Skip("one track offered: no queue to name")
            q = [t["key"] for t in ts[1:6]]
            first = self.copies_of(q[-1])[0]
            entries = [{"title": x} for x in q[:-1]] + [{"title": q[-1], "versionId": first["id"]}]
            req = {"title": ts[0]["key"], "queue": entries}
            a = self.play(req)
            self.carrier.expect(a, 200)
            try:
                bad = []
                try:
                    pb = self.view(a.json, ts[0]["key"])
                    kept = keep_queue(req, a.json)
                except ValueError as e:
                    raise Fail("the answer is refused: %s" % e)
                sent = a.json.get("queue") or []
                if from_parts_urls(sent):
                    bad.append("queue entries carry URLs (MSFP Media music 5.2, MSFP Media fetching 1: built from the ticket)")
                if len(kept) != len(sent):
                    bad.append("%d queue entries sent, the viewer's server keeps %d (MSFP Media music 5.2): %s" % (
                        len(sent), len(kept), dumps(sent).decode()[:300]))
                if kept and kept[-1]["title"] == q[-1] and kept[-1]["versionId"] != first["id"]:
                    bad.append("the entry naming copy %s played %s" % (first["id"], kept[-1]["versionId"]))
                for e, u in zip(kept, queue_urls(self.root, pb["ticket"], kept)):
                    s, _, _ = c.get(u, [("Range", "bytes=0-99")] if e["protocol"] == "file" else ())
                    if s not in (200, 206):
                        bad.append("queue entry %s: %s %d" % (e["title"], u[len(self.root):], s))
                s, _, _ = c.get(pb["base"] + "queue/%d/master.m3u8" % len(q))
                if s != 404:
                    bad.append("queue/%d, past the request's queue: %d, not 404 (MSFP Media fetching 1)" % (len(q), s))
            finally:
                self.stop(a.json)
            # A source may leave out a track it can't play (MSFP Media music
            # 5.2), never one it plays on its own: each queued track left out
            # is played alone, and one that plays is a queue entry missed.
            held = {e["title"] for e in kept}
            for x in q:
                if x in held:
                    continue
                alone = self.play({"title": x})
                if alone.status == 200 and isinstance(alone.json, dict):
                    self.stop(alone.json)
                    bad.append("%s, queued, was left out of the answer's queue, yet it plays on its own (MSFP Media music "
                               "5.2: the source prepares the queue's entries)" % x)
            if bad:
                raise Fail("\n".join(bad))
            return "%d of %d queued tracks prepared (one naming its copy), each at <stream root><ticket>/queue/<n>/; 404 " \
                   "past the queue" % (len(kept), len(q))
        self.check("MU2", "MSFP Media music 5.2; MSFP Media fetching 1", "a play with a queue of entries (one with its own versionId): the entries "
                   "in their forms, no URL, their streams at the names built from the ticket", queue)

        def queue_refusals():
            ts = tracks()
            k = ts[0]["key"]
            other = ts[1]["key"] if len(ts) > 1 else "track/mb/0c000000-0000-4000-8000-00000000000f"
            six = ["track/mb/0c000000-0000-4000-8000-0000000000%02x" % i for i in range(16, 22)]
            bad = []
            E = lambda x: {"title": x}
            for name, b in (("6 entries", {"title": k, "queue": [E(x) for x in six]}),
                            ("an entry twice", {"title": k, "queue": [E(other), E(other)]}),
                            ("the title itself", {"title": k, "queue": [E(k)]}),
                            ("an album key", {"title": k, "queue": [E("album/mb/0b000000-0000-4000-8000-000000000002")]}),
                            ("an entry that is a string, not an object", {"title": k, "queue": [other]}),
                            ("an entry's mediaType without its own remux", {"title": k, "queue": [dict(E(other), mediaType="audio/mp4")]}),
                            ("not an array", {"title": k, "queue": other})):
                a = self.play(b)
                self.carrier.seen(a)
                if a.status == 200:
                    self.stop(a.json)
                if not (a.status == 400 and self.carrier.carried(a)):
                    bad.append("%s: %s" % (name, a.short()))
            if bad:
                raise Fail(self.said("expected a signed 400 for:\n") + "\n".join(bad))
            return self.said("7 malformed queues refused with a signed 400")
        self.check("MU3", "MSFP Media music 5.2", self.said("a malformed queue: a signed 400"), queue_refusals)

        def lyrics():
            ts = tracks()
            found = [(t["key"], cp) for t in ts for cp in t.get("copies") or [] if isinstance(cp, dict)
                     and cp.get("lyrics") in ("plain", "synced")]
            if not found:
                raise Skip("no track copy with lyrics in the catalog")
            key, cp = found[0]
            a = self.carrier.expect(c.call("lyrics", {"title": key, "versionId": cp["id"]}), 200)
            try:
                kept = keep_lyrics(a.body)
            except ValueError as e:
                raise Fail("the viewer's server fails the fetch: %s (MSFP Media music 6)" % e)
            bad = []
            if len(kept["structuredLyrics"]) != len(a.json.get("structuredLyrics") or []):
                bad.append("sets dropped by the viewer's server")
            if cp["lyrics"] == "synced" and not any(all("start" in ln for ln in s["line"]) for s in kept["structuredLyrics"]):
                bad.append("the copy says synced; no set whose lines all carry start (MSFP Media music 6)")
            gone = sorted({f for x in a.json.get("structuredLyrics") or [] if isinstance(x, dict)
                           for f in ("synced", "offset", "displayArtist", "displayTitle") if f in x})
            if gone:
                self.note_default("MSFP Media music 6", "%s: lyrics still send %s, dropped by proposal 17 (ignored)" % (key, ", ".join(gone)))
            for name, b, want in (("no versionId", {"title": key}, 400),
                                  ("a copy it doesn't have", {"title": key, "versionId": "conformance-no-such-copy"}, 404)):
                r = c.call("lyrics", b)
                self.carrier.seen(r)
                if r.status != want or not self.carrier.carried(r):
                    bad.append(self.said("%s: %s, not a signed %d") % (name, r.short(), want))
            if bad:
                raise Fail("\n".join(bad))
            return "%s: %d set(s) of lyrics kept whole; 400 without versionId, 404 for another copy" % (
                key, len(kept["structuredLyrics"]))
        self.check("MU4", "MSFP Media music 6", "lyrics: 200 as structuredLyrics, kept whole; refusals", lyrics)

        def gone():
            self.need("music")
            if "playback" not in self.parts_on():
                raise Skip("playback isn't on")
            seen = [(k, cp) for k, t in self.gone_seen(("track",)) for cp in t.get("copies") or []
                    if isinstance(cp, dict) and isinstance(cp.get("id"), str) and cp.get("lyrics") in ("plain", "synced")]
            if not seen:
                raise Skip("no track with lyrics seen gone (T9, with --watch-changes, removes one)")
            k, cp = seen[0]
            a = c.call("lyrics", {"title": k, "versionId": cp["id"]})
            return self.expect_gone(a, "lyrics", "%s's copy %s" % (k, cp["id"]))
        self.check("MU5", "MSFP Media music 6, base 4", "lyrics of a copy whose track the server no longer holds: 404 gone", gone,
                   level="SHOULD")
