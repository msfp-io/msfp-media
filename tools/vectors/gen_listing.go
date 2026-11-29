package main

// The cases of base (open values) and listing (pages, the titles request,
// opaque key parts, local images), and the media names of fetching.

import (
	"encoding/hex"
	"fmt"
	"strings"
)

// openTokenVerdicts are values of open fields (MSFP Media base section
// 3): kept (valid) when they are tokens, known or not.
func openTokenVerdicts() []verdict {
	var out []verdict
	for _, t := range []string{"h264", "matroska", "movies", "vvc", "pcm_s24le", "hdr10plus", "dv", "a", "0", ".", "_", "-", "..",
		"audio.drama", "x-new_kind.2", "other", strings.Repeat("a", 32), strings.Repeat("a", 33),
		"", "H264", "Movies", "a b", "a/b", "a+b", "a:b", "é", "a\tb", " h264", "h264 ", "mixed,music"} {
		ok, r := reason(openTokenReason(t))
		if ok != openToken(t) {
			panic("openToken and openTokenReason differ on " + t)
		}
		out = append(out, verdict{Text: t, Valid: ok, Reason: r})
	}
	return out
}

// openMediaTypeVerdicts are values of media-type fields (MSFP Media base
// section 3): kept (valid) when they are media types, known or not.
func openMediaTypeVerdicts() []verdict {
	var out []verdict
	for _, t := range []string{"video/mp4", "video/matroska", "audio/mp4", "video/mp2t", "video/vnd.dlna.mpeg-tts",
		"application/ttml+xml", "audio/vnd.dolby.mlp", "video/x-msvideo", "video/new-format_2", "a/b", "0/9",
		"x/" + strings.Repeat("a", 125), "x/" + strings.Repeat("a", 126),
		"", "video", "video/", "/mp4", "video/mp4/x", "Video/MP2T", "video/mp4; codecs=avc1", "video/mp4;codecs=avc1",
		"video/ mp4", " video/mp4", "video/.mp4", "+video/mp4", "video/-mp4", "video/mp4 ", "vidéo/mp4", "video\\mp4",
		"video/mp4,audio/mp4", "*/*", "video/*"} {
		ok, r := reason(openMediaTypeReason(t))
		if ok != openMediaType(t) {
			panic("openMediaType and openMediaTypeReason differ on " + t)
		}
		out = append(out, verdict{Text: t, Valid: ok, Reason: r})
	}
	return out
}

// catalogPageCases are pages of titles (MSFP Media listing section 3.1).
func catalogPageCases() []catalogPageCase {
	s := func(t string) *string { return &t }
	const last, after = "movie/tmdb/9000", "movie/tmdb/100"
	whole := func(titles, size int, remain bool, next *string) catalogPage {
		return catalogPage{Titles: titles, Bytes: size, Remain: &remain, After: after, LastKey: last, Next: next}
	}
	changes := func(titles, gone, size int, next *string) catalogPage {
		return catalogPage{Changes: true, Titles: titles, Gone: gone, Bytes: size, After: after, LastKey: last, Next: next}
	}
	first := whole(5000, 2_000_000, true, s(last))
	first.After = ""
	empty := whole(0, 13, false, nil)
	empty.LastKey = ""
	emptyRemain := whole(0, 13, true, s(after))
	emptyRemain.LastKey = ""
	backwards := whole(10, 4_000, true, s("movie/tmdb/1"))
	backwards.LastKey = "movie/tmdb/1"
	equal := whole(10, 4_000, true, s(after))
	equal.LastKey = after
	gone := whole(10, 4_000, false, nil)
	gone.Gone = 1
	list := []struct {
		name string
		p    catalogPage
	}{
		{"the first page, full, titles remain", first},
		{"5,000 titles and 3 MiB exactly, titles remain", whole(5000, catalogPageBytes, true, s(last))},
		{"5,001 titles", whole(5001, 2_000_000, true, s(last))},
		{"3 MiB and one byte", whole(4000, catalogPageBytes+1, true, s(last))},
		{"4 MiB exactly: past the source's bound, within the carrier's", whole(4000, catalogAnswerBytes, true, s(last))},
		{"4 MiB and one byte: past the carrier's bound", whole(4000, catalogAnswerBytes+1, true, s(last))},
		{"ended early by its size, titles remain", whole(1200, 3_100_000, true, s(last))},
		{"a short page with a next is no end", whole(7, 3_000, true, s(last))},
		{"5,000 titles, the last of the list: no next", whole(5000, 2_000_000, false, nil)},
		{"5,000 titles, the last of the list, next set anyway", whole(5000, 2_000_000, false, s(last))},
		{"a short last page", whole(42, 9_000, false, nil)},
		{"titles remain, next absent", whole(300, 80_000, true, nil)},
		{"titles remain, next empty", whole(300, 80_000, true, s(""))},
		{"titles remain, next isn't the last key", whole(300, 80_000, true, s("movie/tmdb/8999"))},
		{"an empty page after the last title", empty},
		{"an empty page while titles remain", emptyRemain},
		{"next before after", backwards},
		{"next equal to after", equal},
		{"gone in a whole-list answer", gone},
		{"changes: 3,000 titles and 2,000 gone, more to come", changes(3000, 2000, 900_000, s(last))},
		{"changes: 3,000 titles and 2,001 gone", changes(3000, 2001, 900_000, s(last))},
		{"changes: 5,000 gone, none changed", changes(0, 5000, 600_000, s(last))},
		{"changes: a short page with a next", changes(10, 0, 5_000, s(last))},
		{"changes: the last page", changes(10, 3, 5_000, nil)},
		{"changes: nothing changed", changes(0, 0, 40, nil)},
		{"changes: 3 MiB and one byte", changes(900, 0, catalogPageBytes+1, s(last))},
		{"changes: next empty", changes(10, 0, 5_000, s(""))},
	}
	var out []catalogPageCase
	for _, x := range list {
		ok, r := reason(catalogCheckPage(x.p))
		out = append(out, catalogPageCase{Name: x.name, catalogPage: x.p, Valid: ok, Reason: r, Caller: catalogCallerStep(x.p, catalogAnswerBytes)})
	}
	return out
}

// catalogOpaqueVerdicts are opaque parts of keys (MSFP Media listing
// section 4.2).
func catalogOpaqueVerdicts() []verdict {
	var out []verdict
	for _, t := range []string{"q3Zp0Lw8", "a", "Z", "0", "_", "-", "A-z_09", strings.Repeat("x", 64), strings.Repeat("x", 65),
		"", "a.b", "a/b", "a b", "a%20b", "a+b", "a=", "é", "a\tb", ".", "..", "x" + strings.Repeat("Y", 62) + "-"} {
		ok, r := reason(catalogCheckOpaque(t))
		out = append(out, verdict{Text: t, Valid: ok, Reason: r})
	}
	return out
}

// catalogImageCases are image calls, their answers and the images they
// give (MSFP Media listing section 4.4, fetching sections 1 and 3.4).
func catalogImageCases() []catalogImageCase {
	var out []catalogImageCase
	both := []string{"video", "music"}
	offered := []catalogOffered{
		{"movie/local/q3Zp0Lw8", true}, {"series/local/Hk2v9TnA", true}, {"movie/local/NoPic01", false},
		{"series/local/Hk2v9TnA/s1", false}, {"movie/tmdb/949", false},
		{"artist/local/Ar34x", true}, {"album/local/Ab12y", true},
	}
	req := func(name string, parts []string, body string) {
		st, ty := catalogImageRequest(parts, offered, []byte(body))
		out = append(out, catalogImageCase{Name: name, Side: "request", Parts: parts, Offered: offered, Body: body, Status: st, Type: ty})
	}
	req("a local film with an image", both, `{"title":"movie/local/q3Zp0Lw8"}`)
	req("a local series with an image, video on only", []string{"video"}, `{"title":"series/local/Hk2v9TnA"}`)
	req("a local artist with an image, music on only", []string{"music"}, `{"title":"artist/local/Ar34x"}`)
	req("a local album with an image, an unknown member ignored", both, `{"title":"album/local/Ab12y","size":"big"}`)
	req("a local film without an image", both, `{"title":"movie/local/NoPic01"}`)
	req("a season of a local series", both, `{"title":"series/local/Hk2v9TnA/s1"}`)
	req("a title that isn't local", both, `{"title":"movie/tmdb/949"}`)
	req("a local title not offered to the caller", both, `{"title":"movie/local/Other99"}`)
	req("a key in another case", both, `{"title":"movie/local/Q3ZP0LW8"}`)
	req("a music title while only video is on", []string{"video"}, `{"title":"album/local/Ab12y"}`)
	req("a video title while only music is on", []string{"music"}, `{"title":"movie/local/q3Zp0Lw8"}`)
	req("no content part with local titles on", []string{}, `{"title":"movie/local/q3Zp0Lw8"}`)
	req("no content part on, a malformed body", []string{}, `{}`)
	req("title missing", both, `{}`)
	req("title not a string", both, `{"title":949}`)
	req("title null", both, `{"title":null}`)
	req("title an array", both, `{"title":["movie/local/q3Zp0Lw8"]}`)
	req("not an object", both, `["movie/local/q3Zp0Lw8"]`)
	req("not JSON", both, `{"title":"movie/local/q3Zp0Lw8"`)
	req("title twice", both, `{"title":"movie/local/q3Zp0Lw8","title":"movie/local/NoPic01"}`)
	req("title in another case: an unknown member", both, `{"Title":"movie/local/q3Zp0Lw8"}`)

	const root = "https://a.example.org/api/v1/stream/"
	const proot = "https://a.example.org/media/api/v1/stream/"
	ticket := strings.Repeat("Tk7_-", 4) + "Q"
	ans := func(name, r, body string) {
		t, err := catalogImageAnswer([]byte(body))
		ok, why := reason(err)
		u := ""
		if ok {
			u = catalogImageURL(r, t)
		}
		out = append(out, catalogImageCase{Name: name, Side: "answer", StreamRoot: r, Body: body, Valid: &ok, Ticket: t, URL: u, Reason: why})
	}
	tk := func(t string) string { return fmt.Sprintf(`{"ticket":%q}`, t) }
	ans("the exact form", root, tk(ticket))
	ans("a stream root with a prefix: the URL under it", proot, tk(ticket))
	ans("a ticket of 1 character", root, tk("x"))
	ans("a ticket of 64 characters", root, tk(strings.Repeat("A", 64)))
	ans("a ticket of 65 characters", root, tk(strings.Repeat("A", 65)))
	ans("an empty ticket", root, tk(""))
	ans("a ticket with a dot", root, tk("a.b"))
	ans("a ticket with a percent", root, tk("a%41"))
	ans("a ticket with a slash", root, tk("a/b"))
	ans("a URL in place of a ticket", root, tk(root+ticket+"/image"))
	ans("a url member only, as before: refused", root, fmt.Sprintf(`{"url":%q}`, root+ticket+"/image"))
	ans("a url beside the ticket: ignored, the URL built", root, fmt.Sprintf(`{"ticket":%q,"url":%q}`, ticket, "https://b.example.org/x"))
	ans("ticket absent", root, `{}`)
	ans("ticket not a string", root, `{"ticket":1}`)
	ans("ticket null", root, `{"ticket":null}`)
	ans("not an object", root, `[]`)
	ans("not JSON", root, `{"ticket":"`+ticket+`"`)
	ans("ticket twice", root, `{"ticket":"`+ticket+`","ticket":"x"}`)
	ans("an unknown member ignored", root, `{"ticket":"`+ticket+`","expires":600}`)

	img := func(name string, head []byte, size int) {
		f, err := catalogCheckImage(head, size)
		ok, why := reason(err)
		out = append(out, catalogImageCase{Name: name, Side: "image", Hex: hex.EncodeToString(head), Size: size, Valid: &ok, Format: f, Reason: why})
	}
	notIHDR := append(append([]byte{}, catalogPNGSignature...), 0, 0, 0, 4, 'g', 'A', 'M', 'A', 0, 0, 0xb1, 0x8f, 0, 0, 0, 0)
	img("a PNG, 640 by 360", catalogPNG(640, 360), 120_000)
	img("a PNG of 4,096 by 4,096 and 1 MiB exactly", catalogPNG(4096, 4096), catalogImageBytes)
	img("a PNG of 1 MiB and one byte", catalogPNG(640, 360), catalogImageBytes+1)
	img("a PNG 4,097 wide", catalogPNG(4097, 100), 120_000)
	img("a PNG 4,097 tall", catalogPNG(100, 4097), 120_000)
	img("a PNG 0 wide", catalogPNG(0, 100), 120_000)
	img("a PNG 1 by 1", catalogPNG(1, 1), 70)
	img("a PNG whose first chunk isn't IHDR", notIHDR, 120_000)
	img("a PNG signature cut short", catalogPNGSignature[:7], 120_000)
	img("a baseline JPEG, 1920 by 1080", catalogJPEG(0xc0, 1920, 1080, false), 300_000)
	img("a progressive JPEG after a DHT", catalogJPEG(0xc2, 800, 1200, true), 300_000)
	img("a JPEG of 4,096 by 4,096 and 1 MiB exactly", catalogJPEG(0xc0, 4096, 4096, false), catalogImageBytes)
	img("a JPEG 4,097 wide", catalogJPEG(0xc0, 4097, 10, false), 300_000)
	img("a JPEG of height 0", catalogJPEG(0xc0, 100, 0, false), 300_000)
	img("a JPEG of 1 MiB and one byte", catalogJPEG(0xc0, 640, 480, false), catalogImageBytes+1)
	img("a JPEG with no frame header before its scan", []byte{0xff, 0xd8, 0xff, 0xda, 0, 8, 1, 1, 0, 0, 0x3f, 0}, 300_000)
	img("a JPEG header cut short", catalogJPEG(0xc0, 640, 480, false)[:25], 300_000)
	img("a GIF", []byte("GIF89a\x40\x01\xf0\x00"), 50_000)
	img("a WebP", []byte("RIFF\x10\x00\x00\x00WEBPVP8 "), 50_000)
	img("an SVG", []byte(`<svg xmlns="http://www.w3.org/2000/svg"/>`), 41)
	img("empty", nil, 0)
	return out
}

// nameVerdicts are media file and track names (fetching section 1).
func nameVerdicts() []verdict {
	var out []verdict
	for _, n := range []string{"master.m3u8", "s0.mp4", "file", "s3", "a.b-c_d", "...", ".hidden",
		".", "..", "", "a/b", "a%2Fb", "a b", "é", strings.Repeat("a", 64), strings.Repeat("a", 65)} {
		ok, r := reason(checkMediaName(n))
		out = append(out, verdict{Text: n, Valid: ok, Reason: r})
	}
	return out
}

// titleRequestCase is a case of titleRequests (MSFP Media listing
// sections 3, 3.3 and 3.6).
type titleRequestCase struct {
	Name   string   `json:"name"`
	Parts  []string `json:"parts"`
	Body   string   `json:"body"`
	Valid  bool     `json:"valid"`
	Status int      `json:"status"`
	Type   string   `json:"type,omitempty"`
	Output string   `json:"output,omitempty"`
	Reason string   `json:"reason,omitempty"`
}

// titleOffer is what the source of titleRequests holds.
func titleOffer() listingOffer {
	n := func(v int64) *int64 { return &v }
	const artist, album = "artist/mb/0a000000-0000-4000-8000-000000000001", "album/mb/0b000000-0000-4000-8000-000000000002"
	f1, f2, m3, h9 := []string{"Lf1"}, []string{"Lf2"}, []string{"Lm3"}, []string{"Lh9"}
	return listingOffer{
		Visible: []string{"Lf1", "Lf2", "Lm3"},
		Titles: []listingTitle{
			{Key: "movie/tmdb/550", Libraries: f1},
			{Key: "movie/tmdb/550/x/Tr7aQ1", Libraries: f1},
			{Key: "movie/tmdb/603", Libraries: []string{"Lf2", "Lf1"}},
			{Key: "movie/tmdb/680", Libraries: h9},
			{Key: "movie/tmdb/680/x/Hx1", Libraries: h9},
			{Key: "movie/local/q3Zp0Lw8", Libraries: f1},
			{Key: "series/tmdb/1399", Libraries: f2},
			{Key: "series/tmdb/1399/x/Ft2", Libraries: f2},
			{Key: "series/tmdb/1399/s1", Libraries: f2},
			{Key: "series/tmdb/1399/s1/x/Bt1", Libraries: f2},
			{Key: "series/tmdb/1399/s2", Libraries: f2},
			{Key: "series/tmdb/1399/e63056", Libraries: f2, Season: n(1)},
			{Key: "series/tmdb/1399/e63057", Libraries: f2, Season: n(1)},
			{Key: "series/tmdb/1399/e63100", Libraries: f2, Season: n(2)},
			{Key: "series/tvdb/81189", Libraries: f2},
			{Key: "series/tvdb/81189/s1", Libraries: f2},
			{Key: "series/tvdb/81189/s1/e1", Libraries: f2},
			{Key: "series/tvdb/81189/a5", Libraries: f2},
			{Key: artist, Libraries: m3},
			{Key: album, Libraries: m3, Artists: []string{artist}},
			{Key: "track/mb/0c000000-0000-4000-8000-000000000003", Libraries: m3, Album: album},
			{Key: "track/mb/0c000000-0000-4000-8000-000000000004", Libraries: m3, Album: album},
			{Key: "track/local/Tl5Kp2", Libraries: m3},
		},
	}
}

// titleRequestCases are titles requests (MSFP Media listing sections 3,
// 3.3 and 3.6).
func titleRequestCases() []titleRequestCase {
	both, video := []string{"video", "music"}, []string{"video"}
	long := `"` + strings.Repeat("s", 513) + `"`
	list := []struct {
		name  string
		parts []string
		body  string
	}{
		{"libraries absent: every library the caller may see", both, `{}`},
		{"libraries absent, after the first page's last key", both, `{"after":"series/tmdb/1399/s2"}`},
		{"one library", both, `{"libraries":["Lf1"]}`},
		{"a title in two libraries, both asked: the first in byte order", both, `{"libraries":["Lf2","Lf1"]}`},
		{"a title in two libraries, one asked: that one", both, `{"libraries":["Lf2"]}`},
		{"a library the caller may not see: ignored", both, `{"libraries":["Lh9"]}`},
		{"libraries empty: nothing", both, `{"libraries":[]}`},
		{"libraries that isn't an array: 404", both, `{"libraries":"Lf1"}`},
		{"libraries with a number: 404", both, `{"libraries":["Lf1",2]}`},
		{"libraries with a null entry: 404", both, `{"libraries":[null]}`},
		{"libraries with a null beside a library: 404", both, `{"libraries":[null,"Lf1"]}`},
		{"libraries null: 404", both, `{"libraries":null}`},
		{"kind movie", both, `{"kind":"movie"}`},
		{"kind extra: every extra", both, `{"kind":"extra"}`},
		{"kind episode, one library", both, `{"kind":"episode","libraries":["Lf2"]}`},
		{"kind track", both, `{"kind":"track"}`},
		{"kind album with music off: none", video, `{"kind":"album"}`},
		{"kind film, a token that is no kind: none, not a refusal", both, `{"kind":"film"}`},
		{"kind in capitals, not a token: 404", both, `{"kind":"Movie"}`},
		{"kind empty, not a token: 404", both, `{"kind":""}`},
		{"kind that isn't a string: 404", both, `{"kind":["movie"]}`},
		{"under a film: its extras", both, `{"under":"movie/tmdb/550"}`},
		{"under a series: its seasons, its own extras, its episodes by absolute number", both, `{"under":"series/tvdb/81189"}`},
		{"under a TMDB series: its seasons and its extras, not its episodes by TMDB episode ID", both, `{"under":"series/tmdb/1399"}`},
		{"under a season: its episodes by their TMDB episode ID and place.season, its extras", both, `{"under":"series/tmdb/1399/s1"}`},
		{"under another season", both, `{"under":"series/tmdb/1399/s2"}`},
		{"under a season of a tvdb series: its episodes keyed under it", both, `{"under":"series/tvdb/81189/s1"}`},
		{"under an album: its tracks", both, `{"under":"album/mb/0b000000-0000-4000-8000-000000000002"}`},
		{"under an artist: its albums", both, `{"under":"artist/mb/0a000000-0000-4000-8000-000000000001"}`},
		{"under an episode: none", both, `{"under":"series/tmdb/1399/e63056"}`},
		{"under a track: none", both, `{"under":"track/local/Tl5Kp2"}`},
		{"under a film in a library the caller may not see: none", both, `{"under":"movie/tmdb/680"}`},
		{"under a key the source doesn't hold: none", both, `{"under":"movie/tmdb/9999"}`},
		{"under a string in no key form: none, not a refusal", both, `{"under":"series/tmdb/1399/s01"}`},
		{"under and kind: both filters", both, `{"under":"series/tmdb/1399/s1","kind":"extra"}`},
		{"under and libraries: both", both, `{"under":"movie/tmdb/550","libraries":["Lf2"]}`},
		{"under with since: always the whole list", both, `{"under":"series/tmdb/1399/s1","since":42}`},
		{"kind with since: may be changes", both, `{"kind":"movie","since":42}`},
		{"since 0: the whole list", both, `{"since":0}`},
		{"a negative since: as 0", both, `{"since":-5}`},
		{"since as a string: 404", both, `{"since":"42"}`},
		{"since with a fraction: 404", both, `{"since":4.5}`},
		{"under of 512 bytes: none", both, `{"under":"` + strings.Repeat("s", 512) + `"}`},
		{"under over 512 bytes: 404", both, `{"under":` + long + `}`},
		{"after over 512 bytes: 404", both, `{"after":` + long + `}`},
		{"under that isn't a string: 404", both, `{"under":7}`},
		{"under null: 404", both, `{"under":null}`},
		{"unknown members ignored", both, `{"kind":"series","sort":"name"}`},
		{"a body that isn't an object: 404", both, `["Lf1"]`},
		{"a member twice, not I-JSON: 404", both, `{"kind":"movie","kind":"track"}`},
	}
	offer := titleOffer()
	var out []titleRequestCase
	for _, c := range list {
		a, err := listingRequest(offer, c.parts, []byte(c.body))
		tc := titleRequestCase{Name: c.name, Parts: c.parts, Body: c.body, Status: 200}
		tc.Valid, tc.Reason = reason(err)
		if err != nil {
			tc.Status, tc.Type = 404, "not-found"
		} else {
			tc.Output = string(playbackEncode(a))
		}
		out = append(out, tc)
	}
	return out
}
