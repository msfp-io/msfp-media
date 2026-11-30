# MSFP Media version 0: playing

**Draft.**

Playing lets a caller start, keep and stop a playback of a title a
source holds, within limits the carrier sets: to watch it, or to
download it. Which titles it plays, and what their playbacks carry
besides, is said by the content parts,
[video](video.md#5-playing-a-film-an-episode-or-an-extra) and
[music](music.md#5-playing-a-track) (section 2.4). It builds on the
[base](base.md), [listing](listing.md) (it plays title keys from
`titles`) and [fetching](fetching.md) (the caller builds media URLs
from its answers' tickets). Its calls are `play`, `progress` and
`stop`; the carrier says how each reaches the source, and may add
purposes and limits of its own.

The words "must", "must not" and "should" carry their usual meaning in
specifications.

## Contents

1. [Terms](#1-terms)
2. [play](#2-play)
   1. [The request](#21-the-request)
   2. [What the source does](#22-what-the-source-does)
   3. [The answer](#23-the-answer)
   4. [What the content parts add](#24-what-the-content-parts-add)
   5. [Refusals](#25-refusals)
   6. [Choosing the copy and the tracks](#26-choosing-the-copy-and-the-tracks)
   7. [Delivery](#27-delivery)
   8. [The capability list](#28-the-capability-list)
3. [progress](#3-progress)
4. [stop](#4-stop)
5. [A playback's states and endings](#5-a-playbacks-states-and-endings)
6. [Downloads](#6-downloads)
7. [Security considerations](#7-security-considerations)
8. [Open questions](#8-open-questions)

## 1. Terms

- **Source**, **caller**, **carrier**: as in
  [base section 1](base.md#1-terms). The source holds a title's copy and
  streams it; the caller plays it, for a person watching on one of its
  devices, or on its own.
- **Copy**: one version of a title on the source: one file, or several
  files played one after the other as one (parts). A title may have
  several copies (versions). Positions, `durationMs` and the content
  parts' markers are in the whole copy. The listing describes each copy
  before any playback: its version ID, length, media type, exact size,
  `etag` and tracks ([video section 3.2](video.md#32-copies),
  [music section 3.3](music.md#33-a-tracks-copies)). A copy's `etag`
  changes whenever its bytes change.
- **Playback**: one stream the source runs for the caller. It has a
  playback ID and a ticket.
- **Ticket**: an opaque string in `play`'s answer, from which the caller
  builds the media URLs. It is the only credential for fetching the
  media ([fetching section 4](fetching.md#4-tickets)).
- **Delivery**: what the caller asks to be served: the file as it is, a
  remux, or a transcode (section 2.7). Absent, the baseline every caller
  plays (section 2.7), or, with a capability list, what the source picks
  from it (section 2.8).
- **Purpose**: why a playback is started: `play` (a viewer watches it)
  or `download` (section 6). A carrier may add purposes of its own
  (MSFP adds `scan`).
- **Viewer session**: one person watching on one device. A playback
  serves one viewer session (section 2.7).

## 2. play

`play`. The caller asks the source to start a playback of a title for
one viewer session.

### 2.1 The request

| Field | Type | Required | Content |
|-------|------|----------|---------|
| `title` | string | yes | the key of a title `play` takes (section 2.4), as the source sent it in `titles` |
| `purpose` | string | no | `play`, `download` (section 6), or one the carrier adds; absent means `play` |
| `delivery` | string | no | `file`, `remux` or `transcode` (section 2.7); absent: the baseline (section 2.7), or what the source picks from `capabilities` (section 2.8) |
| `mediaType` | string | with `delivery` `remux` only, and then required | the remux's media type: subtype `mp2t` or `mp4` (section 2.7) |
| `transcode` | transcode object | no; with `delivery` `transcode` only | the targets of the transcode (section 2.7) |
| `capabilities` | capability list | no; never with `delivery` | everything the device plays (section 2.8), for the source to pick the delivery |
| `audioRenditions` | boolean | no | `true`: when served as HLS, every audio track of the copy as a rendition ([fetching section 3.1](fetching.md#31-hls-playlists)), so that switching tracks needs no new playback; the answer says whether the source made them (section 2.3) |
| `startPositionMs` | integer | no | where to start, in milliseconds; 0 to 8,640,000,000 (100 days) |
| `maxBitrateKbps` | integer | no | the viewer's bitrate cap, kbit/s; 0 to 10,000,000; 0 means none |
| `versionId` | string | no | the copy to play: a copy's `id` in the listing; any string, one that names none of the copies, of whatever form, plays the first copy; without it, the first copy (section 2.6) |
| `audioTrack` | string | no | the audio track to play: a track ID of that copy in the listing, `a` and a number from 0 to 999 without leading zeros (`a01` is invalid); without it, the file's default audio (section 2.6) |
| `replaces` | string | no | the playback ID of a live playback of this caller that this one replaces (a change of track, copy, delivery or quality), `^[A-Za-z0-9_-]{1,64}$` (section 2.3) |

The request carries no language and names a subtitle only to burn it
in (`transcode.burnSubtitle`, [video section 5.1](video.md#51-the-request)).
The content parts may add members: video the subtitle burned in;
[music](music.md#5-playing-a-track) the next tracks of a queue, at most
5, each with its own `versionId` and `delivery` if it wants, which the
source prepares under the same playback, and which count once against
the carrier's limits.

Without `capabilities`, the request says nothing of the viewer's
device. The caller has every copy's facts in the listing, and knows
what its device plays: it chooses the copy and the audio track, and
asks for what it wants with `delivery`, or leaves `delivery` out for
the baseline that every caller plays (section 2.7). With
`capabilities`, it still chooses the copy and the audio track, and the
source chooses the delivery (section 2.8).

**Values.** Requests follow the rule for unknown values of
[base section 3](base.md#3-unknown-values). `purpose` and `delivery`
name the language's own steps: a `purpose` not of its list (nor the
carrier's) is refused (`400`); a `delivery` that is a token but not of
its list is refused with `409` `delivery-refused`, since it names what
to serve. A remux's media type, a transcode codec and a `range` that are
well-formed but that the source doesn't make are refused with `409`
`target-refused` (section 2.7). A
value that isn't a token, or a `mediaType` that isn't a media type
(base section 3), is malformed, and refused (`400`). Values in
`capabilities` are hints: section 2.8 says how they are read.

Test cases: `requests` in
[vectors/v0/playing.json](../../vectors/v0/playing.json) (members,
combinations of `purpose` and `delivery`, unknown values), and
`queueEntries` (an entry's own copy and delivery).

### 2.2 What the source does

1. It refuses the request (`400`) when `title` isn't the key of a kind
   `play` takes in a content part in use between the two (section 2.4),
   or a number is out of range: a negative number, or one above its
   range. It refuses (`400`) too a `purpose` not of its list, a
   `delivery` that isn't a token, a `mediaType` that isn't a media type
   (section 2.1), a `transcode` object that breaks section 2.7's forms,
   a combination of `purpose` and `delivery` that section 2.7 doesn't
   allow, a `replaces` that isn't of a playback ID's form, and a `capabilities` that breaks section 2.8's forms, comes
   with `delivery`, `mediaType` or `transcode`, or comes through a
   carrier that doesn't take it (section 2.8).
2. It refuses, with the carrier's refusal, when the carrier's limit for
   the purpose is 0 (MSFP: `409` `stream-limit-reached`).
3. It looks for its copies of that exact key in the libraries the caller
   may see. None: `404` (`gone` when it held the title for this caller
   and no longer does, [base section 4](base.md#4-refusals)).
4. It takes the copy `versionId` names, if it is one of them; else the
   first copy (section 2.6), whatever the form of `versionId`: it is
   never malformed as a string. Then it refuses (`400`) a malformed
   `audioTrack`, and a malformed `transcode.burnSubtitle`: `s` and a
   number from 0 to 999 without leading zeros. On a music track,
   `transcode.burnSubtitle` is ignored, whatever it holds
   ([music section 5](music.md#5-playing-a-track)). A track ID's number has
   no leading zeros, like other numbers of the language: `a01` and
   `s007` are malformed, and so is an empty string.
5. It refuses, with the carrier's refusal, when the carrier's limits for
   the purpose are used.
6. The bitrate cap is the lowest non-zero of: `maxBitrateKbps`,
   `transcode.maxBitrateKbps`, the source's own cap, and the carrier's
   cap for this caller (MSFP: `bitrateKbps`). With none, there is no
   cap. It applies to `play` only; a download's speed is capped as
   section 6 says.
7. With `delivery`, it does what is asked, or refuses. It refuses with
   `409` `delivery-refused` the delivery as such: a `delivery` it
   doesn't make, bandwidth (the copy's overall rate, `size` × 8 /
   `durationMs`, above the cap of step 6, for `file` or `remux`; a
   `durationMs` of 0 is above any cap), its
   policy, or a delivery it can't make of that copy (`file` of a copy
   in several parts). It refuses with
   `409` `target-refused` a target it doesn't make: a remux's media
   type, a remux or transcode whose segment format can't carry the
   copy's streams (`mp2t` of DTS or FLAC), a transcode codec, a `copy`
   or a `range` (sections 2.1 and 2.7), video `copy` of a copy whose
   overall rate is above the cap of step 6 (section 2.7), or a subtitle to burn
   ([video section 5.1](video.md#51-the-request)). It never serves another delivery than the
   one asked. With `capabilities`, it picks the delivery as section 2.8
   says. With neither, it serves the baseline (section 2.7).
8. It starts the playback within the carrier's limits and the source's
   transcode budget (section 2.6). A playback that `replaces` names
   counts as this one's: the limits are checked as if it had ended. Over them: the carrier's refusal, or
   `503` `server-busy`. When the media can't be reached now (a drive
   offline, a source it relays from that doesn't answer): `503`
   `unreachable`. When it has no way to play the copy at all:
   `409` `not-playable`.
9. It answers `200` with the playback.

A copy that holds several episodes starts where
[video section 5.2](video.md#52-several-episodes-in-one-copy) says.

### 2.3 The answer

Answer `200`: the playback object. It says only what the listing can't:
the playback, its ticket, and what plays. It carries no URLs: the
caller builds every media URL from the source's stream root, the
ticket and a fixed name ([fetching section 1](fetching.md#1-the-urls)),
so that it never fetches an address the source wrote. The caller checks
and cleans every field, as listed.

| Field | Type | Content | What the caller requires or does |
|-------|------|---------|----------------------------------|
| `id` | string | the playback ID | must match `^[A-Za-z0-9_-]{1,64}$` |
| `ticket` | string | the playback's ticket | must match `^[A-Za-z0-9_-]{1,64}$` |
| `protocol` | string | `hls` or `file` | anything else: refused; without `delivery` and `capabilities`, or with `remux` or `transcode`, must be `hls`; with `file`, `file`; with `capabilities`, `file` with `method` `direct` and `hls` otherwise |
| `method` | string | `direct`, `remux` or `transcode` | anything else: refused; with `delivery`, must be the one asked (`direct` for `file`); with `capabilities`, the one the source picked (section 2.8) |
| `etag` | string | the `etag` of the copy playing, as the listing gives it | must be 1 to 64 characters of `A–Z a–z 0–9 - _` |
| `positionMs` | integer | where the playback starts, in the copy | required, an integer from 0 to 8,640,000,000 (100 days) |
| `versionId` | string | the copy playing | required, must match `^[A-Za-z0-9_-]{1,64}$` |
| `audioTrack` | string, optional | the audio track playing, `a<n>` | not a string: refused; a string of another form: cleared |
| `audioRenditions` | boolean, optional | `true`: the playlist carries every audio track as a rendition ([fetching section 3.1](fetching.md#31-hls-playlists)); `false` or absent: the source made none | anything but a boolean: refused; `true` with `protocol` `file`: dropped |
| `maxBitrateKbps` | integer, optional | the cap in effect | not an integer: refused; out of 0 to 10,000,000: dropped |
| `progressSeconds` | integer, optional | how often the source wants a `progress` report, in seconds (section 3); a source that sends it must send 45 to 120 | 45 to 120; absent, not an integer or out of range: 60 |

The content parts may add members: [video section 5.3](video.md#53-the-answer)
adds `subtitles`, the subtitle tracks served apart, and `fontCount`, the
copy's fonts. A carrier may add members for its own purposes (MSFP's
`scanBytes`). Nothing else of the copy is in the answer: its tracks,
length and seek-bar previews are the listing's.

**The playback ID** follows the form of other opaque IDs. The source
makes it from at least 128 bits of a cryptographically secure random
source, as it makes tickets
([fetching section 4.1](fetching.md#41-the-tickets-form)), so that
nobody can guess another caller's playback.

**The answer wins.** When the answer's `etag` differs from the
listing's (the copy changed since the listing was read), the caller
goes by the answer for this playback, and reads the title again from
`titles`.

**Audio renditions.** The source makes renditions only when the request
asks for them (`audioRenditions`), and may make none: a request for
them is never refused. The answer's `audioRenditions` says which. With
`false`, switching the audio track means a new playback.

**Version IDs** (`versionId`) are the `id`s of the title's copies in
the listing, which lists every version. They follow the rule of library
IDs ([listing section 2.1](listing.md#21-library-ids)): opaque, chosen
by the source, not derived from its media server's IDs without a key.
They need to be stable only for the life of a title's copies, since a
caller passes them back only in a later `play` of the same title. Track
IDs (`a<n>`, `s<n>`) are those of the copy in the listing
([video section 3.3](video.md#33-streams-and-tracks)).

When the answer breaks a "must" above, the caller sends `stop` for that
`id` and gives up. A member of the wrong JSON type is refused where the
table says so: an `audioTrack` that isn't a string refuses the answer,
while a string of another form than `a<n>` is only cleared.

**Replacing a playback.** To change the audio track, the version, the
delivery or the quality, the caller starts a new playback with `play`,
naming the old one in `replaces`. When the new one starts (`200`), the
source ends the old one at that moment (section 5); the carrier's
counts never count both. When the new `play` is refused, the old
playback stays as it was. A `replaces` that names no live playback of
this caller is ignored, as if absent: the caller learns nothing of
other callers' playbacks. A playback may replace one of another title
or another purpose. The replaced playback frees at once what it held
at once (a stream, a transcode, a download under way), never a count
of a day: a replaced download still counts in the day's downloads. Switching the audio track needs no new playback when
the copy is delivered as `file` (it holds every track) or served with
audio renditions (`audioRenditions` `true` in the answer).

Test cases: `answers` and `replaces` in
[vectors/v0/playing.json](../../vectors/v0/playing.json).

### 2.4 What the content parts add

Each content part says which of its kinds `play` takes, what its
baseline is (what the source serves without `delivery`, section 2.7),
and which members it adds to the request and the answer:

| Content part | `play` takes | Baseline | Adds |
|--------------|--------------|----------|------|
| `video` | films, episodes and extras | H.264 video and AAC audio in complete HLS; for a copy with no `video` (an extra such as a theme song), AAC alone (section 2.7) | a subtitle burned in as a transcode target; the subtitle tracks served apart and the copy's fonts in the answer ([video section 5](video.md#5-playing-a-film-an-episode-or-an-extra)) |
| `music` | tracks | AAC in complete HLS, audio only | the next tracks of a queue, each with its own copy and delivery if it wants ([music section 5](music.md#5-playing-a-track)) |

A caller ignores the members a content part adds when the title played
isn't of that part.

### 2.5 Refusals

`400` `invalid-request`, `404` `not-found` or `gone`, `409`, `503`
`server-busy` or `unreachable`, `500`
([base section 4](base.md#4-refusals)), and the carrier's. A `409` is
one of the language's three, or one of the carrier's, told apart by the
problem `type` of its body:

| Status | `type` | Meaning | The caller tells the viewer |
|--------|--------|---------|-----------------------------|
| 409 | `delivery-refused` | the source won't serve the delivery asked, as such (section 2.2, step 7) | nothing yet: the caller asks again with another delivery (one of `instead`, when the refusal names some), or without `delivery`; when no delivery it can use is left, not playable (for a download: download not available) |
| 409 | `target-refused` | the source doesn't make a target the request names: the media type, codec, `copy`, `range` or subtitle to burn (section 2.2, step 7) | nothing yet: the caller asks again with other targets (one of `instead`, when the refusal names some), another delivery, or without `delivery`; when nothing it can use is left, not playable (for a download: download not available) |
| 409 | `not-playable` | the source has no way to play its copy | not playable |
| 409 | a carrier's (MSFP: `stream-limit-reached`) | the carrier's limits for the purpose are all in use or reached, or the limit is 0 (section 2.2, steps 2 and 5) | busy now |
| 503 | `server-busy`, `unreachable` | the source's transcodes are all in use; the media can't be reached now | busy now |

The source must send `not-playable` with `409` only for a title it
can't play at all, `delivery-refused` for a delivery it won't make of a
copy it can play, `target-refused` for a target it doesn't make, and the carrier's refusal for the carrier's limits. A
caller must read the `type` of a `409`: `not-playable` means not
playable; `delivery-refused` and `target-refused` mean asking for
something else; any other
`type`, or a body without one, means busy now. A body that isn't JSON
counts as a body without a `type`. A `429` or `503`, a refusal the
carrier doesn't vouch for, and no answer at all mean busy now. Any other refusal of the language (`400`, `404`, `500`)
means not playable: on `play`, a `500` is read as not playable, though
[base section 4](base.md#4-refusals) calls it temporary for other calls.

With `capabilities` (section 2.8), the source picks only deliveries it
makes: it never answers `delivery-refused` or `target-refused`, and answers `not-playable`
only when it can't serve even the baseline.

Test cases: `refusals` in
[vectors/v0/playing.json](../../vectors/v0/playing.json), each with
whether the carrier vouches for it.

### 2.6 Choosing the copy and the tracks

The caller chooses: it has every copy's facts in the listing and knows
its device. The source only plays what it is asked.

- The listing gives a title's `copies` in the source's order of
  preference, best first ([video section 3.7](video.md#37-the-order-of-copies)).
- **The copy.** A `versionId` that names one of the title's copies: that
  copy plays. Without one, or with one that names none of them,
  whatever its form, the first copy plays.
- **The audio.** An `audioTrack` that names an audio track of that copy:
  that track plays. Without one, or with one that isn't a track of the
  copy, the file's default audio plays: the track the file marks
  default, else its first audio track; never a choice a person of the
  source saved.
- **The subtitles** are the caller's own choice, among the listing's
  tracks and those the answer serves apart
  ([video section 5.3](video.md#53-the-answer)). The request names a
  subtitle only to burn it in (`transcode.burnSubtitle`).
- The answer says what plays (`versionId`, `audioTrack`).

With `delivery` `file`, the copy comes with all its tracks, and the
viewer's player selects the audio itself; the answer's `audioTrack` is
the one chosen as above, which the player starts with.

**How it's served.** With `delivery`, as asked (section 2.7). With
`capabilities`, as the source picks (section 2.8). With neither, the
baseline (section 2.7): `method` is `direct` or `remux` when the copy's
streams already are within the baseline, and `transcode` otherwise. A
transcode counts as one only when it converts a stream: with its video
`copy`, or for a copy with no `video`, only when its audio is converted
(section 2.7). The limits then decide:

| What the copy and track need | Limits | Result |
|------------------------------|--------|--------|
| `direct` or `remux` | a stream free in the carrier's limits | `200` |
| `transcode` | a stream free, a transcode free in the carrier's limits and in the source's budget | `200` |
| `transcode` | the carrier's transcodes all used or 0, or the source's budget used | `503` `server-busy` |
| anything | the carrier's streams all used, or 0 | the carrier's refusal (MSFP: `409` `stream-limit-reached`) |
| no way to play the copy | any | `409` `not-playable` |

The source's **transcode budget** is its own: what it can transcode at
once, less what it keeps for its own uses. A download's transcode takes
one from it too. A remux found to re-encode the video counts as a
transcode from then on, when the source can tell.

A `play` with `delivery` `file` or `remux` never transcodes: it is how a
caller forbids a transcode. One with `delivery` `transcode` needs a
transcode free, as the second and third rows say, unless it converts
nothing: its video `copy` or the copy with no `video`, and its audio
`copy` or the copy with no audio track. So an audio-only copy asked
with `audioCodec` `copy` takes no transcode, as video `copy` with audio
`copy` doesn't.

The source doesn't fall back to another copy, track or quality to avoid
a transcode.

Test cases: `requests` and `deliveries` in
[vectors/v0/playing.json](../../vectors/v0/playing.json).

### 2.7 Delivery

**The deliveries.**

| `delivery` | What is served | `method` in the answer | How it is fetched |
|------------|----------------|------------------------|-------------------|
| `file` | the copy as it is, all its tracks | `direct` | by byte ranges ([fetching section 3.2](fetching.md#32-the-file)) |
| `remux` | the copy's streams, unchanged, in the media type the request names | `remux` | as complete HLS ([fetching section 3.1](fetching.md#31-hls-playlists)) |
| `transcode` | the copy converted to the targets of `transcode` | `transcode` | as complete HLS ([fetching section 3.1](fetching.md#31-hls-playlists)) |
| absent | the baseline (below), or what the source picks from `capabilities` (section 2.8) | any | as complete HLS ([fetching section 3.1](fetching.md#31-hls-playlists)); by byte ranges when the source picks the file |

**The baseline.** Without `delivery` or `capabilities`, the source
serves what every caller must be able to play, in complete HLS of
MPEG-TS segments (`video/mp2t`; `audio/mp2t` for a copy with no
`video`), never `mp4` segments:

- for a copy with video (a film, an episode, an extra): H.264 at most
  High profile and level 4.1, 8-bit 4:2:0, progressive, SDR in BT.709
  (H.273 primaries, transfer and matrix 1); and AAC-LC, at most 2
  channels, at most 48 kHz;
- for a copy with no `video` (a track, or an extra such as a theme
  song): the same AAC, audio only.

It may leave a stream unchanged only when it is already within that,
and only when the copy's overall rate, `size` × 8 / `durationMs`, is
within the cap of section 2.2, step 6; above the cap, it converts the
video stream (the audio, for a copy with no video) within the cap. A
fact the listing leaves out (a `codecs`, a `bitDepth`, a colour's
`primaries`, `transfer` or `matrix`, a track's `channels` or
`sampleRate`) isn't known to be within: that stream is converted. It
never serves the file without `delivery` or `capabilities`.

**A copy made of several parts** (section 1) is never delivered as
`file`: a `play` with `delivery` `file` of such a copy, whatever its
`purpose`, is refused with `409` `delivery-refused`; it may be asked for
as `remux` or `transcode`, and without `delivery` it is served as the
baseline ([fetching section 1](fetching.md#1-the-urls)). So it is
neither presented as a plain file, nor downloaded as it is. The size
the caller presents for a `file` is the copy's exact `size` in the
listing ([video section 3.2](video.md#32-copies)).

**Purpose and delivery.** Combinations of `purpose` and a `delivery` of
the list not in this table are refused (`400`), as is a request without
`delivery` for a purpose whose row doesn't allow it absent (a
`download` without `delivery`, say); a `delivery` that is a
token not of the list gets `409` `delivery-refused` (section 2.1),
whatever the purpose. A carrier that adds a purpose adds its row:

| `purpose` | `delivery` allowed |
|-----------|--------------------|
| `play` (or absent) | `file`, `remux`, `transcode`, absent |
| `download` | `file`; `transcode` with `transcode.maxHeight` or `transcode.maxBitrateKbps` (section 6) |

**Remux.** `mediaType`, required with `delivery` `remux` and only
there, is a media type ([base section 3](base.md#3-unknown-values)) of
subtype `mp2t` (MPEG-TS segments) or `mp4` (fragmented MP4 segments),
the two segment formats of HLS: `video/mp2t` or `video/mp4`, or, for a
copy with no `video`, `audio/mp2t` or `audio/mp4`. A value that isn't a
media type is refused (`400`); a well-formed one the source doesn't
make, another subtype or the wrong top-level type among them, gets
`409` `target-refused`. A remux is always served as complete HLS.

**Transcode targets.** The `transcode` object, with `delivery`
`transcode` only (with any other `delivery`, or none, it is refused,
`400`). All members are optional; one left out takes the baseline's
value.

| Field | Type | Values | Left out | The source serves |
|-------|------|--------|----------|-------------------|
| `videoCodec` | string | a codec token of the [registry](../registry.md) (`h264`, `hevc`, `av1`, `vp9`), or `copy` | `h264` | the picture in that codec, or unchanged with `copy`; ignored for a copy with no `video` |
| `maxHeight` | integer | 480, 720, 1080, 1440, 2160 or 4320 | the copy's own height | a picture at most that tall, never scaled up; ignored with video `copy` and for a copy with no `video` |
| `maxBitrateKbps` | integer | 1,000 to 10,000,000, a whole 1,000 | no cap but step 6's | at most that overall bitrate (with the cap of section 2.2, step 6, the lower wins) |
| `audioCodec` | string | a codec token of the registry (`aac`, `ac3`, `eac3`, `opus`, `flac`), or `copy` | `aac` | the audio in that codec, or unchanged with `copy` |
| `audioChannels` | integer | 2, 6 or 8 | 2 | at most that many channels, never upmixed; ignored with audio `copy` |
| `range` | string | `sdr` or `keep` | `sdr` | `sdr`: tone-mapped to SDR, 8-bit, BT.709; `keep`: the copy's transfer and primaries kept, 10-bit, HDR10+ kept where the codec carries it; ignored with video `copy` and for a copy with no `video` |

- **Values.** A codec that is a token the source doesn't encode, or
  doesn't know, and a `range` that is a token not of its list, are
  refused with `409` `target-refused`; a value that isn't a token, or
  a number not of its values, is refused (`400`). The video part adds
  one target ([video](video.md#51-the-request): `burnSubtitle`, one
  subtitle track burned into the picture).
- **`copy`** (a value of `videoCodec` and `audioCodec`, like `delivery`
  a step of the language's own, not a registry token): that stream is
  served unchanged. `409` `target-refused` when the segment format
  can't carry it. A copied stream takes none of the targets that would
  change it (`maxHeight` on video, `audioChannels` on audio).
  `burnSubtitle` with video `copy` is refused, `409` `target-refused`.
  Video `copy` of a copy whose overall rate, `size` × 8 / `durationMs`,
  is above the cap of section 2.2, step 6 (a `durationMs` of 0 is above
  any cap) is refused, `409` `target-refused`, as a `file` or a `remux`
  of it is refused for bandwidth: a copied picture can't be brought
  within the cap. A transcode whose video is `copy`, or of a copy with
  no `video`, counts as a transcode (section 2.6) only when its audio is
  converted: `audioCodec` `copy` of an audio-only copy converts nothing.
- **`range`.** Dolby Vision is dropped unless the video is `copy`. A
  source that can't make the range asked: `409` `target-refused`.
- **Exactly as asked.** The source converts to exactly the targets
  given, and the baseline's values for those left out, or refuses with
  `target-refused`; it never serves something close. It has no
  bitrate ceiling of its own beyond step 6's caps.

**A source that relays.** A source that holds a copy through another
source (it reads it from that source, as a caller, and serves it to its
own callers) and is asked for a transcode asks that other source for
the file (`delivery` `file`) and transcodes it itself, when it can;
otherwise it asks the other source for the transcode. Between two
sources the ask is always explicit: `delivery`, or the baseline, never
a capability list (section 2.8).

**Segments.** In `mp4` segments, of a remux or a transcode alike, HEVC
is written with the `hvc1` sample entry, parameter sets out of band.
Dolby Vision with a compatible base layer (`dv.compatibility` not 0,
such as profile 8) keeps the base's sample entry (`hvc1`, `av01`) and
is announced by the master playlist's `SUPPLEMENTAL-CODECS`
(`dvh1…/db1p`); Dolby Vision with no compatible base (profile 5) is
written `dvh1` (`dav1` on AV1). The master playlist
describes the stream served ([fetching section 3.1](fetching.md#31-hls-playlists)).

**A playback may start on the first read.** A caller may present a
source's copy to its own media server and clients as a plain file, at
an address of its own, before anyone plays it, with the length, media
type, tracks and size the listing gives. It calls `play` when its media
server or a client first reads that address, not before: presenting a
file, and listing it, start nothing on the source. Reads of the address
then go to that playback's `file`.

**Restart.** When a playback with `delivery` `file` has ended while its
file was still being read (a long pause: the idle limit of
section 3), a caller may start a new playback of the same copy
(`versionId` its `id`, same `purpose`, same `delivery`) and go on
reading at the same byte, **only if the new answer's `etag` is the
`etag` it was reading**. It sends a new `play`; the source treats it as
any other, against the same limits. When the `etag` differs, or the new
`play` is refused, the caller must not join bytes of the two: it stops
the new playback if there is one, fails the read, and reads the title
again from `titles`. A restart is made only for a read that arrives: a
caller never keeps a playback live, or starts one, ahead of a read.

**One playback per viewer session**, not per title: two people watching
one title, or one person on two devices, are two playbacks, and all the
reads of one viewer session go through its one playback. A caller must
not share one playback, or its ticket, between viewer sessions.

Test cases: `deliveries`, `baseline` and `restarts` in
[vectors/v0/playing.json](../../vectors/v0/playing.json).

### 2.8 The capability list

A caller that plays on a device of its own may send, instead of
`delivery`, the device's **capability list**: everything the device
plays. The source then picks the delivery, and says which in the
answer's `method` (section 2.3).

- **Only from a player to its own source.** The capability list
  describes a device. A carrier says whether it takes one; a carrier
  between servers must refuse it (`400`), so that no device is ever
  described to another server (MSFP refuses it). Between servers, the
  ask is always explicit (`delivery`, or the baseline).
- **The whole list.** The list names everything the device plays, the
  same for every request: never trimmed to suit a copy, never a named
  profile. A caller that wants a given delivery asks for it with
  `delivery` instead.
- **The same names as copies.** Each entry mirrors the fields of a copy
  ([video section 3.2](video.md#32-copies),
  [music section 3.3](music.md#33-a-tracks-copies)): the registry's
  tokens, media types and RFC 6381 `codecs` strings, so that the source
  matches a copy against the list field by field.
- With `purpose` `play` only, in version 0: with another purpose it is
  refused (`400`).
- The request's own `maxBitrateKbps` (section 2.1), the player's
  estimate of its bandwidth, is the list's bitrate: the cap of
  section 2.2, step 6, holds as for any `play`.

**The list.** `capabilities` is an object:

| Field | Type | Content |
|-------|------|---------|
| `files` | array of media type, optional | the containers the device plays as a file (delivery `file`), by the copy's `mediaType`: `video/mp4`, `video/matroska`, `audio/flac`…; at most 64; absent: none |
| `segments` | array of media type, optional | the HLS segment formats it plays besides the baseline's MPEG-TS (section 2.7), which every caller plays whatever its list: `video/mp4`, `audio/mp4` (`video/mp2t` and `audio/mp2t` may be listed, and add nothing); at most 4; absent: MPEG-TS alone |
| `video` | array of video entry, optional | the video codecs it decodes, each with its limits; at most 32 |
| `audio` | array of audio entry, optional | the audio codecs it decodes, each with its limits; at most 32 |
| `subtitles` | array of string, optional | the subtitle formats it draws itself from inside a file, as the registry's tokens of a subtitle track's `format` (`subrip`, `ass`, `hdmv_pgs_subtitle`…); at most 32 |

Video entry: one codec, and how far the device plays it.

| Field | Type | Content |
|-------|------|---------|
| `codec` | string | required: the registry's token, as a video stream's `codec` (`h264`, `hevc`, `av1`, `vp9`…) |
| `codecs` | array of string, optional | RFC 6381 strings, each a profile it plays and the highest level (and tier) of that profile it plays: `avc1.640033`, `hvc1.2.4.L153.B0`, `av01.0.13M.10`; at most 16; required for the codecs whose streams require `codecs` (`h264`, `hevc`, `av1`, `vp9`) |
| `maxWidth`, `maxHeight` | integer, optional | the largest picture, in pixels, 1 to 100,000; absent: no bound |
| `maxFps` | string, optional | the highest frame rate, `"<num>/<den>"` as a stream's `fps`; absent: no bound |
| `maxBitDepth` | integer, optional | 1 to 16; absent: 8 |
| `transfers` | array of integer, optional | the H.273 transfer characteristics it shows, as a stream's `colour.transfer` (1, 14, 15, 16, 18…), each 0 to 255; at most 16; absent: standard range only (1, 6, 14, 15) |
| `hdr` | array of string, optional | the `hdr` tokens it shows (`hdr10plus`), kept when the source converts the stream; never stops a match; at most 8 |
| `dv` | array of integer, optional | the Dolby Vision profiles it decodes, 0 to 127 (`[5, 8]`); at most 16; absent: none |
| `interlaced` | boolean, optional | `true`: it plays an interlaced picture; absent: it doesn't |
| `maxRefFrames` | integer, optional | on an `h264` entry only (on another, refused: `400`): the most reference frames it plays, 1 to 16; absent: no bound |
| `threeD` | array of string, optional | the `threeD` layouts it shows; at most 8; absent: 2D only |

Audio entry: one codec, and how far the device plays it.

| Field | Type | Content |
|-------|------|---------|
| `codec` | string | required: the registry's token, as an audio track's `codec` (`aac`, `eac3`, `truehd`, `flac`, `opus`…) |
| `codecs` | array of string, optional | the RFC 6381 strings it plays (`mp4a.40.2`, `mp4a.40.5`, `dtsh`); at most 16; required for the codecs whose tracks require `codecs` (`aac`, `dts`) |
| `maxChannels` | integer, optional | the most channels it plays of that codec, 1 to 64; absent: 2 |
| `objects` | array of string, optional | the `objects` formats it renders (`dolby-atmos`, `dts-x`); at most 8 |
| `maxSampleRate` | integer, optional | in hertz, 8,000 to 768,000; absent: no bound |
| `maxBitDepth` | integer, optional | 8 to 32; absent: no bound |

**Reading the list.** The source refuses (`400`) a `capabilities` that
isn't an object, a member of the wrong JSON type, a list past its
bound, an entry without `codec`, an entry without `codecs` (or with
none in it) whose codec requires them (`h264`, `hevc`, `av1`, `vp9`;
`aac`, `dts`), a `maxRefFrames` on an entry that isn't `h264`, a
number out of its range, and a value that isn't of
its form (a token, a media type, a `codecs` string of
[video section 3.5](video.md#35-names), an `fps` fraction). A value of
the right form it doesn't know (a codec, a media type, a `threeD`
layout) is a hint ([base section 3](base.md#3-unknown-values)): it is
ignored, and never matches a copy. Two entries of the same `codec` are
both read: a stream matches when it matches either.

**Matching.** The copy and the audio track are the caller's choice, as
section 2.6 says. The source matches the copy against the list, field
by field:

- **The video stream** matches a video entry when the entry's `codec`
  is the stream's `codec`, and:
  - where the entry has `codecs`: one of its strings has the stream's
    sample entry (the 4CC before the first `.`, compared exactly), its
    profile, and, for AV1 and VP9, its bit depth, and a level (and a
    tier) at or above the stream's. The parts of a `codecs` string a
    consumer ignores ([video section 3.5](video.md#35-names): tolerance)
    are ignored here too; a stream with no `codecs`, where its codec
    requires one, matches no entry;
  - its `width` and `height` are within `maxWidth` and `maxHeight`, its
    `fps` within `maxFps`, its `bitDepth` (8 when absent) within
    `maxBitDepth`, its `refFrames` within `maxRefFrames`;
  - its `colour.transfer` (1 when absent) is one of `transfers`.
    `hdr` never stops a match: what a stream's `hdr` holds is an
    enhancement ([video section 3.6](video.md#36-colour-and-dynamic-range)), and
    a device that ignores it still plays the base. The entry's `hdr`
    says only which enhancements a converted stream keeps (step 3);
  - a stream with `dv` (Dolby Vision): its profile is one of the
    entry's `dv`, or its `dv.compatibility` isn't 0 and its base matches
    without it; a stream without `dv` is never affected by the entry's
    `dv`;
  - it isn't `interlaced`, or the entry says `interlaced`; the copy has
    no `threeD`, or the entry lists it.
- **The audio track** chosen matches an audio entry when the entry's
  `codec` is the track's `codec`, and where the entry has `codecs`, the
  track's `codecs` is one of them, exactly, except that a `codecs` that
  is a bare four-character code (`Opus`, `fLaC`) also matches its
  lowercase form (`opus`, `flac`;
  [video section 3.5](video.md#35-names)); its `channels` is within
  `maxChannels`, its `sampleRate` within `maxSampleRate` and its
  `bitDepth` within `maxBitDepth`. `objects` never stop a match: a track
  whose `objects` the entry doesn't list still plays its base codec.
- **A fact the listing leaves out** ([video section 3.3](video.md#33-streams-and-tracks)
  makes most optional) never matches a limit on it: a stream without
  `width`, `height`, `fps` or `refFrames` matches no entry with
  `maxWidth`, `maxHeight`, `maxFps` or `maxRefFrames`, and a track
  without `sampleRate` or `bitDepth` none with `maxSampleRate` or
  `maxBitDepth`; a track without `channels` matches no entry, since
  `maxChannels` always applies (2 when absent). Such a stream is
  converted, as the baseline converts what it doesn't know to be within
  it. Only `bitDepth` (8) and `colour.transfer` (1) read a default
  here.
- **The file** matches when the copy is one file (no `parts`), its
  `mediaType` is one of `files` (for the pairs the registry lists,
  `audio/<sub>` and `video/<sub>` count as the same container,
  [video section 3.5](video.md#35-names)), its video stream, if any,
  and the audio track chosen both match, and its overall rate,
  `size` × 8 / `durationMs`, is within the cap of section 2.2, step 6.

**What the source picks.** The first of these it can make, in this
order:

1. `file` (`method` `direct`, `protocol` `file`), when the file
   matches;
2. `remux` (`method` `remux`), when the video stream and the audio
   track both match, a segment format it plays (one of `segments`, or
   the baseline's MPEG-TS) can carry them, and the copy's overall rate
   is within the cap;
3. `transcode` (`method` `transcode`), in a segment format it plays
   (one of `segments`, or MPEG-TS): each
   stream that matches is kept unchanged (`copy`), except that when the
   copy's overall rate is above the cap, the video stream (the audio,
   for a copy with no video) is converted even when it matches, within
   the cap: the cap wins over a match; each stream that doesn't match is
   converted to a codec of the list the source encodes, within that
   entry's limits, the cap of step 6, and the targets of section 2.7
   (a height of its steps, never scaled up; `range` `keep` only when
   the entry's `transfers` hold the copy's; an enhancement of the
   copy's `hdr` kept only when the entry's `hdr` lists it; at most the
   entry's `maxChannels`, as 2, 6 or 8);
4. the baseline (section 2.7), which every caller plays, whatever its
   list, within the cap as section 2.7 says.

A `transcode` counts against the limits as section 2.6 says; when none
is free, the source answers as section 2.6 does (`503`), and doesn't
fall back to the baseline to avoid it, unless the baseline needs no
transcode. A subtitle never changes what the source picks: subtitles
are served apart, or burned in only when asked
([video section 5.4](video.md#54-choosing-the-subtitles)).

The answer says what was picked (`protocol`, `method`); what the
stream holds, the master playlist says
([fetching section 3.1](fetching.md#31-hls-playlists)).

Example: a device that plays MP4 and Matroska files, HEVC Main 10 up to
level 5.1 with HDR10 and HLG, H.264 High up to level 5.1, AAC and E-AC-3
up to 6 channels, and draws SubRip and PGS itself:

```json
{"title":"movie/tmdb/949","capabilities":{
 "files":["video/mp4","video/matroska"],
 "segments":["video/mp4"],
 "video":[{"codec":"hevc","codecs":["hvc1.2.4.L153.B0","hev1.2.4.L153.B0"],
   "maxWidth":3840,"maxHeight":2160,"maxBitDepth":10,"transfers":[1,14,15,16,18]},
  {"codec":"h264","codecs":["avc1.640033"],"maxWidth":3840,"maxHeight":2160}],
 "audio":[{"codec":"aac","codecs":["mp4a.40.2","mp4a.40.5"],"maxChannels":6},
  {"codec":"eac3","maxChannels":6,"objects":["dolby-atmos"]}],
 "subtitles":["subrip","hdmv_pgs_subtitle"]},
 "maxBitrateKbps":40000}
```

## 3. progress

`progress`. The caller tells the source that a playback is still
watched, and where.

Request:

| Field | Type | Required | Content |
|-------|------|----------|---------|
| `id` | string | yes | the playback ID from `play`, `^[A-Za-z0-9_-]{1,64}$` |
| `positionMs` | integer | no | where the viewer is; 0 to 8,640,000,000 |
| `at` | integer | no | when the viewer was there, Unix seconds; at most 30 days before the source's clock and at most 5 minutes after it; absent means now |
| `paused` | boolean | no | `true`: the viewer has paused; absent or `false`: playing |

Answer `200`: `{}`.

Refusals: `400` for a malformed body (a `paused` that isn't a boolean
included), an `at` out of its bounds and an
empty `title` ([music section 5.2](music.md#52-the-queue)) included;
`410` `playback-stopped` when the playback isn't live, or isn't this
caller's, except for a download's late reports (section 6).

**The interval is the source's.** The `play` answer's
`progressSeconds` (section 2.3), 45 to 120 seconds, 60 when absent, is
how often the caller sends `progress` while the viewer watches, paused
too: about every `progressSeconds`, never more often than every 45
seconds, except that it reports at once when the viewer pauses or
resumes, however soon after the last report. The **idle
limit** is twice the interval (2 minutes with the default): the source
ends a playback that has had neither a progress report nor a media
request for that long (section 5), except a download (section 6).
Every report counts, paused or not; an open media response held by a
paused player counts as use too.

**Letting a paused playback end.** During a pause, a caller may stop
reporting so that the source ends the playback at the idle limit and
frees what it holds (a transcode, a stream). It reports the pause
first, as above, and sends no `stop`: a `stop` would record the end of
watching. When the viewer resumes after the playback ended, the caller
starts a new `play` from the position it reported; a `progress` for
the ended playback gets `410` (section 3), which the caller then
expects.

`at` is for progress made away from the caller (a download watched
offline, section 6), reported when the device syncs, as it would have
been during a playback. The caller sends reports with `at` in the order
of their `at`; the source keeps, for a playback, the report with the
latest `at`, and ignores one older than a report it already has. The
content parts may add members:
[music section 5.2](music.md#52-the-queue) adds the queued track
playing. No carrier may forbid positions: `positionMs` and
`startPositionMs` are the language's.

Test cases: `reports` in
[vectors/v0/playing.json](../../vectors/v0/playing.json) (`at` bounds).

## 4. stop

`stop`. The caller tells the source a playback is over.

Request:

| Field | Type | Required | Content |
|-------|------|----------|---------|
| `id` | string | yes | the playback ID, `^[A-Za-z0-9_-]{1,64}$` |
| `positionMs` | integer | no | where the viewer stopped; 0 to 8,640,000,000 |
| `at` | integer | no | when the viewer stopped, Unix seconds; bounds as in `progress` (section 3); absent means now |

Answer `200`: `{}`, whether or not the playback was live. A playback ID
of another caller changes nothing.

Refusals: `400` for a malformed body, a position or an `at` out of range
included.

## 5. A playback's states and endings

A playback exists only on the source, from a `200` to `play`. It is in
one of three states:

| State | How it gets there | `progress` | `stop` | Media with its ticket |
|-------|-------------------|------------|--------|-----------------------|
| **started** | `play` answered `200` | `200`; the playback becomes active | `200`; the playback ends | served; the playback becomes active |
| **active** | a `progress` or a media request since it started | `200` | `200`; the playback ends | served |
| **ended** | `stop`, expiry, or one of the endings below | `410` `playback-stopped` (a download's late reports: `200`, section 6) | `200`, nothing changes | `404` |

- **started** and **active** are both *live*: the ticket works, and the
  playback counts against the limits of its purpose. They differ only in
  that an active playback has been used since it started; a source may
  treat them as one.
- **ended** is final. A playback never comes back to life; the caller
  starts a new one with `play`, with a new ID and a new ticket (a
  restart, section 2.7, is such a new playback). A download's late
  reports (section 6) are recorded without making it live.
- A playback ID of another caller, or one the source never gave, is
  treated as ended: `410` on `progress`, `200` on `stop`, and nothing
  changes.

**Duplicate and late calls.**

- A second `stop` of the same playback is answered `200`, and changes
  nothing. A caller may send `stop` again when it got no answer.
- A `progress` that arrives after the playback ended, however it ended,
  gets `410` `playback-stopped`, and the playback stays ended. The
  caller stops its player. The one exception is a download's late report
  with `at` (section 6).
- Calls of one playback may cross on the way: a `progress` sent before a
  `stop` may arrive after it. The source goes by its own state, never by
  the order the caller sent things in.

**How a playback ends.** A live playback ends, and its ticket stops
working at once, when:

- the caller sends `stop`;
- it has had neither a `progress` nor a media request for its idle
  limit, twice its `progressSeconds` (expiry, section 3; a media
  response still open counts as use); never for a download (section 6);
- a `play` that `replaces` it is answered `200` (section 2.3);
- it is a download, 24 hours after its `play` was answered (section 6);
- it has lasted longer than the source's longest playback, if it has
  one; for a download, its 24 hours stand instead;
- the carrier withdraws the caller's access, or the library holding the
  copy is no longer one the caller may see;
- it is a remux found to re-encode the video, and no transcode is left
  for it, in the carrier's limits or in the source's budget
  (section 2.6);
- the source's operator stops it;
- the carrier ends it, for a reason of its own (a carrier's purpose
  with a lifetime of its own, say).

A playback of `file` that ends while its file is still being read may be
followed by a restart (section 2.7).

When it ends, the source stops the work it started for it (the
transcode, open media responses) and frees what it held of the carrier's
limits. An abandoned playback (the caller crashed, or lost its network)
is cleaned up by expiry: the source checks for expired playbacks at
least once a minute, so that one never holds a stream much longer than
its idle limit after its last use, nor a download much longer than its
lifetime.

The ticket must stop working at once in every case: the next media
request after the ending gets `404`, even when the ending was noticed
only then.

## 6. Downloads

A download lets a viewer keep a copy on a device and watch it offline.
Downloads are the carrier's choice: a carrier says whether, and how
many, a caller may make.

- **The request.** A `play` with `purpose` `download` and `delivery`
  `file` (the copy as it is) or `transcode` to a size the request names:
  a `transcode` object with `maxHeight`, `maxBitrateKbps` or both, and
  its other targets as section 2.7 says. Other deliveries of the list,
  and a request without `delivery`, are refused (`400`). `startPositionMs` is ignored: a download is
  served from its beginning.
- **Limits.** It counts against the carrier's limits for downloads, not
  those for watching; a transcode takes one from the source's budget
  (section 2.6). Over the carrier's limits: the carrier's refusal. A
  transcode with the source's budget used: `503` `server-busy`, as for
  a `play`.
- **The ticket** lasts 24 hours from the answer, without the idle
  limit: the caller may read, stop reading and read again, by byte
  ranges, within those 24 hours. It sends `stop` when the download is
  complete or given up, which frees the download at once. A download
  not complete in 24 hours is restarted as section 2.7 says, with a new
  `play` of the same copy, only on the same `etag`.
- **The speed cap.** When the carrier caps a download's speed, the
  source paces its bytes as
  [fetching section 4.3](fetching.md#43-downloads) says, and never
  refuses a read for its speed. A caller must not count a slow download
  read as a failed fetch while bytes keep arriving; the time bounds of
  [fetching section 2.4](fetching.md#24-bounds) to the status line and
  headers still hold.
- **Late reports.** `progress` and `stop` carry `at` (sections 3 and 4)
  for what the viewer watched offline. For a download, the source
  accepts them for 30 days after its `play` (while now is at most the
  time of the `play` plus 30 days, that last second included), even once
  the playback has ended: it answers `200` and records the position, and
  the playback stays ended. A late report without `at`, or after those
  30 days, is answered as for any ended playback: `410` to `progress`,
  `200` to `stop`.

Test cases: `downloads` in
[vectors/v0/playing.json](../../vectors/v0/playing.json).

## 7. Security considerations

- **The ticket** is the only credential for the media, and is carried by
  `play`'s answer: the carrier must protect that answer on the way. A
  download's ticket lives 24 hours: the caller keeps it as it keeps its
  own credentials.
- **Hostile answers.** Treat every field of a `play` answer as untrusted:
  check the ticket and IDs against their forms and numbers against their
  bounds. The answer carries no URLs: the caller builds them
  ([fetching section 1](fetching.md#1-the-urls)), and never fetches an
  address the source wrote.
- **The viewer's privacy.** Nothing in `play`, `progress` or `stop`
  names a person. Without `capabilities`, a request says nothing of the
  device but the delivery asked (sections 2.1 and 2.7). The capability
  list describes the device closely; that is why it goes only from a
  player to its own source (section 2.8).
- **Downloads leave the source.** A downloaded copy stays on a viewer's
  device; the source can stop a download, not take back what was read.
- **Late reports can't be checked.** `at` is the caller's word; the
  source bounds it (section 3) and trusts nothing else to it.

## 8. Open questions

1. **The capability list** (section 2.8) is new: its shape is for the
   owner's review. Writing choices: one object of five lists (`files`,
   `segments`, `video`, `audio`, `subtitles`), each entry mirroring a
   copy's fields with a `max` bound or a list of accepted values; the
   request's own `maxBitrateKbps` as its bitrate; `purpose` `play` only;
   the source picks `file`, then `remux`, then `transcode`, then the
   baseline. `subtitles` and `objects` change nothing the source picks
   in version 0 (subtitles are served apart, or burned in only when
   asked; `objects` ride on their base codec): they are in the list
   because the list is the device's whole.
2. **The delivery with a capability list** is never refused with
   `delivery-refused` or `target-refused` (section 2.5): the source
   picks only what it makes.
3. **Owner's decisions written in** (proposal 19): the source gives the
   progress interval (`progressSeconds`, 45 to 120 seconds, 60 when
   absent; the idle limit is twice it); `progress` says paused or
   playing (`paused`); a change is a new `play` naming the old playback
   (`replaces`); a target the source doesn't make has its own refusal
   (`target-refused`); a source that relays transcodes itself when it
   can (section 2.7). Writing choices: the idle limit as twice the
   interval; a `replaces` naming no live playback of the caller is
   ignored.
4. **Owner's decisions of 2026-11-28**, from building the conformance
   suite's player mode and an independent review of its capability
   checks: an entry without the `codecs` its codec requires is refused
   (`400`), and so is `maxRefFrames` off `h264`; the bitrate cap wins
   over a match and binds the baseline (sections 2.7, 2.8); a fact the
   listing leaves out never matches a limit and is never within the
   baseline; the baseline is in MPEG-TS segments, which every caller
   plays, so `segments` adds to it; `hdr` never stops a match; the
   Dolby Vision condition is the stream's `dv`; `transfers` are 0 to
   255; a bare four-character audio `codecs` also matches its lowercase
   form.
5. **Owner's decisions of 2026-11-29**, from a review of the specs and
   of the vectors: a requested `versionId`, in `play` and in a queue
   entry, may be any string, and one that names none of the copies, of
   whatever form, plays the first copy (section 2.2, step 4;
   [music section 5.2](music.md#52-the-queue)); a transcode that
   converts nothing, an audio-only copy with `audioCodec` `copy` among
   them, takes no transcode (sections 2.6, 2.7); video `copy` of a copy
   above the cap is refused with `target-refused` (sections 2.2 step 7,
   2.7); an answer's `audioTrack` that isn't a string refuses the
   answer, one of another form is cleared (section 2.3);
   `transcode.burnSubtitle` on a music track is ignored
   ([music section 5](music.md#5-playing-a-track)); an AV1 profile 1
   `codecs` in the short form stays refused, since profile 1 is never
   4:2:0 ([video section 3.5](video.md#35-names)).

The choices made while MSFP version 0 was written, for the rules that
moved here, stay listed in MSFP's
[playback open questions](https://github.com/msfp-io/msfp-spec/blob/main/spec/v0/playback.md#10-open-questions).
