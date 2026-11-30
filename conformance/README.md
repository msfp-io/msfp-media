# MSFP Media's conformance checks

The checks of [MSFP Media version 0](../spec/v0/README.md), as a Python
package, `msfpmedia`: the checks of a **source** (a server that answers
MSFP Media's calls and serves its media), and the readers a **caller**
keeps answers with. They test the language: libraries and titles
([listing](../spec/v0/listing.md)), `play`, `progress` and `stop`
([playing](../spec/v0/playing.md)), the media under a ticket, ranges,
HLS ([fetching](../spec/v0/fetching.md)), copies, subtitles, fonts and
previews ([video](../spec/v0/video.md)), and tracks, queues and lyrics
([music](../spec/v0/music.md)).

MSFP Media has no transport of its own: a carrier brings each call to
the source and decides who may call. So the checks reach a server only
through a carrier's adapter, and there are two:

- **MSFP**: [msfp-spec's conformance suite](https://github.com/msfp-io/msfp-spec/tree/main/conformance)
  pairs with a server as a peer and runs these checks through its
  signed calls (its `msfpconf/carrier.py`), beside MSFP's own checks. It
  imports this package from a checkout of msfp-media beside it.
- **A player's API** (player mode): [player.py](player.py) checks a source
  through a product's own player API, as one of its players would, with
  a binding file the tester writes ([below](#player-mode)).

It needs Python 3 and its standard library, nothing else.

## The package

| Module | What it holds |
|--------|---------------|
| `checks.py` | `MediaChecks`: listing (L, T, I), playing (PB), and the runs of the modules below |
| `streams.py` | the media of a playback (M) and the file (F) |
| `revision.py` | deliveries, restarts, renditions, downloads (PB), previews (PV), music (MU) |
| `carrier.py` | the contract a carrier implements, and a base class with the defaults of a carrier that adds nothing |
| `capabilities.py` | the capability list (CP), the part only player mode reaches |
| `player.py` | player mode: the binding, its check, the player carrier and the run |
| `fake.py` | a made-up product's player API, for the self-test |
| `base.py` | base's text encodings and JSON (sections 2.1, 2.2) |
| `copies.py`, `content.py`, `listing.py`, `music.py`, `playback.py`, `media.py` | the readers: what a caller keeps of titles, copies, answers and media, and how a source reads a titles request |
| `clip.py` | a two-second clip, for a suite that serves media itself |
| `report.py` | results (pass, fail, skip), the report, `Skip` and `Fail` |
| `vectorcheck.py` | the readers against this repository's vectors |

Every check keeps its ID (`L1`, `T3`, `PB5`, `M4`, `F2`…), names the
document and section it tests, whether that section says *must* or
*should*, and whether it needs the source's operator. A section of MSFP
Media is named so (`MSFP Media playing 2.7`); one named alone is the
carrier's (MSFP's `playback 5`, say), where a check also tests what the
carrier adds.

## How a carrier plugs in

`MediaChecks` is a mixin: a carrier's suite inherits it and gives it
`self.carrier`, an object of the interface `carrier.py` describes, and
the run itself (`check`, `parts_on`, `note_default`, the operator;
`checks.py`'s docstring lists them). The checks reach the source only
through the carrier:

| Member | What it gives |
|--------|---------------|
| `root` | the stream root: media URLs are `<root><ticket>/<name>` |
| `call(name, body)` | a call by its name (`libraries`, `titles`, `image`, `play`, `progress`, `stop`, `previews`, `lyrics`), a body as JSON or exact bytes; an answer with `status`, `body`, `json`, `problem_type()`, `short()` |
| `play(body)` | a play, paced as the carrier needs |
| `get(url, headers, method, limit)`, `get_timed(…)` | a media fetch with the headers the carrier sets; timed, for a download's pace |
| `expect(a, status, typ)` | the answer, of this status and type, carried as the carrier carries answers (MSFP: signed); a failure otherwise |
| `seen(a)`, `carried(a)` | records an answer the carrier vouches for; whether an answer is carried so |
| `carried_word` | the word the checks' texts give an answer carried so (MSFP: "a signed 404"); none for a carrier without one ("a 404") |
| `limits()`, `limit_refusal` | the carrier's limits for the caller, as a caller keeps them; its refusal over them (MSFP: `409` `stream-limit-reached`) |
| `refused_headers` | the request headers it refuses a fetch for (MSFP: a browser's `Origin` and `Sec-Fetch-*`) |
| `purposes` | its own purposes of `play`, for the readers (MSFP: scan) |
| `answer_problems(j, purpose)` | its own rules on a play answer (MSFP: a scan's `scanBytes`) |
| `play_cases()` | its own cases of `play` requests, from its vectors; their malformed ones join PB1 |
| `checks(point, **context)` | its own checks, run in their place among these (MSFP: a libraries answer's `limits`, the switch of `local` titles, the race for the last stream, scans) |

What a carrier forbids or allows beyond these comes through its own
vectors: MSFP refuses a capability list (`capabilities`), and its
`play_cases()` carry that refusal into PB1.

## Player mode

Player mode checks a **source** through a product's own player API, the
carrier between a product's players and its server. The suite plays the
caller, already signed in: no pairing, no signing. It runs the same
checks as MSFP's peer mode, with the same IDs, through
`player.PlayerCarrier`, and adds the one part of MSFP Media a carrier
between servers can't reach, the capability list.

```sh
EXAMPLE_TOKEN=... python3 conformance/player.py --binding my-product.json
python3 conformance/player.py --binding my-product.json --check-binding
```

A binding whose base or stream root is plain `http://` is refused unless
the run is given `--plain-http`, for a local test only: MSFP Media
requires HTTPS ([fetching section 1](../spec/v0/fetching.md#1-the-urls)),
and the report says the run accepted plain HTTP.

Options: `--skip` (check IDs or prefixes), `--json FILE`, `-v`, and for
the source's operator `--watch-changes SECONDS` (T9: the operator adds
and removes a title), `--operator`, `--no-operator`.

The exit status is 1 when a check failed, 2 when the binding can't be
used, and 3 when no check failed but every check of what the source
serves (L, T, I, PB, M, F, PV, MU, CP) was skipped: the run warns that
nothing it serves was checked, and doesn't read as a pass. 0 otherwise.

What the carrier is here, and what it isn't:

- **Plain HTTPS** to the binding's addresses, with the binding's headers
  on every call, never on media fetches: a ticket is a media URL's only
  credential ([fetching 1](../spec/v0/fetching.md#1-the-urls)), so a
  product that wants its sign-in there fails the media checks.
  The suite never signs in: the headers carry a ready token.
- **None of MSFP's rules.** No answer is signed; no request header is
  refused on a fetch (a browser is allowed: no `Origin` or `Sec-Fetch`
  check); no purpose of its own (no scan); no limits but the binding's.
  A refusal counts as the source's when it is a problem document
  (`application/problem+json`, [base 4](../spec/v0/base.md#4-refusals)).
- **Words.** The checks' texts say MSFP's words ("a signed 404", "the
  pairing's streams", "the viewer's server"); a carrier gives its own
  (`carrier.py`), and player mode's are neutral ("a 404", "the carrier's
  streams", "the caller").
- **Sections.** A check's sections are MSFP Media's; those of MSFP named
  beside them in peer mode (`core 2.3`, `playback 6`) are left out.
- **The answer bound** is `answerBound` when the binding states it: an
  answer past it is no answer of the source. Without it, the suite holds
  answers to MSFP Media's own bounds alone (a titles page: 5,000 keys,
  3 MiB, T10).
- **A call the binding leaves out**: its checks are skipped, "skipped:
  <call> not in the binding".

The report says it checks a source, with the binding's name; it ends
with the results by role (source) and group (listing, playing,
fetching, the capability list) and by content part, on or off (video's
PV, music's MU).

### The binding file

A JSON object, written by the tester for the product (I-JSON; unknown
members are errors, so that a typo is caught):

| Member | | Content |
|--------|---|---------|
| `msfpMediaBinding` | required | `0`, the format's version |
| `name` | required | the product's name, shown in the report |
| `base` | required | the API's base URL, `https://host[:port][/prefix]`, no trailing `/`, no query |
| `calls` | required | for each call bound (`libraries`, `titles`, `image`, `play`, `progress`, `stop`, `previews`, `lyrics`): `method` (`POST`, `PUT` or `PATCH`: a call has a JSON body; `GET` too for `libraries`, whose request has no members: no body is sent, and L5's bad bodies are skipped; the other calls carry members, and a binding maps paths, never bodies, so they aren't bound to `GET` with a query: a product whose API differs that far adds the calls in MSFP Media's form) and `path`, appended to `base` |
| `calls.<call>.path` `{id}` | | in `progress` and `stop` only: the playback's `id` from the body, percent-encoded, put in the path; `idInBody` (required then) says whether it stays in the body too. When a check sends a body whose `id` is missing or not of a playback ID's form, the product's `404` counts as its refusal, as a `400` would: its routing answers, not MSFP Media |
| `streamRoot` | required | the stream root, ending in `/`: media URLs are `<streamRoot><ticket>/<name>` ([fetching 1](../spec/v0/fetching.md#1-the-urls)) |
| `headers` | optional | header name → value: a string, or `{"env": NAME, "prefix": "Bearer "}` to read the token from the environment (so that it stays out of the file) |
| `parts` | optional | the content parts on: `["video"]`, `["music"]`, both; absent: none |
| `capabilities` | optional | `true`: the carrier takes a capability list ([playing 2.8](../spec/v0/playing.md#28-the-capability-list)); absent: `false`, and CP1 checks it is refused |
| `limits` | optional | the carrier's limits for this caller, as a caller keeps them ([playing 2.2](../spec/v0/playing.md#22-what-the-source-does)): `streams`, `transcodes`, `bitrateKbps`, `downloads`, `downloadsPerDay`, `downloadKbps`; absent: none stated, and the limit checks (PB10, PB18) are skipped |
| `limitRefusal` | with `limits` | the carrier's refusal over them, `{"status": 409, "type": "..."}`, a type that is none of the language's |
| `answerBound` | optional | the carrier's bound for an answer, in bytes (at least 65,536) |

`--check-binding` checks a binding alone, each error on its line. An
example, for a made-up product ([bindings/example.json](bindings/example.json)):

```json
{
 "msfpMediaBinding": 0,
 "name": "Example Media Server",
 "base": "https://media.example.org/api",
 "headers": {"Authorization": {"env": "EXAMPLE_TOKEN", "prefix": "Bearer "}},
 "calls": {
  "libraries": {"method": "POST", "path": "/media/libraries"},
  "titles": {"method": "POST", "path": "/media/titles"},
  "image": {"method": "POST", "path": "/media/image"},
  "play": {"method": "POST", "path": "/playback"},
  "progress": {"method": "POST", "path": "/playback/{id}/progress", "idInBody": false},
  "stop": {"method": "POST", "path": "/playback/{id}/stop", "idInBody": false},
  "previews": {"method": "POST", "path": "/media/previews"}
 },
 "streamRoot": "https://media.example.org/stream/",
 "parts": ["video"],
 "capabilities": true,
 "limits": {"streams": 3, "transcodes": 1, "downloads": 2, "downloadsPerDay": 10},
 "limitRefusal": {"status": 409, "type": "too-many-streams"}
}
```

A binding maps paths and where the `id` goes, never bodies: a product
whose bodies differ from MSFP Media's fails the checks of those calls.

### The capability list (CP)

Through a carrier that takes it, a play may carry `capabilities` instead
of `delivery`; the source picks the delivery and says which in
`method`. The checks test only what [playing 2.8](../spec/v0/playing.md#28-the-capability-list)
(with 2.2 step 1, 2.3 and 2.5) says the source does. Where 2.8 says "the
first it can make", the check first asks for that delivery explicitly,
and expects the list's answer to pick it only when the source served it,
and never when it refused it; a `503` then fails, since no transcode is
needed. Where the source picks a transcode, the check reads the master
playlist's `CODECS`: each converted stream must be of a codec of the
list (step 3), or the whole the baseline (step 4). A fact the listing
leaves out never matches a limit on it (2.8; only `bitDepth`, 8, and
`colour.transfer`, 1, read a default there) and is never within the
baseline (2.7): a stream left unchanged with one fails. What the suite
can't see is said in the detail: whether a transcode kept a matching
stream unchanged inside it (the master playlist's `CODECS` look the
same either way).

| ID | Section | What |
|----|---------|------|
| CP1 | MSFP Media playing 2.2, 2.8 | a carrier that doesn't take the list (`capabilities` absent or `false`): a well-formed list refused with `400` |
| CP2 | MSFP Media playing 2.8, 2.2, 6 | a list out of 2.8's forms and bounds (types, the tables' "at most" counts and ranges, an entry without `codec`, an `h264`, `hevc`, `av1`, `vp9`, `aac` or `dts` entry without `codecs` or with none in it, `maxRefFrames` on an entry that isn't `h264`, values out of form), or with `delivery`, `mediaType`, `transcode` or another purpose than `play`: `400 invalid-request` |
| CP3 | MSFP Media playing 2.8; MSFP Media base 3 | unknown values of the right form are hints: ignored, matching nothing; the baseline |
| CP4 | MSFP Media playing 2.8, 2.3, 2.2 | a list every field of the copy matches: `file` (`direct`) when the source serves the file, never when it refuses it (asked again with `maxBitrateKbps` below the copy's rate) |
| CP5 | MSFP Media playing 2.8 | the streams match, no container, a segment format listed: `remux`, when the source makes it |
| CP6 | MSFP Media playing 2.8 | the audio track matches no entry: neither the file nor a remux; a transcode to the list's codecs, or the baseline |
| CP7 | MSFP Media playing 2.8, 2.7 | a list that matches nothing (`{}`): the baseline |
| CP8 | MSFP Media playing 2.8, 2.2 | `maxBitrateKbps` below the copy's overall rate: neither the file nor a remux; a transcode to the list's codecs, or the baseline, within the cap (the cap wins over a match) |
| CP9 | MSFP Media playing 2.3, 2.5 | every answer to a list: `protocol` `file` exactly with `method` `direct`; never `delivery-refused` or `target-refused` |
| CP10 | MSFP Media playing 2.8 | a video entry whose `maxHeight`, `maxWidth`, `maxFps`, `maxBitDepth`, or `codecs` level or profile is below the copy's: neither the file nor a remux |
| CP11 | MSFP Media playing 2.8 | an audio entry whose `maxChannels`, `maxSampleRate` or `codecs` doesn't reach the track's: neither the file nor a remux |
| CP12 | MSFP Media playing 2.8 | two entries of one codec, the first too low, the second matching: a stream matching either matches (the file) |
| CP13 | MSFP Media playing 2.8; MSFP Media video 3.5 | `audio/<sub>` for a `video/<sub>` copy, for the registry's pairs (`mp4`, `matroska`, `webm`, `ogg`, `3gpp`, `3gpp2`, `mp2t`): the file matches |
| CP14 | MSFP Media playing 2.8 | a copy of several parts: never the file from a list |
| CP15 | MSFP Media playing 2.8 | Dolby Vision: a stream matches with its profile listed, or, without it, when its `dv.compatibility` isn't 0 and its base matches; with compatibility 0, not |
| CP16 | MSFP Media playing 2.8, 2.7; MSFP Media music 5 | a track with a list that matches nothing: the baseline, AAC alone; a track's copy outside it (FLAC) never left unchanged |
| CP17 | MSFP Media playing 2.8 | a copy whose listing leaves out a fact (fps, width, height, refFrames; an audio sampleRate or bitDepth), a list limiting it: neither the file nor a remux; a transcode, or the baseline |
| CP18 | MSFP Media playing 2.8, 2.7 | a list the streams match, without `files` or `segments`: a remux in MPEG-TS, when the source makes it (every caller plays the baseline's segments) |
| CP19 | MSFP Media playing 2.8; MSFP Media video 3.5 | an audio `codecs` that is a four-character code (`fLaC`, `Opus`) matches its lowercase form in a list: the file, when the source serves it |

## The self-test

```sh
python3 conformance/selftest.py [-v] [--quick]
```

1. The readers against every file of [vectors/v0/](../vectors/v0/):
   base's encodings, JSON and integers, language codes and open values;
   the titles request, opaque key parts and `local` images; play
   answers, refusals and restarts as a caller reads them; media names,
   the names under a ticket, ranges, the file's answers, relayed types
   and HLS; video's titles, copies, keys, previews, codecs, answers, font
   sets, WebVTT, ASS, PGS and fonts; and music.
2. The binding check: the example and the fake's bindings are well
   formed, and malformed ones each get their error.
3. Player mode against a made-up product's API in process
   (`msfpmedia/fake.py`, bound by [bindings/fake.json](bindings/fake.json),
   its `{id}` in the paths of `progress` and `stop`, a bearer token, its
   own limits and refusal over them, the capability list; one copy whose
   listing leaves out facts, tracks of `fLaC`, the baseline in MPEG-TS,
   a film, a local film and a track its operator's change removes,
   answered `gone`,
   a `404` from its routing for a missing path ID): every check passes,
   but CP1, which needs a carrier that doesn't take the list.
4. A short run against the fake as a carrier that doesn't take the
   capability list, with `libraries` over `GET`: CP1 passes, the other CP
   checks (CP2 to CP19) skip; L5 (bad bodies) skips.
5. The same run as 3 against the fake with deliberate faults, each in a
   run of its own: the checks aimed at each must fail. The faults: a
   list's answer whose `method` isn't what the list allows, or `direct`
   over `hls`; an empty list answered with the file; lists out of their
   forms accepted; video limits ignored; audio limits ignored; only the
   first entry of a codec read; `audio/mp4` not the container of
   `video/mp4`; a copy of several parts given as the file; Dolby Vision
   ignored; the cap ignored; a stream converted to a codec the list
   doesn't name; a track's FLAC left unchanged as the baseline; a
   `codecs` entry missing where its codec requires it, or `maxRefFrames`
   off `h264`, accepted; the baseline left unchanged above the cap; a
   fact the listing leaves out matched to a limit; the baseline in `mp4`
   segments; MPEG-TS not played from a list without `segments`; `fLaC`
   not matched by `flac`; a `404` for a malformed body whose path ID is
   well formed; `progress` of an ended playback answered `200`; a media
   URL served with a query string; `503` `server-busy` past the streams
   instead of the carrier's refusal (PB10: playing 2.2 step 5 comes
   before the transcode budget); a remux to `mp4` served in MPEG-TS
   segments (PB14); the baseline's `.ts` segments not MPEG-TS (M3); a
   play's queue ignored though its tracks play (MU2); the ticket still
   working after `stop` (PB6); the file of a copy of several parts
   served (PB13).

`--quick` skips part 5. MSFP's suite runs the same checks in peer mode,
and its self-test runs them against its fake server, which began as
this one and imports from `fake.py` the rules of the language both
follow; the comment at the top of each fake says where they differ on
purpose. The faults of `gone` on `play`, `image`, `previews` and
`lyrics` (PB27, I4, PV4, MU5) run in MSFP's self-test. It exits `0` when
every part passes.

## License

The code is under the [MIT license](LICENSE). The specification is under
CC BY 4.0 and the vectors under CC0 (see the repository's README).
