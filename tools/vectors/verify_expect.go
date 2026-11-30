package main

// verifyExpected holds outcomes written by hand from the spec's text,
// never computed by the rules: the generator and the other verify_*.go
// re-run the same rules, so they catch drift but not a wrong rule. A
// case below whose file says otherwise fails the check, and so does an
// entry naming a case the file doesn't have.
//
// Each entry gives what the spec's sentence (cited) settles: the
// verdict, the status and problem type, and fragments the output must
// or must not hold. A field left zero isn't checked.

import (
	"encoding/json"
	"fmt"
	"strings"
)

type expected struct {
	file, group, name string
	valid             int    // 1 valid, 2 not valid, 0 not checked
	status            int    // 0: not checked
	typ               string // "": not checked; "-": none
	has, lacks        []string
}

const (
	yes = 1
	no  = 2
)

var expectations = []expected{
	// playing section 2.2 step 1: a title play doesn't take is malformed.
	{file: "v0/playing.json", group: "requests", name: "a series: 400", valid: no, status: 400, typ: "invalid-request"},
	// Step 1: title is required.
	{file: "v0/playing.json", group: "requests", name: "no title: 400", valid: no, status: 400, typ: "invalid-request"},
	// Step 1: purpose is play or download (a carrier may add its own); MSFP Media adds none.
	{file: "v0/playing.json", group: "requests", name: "an unknown purpose, a token: 400 (purpose is closed)", valid: no, status: 400},
	// Step 3: a key the source holds no copy of: 404 not-found.
	{file: "v0/playing.json", group: "requests", name: "a key of a kind play takes, not offered: 404", valid: no, status: 404, typ: "not-found"},
	// Step 3: once offered, no longer held: 404 gone.
	{file: "v0/playing.json", group: "requests", name: "a title it offered this caller and no longer holds: 404 gone", valid: no, status: 404, typ: "gone"},
	// Step 8: the media can't be reached: 503 unreachable.
	{file: "v0/playing.json", group: "requests", name: "a title whose media can't be reached now: 503 unreachable", valid: no, status: 503, typ: "unreachable"},
	// Step 7: a delivery outside the list is answered delivery-refused, not 400.
	{file: "v0/playing.json", group: "requests", name: "an unknown delivery, a token: 409 delivery-refused", valid: no, status: 409, typ: "delivery-refused"},
	// Step 1: delivery is a token (base section 3); capitals aren't.
	{file: "v0/playing.json", group: "requests", name: "a delivery in capitals, not a token: 400", valid: no, status: 400},
	// Section 2.6: no delivery, the first copy, its default audio, the baseline.
	{file: "v0/playing.json", group: "requests", name: "the title alone: the baseline, the first copy and its default audio, no bitrate cap", valid: yes, status: 200,
		has: []string{`"versionId":"Hd8kQ2mZ"`, `"audioTrack":"a1"`, `"baseline":`}, lacks: []string{`"bitrateCapKbps"`}},
	// Section 2.7: a copy of several parts is never delivered as file.
	{file: "v0/playing.json", group: "deliveries", name: "file of a copy of several parts: 409 delivery-refused", valid: no, status: 409, typ: "delivery-refused"},
	// Section 2.7: the same for a download.
	{file: "v0/playing.json", group: "deliveries", name: "file of a copy of several parts, for a download: 409 delivery-refused", valid: no, status: 409, typ: "delivery-refused"},
	// Step 6: the cap is met at size × 8 / durationMs equal to it.
	{file: "v0/playing.json", group: "deliveries", name: "file at a cap equal to the copy's overall rate (size × 8 / durationMs)", valid: yes, status: 200, has: []string{`"delivery":"file"`, `"bitrateCapKbps":8000`}},
	// Step 7: a file above the cap is refused for bandwidth.
	{file: "v0/playing.json", group: "deliveries", name: "file at a cap below the copy's overall rate: 409 delivery-refused", valid: no, status: 409, typ: "delivery-refused"},
	// Step 7: a remux above the cap too.
	{file: "v0/playing.json", group: "deliveries", name: "remux above the cap: 409 delivery-refused", valid: no, status: 409, typ: "delivery-refused"},
	// Section 2.7: a transcode meets the cap itself, never refused for it.
	{file: "v0/playing.json", group: "deliveries", name: "a transcode above the cap is not refused for bandwidth", valid: yes, status: 200},
	// Step 5 before step 7: the carrier's refusal over its limits.
	{file: "v0/playing.json", group: "deliveries", name: "streams all in use before delivery: 409 stream-limit-reached", valid: no, status: 409, typ: "stream-limit-reached"},
	// Section 2.7: a remux of a copy with no audio track carries its video alone (video 3.2: audioTracks may be empty).
	{file: "v0/playing.json", group: "deliveries", name: "no audio track, remux to video/mp2t: its video alone carried", valid: yes, status: 200, has: []string{`"delivery":"remux"`}},
	// Section 2.6: video and audio both copy (no audio to convert): nothing converted, no transcode.
	{file: "v0/playing.json", group: "deliveries", name: "no audio track, transcode with videoCodec copy: nothing converted, no transcode taken", valid: yes, status: 200, lacks: []string{`"transcodes"`}},
	// Video 3.8 (durationMs 0: unknown duration): without a cap, served.
	{file: "v0/playing.json", group: "deliveries", name: "durationMs 0, file with no cap: served", valid: yes, status: 200},
	// Video 3.8: an unknown rate is never within a cap.
	{file: "v0/playing.json", group: "deliveries", name: "durationMs 0, file under a cap: its rate unknown, 409 delivery-refused", valid: no, status: 409, typ: "delivery-refused"},
	// Video 3.8 and step 6: the same for a remux.
	{file: "v0/playing.json", group: "deliveries", name: "durationMs 0, remux under a cap: its rate unknown, 409 delivery-refused", valid: no, status: 409, typ: "delivery-refused"},
	// Section 6: a download has no bitrate cap.
	{file: "v0/playing.json", group: "deliveries", name: "durationMs 0, a download as file: no bitrate cap, served", valid: yes, status: 200, lacks: []string{`"bitrateCapKbps"`}},
	// Section 2.7: video copy of a copy within the cap is served (the rate equal to the cap is within).
	{file: "v0/playing.json", group: "deliveries", name: "videoCodec copy at a cap equal to the copy's overall rate: served", valid: yes, status: 200, has: []string{`"videoCodec":"copy"`}},
	// Section 2.7 and step 7: a copied picture can't meet the cap: target-refused, as a file or remux is refused.
	{file: "v0/playing.json", group: "deliveries", name: "videoCodec copy above the cap: 409 target-refused", valid: no, status: 409, typ: "target-refused"},
	// Step 6: transcode.maxBitrateKbps is one of the caps, the lowest wins.
	{file: "v0/playing.json", group: "deliveries", name: "videoCodec copy above transcode.maxBitrateKbps: 409 target-refused", valid: no, status: 409, typ: "target-refused"},
	// Step 6: the carrier's cap (MSFP: bitrateKbps) too.
	{file: "v0/playing.json", group: "deliveries", name: "videoCodec copy above the carrier's bitrateKbps: 409 target-refused", valid: no, status: 409, typ: "target-refused"},
	// Step 7 and video 3.8: durationMs 0 is above any cap.
	{file: "v0/playing.json", group: "deliveries", name: "videoCodec copy of a copy with durationMs 0 under a cap: its rate unknown, 409 target-refused", valid: no, status: 409, typ: "target-refused"},
	// Section 2.6: an audio-only copy with audio copy converts nothing, so takes no transcode.
	{file: "v0/playing.json", group: "deliveries", name: "a track, audioCodec copy: nothing converted, no transcode taken", valid: yes, status: 200, lacks: []string{`"transcodes"`}},
	// The same for a video title's copy with no video (a theme song); videoCodec is ignored there.
	{file: "v0/playing.json", group: "deliveries", name: "a theme song, audioCodec copy: nothing converted, no transcode taken", valid: yes, status: 200, lacks: []string{`"transcodes"`, `"videoCodec"`}},
	// Section 2.6: a track's audio converted is a transcode, refused when none is free.
	{file: "v0/playing.json", group: "deliveries", name: "a track, audioCodec aac with the transcodes all used: 503 server-busy", valid: no, status: 503, typ: "server-busy"},
	// Music 5: burnSubtitle on a track is ignored, whatever it holds.
	{file: "v0/playing.json", group: "deliveries", name: "a track, burnSubtitle: ignored, nothing to burn it into", valid: yes, status: 200, lacks: []string{`burnSubtitle`}},
	// The same, a value that would be malformed on video.
	{file: "v0/playing.json", group: "deliveries", name: "a track, a malformed burnSubtitle: ignored", valid: yes, status: 200, lacks: []string{`burnSubtitle`}},
	// The same, a value that isn't a string.
	{file: "v0/playing.json", group: "deliveries", name: "a track, a burnSubtitle that isn't a string: ignored", valid: yes, status: 200},
	// Section 2.2 step 4 and music 5.2: a queue entry's versionId of any form, naming no copy, plays the first.
	{file: "v0/playing.json", group: "queueEntries", name: "an entry's versionId of any form, naming no copy: its first", valid: yes, status: 200, has: []string{`"versionId":"Tb1"`}},
	// The same, longer than a version ID may be.
	{file: "v0/playing.json", group: "queueEntries", name: "an entry's versionId of 65 characters: its first", valid: yes, status: 200, has: []string{`"versionId":"Tb1"`}},
	// Section 2.2 step 4: the request's own versionId of any form plays the first copy.
	{file: "v0/playing.json", group: "requests", name: "versionId of any form, naming no copy: the first copy", valid: yes, status: 200, has: []string{`"versionId":"Hd8kQ2mZ"`}},
	// Section 2.3: an answer's audioTrack that isn't a string refuses the answer.
	{file: "v0/playing.json", group: "answers", name: "audioTrack that isn't a string: refused", valid: no},
	// Section 2.3: a string of another form than a<n> is cleared.
	{file: "v0/playing.json", group: "answers", name: "audioTrack of another form: cleared", valid: yes, lacks: []string{`"audioTrack"`}},
	// Section 2.7: a copy already within the baseline is left unchanged, a remux, no transcode.
	{file: "v0/playing.json", group: "baseline", name: "H.264 High 4.0, 8-bit, SDR in BT.709, AAC-LC stereo at 48 kHz: left unchanged, a remux, no transcode taken", valid: yes, status: 200,
		has: []string{`"video":"copy"`, `"audio":"copy"`}, lacks: []string{`"transcodes"`}},
	// Section 2.7: H.264 up to level 4.1.
	{file: "v0/playing.json", group: "baseline", name: "level 4.1: within", valid: yes, has: []string{`"video":"copy"`}},
	// Section 2.7: level 4.2 is above it.
	{file: "v0/playing.json", group: "baseline", name: "level 4.2: the picture converted", valid: yes, has: []string{`"video":"h264"`, `"method":"transcode"`}},
	// Section 2.7: 8-bit only.
	{file: "v0/playing.json", group: "baseline", name: "High 10: the picture converted", valid: yes, has: []string{`"video":"h264"`}},
	// Section 2.7: progressive only.
	{file: "v0/playing.json", group: "baseline", name: "interlaced: the picture converted", valid: yes, has: []string{`"video":"h264"`}},
	// Section 2.7: a fact the listing leaves out is never within (colour).
	{file: "v0/playing.json", group: "baseline", name: "no colour: not known to be BT.709, the picture converted", valid: yes, has: []string{`"video":"h264"`}},
	// The same, bitDepth.
	{file: "v0/playing.json", group: "baseline", name: "no bitDepth: not known to be 8-bit, the picture converted", valid: yes, has: []string{`"video":"h264"`, `"audio":"copy"`}},
	// The same, a track's channels.
	{file: "v0/playing.json", group: "baseline", name: "no channels: not known to be within, the audio converted", valid: yes, has: []string{`"video":"copy"`, `"audio":"aac"`}},
	// The same, a track's sampleRate.
	{file: "v0/playing.json", group: "baseline", name: "no sampleRate: not known to be within, the audio converted", valid: yes, has: []string{`"video":"copy"`, `"audio":"aac"`}},
	// Section 2.7: AAC-LC up to 48 kHz.
	{file: "v0/playing.json", group: "baseline", name: "AAC at 96 kHz: the audio converted", valid: yes, has: []string{`"video":"copy"`, `"audio":"aac"`}},
	// Section 2.7: mono is within (at most 2 channels).
	{file: "v0/playing.json", group: "baseline", name: "AAC-LC mono at 44.1 kHz: within", valid: yes, has: []string{`"audio":"copy"`}},
	// Section 2.7: the cap binds the baseline: above it, the picture converted.
	{file: "v0/playing.json", group: "baseline", name: "within the baseline, above the cap (3,000 kbit/s, a cap of 2,999): the cap wins, the picture converted, the audio left unchanged", valid: yes,
		has: []string{`"video":"h264"`, `"audio":"copy"`}},
	// Section 2.7: no audio track and the video within: no transcode.
	{file: "v0/playing.json", group: "baseline", name: "no audio track, H.264 within: the video left unchanged, a remux, no transcode taken", valid: yes, status: 200,
		has: []string{`"video":"copy"`, `"method":"remux"`}, lacks: []string{`"audio":`, `"transcodes"`}},
	// Section 2.2 step 8: the transcode budget used: 503 server-busy.
	{file: "v0/playing.json", group: "baseline", name: "HEVC with the transcodes all used: 503 server-busy", valid: no, status: 503, typ: "server-busy"},
	// Video 3.8: an unknown rate is never within a cap, so the picture is converted.
	{file: "v0/playing.json", group: "baseline", name: "durationMs 0 under a cap: its rate unknown, never within the cap, the picture converted", valid: yes, has: []string{`"video":"h264"`}},
	// Section 6: a download without delivery is refused (the purpose table lists file and transcode only).
	{file: "v0/playing.json", group: "downloads", name: "no delivery: 400", valid: no, status: 400},
	// Section 6: remux isn't a download's.
	{file: "v0/playing.json", group: "downloads", name: "remux: 400", valid: no, status: 400},
	// Section 6: a download transcode names a size.
	{file: "v0/playing.json", group: "downloads", name: "transcode without a size: 400", valid: no, status: 400},
	// Section 6: the 24-hour ticket and the downloadKbps speed cap.
	{file: "v0/playing.json", group: "downloads", name: "file: speed cap downloadKbps, 24-hour ticket, no idle rule", valid: yes, has: []string{`"ticketSeconds":86400`, `"speedCapKbps":20000`}, lacks: []string{`"idleSeconds"`}},
	// Section 6: a download doesn't count against streams.
	{file: "v0/playing.json", group: "downloads", name: "streams 0: a download doesn't count against streams", valid: yes, status: 200},
	// Section 6: downloadsPerDay reached: the carrier's refusal.
	{file: "v0/playing.json", group: "downloads", name: "downloadsPerDay reached: 409 stream-limit-reached", valid: no, status: 409, typ: "stream-limit-reached"},
	// Section 6: late reports up to 30 days after the play.
	{file: "v0/playing.json", group: "downloads", name: "late progress 30 days and 1 second after the play: 410 playback-stopped", valid: no, status: 410, typ: "playback-stopped"},
	// Section 2.3: replaces frees what the old playback holds.
	{file: "v0/playing.json", group: "replaces", name: "replacing a live play, streams all in use: 200, the old one ends (one stream in the counts)", valid: yes, status: 200, has: []string{`"replaces":`}},
	// Section 2.3: a replaces naming none is ignored.
	{file: "v0/playing.json", group: "replaces", name: "a replaces naming no live playback of this caller: ignored, streams all in use, 409 stream-limit-reached", valid: no, status: 409, typ: "stream-limit-reached"},
	// Section 3: a paused that isn't a boolean is malformed.
	{file: "v0/playing.json", group: "reports", name: "paused as a string: 400", valid: no, status: 400},
	// Section 3: an empty title is malformed, whatever the playback's state.
	{file: "v0/playing.json", group: "reports", name: "an empty title of an unknown playback: 400 (a malformed body, before the state)", valid: no, status: 400, typ: "invalid-request"},
	// Section 3: the same for an ended playback.
	{file: "v0/playing.json", group: "reports", name: "an empty title of an ended playback: 400", valid: no, status: 400, typ: "invalid-request"},
	// Section 2.3 / video 5.3: at most 64 subtitles entries kept.
	{file: "v0/playing.json", group: "answers", name: "subtitles: 70 entries, the first 64 kept", valid: yes, has: []string{`{"id":"s63","form":"text"}`}, lacks: []string{`"s64"`}},
	// Video 5.3: a form other than section 5.4's table gives its format is dropped alone.
	{file: "v0/playing.json", group: "answers", name: "subtitles: another form than section 5.4's table for its format, dropped alone; a format it doesn't list takes any", valid: yes,
		has: []string{`{"id":"s7","form":"text","ass":true}`}, lacks: []string{`"id":"s4"`, `"id":"s5"`, `"id":"s6"`}},
	// Section 2.3: protocol file for delivery file only.
	{file: "v0/playing.json", group: "answers", name: "delivery remux served as the file: refused", valid: no},
	// Section 2.3: a ticket of the opaque form, 1 to 64 characters.
	{file: "v0/playing.json", group: "answers", name: "a ticket of 65 characters: refused", valid: no},
	// Listing 3.3: libraries must be an array of strings, else 404.
	{file: "v0/listing.json", group: "titleRequests", name: "libraries with a null entry: 404", valid: no, status: 404},
	// The same, a null beside a library.
	{file: "v0/listing.json", group: "titleRequests", name: "libraries with a null beside a library: 404", valid: no, status: 404},
	// Listing 3.3: a library the caller may not see is ignored, not refused.
	{file: "v0/listing.json", group: "titleRequests", name: "a library the caller may not see: ignored", valid: yes, status: 200},
	// Listing 3.3: under over 512 bytes is refused.
	{file: "v0/listing.json", group: "titleRequests", name: "under over 512 bytes: 404", valid: no, status: 404},
	// Listing 3.3: a kind that is a token but no kind: none, not a refusal.
	{file: "v0/listing.json", group: "titleRequests", name: "kind film, a token that is no kind: none, not a refusal", valid: yes, status: 200, has: []string{`"titles":[]`}},
	// Listing 3.1: a page of 5,001 titles is past the bound.
	{file: "v0/listing.json", group: "titlePages", name: "5,001 titles", valid: no},
	// Listing 3.1: titles remain and next is absent: not a valid page.
	{file: "v0/listing.json", group: "titlePages", name: "titles remain, next absent", valid: no},
	// Music 5.2: at most 5 queued tracks.
	{file: "v0/music.json", group: "queue", name: "6 tracks: refused", valid: no},
	// Music 5.2: only tracks are queued.
	{file: "v0/music.json", group: "queue", name: "an album in the queue: refused", valid: no},
	// Music 5.2: the request's title isn't repeated in its queue.
	{file: "v0/music.json", group: "queue", name: "title itself in the queue: refused", valid: no},
	// Music 5.2: a queue entry's versionId may be any string; one naming no copy plays the first.
	{file: "v0/music.json", group: "queue", name: "a versionId out of form: accepted, the track's first copy plays", valid: yes},
	// The same, longer than a version ID may be.
	{file: "v0/music.json", group: "queue", name: "a versionId of 65 characters: accepted, the track's first copy plays", valid: yes},
	// The same, empty.
	{file: "v0/music.json", group: "queue", name: "an empty versionId: accepted, the track's first copy plays", valid: yes},
	// Music 5.2: a versionId that isn't a string is malformed.
	{file: "v0/music.json", group: "queue", name: "a versionId that isn't a string: refused", valid: no},
	// Music 5.2: an entry whose versionId named no copy plays the first; the caller keeps it.
	{file: "v0/music.json", group: "queue", name: "an entry whose request named a versionId out of form: the first copy it plays kept", valid: yes, has: []string{`"versionId":"v1","method":"transcode"`, `"versionId":"v1","method":"direct"`}},
	// Music 5.2: one track of the request.
	{file: "v0/music.json", group: "queue", name: "one track", valid: yes},
	// Video 3.8: durationMs 0 to 8,640,000,000.
	{file: "v0/video.json", group: "copies", name: "durationMs: 8,640,000,001: skipped", valid: no},
	// Video 3.8: durationMs 0 is in range (an unknown duration).
	{file: "v0/video.json", group: "copies", name: "durationMs: 0", valid: yes},
	// Video 3.2: audioTracks may be empty, but is required.
	{file: "v0/video.json", group: "copies", name: "audioTracks missing: skipped", valid: no},
	// Video 3.2: the required core alone is a copy.
	{file: "v0/video.json", group: "copies", name: "the required core only, no audio track", valid: yes},
	// Video 3.5: h264 requires codecs to play as it is.
	{file: "v0/video.json", group: "codecs", name: "h264: codecs missing: can't play as it is", valid: no},
	// Video 3.5 / RFC 6381: avc1.640028 is High (100) at level 4.0.
	{file: "v0/video.json", group: "codecs", name: "h264: High at level 4.0", valid: yes, has: []string{`"profile":100`, `"level":40`}},
	// Video 3.5: a 4CC is compared case-sensitively.
	{file: "v0/video.json", group: "codecs", name: "h264: the 4CC in capitals (compared case-sensitively): can't play as it is", valid: no},
}

// verifyExpected checks each hand-written expectation against its file.
func verifyExpected(read func(string) []byte) []error {
	var errs []error
	files := map[string]map[string]any{}
	for _, e := range expectations {
		f, ok := files[e.file]
		if !ok {
			if err := json.Unmarshal(read(e.file), &f); err != nil {
				errs = append(errs, fmt.Errorf("%s: %v", e.file, err))
				continue
			}
			files[e.file] = f
		}
		where := e.file + ": " + e.group + " " + e.name
		list, _ := f[e.group].([]any)
		var c map[string]any
		for _, x := range list {
			if o, ok := x.(map[string]any); ok && o["name"] == e.name {
				c = o
				break
			}
		}
		if c == nil {
			errs = append(errs, fmt.Errorf("%s: a hand-written expectation names no case", where))
			continue
		}
		bad := func(format string, a ...any) { errs = append(errs, fmt.Errorf(where+": "+format, a...)) }
		if e.valid != 0 && (c["valid"] == true) != (e.valid == yes) {
			bad("valid %v, the spec says %v", c["valid"], e.valid == yes)
		}
		if e.status != 0 {
			if s, _ := c["status"].(float64); int(s) != e.status {
				bad("status %v, the spec says %d", c["status"], e.status)
			}
		}
		if e.typ != "" {
			t, _ := c["type"].(string)
			if want := strings.TrimPrefix(e.typ, "-"); t != want {
				bad("type %q, the spec says %q", t, want)
			}
		}
		out, _ := c["output"].(string)
		for _, h := range e.has {
			if !strings.Contains(out, h) {
				bad("output lacks %s", h)
			}
		}
		for _, l := range e.lacks {
			if strings.Contains(out, l) {
				bad("output holds %s", l)
			}
		}
	}
	return errs
}
