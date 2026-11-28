# MSFP Media test vectors

Values for an implementation's tests to check against. They are under
[CC0 1.0](LICENSE): copy them into any test suite.

| File | Document | What it holds |
|------|----------|---------------|
| [v0/base.json](v0/base.json) | [base](../spec/v0/base.md) | text encodings (`base64url`, `hex`, `decimals`), bodies as strict JSON judges them (`json`) and numbers where an integer is expected (`integers`), media servers' language codes and the tags sent for them (`languageCodes`), and values of open fields and media-type fields, kept or dropped as malformed (`openTokens`, `openMediaTypes`) |
| [v0/listing.json](v0/listing.json) | [listing](../spec/v0/listing.md) | pages of titles, with what the source may send and what the caller does (`titlePages`, for a carrier's bound for an answer, `answerBound`), the titles request against the titles a source holds (`titleRequests`, `titleOffer`), the opaque parts of title keys (`opaqueKeyParts`), and the image of a `local` title (`localImages`) |
| [v0/playing.json](v0/playing.json) | [playing](../spec/v0/playing.md) | `play`, `progress` and `stop` requests as the source judges them, with deliveries, the baseline, replaced playbacks, queue entries, downloads and reports; play answers and what the caller keeps; refusals as the caller reads them; restarts of a file being read. The source's copies, encoders and limits are the file's `context` |
| [v0/fetching.json](v0/fetching.json) | [fetching](../spec/v0/fetching.md) | file and track names in media URLs (`mediaNames`), the names a source serves under each ticket (`names`), ranges and the file's answers (`ranges`, `fileAnswers`), the Content-Type a caller relays (`relayTypes`), and HLS playlists (`hls`) |
| [v0/video.json](v0/video.json) | [video](../spec/v0/video.md) | video titles, copies, extras and `local` titles with what a caller keeps of each, title keys of the `tvdb` and `local` schemes, codecs strings, play's video members, previews, a copy's fonts, and WebVTT, ASS, PGS and font cases |
| [v0/music.json](v0/music.json) | [music](../spec/v0/music.md) | music title keys, titles with what a caller keeps of each, queues and lyrics |

Each document names, beside its rules, the case groups that test them.

**No implementation produced these files.** The media cases were
checked against Overfin's own sanitizer and checks on 2026-11-16: they
agree, except for the HLS cases that [the notes](../spec/v0/notes.md#media)
list under Overfin's HLS. These files come from the generator alone: an
independent program written from the specification. When an
implementation disagrees with them, check the specification first;
either may be wrong, and a report is welcome.

In every file, `valid` is what a receiver must decide. `reason` is the
generator's own wording, for people; an implementation needn't give the
same reason, only the same verdict. Bodies and messages are the exact
bytes, as JSON strings; a body that isn't printable ASCII is given as
`hex` instead.

**Under any carrier.** MSFP Media leaves some things to its carrier: its
limits, its refusal over them, its bound for an answer, whether it
vouches for a refusal, its own purposes and members, and whether it
takes a capability list. A case here holds under any carrier: what a
carrier decides is either an input of the case (`limits`, `inUse` and
`limitRefusal` in playing's `context`, `answerBound` in listing,
`signed` in a refusal), or not here at all. A carrier's own cases are
its vectors: MSFP's are in
[msfp-spec's vectors](https://github.com/msfp-io/msfp-spec/tree/main/vectors).

## The generator

[tools/vectors/](../tools/vectors/) is a small Go program, with the
standard library as its only dependency. Its package
[rules](../tools/vectors/rules/) holds the rules of playing, the names a
ticket opens, ranges and the helpers a carrier's generator needs too:
msfp-spec's generator imports it for MSFP's carrier vectors, adding
MSFP's own rules through its `Carrier`. MSFP Media's generator needs
nothing of msfp-spec.

```
cd tools/vectors
go run .          # checks every file in vectors/
go run . -write   # writes v0/*.json, then checks
```

The check:

- regenerates every file it writes and compares the bytes;
- reads every file back and checks each value on its own: every verdict
  and every output against the generator's rules, and the forms of what
  a caller keeps;
- reads the specification's text (`spec/`, or the folder `-spec`
  names): every link to a vector file resolves, every case group a
  document names is in that file, and every group of every file is
  named by a document.
