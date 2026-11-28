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
the source and decides who may call. So nothing here runs on its own
against a server. A carrier's suite runs these checks through an
adapter of its own:

- **MSFP**: [msfp-spec's conformance suite](https://github.com/msfp-io/msfp-spec/tree/main/conformance)
  pairs with a server as a peer and runs these checks through its
  signed calls (its `msfpconf/carrier.py`), beside MSFP's own checks. It
  imports this package from a checkout of msfp-media beside it.
- **A player's API** (player mode): to come, through an adapter of its
  own, built on the same contract.

It needs Python 3 and its standard library, nothing else.

## The package

| Module | What it holds |
|--------|---------------|
| `checks.py` | `MediaChecks`: listing (L, T, I), playing (PB), and the runs of the modules below |
| `streams.py` | the media of a playback (M) and the file (F) |
| `revision.py` | deliveries, restarts, renditions, downloads (PB), previews (PV), music (MU) |
| `carrier.py` | the contract a carrier implements, and a base class with the defaults of a carrier that adds nothing |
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
| `limits()`, `limit_refusal` | the carrier's limits for the caller, as a caller keeps them; its refusal over them (MSFP: `409` `stream-limit-reached`) |
| `refused_headers` | the request headers it refuses a fetch for (MSFP: a browser's `Origin` and `Sec-Fetch-*`) |
| `purposes` | its own purposes of `play`, for the readers (MSFP: scan) |
| `answer_problems(j, purpose)` | its own rules on a play answer (MSFP: a scan's `scanBytes`) |
| `play_cases()` | its own cases of `play` requests, from its vectors; their malformed ones join PB1 |
| `checks(point, **context)` | its own checks, run in their place among these (MSFP: a libraries answer's `limits`, the switch of `local` titles, the race for the last stream, scans) |

What a carrier forbids or allows beyond these comes through its own
vectors: MSFP refuses a capability list (`capabilities`), and its
`play_cases()` carry that refusal into PB1.

## The self-test

```sh
python3 conformance/selftest.py
```

It checks the readers against every file of [vectors/v0/](../vectors/v0/):
base's encodings, JSON and integers, language codes and open values; the
titles request, opaque key parts and `local` images; play answers,
refusals and restarts as a caller reads them; media names, the names
under a ticket, ranges, the file's answers, relayed types and HLS;
video's titles, copies, keys, previews, codecs, answers, font sets,
WebVTT, ASS, PGS and fonts; and music. A source's decisions (play's
requests to reports) need a source: a carrier's suite checks them live,
and MSFP's self-test checks them against its fake server. It exits `0`
when every case decides as the files say.

## License

The code is under the [MIT license](LICENSE). The specification is under
CC BY 4.0 and the vectors under CC0 (see the repository's README).
