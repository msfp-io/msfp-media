# MSFP Media version 0: the base

**Draft.** Version 0 is a draft: anything may change until version 1,
the first stable one. How the documents fit together is in
[README.md](README.md).

The base holds what every other document of MSFP Media builds on: the
terms, the encodings of text and JSON, case, language tags, the one
rule for unknown values, the refusals of the language, and the
statuses of media answers. It says nothing of who may use the language
or how the two ends know each other: that is the carrier's.

The words "must", "must not" and "should" carry their usual meaning in
specifications. Every example uses `example.org` names and RFC 5737
addresses. The test vectors are in
[vectors/v0/](../../vectors/v0/).

## Contents

1. [Terms](#1-terms)
2. [Encodings](#2-encodings)
   1. [Text encodings](#21-text-encodings)
   2. [JSON](#22-json)
   3. [Case](#23-case)
   4. [Language tags](#24-language-tags)
3. [Unknown values](#3-unknown-values)
4. [Refusals](#4-refusals)
5. [Media answers](#5-media-answers)
6. [Security considerations](#6-security-considerations)
7. [Open questions](#7-open-questions)

## 1. Terms

- **Source**: the end that holds the media and answers: it lists its
  libraries and titles, starts playbacks, and serves the media.
- **Caller**: the end that lists, asks and fetches: it reads the
  source's titles, asks it to play one, fetches the media, and reports
  on the playback.
- **Carrier**: what brings MSFP Media between a caller and a source,
  and decides who may use it: MSFP between servers, a product's own API
  between its players and its server. A carrier says how each call
  reaches the source (its address, its method, how the caller is
  known), which libraries and titles a caller may see, the limits on
  its use, the source's stream root, and when a caller's access ends.
  Wherever this specification needs one of these, it names the carrier
  and what it must provide.
- **Call**: one exchange of the language: a JSON request, and a JSON
  answer or a refusal. The calls are `libraries`, `titles` and `image`
  ([listing](listing.md)), `play`, `progress` and `stop`
  ([playing](playing.md)), and those the content parts add (video's
  `previews`, music's `lyrics`).
- **Media fetch**: a plain `GET` of a URL under the source's stream
  root, built by the caller from a ticket ([fetching](fetching.md)).
- **Content part**: a document that names one kind of content's titles
  and says how they play: [video](video.md) (films and series by TMDB)
  and [music](music.md) (artists, albums and tracks by MusicBrainz).
  Every content part is optional; the carrier says which are in use
  between a caller and a source.
- **Library**, **title key**, **copy**, **playback**, **ticket**:
  defined by the documents that use them
  ([listing](listing.md#1-terms), [playing](playing.md#1-terms)).

## 2. Encodings

### 2.1 Text encodings

- **base64url**: only the characters `A–Z a–z 0–9 - _`; no padding, no
  white space; the unused bits of the last character are zero. A simple
  test: re-encoding the decoded bytes gives the same text. Lengths are
  fixed where the value is: 43 characters for 32 bytes, 22 for 16, 86 for
  64.
- **hex**: lowercase `0–9 a–f` only, at least one character. A SHA-256
  is 64 characters.
- **Decimal integers** written as text (outside JSON): `0` or
  `[1-9][0-9]*`, no sign, no white space, at most
  9,007,199,254,740,991 (2^53 − 1).
- **Times** are Unix seconds.
- **Names** (a library's name, a `local` title's name, music's names)
  are untrusted text, never markup. Before a caller stores one, it
  cleans it, in this order:

  1. every run of characters with the Unicode `White_Space` property
     becomes one space;
  2. other control and format characters (Unicode Cc and Cf) are
     removed;
  3. both ends are trimmed;
  4. the result is cut to the field's length in code points, and trimmed
     again.

  Each field gives its length, and what an empty name becomes. A caller
  treats names as text wherever it shows them, and may clean further.

Test cases: `base64url`, `hex` and `decimals` in
[vectors/v0/base.json](../../vectors/v0/base.json).

### 2.2 JSON

- Bodies are I-JSON (RFC 7493): UTF-8 without a byte order mark; no
  surrogate code points (escaped or not, so no lone surrogates) and no
  noncharacters; no object with the same member name twice, names being
  compared after their escapes are decoded.
- A body must be a JSON object. A body that is a string, a number,
  `true`, `false`, `null` or an array at the top is refused.
- A body must nest no value more than 64 levels deep. The body's object
  is at level 0; a member's value, or an array's entry, is one level
  deeper than the object or array that holds it. A body with a value at
  level 65 is refused.
- A number must be within the range of an IEEE 754 double: one whose
  magnitude rounds above the largest double (about 1.8 × 10^308, such
  as `1e400` or `-1e400`) is refused. Precision is no reason to refuse:
  `0.1` is valid, and a number too small for a double counts as 0.
  Integers have their own, narrower bound (below).
- Member names match exactly, case included. A name in another case is
  an unknown member.
- Unknown members are ignored. This is not leniency: it is how later
  versions add fields ([README](README.md)).
- Integers: a JSON number with no fraction, no exponent, not `-0`, from
  −(2^53 − 1) to 2^53 − 1. Any other number (`2.5`, `1.0`, `1e3`) is
  valid I-JSON, and is invalid only where an integer is expected. Where
  a list ignores entries that aren't integers, it ignores such a number
  too.
- `null` is not a valid value for any member. A sender leaves an empty
  optional member out, or sends `[]` or `""` where the field says so. A
  receiver refuses `null` in a known member of a request as an invalid
  value; in an answer, `null` is a member of the wrong type (below). In
  an unknown member, `null` is ignored like any other value.
- A member of another JSON type than its field says is an invalid value.
  That is for requests, and for known members only: unknown ones are
  ignored, whatever their value. In an answer, a member of the wrong type
  inside a list skips its entry, or counts as absent, and one at the top
  of the answer fails the answer, as each call's section says
  ([listing](listing.md) sections 2.2 and 3.3, and the content parts'
  titles: [video section 3.1](video.md#31-what-the-caller-keeps),
  [music section 3.2](music.md#32-what-the-caller-keeps)).
- String values are compared after JSON decoding. Since keys and IDs
  are ASCII, a sender has no reason to escape any of them.
- Insignificant white space between JSON tokens is allowed. Senders
  should send none.
- **Compression.** Bodies may be compressed with gzip or zstd, as HTTP
  content codings (`Content-Encoding: gzip` or `zstd`, asked for with
  `Accept-Encoding`); a receiver decodes them before reading the JSON,
  and the bounds of a body are on the decoded bytes. A carrier may
  forbid content codings on what it signs (MSFP does).

Test cases: `json` (bodies, I-JSON or not) and `integers` (numbers where
an integer is expected) in
[vectors/v0/base.json](../../vectors/v0/base.json).

### 2.3 Case

Everything is case-sensitive and has one case, except where HTTP says
otherwise (header names):

- hex: lowercase;
- enumerated values (`direct`, `hls`, `file`…): exactly as listed;
- content part names: lowercase, as listed;
- title keys: exactly as the content parts write them
  ([video](video.md#4-title-keys), [music](music.md#2-title-keys);
  [listing](listing.md#4-title-keys) gives the general rules);
- language tags: the case conventions of BCP 47 (RFC 5646 section
  2.1.1): language lowercase, script title case, region uppercase
  (`fr-CA`, `zh-Hant-TW`). Receivers compare tags case-insensitively, so
  `fr-ca` and `fr-CA` count as one tag, but senders write the
  conventional form.

Cases of title keys, valid and not, are each content part's: `localKeys`
and `tvdbKeys` in [vectors/v0/video.json](../../vectors/v0/video.json), `keys` in
[vectors/v0/music.json](../../vectors/v0/music.json). Those of language tags are
section 2.4's.

### 2.4 Language tags

**Language tags.** A tag uses the shortest code BCP 47 allows: the
ISO 639-1 code where one exists (`en`, `fr`), else ISO 639-2/T or 639-3
(`yue`), with a region when known (`fr-CA`), in the case conventions of
section 2.3. `und`, `mul`, `zxx` and `mis` are not sent. An ISO 639-2
code, /B (`fre`, `ger`, `chi`) or /T (`fra`, `deu`, `zho`), of a
language that has an ISO 639-1 code is sent as that code (`fr`, `de`,
`zh`), a region kept (`fre-CA` is sent `fr-CA`). Test cases:
`languageCodes` in
[vectors/v0/base.json](../../vectors/v0/base.json).

**A valid tag** is one already in the form a sender sends: the tag these
rules give for it is itself, unchanged (`fr`, `fr-CA`, `yue`,
`zh-Hant-TW`, `es-419`). Anything else is not a valid tag: `fre`
(not yet converted), `fr-ca` or `FR` (another case), `e` (a tag is 2
to 12 characters, its language 2 to 8 letters), `und`, `fr_CA`. Wherever a
title or a track carries a language tag (video's tracks, music's lyrics),
the receiver checks it is a valid tag, as its document says, and never
converts it: an invalid one counts as absent in what it keeps, and
refuses a request. Valid tags are compared byte for byte, or without
case where a document says so; both give the same answer on valid tags.

## 3. Unknown values

Many fields take a value from a list that grows: a codec, a container's
media type, an edition. The fields a document calls **open** follow one
rule, in every document, so that a new value needs no new version and no
change of the specification.

- A **token** is 1 to 32 characters of `a–z 0–9 . _ -`. An open field
  takes a token, unless its document says otherwise (a few take a class
  of their own, with a bound of their own).
- A **media type** is an IANA-form media type: lowercase, exactly one
  `/`, no parameters, each half starting with a letter or a digit, at
  most 127 characters (the bound of RFC 6838) of `a–z 0–9 . + - _ /`:
  `video/mp4`, `application/ttml+xml`. Fields that take a media type
  follow the rules below, as tokens do.
- **In a fact** (what `titles` says of a title, what an answer says): a
  token or a media type the receiver doesn't know is **kept** as it is.
  It is never turned into another value, and never dropped. A malformed
  value (of another JSON type, empty, too long, with other characters)
  is handled as any malformed member is: an optional member is dropped
  alone, and the entry that holds it stays; a required member is
  dropped with the entry that holds it (a copy, a stream, a track, an
  extra), as when it is missing.
- **In a request**: a value the receiver doesn't know is ignored where
  the field is a hint, and refused where it names what to serve: with
  `409` `delivery-refused` (section 4) for a `delivery`, with `409`
  `target-refused` for a target (a remux's media type, a transcode's
  codec). Only a malformed value gets `400`.
- A caller that doesn't know a copy's `mediaType`, a stream's `codec`
  or its `threeD`, or can't parse a `codecs` string, treats the copy as
  one it can't play as it is: it asks for a `remux` or a `transcode`
  ([playing section 2.7](playing.md#27-delivery)), or doesn't offer the
  copy. An unknown subtitle `format` affects that track only. Other
  unknown values (`edition`, `role`, an `hdr` token, `objects`,
  `extraType`, a segment `kind`) don't stop the copy from playing as it
  is; the content parts say how some are shown.
- No list has a value meaning "other". A sender with no value for an
  optional field leaves it out.
- The values a document gives beside an open field are examples, not
  the list. The lists are the [registry](../registry.md)'s, or an
  outside vocabulary's (IANA media types, RFC 6381, ITU-T H.273, the
  DASH role scheme, MusicBrainz), which the document names.

Test cases: `openTokens` and `openMediaTypes` in
[vectors/v0/base.json](../../vectors/v0/base.json).

## 4. Refusals

A call the source doesn't answer with `200` is refused. A refusal is an
RFC 9457 problem document, `application/problem+json`, with `type`,
`title` and `status` members. The `404` refusal is, byte for byte
(53 bytes, then a line feed):

```
{"type":"not-found","title":"Not found","status":404}
```

followed by `\n`. A receiver must not depend on these exact bytes: only
the status matters, except where the `type` tells refusals apart (the
`409`s of `play`, [playing section 2.5](playing.md#25-refusals)). The
`title` texts are examples; any text will do.

| Field | Type | Content |
|-------|------|---------|
| `type` | string | one of the table below, or a carrier's (below) |
| `title` | string | a short text; any text will do |
| `status` | integer | the HTTP status of the answer |
| `retryAfter` | integer, optional | on a temporary refusal only: seconds, 1 to 3,600, before the caller should try again |
| `instead` | array, optional | on the refusals the table marks: what the source would serve instead, as `play` asks for it (below) |

**The language's refusals.** Each is final or temporary. A final
refusal gets the same answer when the same request is sent again; the
caller changes the request, or gives up. A temporary one may be
retried, after `retryAfter` when it carries one.

| What | Status | `type` | `title` | Final or temporary | Calls | Meaning | What the caller does |
|------|--------|--------|---------|--------------------|-------|---------|----------------------|
| bad ask | 400 | `invalid-request` | `Invalid request` | final | `play`, `progress`, `stop`, `image`, and the content parts' calls (`previews`, `lyrics`) | the body is malformed, or a value is out of range, or isn't a token where one is due (section 3) | gives up; a correct caller never gets it |
| not found | 404 | `not-found` | `Not found` | final | every call | no such title, copy or library for this caller; a malformed body of `libraries` or `titles` | treats the title as not held |
| gone | 404 | `gone` | `No longer held` | final | `play`, `image`, `previews`, `lyrics` | the title was one this caller could see, and the source no longer holds it | drops the title, and reads the source's titles again ([listing section 3.2](listing.md#32-whole-list-or-changes)) |
| not that way | 409 | `delivery-refused` | `This delivery is refused` | final for that delivery; may carry `instead` | `play` | the source won't serve the `delivery` asked, as such: for reasons of its own (bandwidth, policy), because it can't make it of that copy (`file` of a copy of several parts), or because the `delivery` is a token it doesn't know (section 3) | asks again with another delivery (one of `instead`, when given), or without `delivery`; when no delivery it can use is left, tells the viewer "not playable" (for a download, "download not available") ([playing section 2.5](playing.md#25-refusals)) |
| target not possible | 409 | `target-refused` | `This target is refused` | final for that target; may carry `instead` | `play` | the source doesn't make a target the request names: a remux's `mediaType`, a transcode codec, a `range`, a `copy` the segment format can't carry, a subtitle to burn ([video section 5.1](video.md#51-the-request)), or a target value it doesn't know (section 3) | asks again with other targets (one of `instead`, when given), another delivery, or without `delivery`; when nothing it can use is left, tells the viewer "not playable" |
| no way at all | 409 | `not-playable` | `This item can't be played` | final | `play` | the source has no way to play its copy | tells the viewer "not playable" |
| no such playback | 410 | `playback-stopped` | `Playback was stopped` | final | `progress` | the playback isn't live, or isn't this caller's | stops the viewer's player |
| failed | 500 | `internal-error` | `Internal error` | temporary | every call | the source failed | tries again later, as for no answer; on `play`, tells the viewer "not playable" ([playing section 2.5](playing.md#25-refusals)) |
| busy | 503 | `server-busy` | `The server is busy; try again shortly` | temporary, with `retryAfter` when the source knows | `play`; every call when the source is full | the source's transcodes, or its capacity, are all in use | waits; on `play`, tells the viewer "busy now" |
| unreachable | 503 | `unreachable` | `The media can't be reached now` | temporary | `play`, `image`, `previews`, `lyrics` | the source can't reach the media it holds now (its storage or its media server doesn't answer) | waits; on `play`, tells the viewer "busy now" |
| ticket refused | 404 | `ticket-refused` | `Ticket refused` | final for that ticket | media fetches (section 5) | the ticket isn't live, or doesn't open that URL | as section 5 says: a new ticket comes only from a new call |

- **No "not allowed".** A title, a copy, a library or a playback outside
  what the caller may see is answered as one that doesn't exist:
  `not-found` (`playback-stopped` on `progress`). The source never
  tells the caller that something exists which it may not see. `gone`
  is sent only for a title the caller could see. A source answers
  `gone` for as long as it remembers the title; it need not remember it
  for any set time, and one it has forgotten gets `not-found`.
- **`instead`**, on `delivery-refused` and `target-refused` only in version 0: at most 4
  entries, each an object holding the members of a `play` request that
  name what to serve (`delivery`, with `mediaType` or `transcode` where
  [playing section 2.7](playing.md#27-delivery) requires or allows them),
  which the source would serve of the same copy and track, for the same
  purpose. It is a hint: a `play` that asks for one of them may still be
  refused, by limits for instance. A caller skips an entry that isn't
  an object, that has no `delivery` (the baseline is never named in
  `instead`), or whose members break the forms of `play`'s request; it
  ignores `instead` that isn't an array, and any entries past 4. A
  source never names in `instead` a delivery it would refuse right now
  for that request.
- **Media fetches** are not calls: their answers are statuses alone
  (section 5). `ticket-refused` names their `404` for logs and for a
  source that sends a body; the caller reads the status only.

**A carrier's refusals.** A carrier adds refusals of its own, for what
is its own: who may call, how often, its limits. MSFP's are
`rate-limited` (`429`), `stream-limit-reached` (`409` on `play`),
`not-supported` (`404`) and `rotation-refused` (`409`). A carrier's
`type` is a token that is never one of the table above, and says, as
the table does, its status, its calls, and whether it is final or
temporary. A carrier may give its own refusals `retryAfter`, and
`instead` where its text says what goes in it.

**A `type` the caller doesn't know** is read by its status alone:
`400` as a bad ask, `404` as not found, `410` as no such playback,
`429`, `500` and `503` as temporary, and a `409` on `play` as
[playing section 2.5](playing.md#25-refusals) says: `delivery-refused`
and `target-refused` mean asking for something else, `not-playable`
not playable, and any other `type` busy now.

## 5. Media answers

Media fetches ([fetching](fetching.md)) are plain `GET`s. Their
statuses:

| Status | Meaning | What the caller does |
|--------|---------|----------------------|
| 200 | the whole resource | uses it, or relays it, after the checks of [fetching section 3](fetching.md#3-what-is-fetched) |
| 206 | the range asked for | checks `Content-Range` ([fetching section 2.1](fetching.md#21-ranges)), uses or relays it |
| 404 | no such file, a query string, headers the carrier refuses ([fetching section 2](fetching.md#2-requests)), a ticket that isn't live, or a URL its ticket's kind doesn't open | for a playlist, the file or a segment: treats the playback as ended; for a subtitle part, a font, a sheet or an image: goes without it |
| 405 | a `HEAD`, or any other method but `GET`, with `Allow: GET`; never `404` ([fetching section 2.2](fetching.md#22-methods)) | not expected: the caller sends `GET` only; a caller that relays answers its own clients' `HEAD` itself |
| 416 | the `Range` header is malformed or out of the file | answers `416` to its viewer, or fails the read |
| 503 | the source is busy | answers `503` to its viewer, who may try again |
| anything else | not expected | as a failed fetch: a caller that relays answers `404` to its viewer |

A carrier may give a status of this table a meaning of its own on the
tickets it adds (MSFP's scan tickets get `416` past their bytes).

A body that comes with a refusal is not read beyond a few kilobytes, and
never shown.

## 6. Security considerations

- **The carrier protects the calls.** MSFP Media says nothing of how
  the caller and the source know each other, nor of what protects the
  calls on the way: a carrier must authenticate both ends, and protect
  the calls and the media from anyone on the path (MSFP signs its calls
  and requires HTTPS; a product's API uses its own sign-in over HTTPS).
- **Hostile values.** Treat every value from the other end as
  untrusted input: parse strictly (one valid text for each value,
  section 2), bound sizes and counts, keep unknown values as they are
  but never act on them (section 3), clean names (section 2.1), and
  never show a refusal's body (section 5).
- **No "not allowed"** (section 4): a refusal never tells a caller that
  something it may not see exists.

## 7. Open questions

1. **The refusal list** (section 4) is new as a list. The owner's list
   names nine refusals; six take an existing `type` of MSFP version 0
   and its status. `gone`, `target-refused`, `unreachable` and
   `ticket-refused` are new types; `not-playable` stays for "no way at
   all"; `internal-error` (`500`) is kept from MSFP version 0, though
   the owner's list doesn't name it. For the owner's review.
2. **`instead`** (section 4) is new: at most 4 entries, on
   `delivery-refused` and `target-refused` only. For the owner's review.
3. **Names** are cleaned by one rule here (section 2.1), with each
   field's length; MSFP version 0 gave the rule for a server's name, and
   pointed to it for every other name.

The choices made while MSFP version 0 was written, for the rules that
moved here, stay listed in MSFP's
[core open questions](https://github.com/msfp-io/msfp-spec/blob/main/spec/v0/core.md#18-open-questions).
