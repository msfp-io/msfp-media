package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"slices"
	"sort"
	"strings"
)

// vectorLink is a link of the text to a vector file: [..](<...>vectors/v0/<file>.json).
var vectorLink = regexp.MustCompile(`\]\(((?:\.\./)*vectors/(v0/[a-z]+\.json))\)`)

// verifyLinks checks the text against the files: every link to a vector
// file is relative, resolves from the document that holds it and names a
// file this program writes; the groups a paragraph names before such a
// link (`a` and `b` in [vectors/v0/x.json]) are groups of that file; and
// every group of every file is named so at least once.
func verifyLinks(read func(string) []byte) []error {
	var errs []error
	bad := func(format string, a ...any) { errs = append(errs, fmt.Errorf(format, a...)) }

	groups := map[string]map[string]bool{} // file -> its groups (true: an array of cases)
	for _, g := range generated {
		var f map[string]json.RawMessage
		if json.Unmarshal(read(g.path), &f) != nil {
			continue
		}
		groups[g.path] = map[string]bool{}
		for k, v := range f {
			var list []json.RawMessage
			isCases := json.Unmarshal(v, &list) == nil && len(list) > 0 && list[0][0] == '{'
			if k != "about" && len(v) > 0 && (v[0] == '[' || v[0] == '{') {
				groups[g.path][k] = isCases
			}
		}
	}
	named := map[string]map[string]bool{}

	docs, _ := filepath.Glob(filepath.Join(specDir, "*.md"))
	more, _ := filepath.Glob(filepath.Join(specDir, "v0", "*.md"))
	docs = append(docs, more...)
	if len(docs) == 0 {
		bad("no text found under %s (-spec)", specDir)
	}
	for _, doc := range docs {
		rel, _ := filepath.Rel(specDir, doc)
		b, err := os.ReadFile(doc)
		if err != nil {
			bad("%v", err)
			continue
		}
		if strings.Contains(string(b), "msfp-spec/blob/main/vectors") {
			bad("spec/%s: a link to MSFP's vectors; MSFP Media's are its own", rel)
		}
		for _, para := range paragraphs(string(b)) {
			from, carried := 0, ""
			links := vectorLink.FindAllStringSubmatchIndex(para, -1)
			for i, m := range links {
				target, file := para[m[2]:m[3]], para[m[4]:m[5]]
				// The link resolves from the document to vectors/<file>.
				want := path.Join("..", "vectors", file)
				if got := path.Join(path.Dir(filepath.ToSlash(filepath.Join("spec", rel))), target); got != path.Join("vectors", file) {
					bad("spec/%s: %s resolves to %s, not %s", rel, target, got, want)
				}
				g, ok := groups[file]
				if !ok {
					bad("spec/%s: links to %s, which this program doesn't write", rel, file)
					from = m[1]
					continue
				}
				if named[file] == nil {
					named[file] = map[string]bool{}
				}
				// The groups named since the last link, in the text
				// before this one.
				start := max(strings.LastIndex(para[:m[0]], "["), from)
				window := sentenceEnd(para[from:start])
				// "`a` in [x.json] and [y.json]": the names go on.
				if strings.TrimSpace(window) == "and" || strings.TrimSpace(window) == "," {
					window = carried
				}
				window += " " + tail(para, links, i)
				carried = window
				strict := strings.Contains(window, "Test cases") || strings.Contains(window, "test cases")
				for _, n := range groupName.FindAllStringSubmatch(window, -1) {
					if _, ok := g[n[1]]; ok {
						named[file][n[1]] = true
					} else if strict && looksLikeGroup(n[1]) {
						bad("spec/%s: names `%s` in %s, which has no such group", rel, n[1], file)
					}
				}
				from = m[1]
			}
		}
	}
	files := make([]string, 0, len(groups))
	for f := range groups {
		files = append(files, f)
	}
	sort.Strings(files)
	for _, f := range files {
		var missing []string
		for g, cases := range groups[f] {
			if cases && !named[f][g] {
				missing = append(missing, g)
			}
		}
		slices.Sort(missing)
		if len(missing) > 0 {
			bad("%s: the text names no link to its groups %v", f, missing)
		}
	}
	return errs
}
