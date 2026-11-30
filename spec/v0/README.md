# MSFP Media version 0

**Draft.** Version 0 means draft: anything may change, with no promise
of compatibility between two drafts; version 1 will be the first stable
version.

MSFP Media is a language for media: what a title is, what a copy of it
is, and how a caller lists them, asks to play one, fetches it and
reports on the playback. It says nothing of who may use it, nor of how
the two ends know each other: that is the carrier's. It was part of
[MSFP](https://github.com/msfp-io/msfp-spec), the Media Server
Federation Protocol, and was split out of MSFP version 0 so that the
language can serve players as well as servers ([history](#history)).

## Carriers

Three words name the ends and what joins them
([base section 1](base.md#1-terms)):

- the **source**: the end that holds the media and answers;
- the **caller**: the end that lists, asks and fetches;
- the **carrier**: what brings MSFP Media between them and decides who
  may use it.

Two kinds of carrier are in view:

- **MSFP, between servers.** A server's people play the titles of
  another server; MSFP carries the language between the two, with its
  own keys, signed calls, pairings and groups
  ([MSFP version 0](https://github.com/msfp-io/msfp-spec/blob/main/spec/v0/README.md)).
- **A product's own API, between its players and its server.** A
  player speaks the language to its own server, under that product's
  sign-in.

The documents name the carrier wherever they need something only it
knows, and say what it must provide: how each call reaches the source
and how the caller is known; which libraries and titles a caller may
see, `local` titles included; the limits on playbacks, and the
carrier's own refusals ([base section 4](base.md#4-refusals)); the
source's stream root, its certificates and who may fetch under it
([fetching section 1](fetching.md#1-the-urls)); when a caller's access
ends, which ends its tickets
([fetching section 4](fetching.md#4-tickets)); the ticket kinds and
purposes it adds; whether a caller may send a capability list
([playing section 2.8](playing.md#28-the-capability-list)); and which
content parts are on between the two ends.

A carrier states the version of MSFP Media it carries in its text; its
own versions may imply it (in MSFP, each part's version fixes the MSFP
Media version that part carries).

## The documents

| Document | What it holds |
|----------|---------------|
| [base.md](base.md) | the terms (source, caller, carrier), text and JSON encodings, case, language tags, the one rule for unknown values, the language's refusals, the statuses of media answers |
| [listing.md](listing.md) | `libraries` and `titles`, pages bounded by size, changes since a reading, filters by kind and parent, opaque library IDs, the general rules of title keys, copies and extras in `titles`, the description of `local` titles and their `image` |
| [playing.md](playing.md) | `play` (purpose, delivery, transcode targets, restarts, the capability list), `progress`, `stop`, a playback's states and endings, downloads |
| [fetching.md](fetching.md) | what the media URLs serve: complete HLS, the file by byte ranges, subtitles, fonts, sheets and images, and their bounds; tickets, their kinds and how long each works |
| [video.md](video.md) | films, series and extras by TMDB, TheTVDB or the owner's own keys: title keys and their identity rules (TMDB's numbering, several episodes in one copy, other identifiers), copies (streams, tracks, chapters, skip markers), the description of `local` titles, `previews`, subtitles (WebVTT, ASS, PGS), fonts, seek-bar previews |
| [music.md](music.md) | artists, albums (by release) and tracks (by release track) by MusicBrainz or the owner's own keys: descriptions, copies, cover art, `lyrics`, audio-only playback, queues |
| [notes.md](notes.md) | not normative: notes for implementers, on particular media servers and implementations, mapping a media server's names to the registry and the outside vocabularies (H.273, RFC 6381), choosing copies and tracks, decoding safely |
| [registry.md](../registry.md) | for every version: the values of the open fields that describe media (codecs, subtitle formats, container media types, `hdr`, `edition`, `extraType`, segment kinds, roles, `objects`, `threeD`, music types) and the schemes of title keys and of `ids`; a new codec or scheme is an entry there |

Read the base first. Then listing, playing and fetching, which hold
the mechanics every kind of content shares, and the content parts, video
and music, which say what their titles are and how they play. Each
content part is optional.

## Glossary

Each document defines its own terms in full; this list is a summary, in
one place, with where each is defined.

| Term | Meaning | Defined in |
|------|---------|------------|
| Source | the end that holds the media and answers | [base 1](base.md#1-terms) |
| Caller | the end that lists, asks and fetches | [base 1](base.md#1-terms) |
| Carrier | what brings MSFP Media between a caller and a source, and decides who may use it | [base 1](base.md#1-terms) |
| Call | one exchange of the language: a JSON request, and a JSON answer or a refusal | [base 1](base.md#1-terms) |
| Media fetch | a plain `GET` of a URL the caller builds from a ticket | [base 1](base.md#1-terms), [fetching 1](fetching.md#1-the-urls) |
| Content part | a document that names one kind of content's titles and says how they play: `video`, `music` | [base 1](base.md#1-terms) |
| Open field, token, media type | a field whose values come from a list that grows; its value, `a–z 0–9 . _ -` or an IANA-form media type, kept when unknown | [base 3](base.md#3-unknown-values) |
| Registry | the lists of the open fields that describe media, and the schemes of keys and `ids` | [registry](../registry.md) |
| Refusal, problem document | an answer other than `200`: a JSON body (RFC 9457) with `type`, `title`, `status` | [base 4](base.md#4-refusals) |
| Library | a set of titles a source offers, by an opaque ID | [listing 2](listing.md#2-libraries) |
| Title key | the identity of a title: a film, series, season, episode or extra from TMDB's or TheTVDB's IDs; an artist, album or track from MusicBrainz's; or, for titles no public source knows, the owner's own (`local`) | [listing 4](listing.md#4-title-keys), [video 4](video.md#4-title-keys), [music 2](music.md#2-title-keys) |
| Copy, version | one version of a title, one file or several parts, described in `titles` with its length, size, `etag` and tracks; the ID the source gives it | [listing 3.4](listing.md#34-copies), [video 3.2](video.md#32-copies) |
| Delivery, purpose | what a `play` asks to be served (`file`, `remux`, `transcode`); why it is started (`play`, `download`) | [playing 2.7](playing.md#27-delivery) |
| Capability list | what a player's device plays, sent instead of a delivery, so that the source chooses one | [playing 2.8](playing.md#28-the-capability-list) |
| Playback | one stream the source runs for the caller, with an ID and a ticket | [playing 5](playing.md#5-a-playbacks-states-and-endings) |
| Ticket | the opaque credential in the media URLs, the only one | [fetching 4](fetching.md#4-tickets) |
| Stream root | the URL under which a source's media is, given by the carrier | [fetching 1](fetching.md#1-the-urls) |
| Stretch, part | 120 seconds of a subtitle track, fetched on its own | [fetching 3.4](fetching.md#34-subtitles-fonts-sheets-and-images) |
| Sheet | a JPEG of seek-bar preview tiles | [video 5.5](video.md#55-seek-bar-previews) |

## Errors

Every refusal of the language, with its status, its `type`, whether it
is final or temporary, and what the caller does, is in
[base section 4](base.md#4-refusals). The statuses of media fetches are
in [base section 5](base.md#5-media-answers). A carrier's own refusals
(for who may call, how often, its limits) are in the carrier's text; a
caller reads a `type` it doesn't know by its status alone, as base
section 4 says.

## Versioning

- MSFP Media has one version for all its documents: a non-negative
  integer. Version 0 is the documents above. The registry holds for
  every version.
- **Version 0 is a draft.** Anything may change, with no promise of
  compatibility between two drafts. Version 1 will be the first stable
  version.
- **A new version** is needed when an existing member's meaning
  changes, or when a receiver of the older version would misread a
  message.
- **Adding an optional member** doesn't need a new version, as long as
  its absence keeps the old behaviour. Receivers ignore unknown members
  ([base section 2.2](base.md#22-json)) and keep unknown values as the
  one rule for unknown values says
  ([base section 3](base.md#3-unknown-values)), so this is safe.
- **A new codec, format or scheme** is a registry entry, not a new
  version.
- **A carrier states** the version of MSFP Media it carries, in its
  text. Its own versions may imply it: in MSFP, each part's version
  fixes the MSFP Media version that part carries, so a part's version
  announced in `hello` says which MSFP Media version is spoken.
- Corrections that change nothing an honest sender writes may be made to
  an existing version as errata, listed in that version's changes.

## Test vectors

The test vectors are in [vectors/v0/](../../vectors/v0/), one file per
document: text encodings, strict JSON, language codes and open values
(`base.json`), pages, the
titles request, opaque key parts and `local` images (`listing.json`),
`play`, `progress` and `stop` (`playing.json`), media names, ranges,
the file's answers, relayed types and HLS (`fetching.json`), copies,
video titles, WebVTT, ASS, PGS and font cases (`video.json`), and music
keys, titles, queues and lyrics (`music.json`). Each document names the
case groups it uses. They hold under any carrier: what only a carrier
decides is in the carrier's own vectors, or an input of the case. The
checks of a source are in [conformance/](../../conformance/), which
MSFP's conformance suite runs through its carrier; a player mode that
tests MSFP Media alone is to come.

## History

MSFP Media was split out of MSFP version 0, before MSFP version 1, by
[proposal 19](https://github.com/msfp-io/msfp-spec/blob/main/proposals/0019-msfp-media.md).
MSFP described media and federated servers in one specification; the
first half isn't about federation, and players already spoke it to
their own server. The split lets the language change for players without
a change of federation, and lets a player play a video without reading a
federation specification.

What moved, and where:

| MSFP version 0 | MSFP Media version 0 |
|----------------|----------------------|
| core: text and JSON encodings, case, unknown values, refusals of the language, media answers | [base](base.md) |
| `catalog`: libraries, titles, title keys, language tags | [listing](listing.md), [base](base.md) (language tags) |
| `playback`: `play`, `progress`, `stop`, a playback's states and endings, downloads | [playing](playing.md) |
| `media`: the URLs, requests, what is fetched, tickets | [fetching](fetching.md) |
| `video`, `music` | [video](video.md), [music](music.md), with the same section numbers |
| the media sections of the notes for implementers | [notes](notes.md) |
| the registry | [registry](../registry.md) |

New with the split: the `kind` and `under` filters of `titles`,
`titles` without `libraries`, the capability list, and the refusals as
a list of the language.

What stays MSFP's: its core (keys, signed calls, pairing, `hello`,
rotation, revocation, address changes, versions and parts, the
discovery document), `groups`, and, around each part that carries MSFP
Media, who sees what, `limits`, scan access and its ticket kind, the
stream root and who may fetch under it, and the rule that between
servers the ask is always explicit.

The proposals that shaped the language before the split are MSFP's, in
[proposals/](https://github.com/msfp-io/msfp-spec/blob/main/proposals/README.md):
title identity (proposal 5), music (proposal 11), the revision of
version 0 (proposal 16, absorbing proposal 15) and neutrality
(proposal 17). Points they left open are listed in each document's open
questions.
