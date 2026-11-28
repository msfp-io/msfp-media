package rules

import (
	"bytes"
	"encoding/json"
	"slices"
)

// Carrier is what a carrier adds to playing (spec/v0/playing.md): its
// own purposes, and its refusal of a capability list. MSFP Media's
// vectors judge without one (nil); a carrier's own vectors judge with
// its own.
type Carrier struct {
	// Capabilities is the reason a request with a capability list is
	// refused with (400); empty: the list isn't judged here.
	Capabilities string
	// Purposes are the purposes the carrier adds, by name.
	Purposes map[string]CarrierPurpose
}

// CarrierPurpose is the rules of a purpose a carrier adds.
type CarrierPurpose struct {
	// Allowed is its row of section 2.7's table: whether it takes the
	// delivery ("" for none).
	Allowed func(delivery string, t *Targets) bool
	// Zero is step 2: why its limit is 0 ("" when it isn't).
	Zero func(lim Limits) string
	// Start is step 5: why its limits are all in use ("" when they
	// aren't); else it fills in what the playback counts against.
	Start func(s *Started, lim Limits, use Use, progress int64) string
	// Answer is the members it adds to play's answer, as the caller keeps
	// them, from the answer o.
	Answer func(o map[string]any) []Member
	// Silent playbacks record nothing: progress changes nothing, and stop
	// ends them.
	Silent bool
}

// Member is a member of a JSON object a carrier adds.
type Member struct {
	Key   string
	Value any
}

func (c *Carrier) purpose(name string) *CarrierPurpose {
	if c == nil {
		return nil
	}
	if p, ok := c.Purposes[name]; ok {
		return &p
	}
	return nil
}

// withMembers encodes v, a struct, with the members extra inserted before
// the first of the keys before that it holds, else at the end.
func withMembers(v any, extra []Member, before ...string) ([]byte, error) {
	b := playbackEncode(v)
	if len(extra) == 0 {
		return b, nil
	}
	ins := Members(extra)
	splice := func(at int, s []byte) []byte {
		return append(append(append([]byte{}, b[:at]...), s...), b[at:]...)
	}
	d := json.NewDecoder(bytes.NewReader(b))
	d.Token() // {
	for d.More() {
		start := int(d.InputOffset()) // at the comma before the key, or after {
		k, _ := d.Token()
		var raw json.RawMessage
		d.Decode(&raw)
		if slices.Contains(before, k.(string)) {
			if b[start] == ',' {
				return splice(start+1, append(ins, ',')), nil
			}
			return splice(start, append(ins, ',')), nil
		}
	}
	if len(b) == 2 {
		return splice(1, ins), nil
	}
	return splice(len(b)-1, append([]byte{','}, ins...)), nil
}

// Members encodes members as they go inside an object: "a":1,"b":2.
func Members(m []Member) []byte {
	var out []byte
	for i, x := range m {
		if i > 0 {
			out = append(out, ',')
		}
		k := playbackEncode(x.Key)
		out = append(append(append(out, k...), ':'), playbackEncode(x.Value)...)
	}
	return out
}

// Counter is a counter of a carrier's own purpose in limits or inUse
// (MSFP's scansPerDay, scansToday).
type Counter struct {
	Name string
	N    int64
}

// Count is the counter name of own, 0 when absent.
func Count(own []Counter, name string) int64 {
	for _, c := range own {
		if c.Name == name {
			return c.N
		}
	}
	return 0
}

// SetCount sets the counter name of own, added at the end when absent.
func SetCount(own []Counter, name string, n int64) []Counter {
	out := append([]Counter{}, own...)
	for i := range out {
		if out[i].Name == name {
			out[i].N = n
			return out
		}
	}
	return append(out, Counter{name, n})
}

func counterMembers(own []Counter) []Member {
	var m []Member
	for _, c := range own {
		m = append(m, Member{Key: c.Name, Value: c.N})
	}
	return m
}

// readCounters decodes b into v, a struct of known members, and returns
// the other members, integers, in their order: a carrier's counters.
func readCounters(b []byte, v any) ([]Counter, error) {
	if err := json.Unmarshal(b, v); err != nil {
		return nil, err
	}
	known := map[string]bool{}
	k, _ := json.Marshal(v)
	var km map[string]json.RawMessage
	_ = json.Unmarshal(k, &km)
	for name := range km {
		known[name] = true
	}
	var own []Counter
	d := json.NewDecoder(bytes.NewReader(b))
	if _, err := d.Token(); err != nil {
		return nil, err
	}
	for d.More() {
		t, err := d.Token()
		if err != nil {
			return nil, err
		}
		var raw json.RawMessage
		if err := d.Decode(&raw); err != nil {
			return nil, err
		}
		name := t.(string)
		if known[name] || name == "live" {
			continue
		}
		var n int64
		if json.Unmarshal(raw, &n) == nil {
			own = append(own, Counter{name, n})
		}
	}
	return own, nil
}
