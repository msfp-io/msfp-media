# MSFP Media version 0: fetching

**Draft.**

Fetching says what the stream URLs serve, and how a caller fetches
them: HLS, and the file itself read by byte ranges. It says which
tickets open them: a playback's, a download's, and the short tickets of
a `previews` call, for preview sheets, and of an `image` call, for the
image of a `local` title. The content parts add their own URLs, whose
forms, fetches and sizes are all here: [video](video.md#6-media) adds
text and picture subtitles, fonts, seek-bar preview sheets and the
image; what their bytes must be is video's to say. It builds on the
[base](base.md); [playing](playing.md) gives the tickets the URLs are
built from, and says when a download or a restart may happen. Media is
fetched with plain `GET` requests that carry the ticket only. The stream
root, the certificates the caller accepts, and who may fetch are the
carrier's.

The words "must", "must not" and "should" carry their usual meaning in
specifications.

## Contents

1. [The URLs](#1-the-urls)
2. [Requests](#2-requests)
   1. [Ranges](#21-ranges)
   2. [Methods](#22-methods)
   3. [Statuses](#23-statuses)
   4. [Bounds](#24-bounds)
3. [What is fetched](#3-what-is-fetched)
   1. [HLS playlists](#31-hls-playlists)
   2. [The file](#32-the-file)
   3. [The file as a plain file](#33-the-file-as-a-plain-file)
   4. [Subtitles, fonts, sheets and images](#34-subtitles-fonts-sheets-and-images)
4. [Tickets](#4-tickets)
   1. [The ticket's form](#41-the-tickets-form)
   2. [Kinds and how long each works](#42-kinds-and-how-long-each-works)
   3. [Downloads](#43-downloads)
5. [Security considerations](#5-security-considerations)
6. [Open questions](#6-open-questions)

## 1. The URLs

Media is fetched over `https` only. The carrier says which certificates
the caller accepts, and must not let it accept just any: the ticket and
the media have only TLS to protect them.

The **stream root** of a source is an absolute `https` URL ending in
`/`, which the carrier gives the caller (MSFP's is
`<address><prefix>/api/v1/stream/`, built from the server's address).
Example: `https://a.example.org/api/v1/stream/`.

Every media URL is absolute, under the source's stream root:

```
<stream root><ticket>/<name>
```

**Built, never received.** Answers carry no URLs. The caller builds
every media URL itself from the source's stream root, a ticket an
answer gave and one of the fixed names below, so that it never fetches
an address the source wrote.

- `<ticket>` is a ticket of the form of section 4.1. Each ticket is of
  one kind (section 4.2), and opens only the URLs of its kind.
- The stream of a playback is `master.m3u8` when the answer's `protocol`
  is `hls`, and `file` when it is `file` (the copy as it is, all its
  tracks, read by byte ranges: section 3.2). `file` serves only
  playing's `file` delivery, asked or picked; a `remux`, a `transcode`
  and the baseline ([playing section 2.7](playing.md#27-delivery)) are
  served as `hls`. The `file` protocol is only for a copy of one file:
  a `delivery` `file` of a copy made of several parts
  ([playing section 1](playing.md#1-terms)) is refused with `409`
  `delivery-refused`. With `file`, the viewer's player selects
  `audioTrack` itself.
- The content parts add names of their own: [video](video.md#6-media)
  subtitle, picture subtitle, font and preview sheet URLs, and the image
  of a `local` title; [music](music.md#52-the-queue) a stream for each
  entry of a queue, fetched as the main stream is (section 3).

| What | URL, after `<stream root><ticket>/` | Opened when |
|------|-------------------------------------|-------------|
| the stream | `master.m3u8` (`hls`) or `file` (`file`) | always, under a playback's ticket |
| a text track as WebVTT | `subtitles/<id>/<part>`, `subtitles/<id>/whole` | the answer's `subtitles` has an entry `<id>` of `form` `text` |
| an ASS or SSA track as ASS | `ass/<id>/<part>`, `ass/<id>/whole` | that entry also has `ass` `true` |
| a picture track as PGS | `pictures/<id>/<part>` | the answer's `subtitles` has an entry `<id>` of `form` `picture` |
| font *n* | `fonts/<n>` | *n* from 0 to the answer's `fontCount` − 1 |
| preview sheet *n* | `trickplay/<n>` | *n* below the sheet count of the copy's `previewLayout` in the listing ([video section 5.5](video.md#55-seek-bar-previews)) |
| queue entry *n*'s stream | `queue/<n>/file` (`file`) or `queue/<n>/master.m3u8` (`hls`); the files its playlists name under `queue/<n>/` | *n* the entry's place in the request's `queue`, 0 to 4, for an entry the answer kept |
| a `local` title's image | `image` | under the ticket of `image`'s answer |

`<id>` is the track's ID (`s<n>`), `<part>` a number from 0 to 9,999.
Numbers in these URLs are decimal, without leading zeros. **The source
serves exactly these names**, under a ticket of the kind that opens them
(section 4.2), and answers `404` to any other, and to a number past its
count: a font at or past `fontCount`, a sheet at or past the sheet
count, a subtitle track with no entry of that form, a queue entry it
didn't prepare.

The names a playlist gives (section 3) are bare names: they match
`^[A-Za-z0-9._-]{1,64}$` and are never `.` or `..`, which a URL resolves
as folders, not files. The caller checks a ticket and a track ID
against their forms before it builds a URL with them, and the URLs it
builds, split at `/` into their parts, are compared exactly as built:
no part is decoded, normalized or resolved, and a URL with an empty
part, a `.` or `..` part, a `%`, a query or a fragment is never fetched.
Test cases: `mediaNames` and `names` (the names a source serves for a
playback) in [vectors/v0/fetching.json](../../vectors/v0/fetching.json).

## 2. Requests

The caller fetches with plain `GET`:

- The ticket is the only credential: the source reads no signature,
  cookie or other credential on a media URL, and the caller needs none.
  No query string: the source answers `404` to any query.
- **Who may fetch** is the carrier's. A carrier may refuse a fetch by
  its headers, with `404`: MSFP refuses one that carries `Origin`,
  `Sec-Fetch-Site` or `Sec-Fetch-Mode`, since only a browser sends them
  and only servers fetch there.
- `Range` only on the file and on segments (section 2.1).
- No conditional headers (`If-Range`, `If-Match`, `If-None-Match`,
  `If-Modified-Since`, `If-Unmodified-Since`): the caller checks the
  `ETag` of the answer itself (section 3.2). The source ignores them.
- Redirects must not be followed. The connection is checked as the
  carrier says.

### 2.1 Ranges

A request carries at most one `Range` header, in one of three forms, and
no other:

| Form | Meaning |
|------|---------|
| `bytes=<first>-<last>` | bytes *first* to *last*, both included; *first* ≤ *last* |
| `bytes=<first>-` | from *first* to the end |
| `bytes=-<count>` | the last *count* bytes; *count* ≥ 1 |

- Each number is 1 to 15 decimal digits. Leading zeros are accepted. No
  spaces, no other unit.
- **Several ranges** (`bytes=0-1,5-9`) are refused, so ranges can't
  overlap. `bytes=-` is refused.
- The source answers a malformed `Range` with `416`, without reading
  the file. It answers a well-formed one that can't be satisfied with
  `416` too: one whose *first* is at or past the end. A *last* past the
  end means the end; a *count* above the length means the whole. On an
  empty file (size 0) no range is satisfiable, `bytes=-<count>`
  included.
- A `416` for the file carries `Content-Range: bytes */<size>`, with the
  copy's exact `size` (section 3.2).
- `Range` is meant for the file and for segments. On a playlist, a
  subtitle part, a picture part, a font, a sheet or an image, the caller
  sends none, and the source ignores one and sends the whole.
- A caller that relays sends its viewer's `Range` on only when it is
  well-formed; otherwise it answers the viewer `416` itself, and fetches
  nothing.

**Checking a `206`.** The caller uses or relays a `206` only when it
answers the range asked for:

- `Content-Range` is `bytes <start>-<end>/<total>`, three decimal numbers
  (or `*` for *total*, for a segment only, when the source doesn't know
  it, and never for a `bytes=-<count>` range, whose *start* can't be
  checked without *total*), with *start* ≤ *end* < *total*;
- for the file, *total* is the copy's exact `size` (section 3.2), never
  `*`;
- *start* is *first* for the first two forms, and *total* − *count* (or
  0) for the third; *end* is at most *last* for the first form;
- `Content-Length`, when present, is *end* − *start* + 1.

On a segment, a `200` to a request with `Range` is the whole segment,
and is accepted. On the file, the source must answer a satisfiable
`Range` with `206`, and a `200` to one is a failed fetch; so is a `200`
to an unsatisfiable one, which must be answered `416`. A `206` to a
request without `Range`, or a `206` that fails these checks, is a failed
fetch. A caller never trusts the body to stop at `Content-Length`: it
stops reading there.

Test cases: `ranges` (a `Range` header against a size: well-formed,
satisfiable, the bytes it names) and `fileAnswers` (the source's
answers for the file, as the caller checks them, sections 2.1, 2.3 and
3.2) in [vectors/v0/fetching.json](../../vectors/v0/fetching.json).

### 2.2 Methods

Media URLs answer `GET` only. The caller sends `GET` only, never
`HEAD`. The source answers any other method on a media URL, `HEAD`
included, with `405` and `Allow: GET`.

A caller that presents a copy to its own clients as a plain file
answers their `HEAD` itself, from the listing (section 3.3), without
fetching anything.

### 2.3 Statuses

[Base section 5](base.md#5-media-answers) lists what each status means.
The caller accepts `200` and, under section 2.1, `206`; anything else
is a failed fetch, with one exception: a `416` to a range the viewer
asked for may be passed to the viewer as a `416` of its own, without the
source's body or headers. A caller never passes on the source's body or
headers with a failure, and it doesn't retry a failed fetch by itself,
except where the carrier says (MSFP: once after a renewed certificate),
and except by a restart under a new ticket (section 3.3).

### 2.4 Bounds

Both sides bound what one fetch, one ticket and one caller or source may
hold. The sizes below are the language's; the other numbers are each
implementation's; the bounds are required.

- **Time to the answer.** The caller gives a fetch a bounded time to its
  status line and headers, and to connect and finish TLS. The source
  should send a segment's status line and headers within 30 seconds,
  even while the segment is still being made.
- **Length of a fetch.** A fetch of the file or a segment never outlives
  its ticket: when the ticket stops working (section 4.2), every fetch
  under it is cut. A playlist, a subtitle part, a picture part, a font, a
  sheet or an image is read whole within a bounded time.
- **Size.** Anything longer than this is refused:

| What | At most |
|------|---------|
| a playlist | 2 MiB (2,097,152 bytes) |
| a stretch of a text track (WebVTT or ASS) | 5 MiB (5,242,880 bytes) |
| a whole text track (WebVTT or ASS) | 16 MiB (16,777,216 bytes) |
| a stretch of a picture track (PGS) | 64 MiB (67,108,864 bytes) |
| a font | 10 MiB (10,485,760 bytes) |
| a preview sheet | 8 MiB (8,388,608 bytes) |
| an image | 1 MiB (1,048,576 bytes) |

  The file and segments are as long as `Content-Length` says, and no
  longer; nothing of the file lies past the copy's `size`.
- **Fetches at once.** The caller bounds how many fetches it runs at
  once for one ticket and for one source, and the source how many it
  serves at once for one ticket and for one caller. Over the bound, a
  new fetch waits in a bounded queue, or is refused with `503`. Reads
  that are held whole in memory (playlists, subtitles, picture parts,
  fonts, sheets, images) have a bound of their own across the source.

## 3. What is fetched

- **HLS.** Fetch `master.m3u8`, then the playlists it names, then their
  files: every URI in them is a bare file name of the same stream (it
  matches `^[A-Za-z0-9._-]{1,64}$`, and is not `.` or `..`), relative to
  the folder of the `master.m3u8`: `<stream root><ticket>/`, or
  `<stream root><ticket>/queue/<n>/` for a queue entry's stream. Fetch
  each the same way. Section 3.1 says what a playlist may hold.
- **File.** Fetch `file` (or a queue entry's `queue/<n>/file`), with
  ranges (section 3.2).
- **What a content part adds.** Fetched as section 3.4 says, with the
  same plain `GET`s and the ticket of the URL; what the bytes must be is
  the content part's to say ([video section 6](video.md#6-media): the
  subtitle formats, fonts, sheets, the image).

The source serves only what these rules allow. The caller checks again
everything it uses or relays, whatever the source says it did:

- playlists as section 3.1 says, the file as section 3.2 says, and what a
  content part adds as section 3.4 and that part say; whatever fails is
  a failed fetch (section 2.3), answered `404` to the viewer by a caller
  that relays.

A caller that relays sets the `Content-Type` of what it relays itself:
`application/vnd.apple.mpegurl` for playlists, and for what a content
part adds the type section 3.4 gives. The file it relays with the copy's
own `mediaType` from the listing when that is a `video/*` or `audio/*`
type, and as `application/octet-stream` when it has none or another
(`text/html`, `image/svg+xml`, `application/mp4`): a source never makes
it serve a page from its own origin. For segments, it keeps a
`video/*` or `audio/*` type made only of letters, digits and `.+-`,
which it sends lowercased, and sends `application/octet-stream` instead
of any other. Whatever it relays, it sends with
`X-Content-Type-Options: nosniff` and
`Content-Security-Policy: sandbox; default-src 'none'`, so that a
browser opening a relayed URL by itself neither guesses another type
nor runs anything in it. Test cases: `relayTypes` in
[vectors/v0/fetching.json](../../vectors/v0/fetching.json).

Test cases for sections 3.1 to 3.4: `hls` in
[vectors/v0/fetching.json](../../vectors/v0/fetching.json), and the subtitle and
font checks in [vectors/v0/video.json](../../vectors/v0/video.json) (video sections 6.3 to 6.6). The largest sizes and counts (a 2 MiB playlist, 50,000
URIs, cues or events, a 10 MiB font) aren't exercised there, for the
size of the file.

### 3.1 HLS playlists

Version 0 uses a small subset of HLS (RFC 8216): complete playlists
only, audio renditions only, no encryption and no variables.

**Complete from the first fetch.** Every media playlist the source
serves, for a remux or a conversion, lists every segment of the copy
from the first fetch, with `#EXT-X-PLAYLIST-TYPE:VOD` and, as its last
tag, `#EXT-X-ENDLIST`. Every fetch of the same playlist under one ticket
gives the same playlist, so a caller may fetch it once and keep it. A
segment may be made only when it is fetched; its answer then waits,
within the time to the answer of section 2.4. A playlist that grows (one
without `#EXT-X-ENDLIST`, or of type `EVENT`) is refused by the caller:
a player reads it as live, with no total time and no seeking.

**Several audio tracks.** When the `play` request asks for every audio
track (`audioRenditions`, [playing section 2.1](playing.md#21-the-request)),
the source may make them renditions. When it does, the answer says so
(`audioRenditions` `true`,
[playing section 2.3](playing.md#23-the-answer)), the master playlist
names them as `#EXT-X-MEDIA` audio renditions, one per track, and every
`#EXT-X-STREAM-INF` names their group with `AUDIO="audio"`. Switching
tracks then needs no new playback. Otherwise (`false` or absent) the
master playlist has no `#EXT-X-MEDIA`, the audio comes in the stream, and
another track is another `play`.

**What the source sends.** Lines end in a line feed. The first line is
exactly `#EXTM3U`. A playlist holds only these tags, and the URI lines
after `#EXT-X-STREAM-INF` and `#EXTINF`:

| Playlist | Tags allowed |
|----------|--------------|
| `master.m3u8` | `#EXTM3U`, `#EXT-X-VERSION`, `#EXT-X-INDEPENDENT-SEGMENTS`, `#EXT-X-STREAM-INF`, `#EXT-X-MEDIA` |
| a media playlist it names | `#EXTM3U`, `#EXT-X-VERSION`, `#EXT-X-TARGETDURATION`, `#EXT-X-MEDIA-SEQUENCE`, `#EXT-X-PLAYLIST-TYPE`, `#EXT-X-INDEPENDENT-SEGMENTS`, `#EXTINF`, `#EXT-X-DISCONTINUITY`, `#EXT-X-ENDLIST`, `#EXT-X-MAP` |

- **The stream served is described in the master playlist**, and only
  there: every `#EXT-X-STREAM-INF` carries `BANDWIDTH`, `CODECS` (the
  RFC 6381 strings of what is served) and, for a stream with video,
  `RESOLUTION`; `VIDEO-RANGE` (`PQ` or `HLG`) when the picture served is
  PQ or HLG; and `SUPPLEMENTAL-CODECS` when Dolby Vision is kept.
- **Segments** are written as
  [playing section 2.7](playing.md#27-delivery) says (`hvc1` for HEVC
  in `mp4` segments; Dolby Vision kept on a compatible base, or written
  `dvh1`).
- URIs are only in URI lines, in `#EXT-X-MAP`'s `URI` attribute, written
  `#EXT-X-MAP:URI="<name>"`, and in `#EXT-X-MEDIA`'s `URI` attribute.
  Each is a bare name (section 1).
- `#EXT-X-MEDIA` has exactly these attributes: `TYPE=AUDIO`,
  `GROUP-ID="audio"`, `NAME="<track ID>"` (the track's `a<n>`, as the
  listing and `play` give it, never its title), `LANGUAGE="<tag>"` when
  the track has a language, `DEFAULT=YES` or `NO`, `AUTOSELECT=YES` or
  `NO`, `CHANNELS="<n>"` when known (`CHANNELS="16/JOC"` for an E-AC-3
  track whose `objects` is `dolby-atmos`), and `URI="<name>"`. At most 32 of
  them, one with `DEFAULT=YES`. The caller maps each rendition to its
  track by `NAME`, and names it to its viewer in its own words.
- Every media playlist has `#EXT-X-TARGETDURATION`, an integer from 1 to
  60, and `#EXT-X-PLAYLIST-TYPE:VOD`. Every `#EXTINF` duration is a
  decimal above 0 that, rounded to the nearest integer, is at most the
  target duration (RFC 8216 section 4.3.3.1).
- Not in version 0, so never sent: `#EXT-X-MEDIA` of another type than
  `AUDIO` (subtitles are fetched apart, section 3.4),
  `#EXT-X-I-FRAME-STREAM-INF` (seek-bar previews are sheets),
  `#EXT-X-KEY` and `#EXT-X-SESSION-KEY` (TLS protects the media),
  `#EXT-X-DEFINE` (no variable substitution), `#EXT-X-SESSION-DATA`,
  `#EXT-X-BYTERANGE`, and the low-latency tags (`#EXT-X-PART`,
  `#EXT-X-PRELOAD-HINT`, `#EXT-X-RENDITION-REPORT`,
  `#EXT-X-SERVER-CONTROL`, `#EXT-X-SKIP`).
- A playlist holds at most 50,000 URIs.

**What the caller checks.** In this order; the first failure refuses the
whole playlist:

1. It is at most 2 MiB (2,097,152 bytes).
2. It is split into lines at each line feed; one carriage return at the
   end of a line is removed.
3. The first line is exactly `#EXTM3U`.
4. Empty lines are skipped. A line that starts with `#` is a tag or a
   comment. Any other line is a URI line, and must be a bare name, with
   nothing before or after it.
5. In a tag line, every `URI=`, in any case and anywhere in the line
   (inside another attribute's quoted string too), is followed by `"`, a
   bare name, and `"`. So an unquoted URI, an empty one, and one holding
   `/`, `?`, `#`, `%`, a scheme or a host are refused. HLS quoted strings
   have no escapes, so nothing else can end the string.
6. No line is `#EXT-X-DEFINE` or starts with `#EXT-X-DEFINE:`.
7. No line starts with `#EXT-X-KEY:` or `#EXT-X-SESSION-KEY:`.
8. It holds at most 50,000 URIs, counting URI lines and `URI=` values.
9. A media playlist (one with an `#EXTINF` line) has exactly one
   `#EXT-X-PLAYLIST-TYPE:VOD` line, exactly one `#EXT-X-ENDLIST` line,
   after its last URI line, at least one `#EXT-X-TARGETDURATION` line,
   and `#EXT-X-TARGETDURATION` and `#EXTINF` values within the bounds
   above; each `#EXTINF` is checked against the first
   `#EXT-X-TARGETDURATION`. A playlist with neither
   `#EXT-X-STREAM-INF` nor `#EXTINF` is refused.
10. In a master playlist, every `#EXT-X-MEDIA` line has `TYPE=AUDIO` and
    a `NAME`, quoted (`NAME="a1"`), that is an audio track ID of the
    playback; at most 32 of them.

Then, for a caller that relays:

- Tags outside the subset, and comments, should be dropped before the
  playlist is served to the viewer. They may be passed on unchanged
  instead: step 5 holds for them too.
- The caller serves the playlist without rewriting a URI: each bare name
  resolves under the caller's own route for the playback, which fetches
  the same name from the source.
- It may refuse to fetch a name that none of the playback's playlists
  named.

### 3.2 The file

`file` serves the copy as it is: its exact bytes, all its tracks, never
remuxed or converted.

- **Its size and identity are the listing's.** The copy's `size` and
  `etag` are in the listing ([video section 3.2](video.md#32-copies)),
  before anyone plays it. `size` is the file's exact length in bytes;
  `etag` changes whenever its bytes change.
- **Stable bytes.** While a copy's `etag` holds, every read of it, under
  any ticket of any playback, gives the same bytes at the same offsets.
  When its bytes change, the source gives it a new `etag`, and the
  change reaches the listing as a change of the title
  ([listing section 3.2](listing.md#32-whole-list-or-changes)).
- **Headers.** Every `200` or `206` for the file carries
  `Accept-Ranges: bytes` and `ETag: "<etag>"`, a strong entity tag
  holding the copy's `etag`. A `206` carries `Content-Range` with the
  exact `size` as *total* (section 2.1).
- **What the caller checks.** On every answer for the file: `ETag` is
  the `etag` it knows for the copy (the listing's, or the `play`
  answer's when they disagree, as
  [playing section 2.3](playing.md#23-the-answer) says), and
  `Content-Range`'s *total* (or, for a `200`, `Content-Length`, which a
  `200` must carry) is its `size`. Either one different means the copy
  changed: a failed fetch, and the caller reads the title again. It
  never joins bytes of two `etag`s in one read.

### 3.3 The file as a plain file

A caller may present a source's copy to its own media server and its
clients as a plain file at an address of its own, before anyone plays it
([playing section 2.7](playing.md#27-delivery): the `file` delivery,
and a playback started by the first read). What it may rely on:

- **The length**: the copy's `size` from the listing. It answers its
  clients' `HEAD` with it, and their ranges against it, with `206` and
  `Content-Range: bytes <start>-<end>/<size>`, or `416` with
  `Content-Range: bytes */<size>` past the end, the `416` without
  fetching.
- **The identity**: the copy's `etag`. It may give it to its clients as
  its own `ETag`, and keep what it read (a header, an index) for as long
  as the `etag` holds.
- **Stable bytes** (section 3.2): a read at an offset gives the same
  bytes in any playback of the copy while the `etag` holds.
- **Byte ranges**: each read of its clients becomes a fetch of `file`
  with a range under the ticket of the playback; it may fetch a larger
  range than asked (read ahead), within its bounds (section 2.4), never
  past the end.
- **A restart.** When the playback ends while the file is still being
  read (a long pause), it may start a new playback of the same copy and
  go on reading at the same byte, under the new ticket, only if the
  `etag` is unchanged ([playing section 2.7](playing.md#27-delivery):
  restarts). The first answer under the new ticket is checked as
  section 3.2 says: a different `ETag` or length ends the read, as a
  failed fetch.

It must not read the file to learn what it holds: the details come from
the listing only ([listing section 3.4](listing.md#34-copies)), since
each read would start a playback on the source. Its media type is the
copy's `mediaType`, as section 3 says for the file.

### 3.4 Subtitles, fonts, sheets and images

Each is fetched only at a name the answer opened (section 1), read
whole, without `Range`, within its size (section 2.4); then checked as
the content part says, by its content, whatever its `Content-Type`; then
used, or served at an address of the caller's own, to the viewer
playing it only. A caller that relays never hands the source's URLs to
the viewer.

| What | URL (section 1) | Tickets | Answer | Relayed as |
|------|-----------------|---------|--------|------------|
| a text track as WebVTT, a stretch or whole | `subtitles/<id>/<part>`, `subtitles/<id>/whole` | playback, download | WebVTT, rebuilt ([video section 6.3](video.md#63-webvtt)) | `text/vtt; charset=utf-8` |
| an ASS or SSA track as ASS, a stretch or whole | `ass/<id>/<part>`, `ass/<id>/whole` | playback, download | ASS, rebuilt ([video section 6.4](video.md#64-ass)) | `text/x-ass; charset=utf-8` |
| a stretch of a picture track as PGS | `pictures/<id>/<part>` | playback, download | PGS (a VobSub or DVB track converted by the source), checked ([video section 6.5](video.md#65-picture-subtitles)) | `application/octet-stream` |
| a font | `fonts/<n>` | playback, download | a TrueType or OpenType file ([video section 6.6](video.md#66-fonts)) | `font/ttf` or `font/otf` |
| a preview sheet | `trickplay/<n>` | playback, previews | a JPEG ([video section 5.5](video.md#55-seek-bar-previews)) | `image/jpeg` |
| the image of a `local` title | `image` | image | a JPEG or a PNG ([listing section 4.4](listing.md#44-the-image-of-a-local-title-image)) | `image/jpeg` or `image/png` |

- **Stretches** cover 120 seconds of the copy each, part *n* from
  *n* × 120 seconds to (*n* + 1) × 120 seconds, starting 10 seconds
  early, so that a line already on screen comes along; the caller drops
  the doubles. A stretch with nothing in it is a `200` with an empty
  body for a picture track, and a WebVTT part with no cue, or an ASS
  part with no event, for a text track.
- **Whole text tracks.** A text track may be fetched whole, not only in
  stretches, under a playback's or a download's ticket. An ASS or SSA
  track may be fetched as WebVTT, its styling flattened, or as ASS, in
  stretches or whole. Picture tracks come in stretches only.
- **Fonts.** The fonts a copy's ASS tracks use, `fontCount` of them in
  the answer ([video section 6.6](video.md#66-fonts)), at most 64 per
  copy, each at most 10 MiB, 64 MiB in all. The caller tells a font by
  its first four bytes: `00 01 00 00` or `true` is TrueType
  (`font/ttf`), `OTTO` is OpenType (`font/otf`); any other is refused, a
  font collection (`ttcf`) included. A caller may refuse fonts entirely,
  and never fetch them.
- **Sheets** are fetched under the playback's ticket, or under the
  ticket of a `previews` call with a `versionId`
  ([video section 5.6](video.md#56-previews)), which opens that copy's
  sheets only. Their count is the listing's: ⌈`tileCount` / (`columns` ×
  `rows`)⌉ of the copy's `previewLayout`. The source answers `404` for a
  sheet number at or past it.
- **Images.** The image of a `local` title
  ([video section 3.10](video.md#310-the-description-of-a-local-title),
  [music section 4](music.md#4-pictures)) is fetched under the ticket of
  an `image` call
  ([listing section 4.4](listing.md#44-the-image-of-a-local-title-image)),
  which opens that image only. The caller tells JPEG from PNG by content
  (`FF D8 FF`, or the 8-byte PNG signature), and checks and re-encodes
  it as listing section 4.4 says.

## 4. Tickets

### 4.1 The ticket's form

A ticket matches `^[A-Za-z0-9_-]{1,64}$`. It is the only credential: a
bearer capability. The source makes each ticket from at least 128 bits
of a cryptographically secure random source, never from a counter, a
time or any other value a caller could predict. A ticket is never
reused, for another playback or after its own has ended. The source
compares tickets in a way whose time doesn't depend on how much of a
ticket matches (a lookup by a hash of the ticket is enough), and
neither side writes tickets into logs, diagnostics or error messages.
That includes what runs in front of either side and records request
paths: a reverse proxy's or a load balancer's access log, tracing, crash
reports. Each leaves the ticket out of the path it keeps (for example,
writing `<stream root>…/<name>`), or keeps no paths of media URLs.

### 4.2 Kinds and how long each works

Every ticket is of one kind, given by one call, and opens only the URLs
its kind opens:

| Kind | Given by | Opens | Works until |
|------|----------|-------|-------------|
| playback | `play`, to watch ([playing](playing.md#2-play)) | the stream (`hls` or `file`), the names section 1 opens for it (subtitles, fonts, sheets, queue entries) | its playback ends (below) |
| download | `play` with `purpose: download` ([playing section 6](playing.md#6-downloads)) | the stream, its subtitles and fonts | its playback ends, without the idle limit; at most 24 hours after the answer (section 4.3) |
| previews | a `previews` call ([video section 5.6](video.md#56-previews)) | the sheets of the copy it names, by its `previewLayout` | 10 minutes after the answer |
| image | an `image` call ([listing section 4.4](listing.md#44-the-image-of-a-local-title-image)) | the `image` of the title it names | 10 minutes after the answer |

A carrier may add kinds of its own, given by its own calls or purposes,
each with what it opens and how long it works (MSFP adds `scan`). A
carrier's kind follows section 4.1, and opens only names of section 1.

A playback's ticket works while its playback is live. The playback ends,
and the ticket with it, when:

- the caller sends `stop` ([playing](playing.md#4-stop));
- neither `progress` nor a media request came for its idle limit
  ([playing section 3](playing.md#3-progress); not for a download);
- the carrier withdraws the caller's access;
- the library holding the copy is no longer one the caller may see;
- or for any other ending
  [playing section 5](playing.md#5-a-playbacks-states-and-endings) lists.

A previews ticket and an image ticket are no playback: they count
against no limit, get no `progress` or `stop`, and fetches under them
don't make them last longer. The third and fourth endings above end
them too: for an image ticket, the library is the one holding the title
it names, and a `local` title the caller may no longer see ends it as
well ([listing section 4.3](listing.md#43-titles-no-public-source-knows-the-description)).

Under a ticket that has stopped working, or for a URL its kind doesn't
open, the source answers `404`
([base section 4](base.md#4-refusals): ticket refused). A ticket works
only for the caller it was given to, as the carrier knows it.

### 4.3 Downloads

A download's limits are the carrier's
([playing section 6](playing.md#6-downloads)). At the media level:

- **Pacing.** When the carrier caps a download's speed (MSFP:
  `downloadKbps`), the source sends a download ticket's bytes no faster
  than that cap, measured over every window of 10 seconds, across all
  the ticket's fetches together, so that downloads never take all its
  bandwidth. It slows the body; it never refuses a read for its speed.
- The caller must not take a slow body for a failure: only the time to
  the answer (section 2.4) and the ticket's end bound a fetch.
- Ranges and checks are those of any `file` or `hls` stream.

## 5. Security considerations

- **Media is protected by TLS only.** The ticket and the bytes aren't
  signed. HTTPS is required, with certificates the carrier says the
  caller accepts, so an observer can't read a ticket, and an attacker
  on the path can't change the media without breaking TLS.
- **Tickets in paths.** A ticket travels in the URL path, which
  servers and proxies log by default, and it opens its media until it
  ends. A log that kept it gives that media to whoever reads the log;
  hence the rule of section 4.1 for what runs in front of either side.
- **Hostile media.** Check playlists, and what the content parts add
  ([video section 7](video.md#7-security-considerations): subtitles,
  fonts, preview sheets), before using or relaying them; never let a
  playlist name anything outside the stream.
- **What remains.** Subtitles and fonts from the source reach the
  viewer's devices. Rebuilding them removes the known ways to attack a
  player or a font renderer, not all of them. A caller that doesn't want
  that risk refuses fonts (section 3.4) and fetches text tracks in
  stretches, as WebVTT.
- **The file as it is.** A `file` delivery sends the copy's own bytes,
  with all its tracks and metadata, to the viewer's devices. Only its
  media details come from the listing; nothing the file holds is
  trusted by the caller.
- **Downloads** read a copy outside a watched playback. Their pacing
  (section 4.3) is the source's, enforced on every byte it sends, never
  left to the caller.

## 6. Open questions

1. **Media isn't signed.** Only TLS protects what the stream root serves.
   With HTTPS required, that is true in every case; signing media (per
   segment, or signed playlists with hashes) would cost far more.
2. **Cookies.** MSFP version 0 told the caller to send none. Here the
   source reads none instead, since a carrier's caller may be a browser
   player, which sends its cookies whatever the page asks.

The choices made while MSFP version 0 was written, for the rules that
moved here, stay listed in MSFP's
[media open questions](https://github.com/msfp-io/msfp-spec/blob/main/spec/v0/media.md#6-open-questions).
