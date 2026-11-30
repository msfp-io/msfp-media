package main

import (
	"strconv"
	"strings"
)

type playbackRestartCase struct {
	Name    string          `json:"name"`
	Reading playbackReading `json:"reading"`
	Request string          `json:"request"`
	Status  int             `json:"status"`
	Type    string          `json:"type,omitempty"`
	Answer  string          `json:"answer,omitempty"`
	Valid   bool            `json:"valid"`
	Output  string          `json:"output"`
	Reason  string          `json:"reason,omitempty"`
}

// playbackRefusalCase is a play refused, as a caller reads it:
// the refused request's purpose, the status, whether the answer is
// signed, its body.
type playbackRefusalCase struct {
	Name    string `json:"name"`
	Purpose string `json:"purpose,omitempty"`
	Status  int    `json:"status"`
	Signed  bool   `json:"signed"`
	Body    string `json:"body,omitempty"`
	Output  string `json:"output"`
}

type playbackQueueCase struct {
	Name    string `json:"name"`
	Request string `json:"request"`
	Entry   string `json:"entry"`
	Valid   bool   `json:"valid"`
	Status  int    `json:"status,omitempty"`
	Type    string `json:"type,omitempty"`
	Output  string `json:"output,omitempty"`
	Reason  string `json:"reason,omitempty"`
}

type v0PlayingFile struct {
	About        []string              `json:"about"`
	Context      playbackContext       `json:"context"`
	Requests     []playbackCase        `json:"requests"`
	Replaces     []playbackCase        `json:"replaces"`
	Answers      []playbackAnswerCase  `json:"answers"`
	Deliveries   []playbackCase        `json:"deliveries"`
	Baseline     []playbackCase        `json:"baseline"`
	QueueEntries []playbackQueueCase   `json:"queueEntries"`
	Refusals     []playbackRefusalCase `json:"refusals"`
	Restarts     []playbackRestartCase `json:"restarts"`
	Reports      []playbackCase        `json:"reports"`
	Downloads    []playbackCase        `json:"downloads"`
}

func playbackRequestCases() []pbIn {
	film := `"title":"` + pbFilmKey + `"`
	play := func(name string, members ...string) pbIn { return pbIn{Name: name, Text: pbObj(members...)} }
	return []pbIn{
		play("the title alone: the baseline, the first copy and its default audio, no bitrate cap", film),
		play("every member of playback and video", film, `"purpose":"play"`, `"delivery":"transcode"`, `"transcode":{"videoCodec":"h264","maxHeight":1080,"maxBitrateKbps":8000,"audioCodec":"aac","audioChannels":2,"range":"sdr","burnSubtitle":"s4"}`, `"audioRenditions":true`, `"startPositionMs":60000`, `"maxBitrateKbps":20000`, `"versionId":"Hd8kQ2mZ"`, `"audioTrack":"a2"`),
		play("an episode by its numbers", `"title":"series/tmdb/1399/s1/e1"`),
		play("an extra", `"title":"movie/tmdb/348/x/Tr7aQ1"`),
		play("an extra with no video, a theme song: the baseline is audio only", `"title":"`+pbThemeKey+`"`),
		play("a track of the mb scheme: the baseline is audio only", `"title":"`+pbTrackKeyA+`"`),
		play("a track of the local scheme", `"title":"`+pbTrackKeyC+`"`),
		play("unknown members ignored", film, `"Title":"x"`, `"quality":"best"`, `"device":null`),
		play("audioLanguage and subtitleLanguage are unknown members now: ignored, whatever they hold", film, `"audioLanguage":"fr-CA"`, `"subtitleLanguage":7`),
		play("subtitleTrack is an unknown member now: ignored, whatever it holds", film, `"subtitleTrack":"s007"`),
		play("container is an unknown member now: ignored, whatever it holds", film, `"container":"MP4"`),
		play("a key of a kind play takes, not offered: 404", `"title":"movie/tmdb/603"`),
		play("a title it offered this caller and no longer holds: 404 gone", `"title":"`+pbGoneKey+`"`),
		{Name: "order: a title no longer held with streams 0 is 409 (step 2 before step 3)", Text: pbObj(`"title":"` + pbGoneKey + `"`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		play("a title whose media can't be reached now: 503 unreachable", `"title":"`+pbUnreachKey+`"`),
		play("a title whose media can't be reached, a malformed audioTrack: 400 (step 4 before step 8)", `"title":"`+pbUnreachKey+`"`, `"audioTrack":"a01"`),
		{Name: "a title whose media can't be reached, streams all in use: 409 stream-limit-reached (step 5 before step 8)", Text: pbObj(`"title":"` + pbUnreachKey + `"`), InUse: pbUse(func(u *playbackUse) { u.Streams = 2 })},
		play("an episode by TMDB's episode ID, not offered: 404", `"title":"series/tmdb/1399/e63056"`),
		play("a local film, not offered: 404", `"title":"movie/local/q3Zp0Lw8"`),
		play("a series: 400", `"title":"series/tmdb/1399"`),
		play("a season: 400", `"title":"series/tmdb/1399/s1"`),
		play("an album: 400", `"title":"album/mb/0b000000-0000-4000-8000-000000000002"`),
		play("an artist: 400", `"title":"artist/local/Ar7"`),
		play("a key with a leading zero: 400", `"title":"series/tmdb/1399/s01/e1"`),
		play("a TMDB ID above 9,999,999,999: 400", `"title":"movie/tmdb/10000000000"`),
		play("an mb key in capitals: 400", `"title":"track/mb/0C000000-0000-4000-8000-000000000003"`),
		play("no title: 400", `"purpose":"play"`),
		play("a title that isn't a string: 400", `"title":949`),
		play("a null title: 400", `"title":null`),
		{Name: "a body that isn't an object: 400", Text: `["movie/tmdb/949"]`},
		{Name: "a member twice: not I-JSON, 400", Text: `{"title":"movie/tmdb/949","title":"movie/tmdb/603"}`},
		play("purpose play", film, `"purpose":"play"`),
		play("purpose in capitals: 400", film, `"purpose":"Play"`),
		play("an unknown purpose, a token: 400 (purpose is closed)", film, `"purpose":"stream"`),
		play("a purpose that isn't a string: 400", film, `"purpose":1`),
		play("an unknown delivery, a token: 409 delivery-refused", film, `"delivery":"direct"`),
		play("an unknown delivery with purpose download: 409 delivery-refused", film, `"purpose":"download"`, `"delivery":"dash"`),
		{Name: "an unknown delivery with streams all in use: 409 stream-limit-reached (step 5 before step 7)", Text: pbObj(film, `"delivery":"direct"`), InUse: pbUse(func(u *playbackUse) { u.Streams = 2 })},
		play("a delivery in capitals, not a token: 400", film, `"delivery":"FILE"`),
		play("a delivery of 33 characters, not a token: 400", film, `"delivery":"`+strings.Repeat("d", 33)+`"`),
		play("an empty delivery, not a token: 400", film, `"delivery":""`),
		play("a delivery that isn't a string: 400", film, `"delivery":["file"]`),
		play("play with delivery file", film, `"purpose":"play"`, `"delivery":"file"`),
		play("play with delivery remux", film, `"delivery":"remux"`, `"mediaType":"video/mp4"`),
		play("play with delivery transcode: every target left out takes the baseline's", film, `"delivery":"transcode"`),
		play("download without delivery: 400", film, `"purpose":"download"`),
		play("download with delivery file", film, `"purpose":"download"`, `"delivery":"file"`),
		play("download with delivery remux: 400", film, `"purpose":"download"`, `"delivery":"remux"`, `"mediaType":"video/mp2t"`),
		play("download with a transcode naming no size: 400", film, `"purpose":"download"`, `"delivery":"transcode"`, `"transcode":{"videoCodec":"h264"}`),
		play("download with a transcode naming maxHeight", film, `"purpose":"download"`, `"delivery":"transcode"`, `"transcode":{"maxHeight":720}`),
		play("audioRenditions true: a request, never refused", film, `"audioRenditions":true`),
		play("audioRenditions false", film, `"audioRenditions":false`),
		play("audioRenditions that isn't a boolean: 400", film, `"audioRenditions":"true"`),
		play("startPositionMs 0", film, `"startPositionMs":0`),
		play("startPositionMs at 100 days", film, `"startPositionMs":8640000000`),
		play("startPositionMs above 100 days: 400", film, `"startPositionMs":8640000001`),
		play("a negative startPositionMs: 400", film, `"startPositionMs":-1`),
		play("startPositionMs with a fraction: 400", film, `"startPositionMs":1.0`),
		play("startPositionMs as a string: 400", film, `"startPositionMs":"0"`),
		play("maxBitrateKbps 0: none, no cap", film, `"maxBitrateKbps":0`),
		play("maxBitrateKbps at 10,000,000", film, `"maxBitrateKbps":10000000`),
		play("maxBitrateKbps above 10,000,000: 400", film, `"maxBitrateKbps":10000001`),
		play("maxBitrateKbps below 1,000, kept as it is", film, `"maxBitrateKbps":500`),
		play("maxBitrateKbps not a whole 1,000, kept as it is", film, `"maxBitrateKbps":25999`),
		{Name: "the lowest non-zero cap wins: the carrier's", Text: pbObj(film, `"maxBitrateKbps":20000`), Limits: pbLim(func(l *playbackLimits) { l.BitrateKbps = 15000 })},
		play("audioTrack names a track of the copy: that track", film, `"audioTrack":"a3"`),
		play("audioTrack a0, not a track of the copy: as if absent, the default audio", film, `"audioTrack":"a0"`),
		play("audioTrack a999", film, `"audioTrack":"a999"`),
		play("audioTrack a1000: 400", film, `"audioTrack":"a1000"`),
		play("audioTrack with a leading zero: 400", film, `"audioTrack":"a01"`),
		play("audioTrack in capitals: 400", film, `"audioTrack":"A1"`),
		play("audioTrack naming a subtitle: 400", film, `"audioTrack":"s4"`),
		play("an empty audioTrack: 400", film, `"audioTrack":""`),
		play("audioTrack that isn't a string: 400", film, `"audioTrack":1`),
		play("order: a malformed audioTrack of a title not offered is 404 (step 3 before step 4)", `"title":"movie/tmdb/603"`, `"audioTrack":"a01"`),
		play("order: a malformed burnSubtitle of a title not offered is 404 (step 3 before step 4)", `"title":"movie/tmdb/603"`, `"delivery":"transcode"`, `"transcode":{"burnSubtitle":"s04"}`),
		{Name: "order: a malformed audioTrack with streams 0 is 409 (step 2 before step 4)", Text: pbObj(film, `"audioTrack":"a01"`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "order: a malformed burnSubtitle with streams 0 is 409 (step 2 before step 4)", Text: pbObj(film, `"delivery":"transcode"`, `"transcode":{"burnSubtitle":4}`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "order: a bad startPositionMs with streams 0 is 400 (step 1 first)", Text: pbObj(film, `"startPositionMs":-1`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "order: a delivery that isn't a token with streams 0 is 400 (step 1 first)", Text: pbObj(film, `"delivery":"File"`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "order: a malformed mediaType with streams 0 is 400 (step 1 first)", Text: pbObj(film, `"delivery":"remux"`, `"mediaType":"MP4"`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "order: an unknown delivery with streams 0 is 409 stream-limit-reached (step 2 before step 7)", Text: pbObj(film, `"delivery":"direct"`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "order: a title not offered with streams 0 is 409 (step 2 before step 3)", Text: pbObj(`"title":"movie/tmdb/603"`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "streams 0: 409 stream-limit-reached", Text: pbObj(film), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "streams all in use: 409 stream-limit-reached", Text: pbObj(film), InUse: pbUse(func(u *playbackUse) { u.Streams = 2 })},
		{Name: "one stream left", Text: pbObj(film), InUse: pbUse(func(u *playbackUse) { u.Streams = 1 })},
		{Name: "downloads all in use: play is not concerned", Text: pbObj(film), InUse: pbUse(func(u *playbackUse) { u.Downloads = 1 })},
		play("versionId names a copy: it plays", film, `"versionId":"Lw3pX9cJ"`),
		play("versionId names no copy: the first copy", film, `"versionId":"zzz"`),
		play("versionId of any form, naming no copy: the first copy", film, `"versionId":"../x"`),
		play("versionId that isn't a string: 400", film, `"versionId":7`),
		play("versionId and audioTrack named", film, `"versionId":"Uk4nR7vT"`, `"audioTrack":"a1"`, `"delivery":"remux"`, `"mediaType":"video/mp2t"`),
		play("a copy whose default audio isn't its first track", film, `"versionId":"Uk4nR7vT"`, `"delivery":"transcode"`),
		play("a copy with no track marked default: its first audio track", film, `"versionId":"Lw3pX9cJ"`),
		play("audioTrack not of the copy named: as if absent, the default audio", film, `"versionId":"Lw3pX9cJ"`, `"audioTrack":"a7"`),
		// The interval of progress the answer states (sections 2.3, 3, 5).
		{Name: "a source whose interval is 45 seconds: an idle limit of 90", Text: pbObj(film), Progress: 45},
		{Name: "a source whose interval is 120 seconds: an idle limit of 240", Text: pbObj(film), Progress: 120},
		{Name: "a source whose interval would be 30 seconds, out of 45 to 120: 60, an idle limit of 120", Text: pbObj(film), Progress: 30},
	}
}

// playbackReplaceCases are plays naming the playback they replace
// (sections 2.1, 2.2 step 8, 2.3, 5): the old
// one ends when the new one is answered 200, and the two count as one.
func playbackReplaceCases() []pbIn {
	film := `"title":"` + pbFilmKey + `"`
	rp := func(id string) string { return `"replaces":"` + id + `"` }
	// The caller's two streams are in use: the old play, transcoded, and
	// another, not; or a download.
	full := pbUse(func(u *playbackUse) {
		u.Streams, u.Transcodes, u.ServerTranscodesFree = 2, 1, 0
		u.Live = []playbackLive{{ID: pbOldPID, Purpose: "play", Transcode: true}, {ID: pbPID, Purpose: "play"}}
	})
	dl := pbUse(func(u *playbackUse) {
		u.Streams, u.Downloads, u.DownloadsToday = 2, 1, 3
		u.Live = []playbackLive{{ID: pbOldDL, Purpose: "download"}}
	})
	dayFull := pbUse(func(u *playbackUse) {
		u.Downloads, u.DownloadsToday = 1, 10
		u.Live = []playbackLive{{ID: pbOldDL, Purpose: "download"}}
	})
	bad := func(name, v string) pbIn { return pbIn{Name: name, Text: pbObj(film, `"replaces":`+v)} }
	return []pbIn{
		{Name: "replacing a live play, streams all in use: 200, the old one ends (one stream in the counts)", Text: pbObj(film, `"delivery":"file"`, rp(pbOldPID)), InUse: full},
		{Name: "replacing a transcoded play with a transcode, transcodes all in use: 200, its transcode taken over", Text: pbObj(film, `"delivery":"transcode"`, rp(pbOldPID)), InUse: full},
		{Name: "replacing a play that holds no transcode with a transcode, transcodes all in use: 503 server-busy, the old one stays", Text: pbObj(film, `"delivery":"transcode"`, rp(pbPID)), InUse: full},
		{Name: "replacing a play that holds no transcode with the file: 200", Text: pbObj(film, `"delivery":"file"`, rp(pbPID)), InUse: full},
		{Name: "replacing a live play with another copy and audio track: 200", Text: pbObj(film, `"versionId":"Lw3pX9cJ"`, `"audioTrack":"a2"`, rp(pbOldPID)), InUse: full},
		{Name: "a replaces naming no live playback of this caller: ignored, streams all in use, 409 stream-limit-reached", Text: pbObj(film, `"delivery":"file"`, rp("play_otherotherotherotherother")), InUse: full},
		{Name: "a replaces naming no live playback, streams free: ignored, 200", Text: pbObj(film, `"delivery":"file"`, rp("play_otherotherotherotherother"))},
		{Name: "a play replacing a live download, streams all in use: 409 stream-limit-reached (a download frees no stream)", Text: pbObj(film, `"delivery":"file"`, rp(pbOldDL)), InUse: dl},
		{Name: "a download replacing a live download, downloads all in use: 200", Text: pbObj(film, `"purpose":"download"`, `"delivery":"file"`, rp(pbOldDL)), InUse: dl},
		{Name: "a download replacing a live download, downloadsPerDay reached: 409 stream-limit-reached (the day's count stays)", Text: pbObj(film, `"purpose":"download"`, `"delivery":"file"`, rp(pbOldDL)), InUse: dayFull},
		{Name: "replacing a live play, streams 0: 409 stream-limit-reached (step 2)", Text: pbObj(film, rp(pbOldPID)), InUse: full, Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
		{Name: "replacing a live play with a title not offered: 404, the old one stays", Text: pbObj(`"title":"movie/tmdb/603"`, rp(pbOldPID)), InUse: full},
		{Name: "replacing a live play with a target not made: 409 target-refused, the old one stays", Text: pbObj(film, `"delivery":"transcode"`, `"transcode":{"videoCodec":"vvc"}`, rp(pbOldPID)), InUse: full},
		{Name: "a replaces of 64 characters naming none", Text: pbObj(film, rp(strings.Repeat("R", 64)))},
		bad("a replaces of 65 characters: 400", `"`+strings.Repeat("R", 65)+`"`),
		bad("a replaces with a dot: 400", `"play.1"`),
		bad("an empty replaces: 400", `""`),
		bad("a replaces that isn't a string: 400", `7`),
		bad("a null replaces: 400", `null`),
		{Name: "order: a malformed replaces with streams 0 is 400 (step 1 first)", Text: pbObj(film, `"replaces":"a b"`), Limits: pbLim(func(l *playbackLimits) { l.Streams = 0 })},
	}
}

func playbackDeliveryCases() []pbIn {
	film := `"title":"` + pbFilmKey + `"`
	theme := `"title":"` + pbThemeKey + `"`
	track := `"title":"` + pbTrackKeyA + `"`
	test := `"title":"` + pbTestKey + `"`
	parts := `"versionId":"Uk4nR7vT"`
	sdrCopy := `"versionId":"Lw3pX9cJ"`
	play := func(name string, members ...string) pbIn {
		return pbIn{Name: name, Text: pbObj(append([]string{film}, members...)...)}
	}
	of := func(name, title string, members ...string) pbIn {
		return pbIn{Name: name, Text: pbObj(append([]string{title}, members...)...)}
	}
	tc := func(name, targets string, extra ...string) pbIn {
		return play(name, append([]string{`"delivery":"transcode"`, `"transcode":` + targets}, extra...)...)
	}
	allUsed := pbUse(func(u *playbackUse) { u.Transcodes = 1; u.ServerTranscodesFree = 0 })
	return []pbIn{
		play("file of a copy of one file", `"delivery":"file"`),
		play("file of a copy of several parts: 409 delivery-refused", `"delivery":"file"`, parts),
		play("file of a copy of several parts, for a download: 409 delivery-refused", `"purpose":"download"`, `"delivery":"file"`, parts),
		play("remux of a copy of several parts", `"delivery":"remux"`, `"mediaType":"video/mp2t"`, `"audioTrack":"a1"`, parts),
		play("transcode of a copy of several parts", `"delivery":"transcode"`, parts),
		play("no delivery, a copy of several parts: the baseline", parts),
		play("file at a cap equal to the copy's overall rate (size × 8 / durationMs)", `"delivery":"file"`, `"maxBitrateKbps":8000`),
		play("file at a cap below the copy's overall rate: 409 delivery-refused", `"delivery":"file"`, `"maxBitrateKbps":7999`),
		play("a remux of 40,000 kbit/s with no cap: no ceiling of its own", `"delivery":"remux"`, `"mediaType":"video/mp4"`, parts),
		play("remux above the cap: 409 delivery-refused", `"delivery":"remux"`, `"mediaType":"video/mp4"`, parts, `"maxBitrateKbps":20000`),
		{Name: "file above the carrier's bitrateKbps: 409 delivery-refused", Text: pbObj(film, `"delivery":"file"`), Limits: pbLim(func(l *playbackLimits) { l.BitrateKbps = 5000 })},
		{Name: "the carrier's bitrateKbps is a cap: the lowest", Text: pbObj(film, `"maxBitrateKbps":20000`), Limits: pbLim(func(l *playbackLimits) { l.BitrateKbps = 9000 })},
		play("a transcode above the cap is not refused for bandwidth", `"delivery":"transcode"`, `"maxBitrateKbps":2000`),
		play("no delivery above the cap: the baseline", `"maxBitrateKbps":2000`),
		// Remux media types (section 2.7).
		play("remux without mediaType: 400", `"delivery":"remux"`),
		play("mediaType with delivery file: 400", `"delivery":"file"`, `"mediaType":"video/mp4"`),
		play("mediaType without delivery: 400", `"mediaType":"video/mp4"`),
		play("mediaType with an unknown delivery: 400", `"delivery":"dash"`, `"mediaType":"video/mp4"`),
		play("mediaType video/mp2t (MPEG-TS segments)", `"delivery":"remux"`, `"mediaType":"video/mp2t"`),
		play("mediaType video/mp4 (fragmented MP4 segments)", `"delivery":"remux"`, `"mediaType":"video/mp4"`),
		play("mediaType video/matroska, a media type: 409 target-refused", `"delivery":"remux"`, `"mediaType":"video/matroska"`),
		play("mediaType video/vnd.dlna.mpeg-tts, another subtype: 409 target-refused", `"delivery":"remux"`, `"mediaType":"video/vnd.dlna.mpeg-tts"`),
		play("mediaType audio/mp4 for a copy with video: 409 target-refused", `"delivery":"remux"`, `"mediaType":"audio/mp4"`),
		play("mediaType application/mp4: 409 target-refused", `"delivery":"remux"`, `"mediaType":"application/mp4"`),
		play("mediaType mpegts, the first version's token, no media type: 400", `"delivery":"remux"`, `"mediaType":"mpegts"`),
		play("mediaType in capitals: 400", `"delivery":"remux"`, `"mediaType":"video/MP4"`),
		play("mediaType with a parameter: 400", `"delivery":"remux"`, `"mediaType":"video/mp4; codecs=avc1"`),
		play("mediaType with two slashes: 400", `"delivery":"remux"`, `"mediaType":"video/mp4/x"`),
		play("mediaType whose subtype starts with a dot: 400", `"delivery":"remux"`, `"mediaType":"video/.mp4"`),
		play("mediaType of 128 characters: 400", `"delivery":"remux"`, `"mediaType":"video/`+strings.Repeat("x", 122)+`"`),
		play("an empty mediaType: 400", `"delivery":"remux"`, `"mediaType":""`),
		play("mediaType that isn't a string: 400", `"delivery":"remux"`, `"mediaType":["video/mp4"]`),
		play("mediaType video/mp2t of a copy whose audio is DTS: the segment format can't carry it, 409 target-refused", `"delivery":"remux"`, `"mediaType":"video/mp2t"`, parts),
		of("a theme song, remux to audio/mp4", theme, `"delivery":"remux"`, `"mediaType":"audio/mp4"`),
		of("a theme song, remux to audio/mp2t", theme, `"delivery":"remux"`, `"mediaType":"audio/mp2t"`),
		of("a theme song, remux to video/mp4: 409 target-refused", theme, `"delivery":"remux"`, `"mediaType":"video/mp4"`),
		of("a track of FLAC, remux to audio/mp4", track, `"delivery":"remux"`, `"mediaType":"audio/mp4"`),
		of("a track of FLAC, remux to audio/mp2t: 409 target-refused", track, `"delivery":"remux"`, `"mediaType":"audio/mp2t"`),
		// Transcode targets.
		tc("transcode, every target", `{"videoCodec":"hevc","maxHeight":2160,"maxBitrateKbps":30000,"audioCodec":"eac3","audioChannels":6,"range":"keep","burnSubtitle":"s5"}`),
		tc("transcode, no targets: each the baseline's (h264, the copy's height, aac, 2 channels, sdr)", `{}`),
		tc("transcode, only maxHeight: the others the baseline's", `{"maxHeight":720}`),
		tc("transcode, unknown members ignored", `{"maxHeight":720,"preset":"fast"}`),
		tc("transcode videoCodec av1, an encoder the source has", `{"videoCodec":"av1"}`),
		tc("transcode videoCodec vvc, a token it doesn't encode: 409 target-refused", `{"videoCodec":"vvc"}`),
		tc("transcode videoCodec h265, a token it doesn't know: 409 target-refused", `{"videoCodec":"h265"}`),
		tc("transcode videoCodec in capitals, not a token: 400", `{"videoCodec":"H264"}`),
		tc("transcode videoCodec of 33 characters, not a token: 400", `{"videoCodec":"`+strings.Repeat("h", 33)+`"}`),
		tc("transcode videoCodec that isn't a string: 400", `{"videoCodec":264}`),
		tc("transcode audioCodec opus", `{"audioCodec":"opus"}`),
		tc("transcode audioCodec flac, a token it doesn't encode: 409 target-refused", `{"audioCodec":"flac"}`),
		tc("transcode audioCodec in capitals, not a token: 400", `{"audioCodec":"AAC"}`),
		tc("transcode maxHeight 480", `{"maxHeight":480}`),
		tc("transcode maxHeight 4320", `{"maxHeight":4320}`),
		tc("transcode maxHeight not of the six: 400", `{"maxHeight":1000}`),
		tc("transcode maxHeight 0: 400", `{"maxHeight":0}`),
		tc("transcode maxBitrateKbps 1,000", `{"maxBitrateKbps":1000}`),
		tc("transcode maxBitrateKbps 10,000,000", `{"maxBitrateKbps":10000000}`),
		tc("transcode maxBitrateKbps below 1,000: 400", `{"maxBitrateKbps":999}`),
		tc("transcode maxBitrateKbps not a whole 1,000: 400", `{"maxBitrateKbps":1500}`),
		tc("transcode maxBitrateKbps above 10,000,000: 400", `{"maxBitrateKbps":10001000}`),
		tc("transcode maxBitrateKbps is a cap: the lowest wins", `{"maxBitrateKbps":4000}`, `"maxBitrateKbps":20000`),
		tc("transcode audioChannels 2", `{"audioChannels":2}`),
		tc("transcode audioChannels 8", `{"audioChannels":8}`),
		tc("transcode audioChannels not 2, 6 or 8: 400", `{"audioChannels":5}`),
		tc("transcode audioChannels as a string: 400", `{"audioChannels":"6"}`),
		tc("burnSubtitle a track of the copy", `{"burnSubtitle":"s4"}`),
		tc("burnSubtitle not a track of the copy: 409 target-refused", `{"burnSubtitle":"s9"}`),
		tc("burnSubtitle with a leading zero: 400", `{"burnSubtitle":"s04"}`),
		tc("burnSubtitle off: 400", `{"burnSubtitle":"off"}`),
		tc("burnSubtitle a number: 400", `{"burnSubtitle":4}`),
		tc("burnSubtitle null: 400", `{"burnSubtitle":null}`),
		tc("a transcode that isn't an object: 400", `"h264"`),
		play("a transcode object with delivery file: 400", `"delivery":"file"`, `"transcode":{}`),
		play("a transcode object without delivery: 400", `"transcode":{"maxHeight":720}`),
		// copy (section 2.7).
		tc("videoCodec copy: the picture unchanged, maxHeight and range not taken; the audio converted, a transcode", `{"videoCodec":"copy","maxHeight":720,"range":"sdr","audioCodec":"aac"}`),
		{Name: "videoCodec and audioCodec copy: nothing converted, no transcode taken", Text: pbObj(film, `"delivery":"transcode"`, `"transcode":{"videoCodec":"copy","audioCodec":"copy","audioChannels":2}`), InUse: allUsed},
		{Name: "videoCodec copy, the audio converted, the transcodes all used: 503 server-busy", Text: pbObj(film, `"delivery":"transcode"`, `"transcode":{"videoCodec":"copy"}`), InUse: allUsed},
		tc("audioCodec copy: the audio unchanged, audioChannels not taken", `{"audioCodec":"copy","audioChannels":6}`, `"audioTrack":"a1"`),
		tc("videoCodec copy with burnSubtitle: 409 target-refused", `{"videoCodec":"copy","burnSubtitle":"s4"}`),
		// video copy and the cap (section 2.7): a copied picture can't be brought within it.
		tc("videoCodec copy at a cap equal to the copy's overall rate: served", `{"videoCodec":"copy"}`, `"maxBitrateKbps":8000`),
		tc("videoCodec copy above the cap: 409 target-refused", `{"videoCodec":"copy"}`, `"maxBitrateKbps":7999`),
		tc("videoCodec copy above transcode.maxBitrateKbps: 409 target-refused", `{"videoCodec":"copy","audioCodec":"copy","maxBitrateKbps":4000}`),
		{Name: "videoCodec copy above the carrier's bitrateKbps: 409 target-refused", Text: pbObj(film, `"delivery":"transcode"`, `"transcode":{"videoCodec":"copy"}`), Limits: pbLim(func(l *playbackLimits) { l.BitrateKbps = 5000 })},
		of("videoCodec copy of a copy with durationMs 0 under a cap: its rate unknown, 409 target-refused", test, `"versionId":"Dur0"`, `"delivery":"transcode"`, `"transcode":{"videoCodec":"copy"}`, `"maxBitrateKbps":100000`),
		tc("audioCodec copy of a PCM track no segment format carries: 409 target-refused", `{"audioCodec":"copy"}`, parts, `"audioTrack":"a3"`),
		tc("audioCodec copy of a DTS track: mp4 segments carry it", `{"audioCodec":"copy"}`, parts, `"audioTrack":"a2"`),
		of("videoCodec copy of AV1 with Opus copied: mp4 segments carry both", `"title":"`+pbTestKey+`"`, `"versionId":"Av1"`, `"delivery":"transcode"`, `"transcode":{"videoCodec":"copy","audioCodec":"copy"}`),
		tc("videoCodec Copy in capitals: 400", `{"videoCodec":"Copy"}`),
		{Name: "a track, audioCodec copy: nothing converted, no transcode taken", Text: pbObj(track, `"delivery":"transcode"`, `"transcode":{"audioCodec":"copy"}`), InUse: allUsed},
		{Name: "a theme song, audioCodec copy: nothing converted, no transcode taken", Text: pbObj(theme, `"delivery":"transcode"`, `"transcode":{"videoCodec":"hevc","audioCodec":"copy"}`), InUse: allUsed},
		{Name: "a track, audioCodec aac with the transcodes all used: 503 server-busy", Text: pbObj(track, `"delivery":"transcode"`, `"transcode":{"audioCodec":"aac"}`), InUse: allUsed},
		// burnSubtitle on a track: ignored, nothing to burn it into (MSFP Media music section 5).
		of("a track, burnSubtitle: ignored, nothing to burn it into", track, `"delivery":"transcode"`, `"transcode":{"audioCodec":"aac","burnSubtitle":"s0"}`),
		of("a track, a malformed burnSubtitle: ignored", track, `"delivery":"transcode"`, `"transcode":{"burnSubtitle":"s01"}`),
		of("a track, a burnSubtitle that isn't a string: ignored", track, `"delivery":"transcode"`, `"transcode":{"burnSubtitle":4}`),
		// range (section 2.7).
		tc("range keep: the copy's transfer and primaries kept", `{"videoCodec":"hevc","range":"keep"}`),
		tc("range sdr: tone-mapped", `{"range":"sdr"}`),
		tc("range hdr10, a token not of its list: 409 target-refused", `{"range":"hdr10"}`),
		tc("range in capitals, not a token: 400", `{"range":"SDR"}`),
		tc("range that isn't a string: 400", `{"range":1}`),
		{Name: "range keep from a source that can't keep it: 409 target-refused", Text: pbObj(film, `"delivery":"transcode"`, `"transcode":{"range":"keep"}`), Ranges: []string{"sdr"}},
		{Name: "range sdr from a source that makes sdr only", Text: pbObj(film, `"delivery":"transcode"`, `"transcode":{"range":"sdr"}`), Ranges: []string{"sdr"}},
		tc("range with video copy: ignored, even one not of its list", `{"videoCodec":"copy","range":"hdr10"}`),
		of("a track, transcode with range keep: ignored for a copy with no video", track, `"delivery":"transcode"`, `"transcode":{"range":"keep","audioCodec":"opus"}`),
		// Limits and order.
		{Name: "transcode with the carrier's transcodes all used: 503 server-busy", Text: pbObj(film, `"delivery":"transcode"`), InUse: pbUse(func(u *playbackUse) { u.Transcodes = 1 })},
		{Name: "transcode with transcodes 0: 503 server-busy", Text: pbObj(film, `"delivery":"transcode"`), Limits: pbLim(func(l *playbackLimits) { l.Transcodes = 0 })},
		{Name: "transcode with the server's budget used: 503 server-busy", Text: pbObj(film, `"delivery":"transcode"`), InUse: pbUse(func(u *playbackUse) { u.ServerTranscodesFree = 0 })},
		{Name: "a codec it doesn't encode with the transcodes all used: 409 target-refused (step 7 before step 8)", Text: pbObj(film, `"delivery":"transcode"`, `"transcode":{"videoCodec":"vvc"}`), InUse: pbUse(func(u *playbackUse) { u.Transcodes = 1 })},
		{Name: "remux with the transcodes all used: no transcode needed", Text: pbObj(film, `"delivery":"remux"`, `"mediaType":"video/mp2t"`), InUse: allUsed},
		{Name: "file with the transcodes all used: no transcode needed", Text: pbObj(film, `"delivery":"file"`), InUse: allUsed},
		{Name: "streams all in use before delivery: 409 stream-limit-reached", Text: pbObj(film, `"delivery":"file"`, parts), InUse: pbUse(func(u *playbackUse) { u.Streams = 2 })},
		{Name: "a media type it doesn't make with streams all in use: 409 stream-limit-reached (step 5 before step 7)", Text: pbObj(film, `"delivery":"remux"`, `"mediaType":"video/matroska"`), InUse: pbUse(func(u *playbackUse) { u.Streams = 2 })},
		of("a track, file", track, `"delivery":"file"`),
		of("a track, transcode: video targets ignored for a copy with no video, an unknown one too", track, `"delivery":"transcode"`, `"transcode":{"videoCodec":"vvc","maxHeight":720,"audioCodec":"aac"}`),
		of("a track, transcode with no targets: aac, 2 channels", track, `"delivery":"transcode"`),
		of("a theme song, transcode: video targets ignored", theme, `"delivery":"transcode"`, `"transcode":{"videoCodec":"hevc","audioCodec":"opus"}`),
		play("a copy within the baseline, transcode named: still a transcode", `"delivery":"transcode"`, sdrCopy),
		// A copy with no audio track (video section 3.2).
		of("no audio track, remux to video/mp2t: its video alone carried", test, `"versionId":"Mute"`, `"delivery":"remux"`, `"mediaType":"video/mp2t"`),
		of("no audio track, remux to video/mp4", test, `"versionId":"Mute"`, `"delivery":"remux"`, `"mediaType":"video/mp4"`),
		of("no audio track, file", test, `"versionId":"Mute"`, `"delivery":"file"`),
		{Name: "no audio track, transcode with videoCodec copy: nothing converted, no transcode taken", Text: pbObj(test, `"versionId":"Mute"`, `"delivery":"transcode"`, `"transcode":{"videoCodec":"copy"}`), InUse: allUsed},
		of("no audio track, transcode: audio targets ignored, an unknown one too", test, `"versionId":"Mute"`, `"delivery":"transcode"`, `"transcode":{"audioCodec":"vorbis","audioChannels":6}`),
		// A durationMs of 0: an unknown duration, an unknown rate.
		of("durationMs 0, file with no cap: served", test, `"versionId":"Dur0"`, `"delivery":"file"`),
		of("durationMs 0, file under a cap: its rate unknown, 409 delivery-refused", test, `"versionId":"Dur0"`, `"delivery":"file"`, `"maxBitrateKbps":100000`),
		of("durationMs 0, remux under a cap: its rate unknown, 409 delivery-refused", test, `"versionId":"Dur0"`, `"delivery":"remux"`, `"mediaType":"video/mp2t"`, `"maxBitrateKbps":100000`),
		of("durationMs 0, a download as file: no bitrate cap, served", test, `"versionId":"Dur0"`, `"purpose":"download"`, `"delivery":"file"`),
	}
}

// playbackBaselineCases are plays without delivery: what the baseline
// leaves unchanged, and what it converts (section 2.7).
func playbackBaselineCases() []pbIn {
	of := func(name, title, versionID string, extra ...string) pbIn {
		m := []string{`"title":"` + title + `"`}
		if versionID != "" {
			m = append(m, `"versionId":"`+versionID+`"`)
		}
		return pbIn{Name: name, Text: pbObj(append(m, extra...)...)}
	}
	allUsed := pbUse(func(u *playbackUse) { u.Transcodes = 1; u.ServerTranscodesFree = 0 })
	within := of("H.264 High 4.0, 8-bit, SDR in BT.709, AAC-LC stereo at 48 kHz: left unchanged, a remux", pbFilmKey, "Lw3pX9cJ")
	within.InUse = allUsed
	within.Name += ", no transcode taken"
	music := of("a track of AAC-LC stereo at 44.1 kHz: left unchanged, no transcode taken", pbTrackKeyC, "")
	music.InUse = allUsed
	busy := of("HEVC with the transcodes all used: 503 server-busy", pbFilmKey, "")
	busy.InUse = allUsed
	mute := of("no audio track, H.264 within: the video left unchanged, a remux, no transcode taken", pbTestKey, "Mute")
	mute.InUse = allUsed
	return []pbIn{
		within,
		of("HEVC in PQ, E-AC-3 5.1: both converted, a transcode", pbFilmKey, ""),
		busy,
		of("its audio track a2, HE-AAC: the audio converted", pbFilmKey, "Lw3pX9cJ", `"audioTrack":"a2"`),
		of("its audio track a3, AAC-LC in 5.1: the audio converted", pbFilmKey, "Lw3pX9cJ", `"audioTrack":"a3"`),
		of("level 4.1: within", pbTestKey, "L41"),
		of("level 4.2: the picture converted", pbTestKey, "L42"),
		of("Main profile, level 3.1: within", pbTestKey, "Main"),
		of("avc3, High 4.0: within", pbTestKey, "Avc3"),
		of("High 10: the picture converted", pbTestKey, "Hi10"),
		of("interlaced: the picture converted", pbTestKey, "Intl"),
		of("no colour: not known to be BT.709, the picture converted", pbTestKey, "NoCol"),
		of("no matrix: not known to be BT.709, the picture converted", pbTestKey, "P709"),
		of("no codecs: not known to be within, the picture converted", pbTestKey, "NoCodecs"),
		of("AAC at 96 kHz: the audio converted", pbTestKey, "Hz96"),
		of("AAC-LC mono at 44.1 kHz: within", pbTestKey, "Mono"),
		of("AC-3 stereo: the audio converted", pbTestKey, "Ac3"),
		of("AV1 and Opus: both converted", pbTestKey, "Av1"),
		of("an extra with no video, a theme song of AAC-LC: audio only, left unchanged", pbThemeKey, ""),
		music,
		of("within the baseline, at a cap equal to its overall rate (3,000 kbit/s): left unchanged, a remux", pbFilmKey, "Lw3pX9cJ", `"maxBitrateKbps":3000`),
		of("within the baseline, above the cap (3,000 kbit/s, a cap of 2,999): the cap wins, the picture converted, the audio left unchanged", pbFilmKey, "Lw3pX9cJ", `"maxBitrateKbps":2999`),
		of("a theme song of AAC-LC above the cap (256 kbit/s, a cap of 128): no video, the audio converted", pbThemeKey, "", `"maxBitrateKbps":128`),
		of("a track of FLAC: converted to AAC, audio only", pbTrackKeyA, ""),
		mute,
		of("no audio track, above the cap (5,000 kbit/s, a cap of 4,999): the picture converted", pbTestKey, "Mute", `"maxBitrateKbps":4999`),
		of("no bitDepth: not known to be 8-bit, the picture converted", pbTestKey, "NoDepth"),
		of("no channels: not known to be within, the audio converted", pbTestKey, "NoCh"),
		of("no sampleRate: not known to be within, the audio converted", pbTestKey, "NoHz"),
		of("durationMs 0 with no cap: within, left unchanged", pbTestKey, "Dur0"),
		of("durationMs 0 under a cap: its rate unknown, never within the cap, the picture converted", pbTestKey, "Dur0", `"maxBitrateKbps":100000`),
	}
}

func playbackQueueEntryCases() []playbackQueueCase {
	req := func(members ...string) string {
		return pbObj(append([]string{`"title":"` + pbTrackKeyA + `"`, `"queue":[{"title":"` + pbTrackKeyB + `"},{"title":"` + pbTrackKeyC + `"}]`}, members...)...)
	}
	entry := func(members ...string) string {
		return pbObj(append([]string{`"title":"` + pbTrackKeyB + `"`}, members...)...)
	}
	opus := req(`"delivery":"transcode"`, `"transcode":{"audioCodec":"opus"}`)
	list := []struct{ name, request, entry string }{
		{"an entry with its title alone: the request's delivery, its first copy", opus, entry()},
		{"an entry naming its copy", opus, entry(`"versionId":"Tb2"`)},
		{"an entry naming no copy of its own: its first", opus, entry(`"versionId":"Zz9"`)},
		{"an entry's versionId of any form, naming no copy: its first", opus, entry(`"versionId":"../x"`)},
		{"an entry's versionId of 65 characters: its first", opus, entry(`"versionId":"` + strings.Repeat("v", 65) + `"`)},
		{"an entry with its own delivery file", opus, entry(`"delivery":"file"`)},
		{"an entry with its own remux to audio/mp4", opus, entry(`"versionId":"Tb2"`, `"delivery":"remux"`, `"mediaType":"audio/mp4"`)},
		{"an entry with its own transcode and targets", req(`"delivery":"file"`), entry(`"delivery":"transcode"`, `"transcode":{"audioCodec":"aac","audioChannels":2}`)},
		{"an entry with its own delivery takes none of the request's targets", opus, entry(`"delivery":"transcode"`)},
		{"an entry with its own delivery: the request's mediaType isn't taken", req(`"delivery":"remux"`, `"mediaType":"audio/mp4"`), entry(`"delivery":"transcode"`)},
		{"an entry without delivery, the request's remux: its mediaType too", req(`"delivery":"remux"`, `"mediaType":"audio/mp4"`), entry()},
		{"an entry without delivery, the request without: the baseline", req(), entry()},
		{"an entry's remux without mediaType: 400", opus, entry(`"delivery":"remux"`)},
		{"an entry's mediaType without its own delivery: 400 (the request's transcode taken)", opus, entry(`"mediaType":"audio/mp4"`)},
		{"an entry's unknown delivery: 409 delivery-refused", opus, entry(`"delivery":"dash"`)},
		{"an entry's remux to audio/mp2t of Opus: 409 target-refused", opus, entry(`"versionId":"Tb2"`, `"delivery":"remux"`, `"mediaType":"audio/mp2t"`)},
		{"an entry's versionId that isn't a string: 400", opus, entry(`"versionId":2`)},
		{"an entry's delivery that isn't a token: 400", opus, entry(`"delivery":"File"`)},
		{"an entry's audioTrack, not an entry member: ignored", opus, entry(`"audioTrack":"a01"`)},
		{"an entry without title: 400", opus, `{"versionId":"Tb2"}`},
		{"an entry that isn't an object: 400", opus, `"` + pbTrackKeyB + `"`},
		{"an entry of the request's purpose, a download: file", req(`"purpose":"download"`, `"delivery":"file"`), entry()},
		{"an entry whose own delivery its purpose doesn't allow: 400", req(`"purpose":"download"`, `"delivery":"file"`), entry(`"delivery":"remux"`, `"mediaType":"audio/mp4"`)},
	}
	ctx := playbackContextOf()
	var out []playbackQueueCase
	for _, c := range list {
		got, err := playbackQueueEntry(ctx, ctx.Limits, ctx.InUse, []byte(c.request), []byte(c.entry))
		ok, r := reason(err)
		st, typ := playbackStatus(err)
		out = append(out, playbackQueueCase{Name: c.name, Request: c.request, Entry: c.entry, Valid: ok, Status: st, Type: typ, Output: string(got), Reason: r})
	}
	return out
}

func playbackDownloadCases() []pbIn {
	film := `"title":"` + pbFilmKey + `"`
	dl := func(members ...string) string {
		return pbObj(append([]string{film, `"purpose":"download"`}, members...)...)
	}
	file := dl(`"delivery":"file"`)
	ended := func(playedAt int64) *playbackState {
		return &playbackState{State: "ended", Purpose: "download", Title: pbFilmKey, PlayedAt: playedAt}
	}
	at := func(t int64, extra ...string) string {
		return pbObj(append([]string{`"id":"` + pbPID + `"`, `"positionMs":1800000`, `"at":` + strconv.FormatInt(t, 10)}, extra...)...)
	}
	noAt := pbObj(`"id":"`+pbPID+`"`, `"positionMs":1800000`)
	return []pbIn{
		{Name: "file: speed cap downloadKbps, 24-hour ticket, no idle rule", Text: file},
		{Name: "startPositionMs ignored: served from the beginning", Text: dl(`"delivery":"file"`, `"startPositionMs":600000`)},
		{Name: "transcode to maxHeight: the source's budget, not the carrier's transcodes", Text: dl(`"delivery":"transcode"`, `"transcode":{"maxHeight":720}`)},
		{Name: "transcode to maxBitrateKbps", Text: dl(`"delivery":"transcode"`, `"transcode":{"maxBitrateKbps":4000}`)},
		{Name: "transcode to both, with other targets", Text: dl(`"delivery":"transcode"`, `"transcode":{"maxHeight":1080,"maxBitrateKbps":6000,"audioCodec":"aac","audioChannels":2}`)},
		{Name: "transcode without a size: 400", Text: dl(`"delivery":"transcode"`, `"transcode":{}`)},
		{Name: "transcode without a transcode object: 400", Text: dl(`"delivery":"transcode"`)},
		{Name: "transcode naming only an audio target: 400", Text: dl(`"delivery":"transcode"`, `"transcode":{"audioCodec":"aac"}`)},
		{Name: "no delivery: 400", Text: dl()},
		{Name: "remux: 400", Text: dl(`"delivery":"remux"`, `"mediaType":"video/mp4"`)},
		{Name: "a copy of several parts as file: 409 delivery-refused", Text: dl(`"delivery":"file"`, `"versionId":"Uk4nR7vT"`)},
		{Name: "a copy of several parts, transcoded", Text: dl(`"delivery":"transcode"`, `"versionId":"Uk4nR7vT"`, `"transcode":{"maxHeight":1080}`)},
		{Name: "no bitrate cap of play: a file above maxBitrateKbps", Text: dl(`"delivery":"file"`, `"maxBitrateKbps":1000`)},
		{Name: "downloads 0: 409 stream-limit-reached", Text: file, Limits: pbLim(func(l *playbackLimits) { l.Downloads = 0 })},
		{Name: "downloads 0, bad audioTrack: 409 (step 2 before step 4)", Text: dl(`"delivery":"file"`, `"audioTrack":"a01"`), Limits: pbLim(func(l *playbackLimits) { l.Downloads = 0 })},
		{Name: "downloads all in use: 409 stream-limit-reached", Text: file, InUse: pbUse(func(u *playbackUse) { u.Downloads = 1 })},
		{Name: "downloadsPerDay reached: 409 stream-limit-reached", Text: file, InUse: pbUse(func(u *playbackUse) { u.DownloadsToday = 10 })},
		{Name: "one download left today", Text: file, InUse: pbUse(func(u *playbackUse) { u.DownloadsToday = 9 })},
		{Name: "downloadsPerDay 0: no daily cap besides downloads", Text: file, Limits: pbLim(func(l *playbackLimits) { l.DownloadsPerDay = 0 }), InUse: pbUse(func(u *playbackUse) { u.DownloadsToday = 500 })},
		{Name: "downloadKbps 0: no speed cap", Text: file, Limits: pbLim(func(l *playbackLimits) { l.DownloadKbps = 0 })},
		{Name: "streams all in use: a download doesn't count against streams", Text: file, InUse: pbUse(func(u *playbackUse) { u.Streams = 2 })},
		{Name: "streams 0: a download doesn't count against streams", Text: file, Limits: pbLim(func(l *playbackLimits) { l.Streams = 0; l.Transcodes = 0 })},
		{Name: "transcode with the carrier's transcodes all used: not concerned", Text: dl(`"delivery":"transcode"`, `"transcode":{"maxHeight":720}`), InUse: pbUse(func(u *playbackUse) { u.Transcodes = 1 })},
		{Name: "transcode with the server's budget used: 503 server-busy", Text: dl(`"delivery":"transcode"`, `"transcode":{"maxHeight":720}`), InUse: pbUse(func(u *playbackUse) { u.ServerTranscodesFree = 0 })},
		{Name: "late progress with at, 10 days after the play: recorded, stays ended", Call: "progress", Playback: ended(pbNow - 10*86400), Text: at(pbNow - 9*86400)},
		{Name: "late stop with at: recorded, stays ended", Call: "stop", Playback: ended(pbNow - 10*86400), Text: at(pbNow - 86400)},
		{Name: "late progress without at: 410 playback-stopped", Call: "progress", Playback: ended(pbNow - 10*86400), Text: noAt},
		{Name: "late stop without at: 200, nothing changes", Call: "stop", Playback: ended(pbNow - 10*86400), Text: noAt},
		{Name: "late progress exactly 30 days after the play: recorded", Call: "progress", Playback: ended(pbNow - 30*86400), Text: at(pbNow - 29*86400)},
		{Name: "late progress 30 days and 1 second after the play: 410 playback-stopped", Call: "progress", Playback: ended(pbNow - 30*86400 - 1), Text: at(pbNow - 29*86400)},
		{Name: "late stop 30 days and 1 second after the play: 200, nothing changes", Call: "stop", Playback: ended(pbNow - 30*86400 - 1), Text: at(pbNow - 29*86400)},
		{Name: "late progress older than a report already had: ignored", Call: "progress", Playback: &playbackState{State: "ended", Purpose: "download", Title: pbFilmKey, PlayedAt: pbNow - 10*86400, LastAt: pbNow - 5*86400}, Text: at(pbNow - 6*86400)},
		{Name: "late progress with an at out of bounds: 400", Call: "progress", Playback: ended(pbNow - 10*86400), Text: at(pbNow - 30*86400 - 1)},
		{Name: "progress of a live download, with at", Call: "progress", Playback: &playbackState{State: "active", Purpose: "download", Title: pbFilmKey, PlayedAt: pbNow - 3600}, Text: at(pbNow - 600)},
		{Name: "stop of a live download: frees it", Call: "stop", Playback: &playbackState{State: "active", Purpose: "download", Title: pbFilmKey, PlayedAt: pbNow - 3600}, Text: noAt},
		{Name: "a late report of a play (not a download): 410 playback-stopped", Call: "progress", Playback: &playbackState{State: "ended", Purpose: "play", Title: pbFilmKey, PlayedAt: pbNow - 86400}, Text: at(pbNow - 3600)},
	}
}

func playbackReportCases() []pbIn {
	idm := `"id":"` + pbPID + `"`
	active := &playbackState{State: "active", Purpose: "play", Title: pbFilmKey, PlayedAt: pbNow - 3600, LastAt: pbNow - 60}
	fresh := &playbackState{State: "active", Purpose: "play", Title: pbFilmKey, PlayedAt: pbNow - 40*86400}
	started := &playbackState{State: "started", Purpose: "play", Title: pbFilmKey, PlayedAt: pbNow - 10}
	ended := &playbackState{State: "ended", Purpose: "play", Title: pbFilmKey, PlayedAt: pbNow - 3600}
	unknown := &playbackState{State: "unknown"}
	queued := &playbackState{State: "active", Purpose: "play", Title: pbTrackKeyA, Queue: []string{pbTrackKeyB, pbTrackKeyC}, PlayedAt: pbNow - 300}
	p := func(name string, pb *playbackState, members ...string) pbIn {
		return pbIn{Name: name, Call: "progress", Playback: pb, Text: pbObj(members...)}
	}
	s := func(name string, pb *playbackState, members ...string) pbIn {
		return pbIn{Name: name, Call: "stop", Playback: pb, Text: pbObj(members...)}
	}
	t := func(v int64) string { return `"at":` + strconv.FormatInt(v, 10) }
	return []pbIn{
		p("progress: the position, at absent means now", active, idm, `"positionMs":600000`),
		p("paused true: the viewer has paused, recorded", active, idm, `"positionMs":600000`, `"paused":true`),
		p("paused false: playing", active, idm, `"positionMs":600000`, `"paused":false`),
		p("paused as a string: 400", active, idm, `"paused":"yes"`),
		p("an empty title of an unknown playback: 400 (a malformed body, before the state)", unknown, idm, `"title":""`),
		p("an empty title of an ended playback: 400", ended, idm, `"title":""`),
		s("stop with an empty title of an unknown playback: 400", unknown, idm, `"title":""`),
		p("paused as a number: 400", active, idm, `"paused":1`),
		p("paused null: 400", active, idm, `"paused":null`),
		p("paused true of an ended playback: 410 playback-stopped", ended, idm, `"paused":true`),
		p("a malformed paused of an unknown playback: 400 first", unknown, idm, `"paused":"yes"`),
		p("progress of a started playback: it becomes active", started, idm, `"positionMs":0`),
		p("progress with the id alone", active, idm),
		p("at 30 days before now", fresh, idm, `"positionMs":1000`, t(pbNow-30*86400)),
		p("at 30 days and 1 second before now: 400", active, idm, t(pbNow-30*86400-1)),
		p("at 5 minutes after now", fresh, idm, t(pbNow+300)),
		p("at 5 minutes and 1 second after now: 400", active, idm, t(pbNow+301)),
		p("at older than the report it has: ignored", active, idm, `"positionMs":1000`, t(pbNow-61)),
		p("at equal to the report it has: recorded", active, idm, `"positionMs":1000`, t(pbNow-60)),
		p("at as a string: 400", active, idm, `"at":"1795132800"`),
		p("at with a fraction: 400", active, idm, `"at":1795132800.5`),
		p("at in milliseconds: out of bounds, 400", active, idm, t(pbNow*1000)),
		p("at null: 400", active, idm, `"at":null`),
		p("positionMs at 100 days", active, idm, `"positionMs":8640000000`),
		p("positionMs above 100 days: 400", active, idm, `"positionMs":8640000001`),
		p("a negative positionMs: 400", active, idm, `"positionMs":-1`),
		p("no id: 400", active, `"positionMs":0`),
		p("an id of capitals and digits, the opaque form", active, `"id":"Pb7Q-x_9"`),
		p("an id of 64 characters", active, `"id":"`+strings.Repeat("P", 64)+`"`),
		p("an id of 65 characters: 400", active, `"id":"`+strings.Repeat("P", 65)+`"`),
		p("an empty id: 400", active, `"id":""`),
		p("an id with a dot: 400", active, `"id":"play.1"`),
		p("an id that isn't a string: 400", active, `"id":7`),
		{Name: "a body that isn't an object: 400", Call: "progress", Playback: active, Text: `"` + pbPID + `"`},
		p("progress of an ended playback: 410 playback-stopped", ended, idm, `"positionMs":0`),
		p("progress of an ended playback, with at: 410 (not a download)", ended, idm, t(pbNow-60)),
		p("progress of another caller's or an unknown playback: 410 playback-stopped", unknown, idm),
		p("a malformed progress of an unknown playback: 400 first", unknown, idm, `"positionMs":-1`),
		p("unknown members ignored", active, idm, `"positionMs":5000`, `"volume":0.5`),
		p("music: title of the queue's entry playing", queued, idm, `"title":"`+pbTrackKeyB+`"`, `"positionMs":12000`),
		p("music: title of the request", queued, idm, `"title":"`+pbTrackKeyA+`"`, `"positionMs":12000`),
		p("music: no title, the request's", queued, idm, `"positionMs":12000`),
		p("music: a title neither the request's nor of the queue: 400", queued, idm, `"title":"track/local/Other1"`),
		p("music: a title that isn't a string: 400", queued, idm, `"title":7`),
		p("music: an empty title, neither the request's nor of the queue: 400", queued, idm, `"title":""`),
		p("a film with its own title", active, idm, `"title":"`+pbFilmKey+`"`),
		p("a film with another title: 400", active, idm, `"title":"movie/tmdb/603"`),
		s("stop: position recorded, the playback ends", active, idm, `"positionMs":600000`),
		s("stop of a started playback", started, idm),
		s("stop with at 30 days before now", fresh, idm, t(pbNow-30*86400)),
		s("stop with at out of bounds: 400", active, idm, t(pbNow+301)),
		s("stop with a positionMs above 100 days: 400", active, idm, `"positionMs":8640000001`),
		s("stop with at older than the report it has: ends, position kept", active, idm, `"positionMs":1`, t(pbNow-61)),
		s("a second stop: 200, nothing changes", ended, idm),
		s("stop of another caller's or an unknown playback: 200, nothing changes", unknown, idm),
		s("stop without id: 400", active, `"positionMs":0`),
		s("stop with paused, a member of progress only: unknown, ignored", active, idm, `"paused":true`),
		s("stop with paused null, a member of progress only: unknown, ignored", active, idm, `"paused":null`),
		s("music: stop with the title of the queue's last entry", queued, idm, `"title":"`+pbTrackKeyC+`"`, `"positionMs":30000`),
		s("music: stop with the request's title", queued, idm, `"title":"`+pbTrackKeyA+`"`, `"positionMs":30000`),
		s("music: stop without title, the request's", queued, idm, `"positionMs":30000`),
		s("music: stop with a title neither the request's nor of the queue: 400", queued, idm, `"title":"track/local/Other1"`),
		s("music: stop with a title that isn't a string: 400", queued, idm, `"title":null`),
		s("stop of a film with another title: 400", active, idm, `"title":"movie/tmdb/603"`),
	}
}

func playbackAnswerCases() []playbackAnswerCase {
	id := `"id":"` + pbPID + `"`
	tk := `"ticket":"Tk3vQ9xY_-a"`
	hls := `"protocol":"hls"`
	file := `"protocol":"file"`
	etag := `"etag":"9c1e4f70"`
	pos := `"positionMs":0`
	ver := `"versionId":"Hd8kQ2mZ"`
	video := playbackAsked{Part: "video", CatalogEtag: "9c1e4f70", CatalogSubtitles: []string{"s4", "s5", "s6", "s7"}}
	with := func(f func(*playbackAsked)) playbackAsked {
		a := video
		f(&a)
		return a
	}
	delivery := func(d string) playbackAsked { return with(func(a *playbackAsked) { a.Delivery = d }) }
	music := playbackAsked{Part: "music", CatalogEtag: "9c1e4f70"}
	// The catalog's formats for its tracks: section 5.4's table applies.
	formats := with(func(a *playbackAsked) {
		a.CatalogFormats = map[string]string{"s4": "subrip", "s5": "ass", "s6": "hdmv_pgs_subtitle"}
	})
	var many []string
	var entries []string
	for i := 0; i < 70; i++ {
		many = append(many, "s"+strconv.Itoa(i))
		entries = append(entries, `{"id":"s`+strconv.Itoa(i)+`","form":"text"}`)
	}
	seventy := with(func(a *playbackAsked) { a.CatalogSubtitles = many })
	// ans is an answer of the given members, the others the defaults.
	ans := func(method, protocol string, extra ...string) string {
		return pbObj(append([]string{id, tk, protocol, `"method":"` + method + `"`, etag, pos, ver}, extra...)...)
	}
	tr := func(extra ...string) string { return ans("transcode", hls, extra...) }
	without := func(drop string) string {
		var m []string
		for _, x := range []string{id, tk, hls, `"method":"transcode"`, etag, pos, ver} {
			if !strings.HasPrefix(x, `"`+drop+`"`) {
				m = append(m, x)
			}
		}
		return pbObj(m...)
	}
	ticket := func(t string) string {
		return pbObj(id, `"ticket":`+t, hls, `"method":"transcode"`, etag, pos, ver)
	}
	long := strings.Repeat("A", 64)
	type in struct {
		name  string
		asked playbackAsked
		text  string
	}
	list := []in{
		{"every member of playback and video, cleaned; the URLs built from the ticket", video, tr(`"audioTrack":"a1"`, `"audioRenditions":true`, `"maxBitrateKbps":20000`,
			`"subtitles":[{"id":"s4","form":"text","ass":true},{"id":"s5","form":"text"},{"id":"s6","form":"picture"}]`, `"fontCount":3`)},
		{"the required members alone: the stream's URL only", video, tr()},
		{"members dropped by proposal 17 are unknown: ignored", video, tr(`"stream":{"url":"https://b.example.org/x/master.m3u8","protocol":"hls","mimeType":"application/vnd.apple.mpegurl"}`, `"durationMs":8160000`,
			`"audioTracks":[{"id":"a1"}]`, `"subtitleTracks":[{"id":"s4"}]`, `"subtitleTrack":"s4"`, `"forcedTracks":["s5"]`, `"burnedTrack":"s4"`, `"fonts":["https://b.example.org/f"]`, `"trickplay":{"columns":10}`)},
		{"versions and info, dropped members, are unknown: ignored", video, tr(`"versions":[{"id":"Hd8kQ2mZ","name":"1080p"}]`, `"info":{"reasons":["codec"]}`)},
		{"a stream URL instead of a ticket: refused, no ticket", video, without("ticket")[:len(without("ticket"))-1] + `,"stream":{"url":"` + pbRoot + `Tk3vQ9xY/master.m3u8","protocol":"hls"}}`},
		{"a ticket of 64 characters", video, ticket(`"` + long + `"`)},
		{"a ticket of 65 characters: refused", video, ticket(`"` + long + `A"`)},
		{"a ticket with a dot: refused", video, ticket(`"Tk3.vQ9"`)},
		{"a ticket with a slash: refused", video, ticket(`"Tk3/vQ9"`)},
		{"a ticket with a percent: refused", video, ticket(`"Tk3%2F"`)},
		{"an empty ticket: refused", video, ticket(`""`)},
		{"a ticket that isn't a string: refused", video, ticket(`7`)},
		{"no protocol: refused", video, without("protocol")},
		{"protocol dash: refused", video, ans("transcode", `"protocol":"dash"`)},
		{"protocol in capitals: refused", video, ans("transcode", `"protocol":"HLS"`)},
		{"delivery file: method direct, the file", delivery("file"), ans("direct", file)},
		{"delivery remux: method remux, HLS", delivery("remux"), ans("remux", hls)},
		{"no delivery: direct as HLS", video, ans("direct", hls)},
		{"no delivery: the file is refused, the baseline is HLS", video, ans("direct", file)},
		{"no delivery: remux as HLS", video, ans("remux", hls)},
		{"delivery file, method remux: refused", delivery("file"), ans("remux", hls)},
		{"delivery file, method direct as HLS: refused", delivery("file"), ans("direct", hls)},
		{"delivery remux served as the file: refused", delivery("remux"), ans("remux", file)},
		{"delivery file, the file, method remux: refused", delivery("file"), ans("remux", file)},
		{"delivery remux, HLS, method transcode: refused", delivery("remux"), ans("transcode", hls)},
		{"delivery transcode, method direct: refused", delivery("transcode"), ans("direct", file)},
		{"method in capitals: refused", video, ans("Direct", hls)},
		{"an unknown method, copy among them: refused", video, ans("copy", hls)},
		{"no method: refused", video, without("method")},
		{"an id in capitals and digits, the opaque form", video, pbObj(`"id":"Pb7Q-x_9"`, tk, hls, `"method":"transcode"`, etag, pos, ver)},
		{"an id of 64 characters", video, pbObj(`"id":"`+long+`"`, tk, hls, `"method":"transcode"`, etag, pos, ver)},
		{"an id of 65 characters: refused", video, pbObj(`"id":"`+long+`A"`, tk, hls, `"method":"transcode"`, etag, pos, ver)},
		{"an id with a dot: refused", video, pbObj(`"id":"play.1"`, tk, hls, `"method":"transcode"`, etag, pos, ver)},
		{"no id: refused", video, without("id")},
		{"no etag: refused", video, without("etag")},
		{"an empty etag: refused", video, pbObj(id, tk, hls, `"method":"transcode"`, `"etag":""`, pos, ver)},
		{"an etag of 65 characters: refused", video, pbObj(id, tk, hls, `"method":"transcode"`, `"etag":"`+strings.Repeat("e", 65)+`"`, pos, ver)},
		{"an etag in quotes, as in a header: refused", video, pbObj(id, tk, hls, `"method":"transcode"`, `"etag":"\"9c1e4f70\""`, pos, ver)},
		{"another etag than the catalog's: kept, the answer wins, the title read again", video, pbObj(id, tk, hls, `"method":"transcode"`, `"etag":"0d0d0d0d"`, pos, ver)},
		{"no positionMs: refused", video, without("positionMs")},
		{"positionMs at 100 days", video, pbObj(id, tk, hls, `"method":"transcode"`, etag, `"positionMs":8640000000`, ver)},
		{"positionMs above 100 days: refused", video, pbObj(id, tk, hls, `"method":"transcode"`, etag, `"positionMs":8640000001`, ver)},
		{"positionMs as a string: refused", video, pbObj(id, tk, hls, `"method":"transcode"`, etag, `"positionMs":"0"`, ver)},
		{"no versionId: refused, it is required", video, without("versionId")},
		{"versionId of another form: refused", video, pbObj(id, tk, hls, `"method":"transcode"`, etag, pos, `"versionId":"../v1"`)},
		{"versionId that isn't a string: refused", video, pbObj(id, tk, hls, `"method":"transcode"`, etag, pos, `"versionId":1`)},
		{"audioTrack of another form: cleared", video, tr(`"audioTrack":"a 1"`)},
		{"audioTrack with a leading zero: cleared", video, tr(`"audioTrack":"a01"`)},
		{"audioTrack that isn't a string: refused", video, tr(`"audioTrack":1`)},
		{"audioRenditions true with HLS: kept", video, tr(`"audioRenditions":true`)},
		{"audioRenditions false: none made, nothing kept", video, tr(`"audioRenditions":false`)},
		{"audioRenditions true with the file: dropped", delivery("file"), ans("direct", file, `"audioRenditions":true`)},
		{"audioRenditions that isn't a boolean: refused", video, tr(`"audioRenditions":"true"`)},
		{"maxBitrateKbps above 10,000,000: dropped", video, tr(`"maxBitrateKbps":10000001`)},
		{"maxBitrateKbps that isn't an integer: refused", video, tr(`"maxBitrateKbps":"20000"`)},
		// progressSeconds (sections 2.3, 3).
		{"progressSeconds 45: kept", video, tr(`"progressSeconds":45`)},
		{"progressSeconds 120: kept", video, tr(`"progressSeconds":120`)},
		{"progressSeconds 44: out of range, 60", video, tr(`"progressSeconds":44`)},
		{"progressSeconds 121: out of range, 60", video, tr(`"progressSeconds":121`)},
		{"progressSeconds as a string: 60, the answer kept", video, tr(`"progressSeconds":"90"`)},
		{"progressSeconds with a fraction: 60", video, tr(`"progressSeconds":90.5`)},
		{"progressSeconds null: 60", video, tr(`"progressSeconds":null`)},
		// subtitles and fontCount (MSFP Media video section 5.3).
		{"subtitles: an entry not a track of the copy in the catalog, dropped alone", video, tr(`"subtitles":[{"id":"s9","form":"text"},{"id":"s4","form":"text"}]`)},
		{"subtitles: a form neither text nor picture, dropped alone", video, tr(`"subtitles":[{"id":"s4","form":"ass"},{"id":"s5","form":"Text"},{"id":"s6","form":"picture"}]`)},
		{"subtitles: ass with picture, dropped; ass that isn't a boolean, absent", video, tr(`"subtitles":[{"id":"s6","form":"picture","ass":true},{"id":"s4","form":"text","ass":"true"},{"id":"s5","form":"text","ass":false}]`)},
		{"subtitles: an entry twice, the second dropped", video, tr(`"subtitles":[{"id":"s4","form":"text"},{"id":"s4","form":"picture","ass":true}]`)},
		{"subtitles: entries of another form, dropped alone", video, tr(`"subtitles":["s4",{"id":4,"form":"text"},{"form":"text"},{"id":"s04","form":"text"},null,{"id":"s5","form":"text","url":"https://b.example.org/s5"}]`)},
		{"subtitles that isn't an array: absent", video, tr(`"subtitles":{"id":"s4","form":"text"}`)},
		{"subtitles empty", video, tr(`"subtitles":[]`)},
		{"subtitles: 70 entries, the first 64 kept", seventy, tr(`"subtitles":[` + strings.Join(entries, ",") + `]`)},
		{"subtitles: an entry dropped doesn't count toward the 64", seventy, tr(`"subtitles":[{"id":"s99","form":"text"},` + strings.Join(entries[:65], ",") + `]`)},
		{"subtitles: formats of section 5.4's table, their forms kept", formats, tr(`"subtitles":[{"id":"s4","form":"text"},{"id":"s5","form":"text","ass":true},{"id":"s6","form":"picture"},{"id":"s7","form":"picture"}]`)},
		{"subtitles: another form than section 5.4's table for its format, dropped alone; a format it doesn't list takes any", formats, tr(`"subtitles":[{"id":"s4","form":"picture"},{"id":"s5","form":"text"},{"id":"s6","form":"text"},{"id":"s7","form":"text","ass":true}]`)},
		{"subtitles: subrip with ass true, not its table's: dropped", formats, tr(`"subtitles":[{"id":"s4","form":"text","ass":true},{"id":"s5","form":"text","ass":true}]`)},
		{"fontCount 0", video, tr(`"fontCount":0`)},
		{"fontCount 64: fonts 0 to 63", video, tr(`"fontCount":64`)},
		{"fontCount 65: 0", video, tr(`"fontCount":65`)},
		{"a negative fontCount: 0", video, tr(`"fontCount":-1`)},
		{"fontCount as a string: 0", video, tr(`"fontCount":"3"`)},
		{"fontCount with a fraction: 0", video, tr(`"fontCount":2.5`)},
		{"a track's answer: video's subtitles and fontCount ignored", music, tr(`"subtitles":[{"id":"s4","form":"text"}]`, `"fontCount":2`)},
		{"unknown members, title and next among them, ignored", video, tr(`"title":"movie/tmdb/603"`, `"next":{"title":"movie/tmdb/604"}`)},
		{"an answer that isn't an object: refused", video, `[]`},
	}
	var out []playbackAnswerCase
	for _, c := range list {
		got, err := playbackKeepAnswer([]byte(c.text), c.asked, pbRoot, nil)
		ok, r := reason(err)
		out = append(out, playbackAnswerCase{Name: c.name, Asked: c.asked, Text: c.text, Valid: ok, Output: string(got), Reason: r})
	}
	return out
}

func playbackRestartCases() []playbackRestartCase {
	reading := playbackReading{VersionID: "Hd8kQ2mZ", Etag: "9c1e4f70", Purpose: "play", Delivery: "file", Offset: 104857600}
	req := `{"title":"` + pbFilmKey + `","versionId":"Hd8kQ2mZ","delivery":"file"}`
	ans := func(etag, method, protocol string) string {
		return pbObj(`"id":"play_bbbbbbbbbbbbbbbbbbbbbbbbbb"`, `"ticket":"Nw7tK2"`, `"protocol":"`+protocol+`"`, `"method":"`+method+`"`, `"etag":"`+etag+`"`, `"positionMs":0`, `"versionId":"Hd8kQ2mZ"`)
	}
	ok := ans("9c1e4f70", "direct", "file")
	dl := reading
	dl.Purpose = "download"
	remux := reading
	remux.Delivery = "remux"
	type in struct {
		name    string
		reading playbackReading
		request string
		status  int
		typ     string
		answer  string
	}
	list := []in{
		{"the same etag: the read goes on at the same byte", reading, req, 200, "", ok},
		{"the same etag, purpose play named", reading, `{"title":"` + pbFilmKey + `","purpose":"play","versionId":"Hd8kQ2mZ","delivery":"file"}`, 200, "", ok},
		{"another etag: the new playback stopped, the read failed, the title read again", reading, req, 200, "", ans("0d0d0d0d", "direct", "file")},
		{"the etag in another case: another etag", reading, req, 200, "", ans("9C1E4F70", "direct", "file")},
		{"the new play refused, stream-limit-reached: the read failed", reading, req, 409, "stream-limit-reached", ""},
		{"the new play refused, delivery-refused: the read failed", reading, req, 409, "delivery-refused", ""},
		{"no answer to the new play (busy): the read failed", reading, req, 503, "server-busy", ""},
		{"the new play refused, gone: the read failed", reading, req, 404, "gone", ""},
		{"the new play refused, unreachable: the read failed", reading, req, 503, "unreachable", ""},
		{"the new answer refused (method remux): stopped, the read failed", reading, req, 200, "", ans("9c1e4f70", "remux", "hls")},
		{"the new answer refused (a bad etag): stopped, the read failed", reading, req, 200, "", ans("9c1e.4f70", "direct", "file")},
		{"the new answer refused (no ticket): stopped, the read failed", reading, req, 200, "", strings.Replace(ok, `"ticket":"Nw7tK2",`, "", 1)},
		{"a play of another copy: not a restart", reading, `{"title":"` + pbFilmKey + `","versionId":"Lw3pX9cJ","delivery":"file"}`, 200, "", ok},
		{"a play without versionId: not a restart", reading, `{"title":"` + pbFilmKey + `","delivery":"file"}`, 200, "", ok},
		{"a play of another purpose: not a restart", reading, `{"title":"` + pbFilmKey + `","purpose":"download","versionId":"Hd8kQ2mZ","delivery":"file"}`, 200, "", ok},
		{"a play of another delivery: not a restart", reading, `{"title":"` + pbFilmKey + `","versionId":"Hd8kQ2mZ","delivery":"remux","mediaType":"video/mp2t"}`, 200, "", ans("9c1e4f70", "remux", "hls")},
		{"a reading of a remux: never restarted", remux, `{"title":"` + pbFilmKey + `","versionId":"Hd8kQ2mZ","delivery":"remux","mediaType":"video/mp2t"}`, 200, "", ans("9c1e4f70", "remux", "hls")},
		{"a download past its 24 hours, the same etag: goes on", dl, `{"title":"` + pbFilmKey + `","purpose":"download","versionId":"Hd8kQ2mZ","delivery":"file"}`, 200, "", ok},
		{"a download past its 24 hours, another etag: failed", dl, `{"title":"` + pbFilmKey + `","purpose":"download","versionId":"Hd8kQ2mZ","delivery":"file"}`, 200, "", ans("0d0d0d0d", "direct", "file")},
	}
	var out []playbackRestartCase
	for _, c := range list {
		r := playbackRestart(c.reading, []byte(c.request), c.status, []byte(c.answer), pbRoot)
		out = append(out, playbackRestartCase{Name: c.name, Reading: c.reading, Request: c.request, Status: c.status, Type: c.typ, Answer: c.answer, Valid: r.Join, Output: string(playbackEncode(r)), Reason: r.Why})
	}
	return out
}

// playbackRefusalCases are plays refused, as a caller reads them
// (section 2.5, MSFP Media base section 4).
func playbackRefusalCases() []playbackRefusalCase {
	pr := func(status int, typ string, extra ...string) string {
		return pbObj(append([]string{`"type":"` + typ + `"`, `"title":"x"`, `"status":` + strconv.Itoa(status)}, extra...)...)
	}
	tr := func(extra ...string) string { return pr(409, "target-refused", extra...) }
	list := []playbackRefusalCase{
		{Name: "delivery-refused: asks again", Status: 409, Signed: true, Body: pr(409, "delivery-refused")},
		{Name: "target-refused: asks again", Status: 409, Signed: true, Body: tr()},
		{Name: "target-refused with instead: the entries kept", Status: 409, Signed: true, Body: tr(`"instead":[{"delivery":"transcode","transcode":{"videoCodec":"h264","maxHeight":1080}},{"delivery":"remux","mediaType":"video/mp4"},{"delivery":"file"}]`)},
		{Name: "delivery-refused with instead: a transcode", Status: 409, Signed: true, Body: pr(409, "delivery-refused", `"instead":[{"delivery":"transcode"}]`)},
		{Name: "instead: an entry's unknown members not kept", Status: 409, Signed: true, Body: tr(`"instead":[{"delivery":"file","why":"bandwidth"}]`)},
		{Name: "instead: entries past 4 ignored", Status: 409, Signed: true, Body: tr(`"instead":[{"delivery":"file"},{"delivery":"file"},{"delivery":"file"},{"delivery":"file"},{"delivery":"transcode"}]`)},
		{Name: "instead: an entry past 4 ignored even when earlier ones are skipped", Status: 409, Signed: true, Body: tr(`"instead":["file",7,null,{},{"delivery":"file"}]`)},
		{Name: "instead: entries that break play's forms skipped alone", Status: 409, Signed: true, Body: tr(`"instead":[{"delivery":"remux"},{"delivery":"file","mediaType":"video/mp4"},{"delivery":"transcode","transcode":{"maxHeight":1000}},{"delivery":"Remux","mediaType":"video/mp4"}]`)},
		{Name: "instead: an entry that breaks play's forms skipped, the next kept", Status: 409, Signed: true, Body: tr(`"instead":[{"delivery":"remux","mediaType":"MP4"},{"delivery":"remux","mediaType":"video/mp2t"}]`)},
		{Name: "instead: a burnSubtitle of another form skipped", Status: 409, Signed: true, Body: tr(`"instead":[{"delivery":"transcode","transcode":{"burnSubtitle":"s04"}},{"delivery":"transcode","transcode":{"burnSubtitle":"s4"}}]`)},
		{Name: "instead: an entry without delivery skipped", Status: 409, Signed: true, Body: tr(`"instead":[{"mediaType":"video/mp4"},{"delivery":"file"}]`)},
		{Name: "instead: an unknown delivery token kept, of the right form", Status: 409, Signed: true, Body: tr(`"instead":[{"delivery":"dash"}]`)},
		{Name: "instead for a download: a remux, which a download can't ask, skipped", Purpose: "download", Status: 409, Signed: true, Body: pr(409, "delivery-refused", `"instead":[{"delivery":"remux","mediaType":"video/mp4"},{"delivery":"transcode","transcode":{"maxHeight":720}},{"delivery":"transcode"}]`)},
		{Name: "instead that isn't an array: ignored", Status: 409, Signed: true, Body: tr(`"instead":{"delivery":"file"}`)},
		{Name: "instead on not-playable: not read", Status: 409, Signed: true, Body: pr(409, "not-playable", `"instead":[{"delivery":"file"}]`)},
		{Name: "not-playable: not playable", Status: 409, Signed: true, Body: pr(409, "not-playable")},
		{Name: "stream-limit-reached, a carrier's: busy now", Status: 409, Signed: true, Body: pr(409, "stream-limit-reached")},
		{Name: "a 409 of a type it doesn't know: busy now", Status: 409, Signed: true, Body: pr(409, "conformance-new")},
		{Name: "a 409 without a type: busy now", Status: 409, Signed: true, Body: `{"title":"x","status":409}`},
		{Name: "a 409 whose body isn't JSON: busy now", Status: 409, Signed: true, Body: `delivery-refused`},
		{Name: "a delivery-refused the carrier doesn't vouch for: busy now", Status: 409, Signed: false, Body: pr(409, "delivery-refused")},
		{Name: "a 404 the carrier doesn't vouch for: busy now", Status: 404, Signed: false, Body: pr(404, "not-found")},
		{Name: "not-found: not playable", Status: 404, Signed: true, Body: pr(404, "not-found")},
		{Name: "gone: not playable, the title dropped and the titles read again", Status: 404, Signed: true, Body: pr(404, "gone")},
		{Name: "not-supported, a carrier's: not playable", Status: 404, Signed: true, Body: pr(404, "not-supported")},
		{Name: "invalid-request: not playable", Status: 400, Signed: true, Body: pr(400, "invalid-request")},
		{Name: "internal-error: not playable", Status: 500, Signed: true, Body: pr(500, "internal-error")},
		{Name: "server-busy with retryAfter: busy now, retryAfter kept", Status: 503, Signed: true, Body: pr(503, "server-busy", `"retryAfter":30`)},
		{Name: "unreachable: busy now", Status: 503, Signed: true, Body: pr(503, "unreachable")},
		{Name: "unreachable with retryAfter 3,600: kept", Status: 503, Signed: true, Body: pr(503, "unreachable", `"retryAfter":3600`)},
		{Name: "retryAfter 3,601: out of range, not kept", Status: 503, Signed: true, Body: pr(503, "server-busy", `"retryAfter":3601`)},
		{Name: "retryAfter 0: out of range, not kept", Status: 503, Signed: true, Body: pr(503, "server-busy", `"retryAfter":0`)},
		{Name: "retryAfter as a string: not kept", Status: 503, Signed: true, Body: pr(503, "server-busy", `"retryAfter":"30"`)},
		{Name: "rate-limited, a carrier's, with retryAfter: busy now", Status: 429, Signed: true, Body: pr(429, "rate-limited", `"retryAfter":10`)},
		{Name: "stream-limit-reached with retryAfter: busy now, kept", Status: 409, Signed: true, Body: pr(409, "stream-limit-reached", `"retryAfter":60`)},
	}
	for i, c := range list {
		list[i].Output = string(playbackEncode(playbackReadRefusal(c.Status, c.Signed, []byte(c.Body), c.Purpose)))
	}
	return list
}

func playingFile() v0PlayingFile {
	ctx := playbackContextOf()
	return v0PlayingFile{
		About: []string{
			"MSFP Media version 0's playing (spec/v0/playing.md), with video sections 5.1 and 5.3's members, music section 5.2's queue entries and title in progress and stop, fetching section 1's URLs and base section 4's refusals. The source is the side that plays, the caller the side that asks. A section named alone is playing's. What only a carrier decides has no cases here: a carrier's own purposes and members, and whether it takes a capability list (section 2.8); those are the carrier's vectors. Generated by tools/vectors; no implementation has produced them yet.",
			"context: the source's copies of each title it offers the caller (parts above 1: a copy of several files; size and durationMs give the overall rate, size × 8 / durationMs kbit/s; the video stream, absent for a copy with no video, and the audio tracks with the facts the baseline goes by), the codecs it encodes (videoEncoders, audioEncoders: a transcode codec outside them is refused with 409 target-refused), the ranges it makes (another: 409 target-refused), the codecs each segment format carries (segmentCodecs: a remux, or a copied stream, outside them is refused with 409 target-refused), its own bitrate cap (ownCapKbps, 0: none), the interval of progress its answers state (progressSeconds, 45 to 120; another value: 60), the titles it offered this caller and no longer holds (gone: 404 gone), the titles whose media it can't reach now (unreachable: 503 unreachable, at step 8), the carrier's limits for the caller and what is in use (limits, inUse: streams, transcodes, bitrateKbps, downloads, downloadsPerDay and downloadKbps, and in use streams, transcodes, downloads, downloadsToday and the source's own budget, serverTranscodesFree; a carrier's own purposes add counters of their own, none here), the carrier's refusal when a limit is 0 or all in use (limitRefusal, an input: the vectors hold for a carrier that refuses so), its stream root, and now (Unix seconds). A case's limits, inUse, ranges or progressSeconds replaces the context's for that case.",
			"requests, replaces, deliveries, baseline, downloads, reports: call play, progress or stop; text is the request body as received. valid true: status 200 and output; valid false: status and type, the refusal (sections 2.2, 2.5, 3, 4). Unknown values follow base section 3: a well-formed value not of a list is refused where it names what to serve, 409 delivery-refused for a delivery, 409 target-refused for a target (a remux's mediaType, a transcode codec, range, a copy the segment format can't carry, a subtitle to burn the copy doesn't have); a malformed one 400. delivery-refused is for the delivery as such: a delivery it doesn't make, file of a copy of several parts, a file or remux above the cap. Over the carrier's limits, or with a limit of 0: limitRefusal. paused is a member of progress (a boolean; another value 400) and an unknown member of stop. Members an earlier draft had (audioLanguage, subtitleLanguage, subtitleTrack, container) are unknown members, ignored whatever they hold.",
			"replaces: plays naming, in replaces, the playback they replace (sections 2.1 to 2.3, 5). inUse.live lists the caller's live playbacks that inUse counts (their purpose, and whether they hold a transcode). A replaces naming one of them: the limits are checked as if it had ended (a play frees a stream and its transcode, a download a download but not the day's count), and output names it in replaces: the source ends it when it answers 200; refused, the old one stays. A replaces naming none of them is ignored. A replaces not of a playback ID's form is 400.",
			"For play, output is what the source starts: the request as read; baseline, without delivery, what it serves of each stream (copy: left unchanged, within the baseline of section 2.7; else the baseline's codec; no video member for a copy with no video) and the method; a transcode's targets with the baseline's values for those left out (maxHeight left out: the copy's own height), without the targets a copied stream or a copy with no video doesn't take; the copy (versionId: the one named, else the first) and audio (audioTrack: the one named, else the file's default audio); the start position, the bitrate cap of step 6 (play only, absent: none), the speed cap (downloadKbps, downloads only), what it counts against, which transcodes it takes (carrier and source: the carrier's transcodes and the source's budget; source: the budget alone, for a download; absent: none; video and audio copy take none), the ticket's lifetime, the interval its answer states (progressSeconds) and the idle limit, twice it (idleSeconds; none for a download), and the playback it replaces. Members in that order, absent ones left out.",
			"queueEntries: request is a play request, entry one entry of its queue; output is what the source starts for that entry, as for play: the entry's title and versionId, its own delivery with its own mediaType or transcode, or without one the request's; purpose, the caps and audioRenditions are the request's. It counts once, under the request (no counts, interval or replaces). What music does with a refused entry is music's (music.json).",
			"progress and stop cases carry playback: the source's playback the id names (state started, active or ended; unknown: another caller's or never given), its purpose, title and queue, when its play was answered (playedAt), the at of the latest report it has (lastAt). output: effect (recorded, recorded and ended, ended, ignored, unchanged), the state after, and what is recorded (paused when a progress says true).",
			"answers: text is a play answer; asked is what the caller asked (purpose, delivery) and knows (the title's content part, the copy's etag and subtitle track IDs in the listing). valid false: the caller sends stop and gives up. valid true: output is what it keeps, in the order id, ticket, protocol, method, etag, positionMs, versionId, audioTrack, audioRenditions (only when true, with hls), maxBitrateKbps, progressSeconds (the interval it sends progress at: the answer's when an integer from 45 to 120, else 60; never a refusal), subtitles and fontCount (video only), then urls, the URLs it builds from the stream root and the ticket (the stream; each subtitle track's subtitles/, ass/ or pictures/ base, to which it adds /<part> or /whole; each font), then readTitleAgain when the etag isn't the listing's. Unknown members, those of an earlier draft among them, are not kept.",
			"refusals: a play refused, as the caller reads it (section 2.5, base section 4): purpose is the refused request's (absent: play), status the answer's, signed whether the carrier vouches for the refusal (an input), body the problem document. output: tells (asks again: with another delivery or other targets, one of instead or without delivery; not playable; busy now), instead (the entries it may ask for: of the first 4, each object with a delivery whose delivery, mediaType and transcode keep the forms of a play request of that purpose, with only those members), retryAfter (kept from 1 to 3,600 on a refusal read as busy now), dropTitle (gone: it drops the title and reads the source's titles again). A refusal the carrier doesn't vouch for, a 429 and a 503 mean busy now; a 409 is read by its type (delivery-refused and target-refused: asks again; not-playable: not playable; any other, a carrier's among them, none, or a body that isn't JSON: busy now); any other refusal of the language (400, 404, 500) means not playable.",
			"restarts: a caller reading a playback's file (reading: its copy, etag, purpose, delivery and the byte it was at) sends request, a new play; status (and type) is the answer's, answer its body when 200. valid true: it goes on reading at offset; false: output says whether it stops the new playback, fails the read and reads the title again from titles (section 2.7).",
		},
		Context:      ctx,
		Requests:     pbJudge(ctx, playbackRequestCases()),
		Replaces:     pbJudge(ctx, playbackReplaceCases()),
		Answers:      playbackAnswerCases(),
		Deliveries:   pbJudge(ctx, playbackDeliveryCases()),
		Baseline:     pbJudge(ctx, playbackBaselineCases()),
		QueueEntries: playbackQueueEntryCases(),
		Refusals:     playbackRefusalCases(),
		Restarts:     playbackRestartCases(),
		Reports:      pbJudge(ctx, playbackReportCases()),
		Downloads:    pbJudge(ctx, playbackDownloadCases()),
	}
}

// genV0Playing makes vectors/v0/playing.json.
func genV0Playing() []byte { return encode(playingFile()) }
