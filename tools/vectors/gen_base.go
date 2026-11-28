package main

// The cases of base sections 2.1 (text encodings) and 2.2 (JSON).

import (
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"
	"unicode/utf8"
)

// b64 is base64url without padding (base section 2.1).
var b64 = base64.RawURLEncoding

// checkBase64url applies base section 2.1 to a value of n bytes: only
// A-Z a-z 0-9 - _, no padding, no white space, the unused bits of the last
// character zero (re-encoding the bytes gives the same text), and the
// length the value fixes.
func checkBase64url(text string, n int) error {
	for _, c := range []byte(text) {
		if !(c >= 'A' && c <= 'Z' || c >= 'a' && c <= 'z' || c >= '0' && c <= '9' || c == '-' || c == '_') {
			return fmt.Errorf("character %q outside the alphabet", c)
		}
	}
	if want := b64.EncodedLen(n); len(text) != want {
		return fmt.Errorf("%d characters, not %d for %d bytes", len(text), want, n)
	}
	b, err := b64.DecodeString(text)
	if err != nil || b64.EncodeToString(b) != text {
		return errors.New("unused bits are not zero")
	}
	return nil
}

// base64Case is a case of base64url: the text, and the bytes the value
// holds (its fixed length).
type base64Case struct {
	Name   string `json:"name"`
	Text   string `json:"text"`
	Bytes  int    `json:"bytes"`
	Valid  bool   `json:"valid"`
	Reason string `json:"reason,omitempty"`
}

func base64Cases() []base64Case {
	b32 := make([]byte, 32)
	for i := range b32 {
		b32[i] = byte(0xc0 + i)
	}
	b16, b64b := b32[:16], append(append([]byte{}, b32...), b32...)
	t32, t16, t64 := b64.EncodeToString(b32), b64.EncodeToString(b16), b64.EncodeToString(b64b)
	// The last character with one unused bit set: 32 bytes leave 4
	// unused bits, 16 bytes 4 as well.
	flip := func(t string) string {
		last := strings.IndexByte("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_", t[len(t)-1])
		return t[:len(t)-1] + string("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"[last|1])
	}
	in := []struct {
		name, text string
		n          int
	}{
		{"32 bytes, 43 characters", t32, 32},
		{"16 bytes, 22 characters", t16, 16},
		{"64 bytes, 86 characters", t64, 64},
		{"32 bytes, a nonzero unused bit in the last character", flip(t32), 32},
		{"16 bytes, a nonzero unused bit in the last character", flip(t16), 16},
		{"32 bytes, padded", t32 + "=", 32},
		{"32 bytes, a space inside", t32[:20] + " " + t32[20:], 32},
		{"32 bytes, a line feed at the end", t32 + "\n", 32},
		{"32 bytes, the standard alphabet's + and /", t32[:5] + "+/" + t32[7:], 32},
		{"31 bytes where 32 are fixed", b64.EncodeToString(b32[:31]), 32},
		{"33 bytes where 32 are fixed", b64.EncodeToString(append(append([]byte{}, b32...), 0)), 32},
		{"16 bytes where 32 are fixed", t16, 32},
	}
	var out []base64Case
	for _, c := range in {
		ok, r := reason(checkBase64url(c.text, c.n))
		out = append(out, base64Case{Name: c.name, Text: c.text, Bytes: c.n, Valid: ok, Reason: r})
	}
	return out
}

func hexVerdicts() []verdict {
	var out []verdict
	for _, c := range []struct{ name, text string }{
		{"lowercase", "00ff7a"},
		{"one character", "0"},
		{"empty", ""},
		{"a SHA-256, 64 characters", fmt.Sprintf("%x", sha256.Sum256(nil))},
		{"uppercase", "00FF7A"},
		{"a mixed case", "00Ff7a"},
		{"a letter past f", "00fg"},
		{"a 0x prefix", "0x00ff"},
		{"a space", "00 ff"},
	} {
		ok, r := reason(checkHex(c.text))
		out = append(out, verdict{Name: c.name, Text: c.text, Valid: ok, Reason: r})
	}
	return out
}

func decimalVerdicts() []verdict {
	var out []verdict
	for _, c := range []struct{ name, text string }{
		{"zero", "0"},
		{"a number", "42"},
		{"2^53 - 1", "9007199254740991"},
		{"2^53", "9007199254740992"},
		{"a leading zero", "007"},
		{"a sign", "-1"},
		{"a plus sign", "+1"},
		{"white space before", " 1"},
		{"white space after", "1 "},
		{"a fraction", "1.5"},
		{"an exponent", "1e3"},
		{"empty", ""},
	} {
		_, err := checkDecimal(c.text)
		ok, r := reason(err)
		out = append(out, verdict{Name: c.name, Text: c.text, Valid: ok, Reason: r})
	}
	return out
}

// jsonVerdicts are bodies as base section 2.2 judges them: I-JSON or not.
// A body that isn't printable ASCII is given as hex.
func jsonVerdicts() []verdict {
	var out []verdict
	for _, c := range []struct{ name, body string }{
		{"an object", `{"title":"movie/tmdb/949"}`},
		{"an empty object", `{}`},
		{"an array at the top: not an object", `["a","b"]`},
		{"a string at the top", `"movie/tmdb/949"`},
		{"a number at the top", `1`},
		{"null at the top", `null`},
		{"true at the top", `true`},
		{"false at the top", `false`},
		{"an array in an object", `{"a":["a","b"]}`},
		{"a value at level 64, the deepest", deep(64, "{\"a\":", "}")},
		{"a value at level 65", deep(65, "{\"a\":", "}")},
		{"a value at level 64 in arrays", "{\"a\":" + deep(63, "[", "]") + "}"},
		{"a value at level 65 in arrays", "{\"a\":" + deep(64, "[", "]") + "}"},
		{"1e308, within a double's range", `{"a":1e308}`},
		{"the largest double", `{"a":1.7976931348623157e308}`},
		{"1e400, past a double's range", `{"a":1e400}`},
		{"-1e400, past a double's range", `{"a":-1e400}`},
		{"an integer of 400 digits, past a double's range", `{"a":` + "1" + strings.Repeat("0", 399) + `}`},
		{"0.1, which a double holds only roughly", `{"a":0.1}`},
		{"1e-400, too small for a double: 0", `{"a":1e-400}`},
		{"white space between tokens: space, tab, line feed, carriage return", "{ \"a\" :\t[1 ,\r\n2] }"},
		{"white space before and after the value", " \n{}\n "},
		{"a form feed between tokens: not JSON white space", "{\"a\":\f1}"},
		{"a no-break space between tokens", "{\"a\": 1}"},
		{"a member name twice", `{"a":1,"a":2}`},
		{"a member name twice, once escaped", `{"title":"x","title":"y"}`},
		{"a member name twice in a nested object", `{"a":{"b":1,"b":1}}`},
		{"the same name in two objects", `{"a":{"b":1},"c":{"b":2}}`},
		{"two names that differ in case", `{"Title":"x","title":"y"}`},
		{"a surrogate pair, escaped", `{"a":"🎬"}`},
		{"a lone high surrogate, escaped", `{"a":"\ud800"}`},
		{"a lone low surrogate, escaped", `{"a":"\udc00"}`},
		{"a high surrogate followed by another escape", `{"a":"\ud800A"}`},
		{"a surrogate in UTF-8 (ED A0 80)", "{\"a\":\"\xed\xa0\x80\"}"},
		{"a noncharacter, escaped (U+FFFF)", `{"a":"￿"}`},
		{"a noncharacter, escaped (U+FDD0)", `{"a":"﷐"}`},
		{"a noncharacter in UTF-8 (U+FFFE)", "{\"a\":\"\xef\xbf\xbe\"}"},
		{"a noncharacter in UTF-8 (U+1FFFF)", "{\"a\":\"\xf0\x9f\xbf\xbf\"}"},
		{"a noncharacter as a pair of escapes (U+10FFFF)", `{"a":"􏿿"}`},
		{"a character in UTF-8", "{\"a\":\"é\"}"},
		{"invalid UTF-8", "{\"a\":\"\xff\"}"},
		{"an overlong UTF-8 form", "{\"a\":\"\xc0\xaf\"}"},
		{"a byte order mark", "\xef\xbb\xbf{}"},
		{"a control character in a string", "{\"a\":\"x\ty\"}"},
		{"an escaped control character", `{"a":"x\ty\u0000"}`},
		{"an unknown escape", `{"a":"\x"}`},
		{"null in a member", `{"a":null}`},
		{"a number with a fraction", `{"a":2.5}`},
		{"a number with an exponent", `{"a":1e3}`},
		{"-0", `{"a":-0}`},
		{"a leading zero", `{"a":01}`},
		{"a plus sign", `{"a":+1}`},
		{"a fraction without digits", `{"a":1.}`},
		{"text after the value", `{}{}`},
		{"a comma after the last member", `{"a":1,}`},
		{"single quotes", `{'a':1}`},
		{"an unterminated object", `{"a":1`},
		{"an empty body", ``},
	} {
		v := verdict{Name: c.name, Text: c.body}
		if !printableASCII(c.body) {
			v.Text, v.Hex = "", hex.EncodeToString([]byte(c.body))
		}
		v.Valid, v.Reason = reason(checkBody([]byte(c.body)))
		out = append(out, v)
	}
	return out
}

// integerVerdicts are numbers, as they appear in a body, where an integer
// is expected (base section 2.2).
func integerVerdicts() []verdict {
	var out []verdict
	for _, c := range []struct{ name, text string }{
		{"zero", "0"},
		{"a number", "120"},
		{"a negative number", "-1"},
		{"2^53 - 1", "9007199254740991"},
		{"-(2^53 - 1)", "-9007199254740991"},
		{"2^53", "9007199254740992"},
		{"-2^53", "-9007199254740992"},
		{"-0", "-0"},
		{"a fraction of zero", "1.0"},
		{"a fraction", "2.5"},
		{"an exponent", "1e3"},
		{"an exponent in capitals", "1E3"},
		{"an exponent that makes an integer of a fraction", "2.5e1"},
	} {
		ok, r := reason(checkInteger(c.text))
		out = append(out, verdict{Name: c.name, Text: c.text, Valid: ok, Reason: r})
	}
	return out
}

func printableASCII(s string) bool {
	if !utf8.ValidString(s) {
		return false
	}
	for _, c := range []byte(s) {
		if c < 0x20 || c > 0x7e {
			return false
		}
	}
	return true
}

// deep is a body whose innermost value, 1, is at level n: n holders, the
// outermost at level 0.
func deep(n int, open, close string) string {
	return strings.Repeat(open, n) + "1" + strings.Repeat(close, n)
}
