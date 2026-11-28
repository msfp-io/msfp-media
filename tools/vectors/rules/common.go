package rules

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"strconv"
	"strings"
	"unicode"
)

// mediaType is the type/subtype of a Content-Type value, lowercase,
// without parameters or white space; "-" for an absent header.
func mediaType(ct string) string {
	if i := strings.IndexByte(ct, ';'); i >= 0 {
		ct = ct[:i]
	}
	ct = strings.ToLower(strings.TrimSpace(ct))
	if ct == "" {
		return "-"
	}
	return ct
}

// encode writes a vector file: two-space indents, no HTML escaping, a
// final line feed.
func encode(v any) []byte {
	var buf bytes.Buffer
	e := json.NewEncoder(&buf)
	e.SetEscapeHTML(false)
	e.SetIndent("", "  ")
	if err := e.Encode(v); err != nil {
		panic(err)
	}
	return buf.Bytes()
}

// openToken tells a token (MSFP Media base section 3): 1 to 32
// characters of a-z 0-9 . _ -. The value of an open field is kept when
// it is a token, known or not; when it isn't, an optional member is
// dropped alone and a required one takes its holder with it. Every
// part's open fields check their values with it.
func openToken(s string) bool {
	if len(s) < 1 || len(s) > 32 {
		return false
	}
	for _, c := range []byte(s) {
		if !(c >= 'a' && c <= 'z' || c >= '0' && c <= '9' || c == '.' || c == '_' || c == '-') {
			return false
		}
	}
	return true
}

// openTokenValue is v when it is a string and a token (openToken),
// else "": an open field keeps any token, known or not.
func openTokenValue(v any) string {
	if s, ok := v.(string); ok && openToken(s) {
		return s
	}
	return ""
}

// openTokenReason is openToken with the reason a value isn't a token.
func openTokenReason(s string) error {
	if len(s) < 1 || len(s) > 32 {
		return fmt.Errorf("%d bytes, not 1 to 32", len(s))
	}
	for _, c := range []byte(s) {
		if !openToken(string(c)) {
			return fmt.Errorf("byte %q outside a-z 0-9 . _ -", c)
		}
	}
	return nil
}

// openMediaType tells a media type (MSFP Media base section 3): an
// IANA-form media type, lowercase, exactly one /, no parameters, each
// half starting with a letter or a digit, at most 127 characters of
// a-z 0-9 . + - _ /. Fields that take one follow the rules of tokens:
// kept when unknown, dropped as malformed otherwise. Every part's
// media-type fields check their values with it.
func openMediaType(s string) bool {
	return openMediaTypeReason(s) == nil
}

// openMediaTypeValue is v when it is a string and a media type
// (openMediaType), else "".
func openMediaTypeValue(v any) string {
	if s, ok := v.(string); ok && openMediaType(s) {
		return s
	}
	return ""
}

// openMediaTypeReason is openMediaType with the reason a value isn't a
// media type.
func openMediaTypeReason(s string) error {
	if len(s) < 1 || len(s) > 127 {
		return fmt.Errorf("%d bytes, not 1 to 127", len(s))
	}
	for _, c := range []byte(s) {
		if !(c >= 'a' && c <= 'z' || c >= '0' && c <= '9' || c == '.' || c == '+' || c == '-' || c == '_' || c == '/') {
			return fmt.Errorf("byte %q outside a-z 0-9 . + - _ /", c)
		}
	}
	top, sub, ok := strings.Cut(s, "/")
	if !ok || strings.Contains(sub, "/") {
		return errors.New("not exactly one /")
	}
	alnum := func(h string) bool {
		return h != "" && (h[0] >= 'a' && h[0] <= 'z' || h[0] >= '0' && h[0] <= '9')
	}
	if !alnum(top) || !alnum(sub) {
		return errors.New("a half that doesn't start with a letter or a digit")
	}
	return nil
}

// verdict is a case of a list judged one value at a time: its text (or
// hex), whether it is valid, and why not.
type verdict struct {
	Name    string `json:"name,omitempty"`
	Text    string `json:"text,omitempty"`
	Hex     string `json:"hex,omitempty"`
	Valid   bool   `json:"valid"`
	Reason  string `json:"reason,omitempty"`
	Comment string `json:"comment,omitempty"`
}

// reason is an error as a case writes it: valid, or invalid with a reason.
func reason(err error) (bool, string) {
	if err == nil {
		return true, ""
	}
	return false, err.Error()
}

// maxInt is the largest integer carried: 2^53 - 1 (base section 2.2).
const maxInt = 1<<53 - 1

// checkDecimal applies the rules for a decimal integer in a header or
// a signed message.
func checkDecimal(text string) (int64, error) {
	if text == "" {
		return 0, errors.New("empty")
	}
	for _, c := range text {
		if c < '0' || c > '9' {
			return 0, fmt.Errorf("character %q is not a digit", c)
		}
	}
	if len(text) > 1 && text[0] == '0' {
		return 0, errors.New("a leading zero")
	}
	n, err := strconv.ParseInt(text, 10, 64)
	if err != nil || n > maxInt {
		return 0, errors.New("above 2^53 - 1")
	}
	return n, nil
}

// checkInteger applies the rules for a JSON integer, given the number's
// text as it appears in the body.
func checkInteger(text string) error {
	t := strings.TrimPrefix(text, "-")
	if t == "" {
		return errors.New("empty")
	}
	if strings.ContainsAny(t, ".eE") {
		return errors.New("a fraction or an exponent")
	}
	if text == "-0" {
		return errors.New("-0")
	}
	if _, err := checkDecimal(t); err != nil {
		return err
	}
	return nil
}

// checkMediaName applies the rule for a file or track name in a media URL
// (MSFP Media fetching section 1): 1 to 64 characters of A-Z a-z 0-9 . _ -,
// and never "." or "..", which a URL resolves as folders.
func checkMediaName(s string) error {
	if s == "." || s == ".." {
		return errors.New(`"." and ".." are not names`)
	}
	if len(s) < 1 || len(s) > 64 {
		return errors.New("not 1 to 64 characters")
	}
	for _, c := range []byte(s) {
		if !(c >= 'A' && c <= 'Z' || c >= 'a' && c <= 'z' || c >= '0' && c <= '9' || c == '.' || c == '_' || c == '-') {
			return errors.New("a character outside A-Z a-z 0-9 . _ -")
		}
	}
	return nil
}

// cleanName is base section 2.1's cleaning, with max code points
// instead of 80.
func cleanName(s string, max int) string {
	var b strings.Builder
	space := false
	for _, r := range s { // 1. runs of White_Space become one space
		if unicode.Is(unicode.White_Space, r) {
			if !space {
				b.WriteByte(' ')
			}
			space = true
			continue
		}
		space = false
		b.WriteRune(r)
	}
	t := strings.Map(func(r rune) rune { // 2. Cc and Cf removed
		if unicode.Is(unicode.Cc, r) || unicode.Is(unicode.Cf, r) {
			return -1
		}
		return r
	}, b.String())
	t = strings.Trim(t, " ") // 3. both ends trimmed
	if r := []rune(t); len(r) > max {
		t = string(r[:max]) // 4. cut, then trimmed again
	}
	return strings.Trim(t, " ")
}

type obj = map[string]any

func str(o obj, k string) string { s, _ := o[k].(string); return s }

func num(o obj, k string) int64 { f, _ := o[k].(float64); return int64(f) }

func sameReason(err error, x obj) bool {
	if err == nil {
		return str(x, "reason") == ""
	}
	return err.Error() == str(x, "reason")
}
