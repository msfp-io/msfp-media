package main

// verifyAll reads the vector files back and re-checks every value from
// the files' own fields: keys from seeds, codes from their parts,
// messages rebuilt from their fields, every signature under the strict
// rules, every verdict against this program's checks.

import (
	"encoding/hex"
	"encoding/json"
	"fmt"
)

func verifyAll(read func(string) []byte) []error {
	var errs []error
	bad := func(format string, a ...any) { errs = append(errs, fmt.Errorf(format, a...)) }
	load := func(rel string) obj {
		var o obj
		b := read(rel)
		if err := checkIJSON(b); err != nil {
			bad("%s: %v", rel, err)
		}
		if err := json.Unmarshal(b, &o); err != nil {
			bad("%s: %v", rel, err)
		}
		return o
	}
	cases := func(file, list string) []obj {
		var out []obj
		l, _ := load(file)[list].([]any)
		if len(l) == 0 {
			bad("%s: no %s", file, list)
		}
		for _, v := range l {
			if x, ok := v.(obj); ok {
				out = append(out, x)
			}
		}
		return out
	}
	verdicts := func(file, list string, f func(obj) error) {
		for _, x := range cases(file, list) {
			err := f(x)
			if (err == nil) != (x["valid"] == true) {
				bad("%s: %s %q%q: the file says valid=%v, the check says %v", file, list, str(x, "name"), str(x, "text"), x["valid"], err)
			}
		}
	}
	text := func(x obj) []byte {
		if h := str(x, "hex"); h != "" {
			b, _ := hex.DecodeString(h)
			return b
		}
		return []byte(str(x, "text"))
	}

	// base.json
	for _, x := range cases("v0/base.json", "languageCodes") {
		got, err := sentTag(str(x, "text"))
		if (err == nil) != (x["valid"] == true) || got != str(x, "output") {
			bad("v0/base.json: languageCodes %q: the file says valid=%v, output %q; the rules give %v, %q", str(x, "text"), x["valid"], str(x, "output"), err, got)
		}
	}

	// base.json: the encodings of section 2.1 and the JSON of 2.2, each
	// verdict and reason again; a valid body is JSON to Go's reader too,
	// and a valid base64url value decodes to its bytes.
	same := func(list string, x obj, err error) {
		if (err == nil) != (x["valid"] == true) || !sameReason(err, x) {
			bad("v0/base.json: %s %q: the file says valid=%v %q; the rules give %v", list, str(x, "name"), x["valid"], str(x, "reason"), err)
		}
	}
	for _, x := range cases("v0/base.json", "base64url") {
		err := checkBase64url(str(x, "text"), int(num(x, "bytes")))
		same("base64url", x, err)
		if b, e := b64.DecodeString(str(x, "text")); err == nil && (e != nil || len(b) != int(num(x, "bytes"))) {
			bad("v0/base.json: base64url %q: valid, but not %d bytes", str(x, "name"), num(x, "bytes"))
		}
	}
	for _, x := range cases("v0/base.json", "hex") {
		same("hex", x, checkHex(str(x, "text")))
	}
	for _, x := range cases("v0/base.json", "decimals") {
		_, err := checkDecimal(str(x, "text"))
		same("decimals", x, err)
	}
	for _, x := range cases("v0/base.json", "json") {
		body := text(x)
		err := checkBody(body)
		same("json", x, err)
		if err == nil && !json.Valid(body) {
			bad("v0/base.json: json %q: valid, but not JSON to Go's reader", str(x, "name"))
		}
		if x["hex"] != nil && printableASCII(string(body)) {
			bad("v0/base.json: json %q: hex for printable ASCII", str(x, "name"))
		}
	}
	for _, x := range cases("v0/base.json", "integers") {
		same("integers", x, checkInteger(str(x, "text")))
	}

	// fetching.json and video.json: the checks of media.go.
	verdicts("v0/fetching.json", "mediaNames", func(x obj) error { return checkMediaName(str(x, "text")) })
	verdicts("v0/fetching.json", "hls", func(x obj) error { return checkPlaylist([]byte(str(x, "text"))) })
	verdicts("v0/video.json", "pgs", func(x obj) error { return checkPGS(text(x)) })
	for _, x := range cases("v0/video.json", "webvtt") {
		got, err := rebuildVTT(text(x))
		if (err == nil) != (x["valid"] == true) || string(got) != str(x, "output") {
			bad("v0/video.json: webvtt %q: the file says valid=%v, output %q; the rules give %v, %q", str(x, "name"), x["valid"], str(x, "output"), err, got)
		}
	}

	// music.json
	mf := load("v0/music.json")
	var libs []string
	for _, l := range mf["libraries"].([]any) {
		libs = append(libs, l.(string))
	}
	for _, x := range cases("v0/music.json", "keys") {
		kind, err := checkMusicKey(str(x, "text"))
		if (err == nil) != (x["valid"] == true) || kind != str(x, "kind") {
			bad("v0/music.json: key %q: the file says valid=%v, kind %q; the rules give %v, %q", str(x, "text"), x["valid"], str(x, "kind"), err, kind)
		}
	}
	for _, x := range cases("v0/music.json", "titles") {
		got, err := keepMusicTitle([]byte(str(x, "text")), libs)
		if (err == nil) != (x["valid"] == true) || string(got) != str(x, "output") {
			bad("v0/music.json: title %q: the file says valid=%v, output %q; the rules give %v, %q", str(x, "name"), x["valid"], str(x, "output"), err, got)
		}
		if err == nil {
			if e := checkIJSON(got); e != nil {
				bad("v0/music.json: title %q: output: %v", str(x, "name"), e)
			}
		}
	}

	// video.json
	videoFile := load("v0/video.json")
	var vlibs []string
	for _, l := range videoFile["libraries"].([]any) {
		vlibs = append(vlibs, l.(string))
	}
	for _, x := range cases("v0/video.json", "titles") {
		got, err := keepVideoTitle([]byte(str(x, "text")), vlibs)
		if (err == nil) != (x["valid"] == true) || string(got) != str(x, "output") {
			bad("v0/video.json: title %q: the file says valid=%v, output %q; the rules give %v, %q", str(x, "name"), x["valid"], str(x, "output"), err, got)
		}
		if err == nil {
			if e := checkIJSON(got); e != nil {
				bad("v0/video.json: title %q: output: %v", str(x, "name"), e)
			}
		}
	}

	// Each document checks its own vectors in its own file.
	errs = append(errs, verifyBase(read)...)
	errs = append(errs, verifyListing(read)...)
	errs = append(errs, verifyVideo(read)...)
	errs = append(errs, verifyMusic(read)...)
	errs = append(errs, verifyMedia(read)...)
	errs = append(errs, verifyPlaying(read)...)
	errs = append(errs, verifyExpected(read)...)
	return errs
}
