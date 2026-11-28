package rules

import (
	"regexp"
	"strings"
)

// groupName is a case group as the text names it: `titlePages`.
var groupName = regexp.MustCompile("`([a-z][A-Za-z0-9]*)`")

// looksLikeGroup tells a name of a group's form (camelCase, or a plural)
// from the other words the text puts in backticks.
func looksLikeGroup(s string) bool {
	return strings.ToLower(s) != s || strings.HasSuffix(s, "s") && len(s) > 3
}

// paragraphs splits a document at blank lines, and each table into its
// rows.
func paragraphs(doc string) []string {
	var out []string
	for _, p := range strings.Split(doc, "\n\n") {
		if strings.HasPrefix(strings.TrimSpace(p), "|") {
			out = append(out, strings.Split(p, "\n")...)
			continue
		}
		out = append(out, p)
	}
	return out
}

// tail is the rest of the sentence after the last link of a paragraph,
// when link i is the last: the groups named there are that link's ("from
// [x.json], `a`").
func tail(para string, links [][]int, i int) string {
	if i < len(links)-1 {
		return ""
	}
	rest := para[links[i][1]:]
	for _, end := range []string{". ", ".\n"} {
		if j := strings.Index(rest, end); j >= 0 {
			rest = rest[:j]
		}
	}
	return rest
}

// sentenceEnd is the last sentence of a text: the groups a link takes are
// those of the sentence that holds it.
func sentenceEnd(s string) string {
	for _, end := range []string{". ", ".\n"} {
		if j := strings.LastIndex(s, end); j >= 0 {
			s = s[j+len(end):]
		}
	}
	return s
}
