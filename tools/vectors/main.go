// Command vectors makes and checks MSFP Media's test vectors.
//
//	go run .          checks every vector file against the specification's rules
//	go run . -write   writes vectors/v0/*.json, then checks
//
// The check also reads the specification's text (-spec, by default
// spec/ of this repository): every link it gives to a vector file
// resolves, and every case group it names is in that file.
package main

import (
	"bytes"
	"flag"
	"fmt"
	"os"
	"path/filepath"
)

// specDir is MSFP Media's spec folder (-spec).
var specDir string

// readSpec reads a file of the spec folder, or nil.
func readSpec(rel string) []byte {
	b, _ := os.ReadFile(filepath.Join(specDir, rel))
	return b
}

// generated lists every file this program writes, by its path under the
// vectors folder.
var generated = []struct {
	path string
	make func() []byte
}{
	{"v0/base.json", genV0Base},
	{"v0/listing.json", genV0Listing},
	{"v0/playing.json", genV0Playing},
	{"v0/fetching.json", genV0Fetching},
	{"v0/video.json", genV0Video},
	{"v0/music.json", genV0Music},
}

func main() {
	write := flag.Bool("write", false, "write the generated vector files before checking")
	dir := flag.String("dir", "../../vectors", "the vectors folder")
	spec := flag.String("spec", "../../spec", "the spec folder: the text that points to the vectors")
	flag.Parse()
	specDir = *spec

	failed := false
	fail := func(format string, a ...any) {
		fmt.Fprintf(os.Stderr, "FAIL "+format+"\n", a...)
		failed = true
	}

	if *write {
		for _, g := range generated {
			p := filepath.Join(*dir, g.path)
			if err := os.MkdirAll(filepath.Dir(p), 0o755); err != nil {
				fail("%v", err)
				continue
			}
			if err := os.WriteFile(p, g.make(), 0o644); err != nil {
				fail("%v", err)
			}
		}
	}

	// 1. Every file is what this program makes, byte for byte.
	read := func(rel string) []byte {
		b, err := os.ReadFile(filepath.Join(*dir, rel))
		if err != nil {
			fail("%v", err)
		}
		return b
	}
	for _, g := range generated {
		if !bytes.Equal(read(g.path), g.make()) {
			fail("%s: differs from what this program makes (run with -write?)", g.path)
		}
	}

	// 2. Every value in the files checks out on its own, read back from
	// the files rather than from the generator's variables.
	for _, err := range verifyAll(read) {
		fail("%v", err)
	}

	// 3. The text's links to the files resolve, and the groups it names
	// are in them.
	for _, err := range verifyLinks(read) {
		fail("%v", err)
	}

	if failed {
		os.Exit(1)
	}
	fmt.Println("ok: every vector checks out")
}
