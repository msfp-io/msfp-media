package rules

import "strings"

// playbackCase is one call and its outcome: a play, progress or stop the
// source judges.
type playbackCase struct {
	Name     string          `json:"name"`
	Call     string          `json:"call"`
	Limits   *playbackLimits `json:"limits,omitempty"`
	InUse    *playbackUse    `json:"inUse,omitempty"`
	Ranges   []string        `json:"ranges,omitempty"`
	Progress int64           `json:"progressSeconds,omitempty"`
	Playback *playbackState  `json:"playback,omitempty"`
	Text     string          `json:"text"`
	Valid    bool            `json:"valid"`
	Status   int             `json:"status,omitempty"`
	Type     string          `json:"type,omitempty"`
	Output   string          `json:"output,omitempty"`
	Reason   string          `json:"reason,omitempty"`
}

type playbackAnswerCase struct {
	Name   string        `json:"name"`
	Asked  playbackAsked `json:"asked"`
	Text   string        `json:"text"`
	Valid  bool          `json:"valid"`
	Output string        `json:"output,omitempty"`
	Reason string        `json:"reason,omitempty"`
}

const (
	pbNow        = 1795132800
	pbPID        = "play_abcdefghijklmnopqrstuvwxyz"
	pbRoot       = "https://a.example.org/api/v1/stream/"
	pbFilmKey    = "movie/tmdb/949"
	pbTestKey    = "movie/tmdb/550"
	pbThemeKey   = "movie/tmdb/348/x/Th1aQ2"
	pbTrackKeyA  = "track/mb/0c000000-0000-4000-8000-000000000003"
	pbTrackKeyB  = "track/mb/0c000000-0000-4000-8000-000000000004"
	pbTrackKeyC  = "track/local/Tl5Kp2"
	pbGoneKey    = "movie/tmdb/680"
	pbUnreachKey = "movie/tmdb/155"
	pbOldPID     = "play_oldoldoldoldoldoldoldoldold"
	pbOldDL      = "play_dldldldldldldldldldldldldl"
)

// pbSize is the size of a copy of durationMs whose overall rate is kbps.
func pbSize(kbps, durationMs int64) int64 { return kbps * durationMs / 8 }

func playbackContextOf() playbackContext {
	const film = 8160000 // 2 h 16 min
	sdr := &playbackColour{Primaries: 1, Transfer: 1, Matrix: 1}
	avc := func(codecs string) *playbackVideoInfo {
		return &playbackVideoInfo{Codec: "h264", Codecs: codecs, Height: 1080, BitDepth: 8, Colour: sdr}
	}
	lc := func(id string, def bool) playbackTrackInfo {
		return playbackTrackInfo{ID: id, Codec: "aac", Codecs: "mp4a.40.2", Channels: 2, SampleRate: 48000, Default: def}
	}
	test := func(id string, v *playbackVideoInfo, a ...playbackTrackInfo) playbackCopy {
		return playbackCopy{ID: id, Parts: 1, Etag: "e" + id, Size: pbSize(5000, film), DurationMs: film, Video: v, Audio: a}
	}
	dur0 := test("Dur0", avc("avc1.640028"), lc("a1", true))
	dur0.DurationMs = 0 // an unknown duration (video section 3.8)
	return playbackContext{
		Copies: map[string][]playbackCopy{
			pbFilmKey: {
				{ID: "Hd8kQ2mZ", Parts: 1, Etag: "9c1e4f70", Size: pbSize(8000, film), DurationMs: film,
					Video:     &playbackVideoInfo{Codec: "hevc", Codecs: "hvc1.2.4.L153.B0", Height: 2160, BitDepth: 10, Colour: &playbackColour{Primaries: 9, Transfer: 16, Matrix: 9}},
					Audio:     []playbackTrackInfo{{ID: "a1", Codec: "eac3", Codecs: "ec-3", Channels: 6, SampleRate: 48000, Default: true}, lc("a2", false), lc("a3", false)},
					Subtitles: []string{"s4", "s5"}},
				{ID: "Uk4nR7vT", Parts: 2, Etag: "2b7d00aa", Size: pbSize(40000, film), DurationMs: film, Video: avc("avc1.640028"),
					Audio: []playbackTrackInfo{lc("a1", false), {ID: "a2", Codec: "dts", Codecs: "dtsh", Channels: 6, SampleRate: 48000, Default: true}, {ID: "a3", Codec: "pcm_s24le", Channels: 2, SampleRate: 48000}}, Subtitles: []string{"s3"}},
				{ID: "Lw3pX9cJ", Parts: 1, Etag: "51f0c3d2", Size: pbSize(3000, film), DurationMs: film, Video: avc("avc1.640028"),
					Audio: []playbackTrackInfo{lc("a1", false), {ID: "a2", Codec: "aac", Codecs: "mp4a.40.5", Channels: 2, SampleRate: 48000}, {ID: "a3", Codec: "aac", Codecs: "mp4a.40.2", Channels: 6, SampleRate: 48000}}},
			},
			pbTestKey: {
				test("L41", avc("avc1.640029"), lc("a1", true)),
				test("L42", avc("avc1.64002A"), lc("a1", true)),
				test("Main", avc("avc1.4D401F"), lc("a1", true)),
				test("Avc3", avc("avc3.640028"), lc("a1", true)),
				test("Hi10", &playbackVideoInfo{Codec: "h264", Codecs: "avc1.6E0028", Height: 1080, BitDepth: 10, Colour: sdr}, lc("a1", true)),
				test("Intl", &playbackVideoInfo{Codec: "h264", Codecs: "avc1.640028", Height: 1080, BitDepth: 8, Interlaced: true, Colour: sdr}, lc("a1", true)),
				test("NoCol", &playbackVideoInfo{Codec: "h264", Codecs: "avc1.640028", Height: 1080, BitDepth: 8}, lc("a1", true)),
				test("P709", &playbackVideoInfo{Codec: "h264", Codecs: "avc1.640028", Height: 1080, BitDepth: 8, Colour: &playbackColour{Primaries: 1, Transfer: 1}}, lc("a1", true)),
				test("NoCodecs", &playbackVideoInfo{Codec: "h264", Height: 1080, BitDepth: 8, Colour: sdr}, lc("a1", true)),
				test("Hz96", avc("avc1.640028"), playbackTrackInfo{ID: "a1", Codec: "aac", Codecs: "mp4a.40.2", Channels: 2, SampleRate: 96000}),
				test("Mono", avc("avc1.640028"), playbackTrackInfo{ID: "a1", Codec: "aac", Codecs: "mp4a.40.2", Channels: 1, SampleRate: 44100}),
				test("Ac3", avc("avc1.640028"), playbackTrackInfo{ID: "a1", Codec: "ac3", Channels: 2, SampleRate: 48000}),
				test("Av1", &playbackVideoInfo{Codec: "av1", Codecs: "av01.0.08M.10", Height: 2160, BitDepth: 10, Colour: &playbackColour{Primaries: 9, Transfer: 16, Matrix: 9}}, playbackTrackInfo{ID: "a1", Codec: "opus", Channels: 2, SampleRate: 48000}),
				// A copy with no audio track (video section 3.2: audioTracks may be empty).
				test("Mute", avc("avc1.640028")),
				// Facts the listing leaves out (playing section 2.7: never within).
				test("NoDepth", &playbackVideoInfo{Codec: "h264", Codecs: "avc1.640028", Height: 1080, Colour: sdr}, lc("a1", true)),
				test("NoCh", avc("avc1.640028"), playbackTrackInfo{ID: "a1", Codec: "aac", Codecs: "mp4a.40.2", SampleRate: 48000}),
				test("NoHz", avc("avc1.640028"), playbackTrackInfo{ID: "a1", Codec: "aac", Codecs: "mp4a.40.2", Channels: 2}),
				dur0,
			},
			"series/tmdb/1399/s1/e1":  {{ID: "Ep1aB2cD", Parts: 1, Etag: "e1e1e1e1", Size: pbSize(5000, 3600000), DurationMs: 3600000, Video: avc("avc1.640028"), Audio: []playbackTrackInfo{lc("a1", true)}}},
			"movie/tmdb/348/x/Tr7aQ1": {{ID: "Xt0aZ9", Parts: 1, Etag: "77aa", Size: pbSize(2000, 120000), DurationMs: 120000, Video: avc("avc1.64001F"), Audio: []playbackTrackInfo{lc("a1", false)}}},
			pbThemeKey:                {{ID: "Th0", Parts: 1, Etag: "7e7e", Size: pbSize(256, 90000), DurationMs: 90000, Audio: []playbackTrackInfo{{ID: "a0", Codec: "aac", Codecs: "mp4a.40.2", Channels: 2, SampleRate: 44100}}}},
			pbTrackKeyA:               {{ID: "Vq3kM0aZ7pXc", Parts: 1, Etag: "7f3a9c21", Size: pbSize(936, 240000), DurationMs: 240000, Audio: []playbackTrackInfo{{ID: "a0", Codec: "flac", Codecs: "fLaC", Channels: 2, SampleRate: 44100}}}},
			pbTrackKeyB: {
				{ID: "Tb1", Parts: 1, Etag: "b1b1", Size: pbSize(320, 200000), DurationMs: 200000, Audio: []playbackTrackInfo{{ID: "a0", Codec: "mp3", Channels: 2, SampleRate: 44100}}},
				{ID: "Tb2", Parts: 1, Etag: "b2b2", Size: pbSize(160, 200000), DurationMs: 200000, Audio: []playbackTrackInfo{{ID: "a0", Codec: "opus", Codecs: "Opus", Channels: 2, SampleRate: 48000}}},
			},
			pbUnreachKey: {test("Nas1", avc("avc1.640028"), lc("a1", true))},
			pbTrackKeyC:  {{ID: "Lt1", Parts: 1, Etag: "aa11", Size: pbSize(256, 180000), DurationMs: 180000, Audio: []playbackTrackInfo{{ID: "a0", Codec: "aac", Codecs: "mp4a.40.2", Channels: 2, SampleRate: 44100}}}},
		},
		VideoEncoders: []string{"h264", "hevc", "av1"},
		AudioEncoders: []string{"aac", "ac3", "eac3", "opus"},
		Ranges:        []string{"sdr", "keep"},
		SegmentCodecs: map[string][]string{
			"mp2t": {"h264", "hevc", "aac", "ac3", "eac3", "mp3"},
			"mp4":  {"h264", "hevc", "av1", "vp9", "aac", "ac3", "eac3", "dts", "opus", "flac", "alac", "mp3"},
		},
		Progress:    60,
		Gone:        []string{pbGoneKey},
		Unreachable: []string{pbUnreachKey},
		Limits:      playbackLimits{Streams: 2, Transcodes: 1, Downloads: 1, DownloadsPerDay: 10, DownloadKbps: 20000},
		InUse:       playbackUse{ServerTranscodesFree: 4},
		// MSFP's refusal over its limits; another carrier gives its own.
		LimitRefusal: playbackLimitRefusal{Status: 409, Type: "stream-limit-reached"},
		StreamRoot:   pbRoot,
		Now:          pbNow,
	}
}

// pbIn is a case before its outcome is worked out.
type pbIn struct {
	Name, Text string
	Limits     *playbackLimits
	InUse      *playbackUse
	Ranges     []string
	Progress   int64
	Playback   *playbackState
	Call       string
}

// pbJudge works out each case's outcome with the rules of playback.go.
func pbJudge(ctx playbackContext, in []pbIn) []playbackCase {
	var out []playbackCase
	for _, c := range in {
		pc := playbackCase{Name: c.Name, Call: c.Call, Limits: c.Limits, InUse: c.InUse, Ranges: c.Ranges, Progress: c.Progress, Playback: c.Playback, Text: c.Text}
		if pc.Call == "" {
			pc.Call = "play"
		}
		got, err := pbRun(ctx, pc)
		pc.Valid, pc.Reason = reason(err)
		pc.Output = string(got)
		pc.Status, pc.Type = playbackStatus(err)
		out = append(out, pc)
	}
	return out
}

// pbRun applies the rule a case names; verify_rev_playback.go calls it too.
func pbRun(ctx playbackContext, c playbackCase) ([]byte, error) {
	if c.Call == "play" {
		lim, use := ctx.Limits, ctx.InUse
		if c.Limits != nil {
			lim = *c.Limits
		}
		if c.InUse != nil {
			use = *c.InUse
		}
		if c.Ranges != nil {
			ctx.Ranges = c.Ranges
		}
		if c.Progress != 0 {
			ctx.Progress = c.Progress
		}
		return playbackPlay(ctx, lim, use, []byte(c.Text))
	}
	var pb playbackState
	if c.Playback != nil {
		pb = *c.Playback
	}
	return playbackReport(c.Call, ctx.Now, pb, []byte(c.Text), ctx.Carrier)
}

func pbObj(members ...string) string { return "{" + strings.Join(members, ",") + "}" }

func pbLim(f func(*playbackLimits)) *playbackLimits {
	l := playbackContextOf().Limits
	f(&l)
	return &l
}

func pbUse(f func(*playbackUse)) *playbackUse {
	u := playbackContextOf().InUse
	f(&u)
	return &u
}

// mediaNameCase is a name under a ticket and whether the source
// serves it.
type mediaNameCase struct {
	Name   string      `json:"name"`
	Ticket mediaTicket `json:"ticket"`
	Text   string      `json:"text"`
	Valid  bool        `json:"valid"`
	Reason string      `json:"reason,omitempty"`
}
