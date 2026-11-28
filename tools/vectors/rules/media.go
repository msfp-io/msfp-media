package rules

import (
	"errors"
	"regexp"
	"slices"
	"strconv"
	"strings"
)

var rangeForm = regexp.MustCompile(`^bytes=(?:([0-9]{1,15})-([0-9]{1,15})?|-([0-9]{1,15}))$`)

// mediaRangeOf is a well-formed Range: its form and numbers.
type mediaRangeOf struct {
	Form        int // 1: first-last, 2: first-, 3: -count
	First, Last int64
	Count       int64
}

var errRangeMalformed = errors.New("malformed: 416, the file not read")

func parseRange(h string) (mediaRangeOf, error) {
	m := rangeForm.FindStringSubmatch(h)
	if m == nil {
		return mediaRangeOf{}, errRangeMalformed
	}
	n := func(s string) int64 { v, _ := strconv.ParseInt(s, 10, 64); return v }
	switch {
	case m[3] != "":
		r := mediaRangeOf{Form: 3, Count: n(m[3])}
		if r.Count < 1 {
			return r, errRangeMalformed
		}
		return r, nil
	case m[2] != "":
		r := mediaRangeOf{Form: 1, First: n(m[1]), Last: n(m[2])}
		if r.First > r.Last {
			return r, errRangeMalformed
		}
		return r, nil
	default:
		return mediaRangeOf{Form: 2, First: n(m[1])}, nil
	}
}

// checkRange gives the bytes a Range asks of a file of size bytes: start
// and end, both included.
func checkRange(h string, size int64) (start, end int64, err error) {
	r, err := parseRange(h)
	if err != nil {
		return 0, 0, err
	}
	switch r.Form {
	case 3:
		if size == 0 {
			return 0, 0, errors.New("not satisfiable: 416, the file has no byte")
		}
		return max(0, size-r.Count), size - 1, nil
	default:
		if r.First >= size {
			return 0, 0, errors.New("not satisfiable: 416, first at or past the end")
		}
		end := size - 1
		if r.Form == 1 && r.Last < end {
			end = r.Last
		}
		return r.First, end, nil
	}
}

// mediaTicket is what a source knows of a ticket: its kind
// (playback, download, scan, previews or image), and for a playback what
// its answer opened: the protocol, the subtitle entries, fontCount, the
// sheet count of the copy's previewLayout, the protocol of each queue
// entry it prepared ("" for one it didn't), and the bare names the
// playlists of its streams give.
type mediaTicket struct {
	Kind       string             `json:"kind"`
	Protocol   string             `json:"protocol,omitempty"`
	Subtitles  []playbackSubtitle `json:"subtitles,omitempty"`
	FontCount  int64              `json:"fontCount,omitempty"`
	SheetCount int64              `json:"sheetCount,omitempty"`
	Queue      []string           `json:"queue,omitempty"`
	Names      []string           `json:"names,omitempty"`
}

var mediaNumberForm = regexp.MustCompile(`^(0|[1-9][0-9]*)$`)

// mediaNumber reads a decimal number without leading zeros, below top.
func mediaNumber(s string, top int64) (int64, bool) {
	if !mediaNumberForm.MatchString(s) || len(s) > 15 {
		return 0, false
	}
	n, err := strconv.ParseInt(s, 10, 64)
	return n, err == nil && n < top
}

// mediaServes says whether the source serves name, the URL's path
// after <stream root><ticket>/, under a ticket: nil, or why it answers
// 404. It serves exactly the names section 1 lists, within their counts.
func mediaServes(t mediaTicket, name string) error {
	p := strings.Split(name, "/")
	stream := func(protocol string, p []string) error {
		switch {
		case len(p) != 1:
			return errors.New("not a name of the stream")
		case protocol == "file" && p[0] == "file", protocol == "hls" && p[0] == "master.m3u8":
			return nil
		case protocol == "hls" && checkMediaName(p[0]) == nil && slices.Contains(t.Names, p[0]):
			return nil
		}
		return errors.New("not a name of the stream")
	}
	switch t.Kind {
	case "image":
		if name == "image" {
			return nil
		}
		return errors.New("an image ticket opens image only")
	case "previews":
		if len(p) == 2 && p[0] == "trickplay" {
			if _, ok := mediaNumber(p[1], t.SheetCount); ok {
				return nil
			}
			return errors.New("a sheet at or past the sheet count")
		}
		return errors.New("a previews ticket opens the sheets only")
	case "playback", "download":
	default:
		return errors.New("no ticket of that kind")
	}
	switch p[0] {
	case "subtitles", "ass", "pictures":
		if len(p) != 3 {
			return errors.New("a subtitle URL is <kind>/<id>/<part> or /whole")
		}
		var e *playbackSubtitle
		for i := range t.Subtitles {
			if t.Subtitles[i].ID == p[1] {
				e = &t.Subtitles[i]
			}
		}
		switch {
		case e == nil:
			return errors.New("a subtitle track the answer didn't list")
		case p[0] == "subtitles" && e.Form != "text", p[0] == "pictures" && e.Form != "picture", p[0] == "ass" && !e.ASS:
			return errors.New("a form the answer didn't open for that track")
		case p[2] == "whole" && p[0] != "pictures":
			return nil
		}
		if _, ok := mediaNumber(p[2], 10000); !ok {
			return errors.New("a part that isn't a number from 0 to 9,999")
		}
		return nil
	case "fonts":
		if len(p) == 2 {
			if _, ok := mediaNumber(p[1], t.FontCount); ok {
				return nil
			}
		}
		return errors.New("a font at or past fontCount")
	case "trickplay":
		if t.Kind != "playback" {
			return errors.New("a download ticket opens no sheets")
		}
		if len(p) == 2 {
			if _, ok := mediaNumber(p[1], t.SheetCount); ok {
				return nil
			}
		}
		return errors.New("a sheet at or past the sheet count")
	case "queue":
		if t.Kind != "playback" {
			return errors.New("a download ticket opens no queue")
		}
		if len(p) < 2 {
			return errors.New("a queue URL is queue/<n>/<name>")
		}
		n, ok := mediaNumber(p[1], int64(len(t.Queue)))
		if !ok || t.Queue[n] == "" {
			return errors.New("a queue entry the source didn't prepare")
		}
		return stream(t.Queue[n], p[2:])
	}
	return stream(t.Protocol, p)
}
