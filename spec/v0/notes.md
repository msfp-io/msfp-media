# MSFP Media version 0: notes for implementers

**Not normative.** Nothing here is a rule. The specification names no
product; this file does. It holds what the documents said of particular
media servers and implementations (Overfin, Jellyfin, Plex, Kodi and
others), advice on mapping a media server's names to the vocabularies
MSFP Media uses, and advice to callers on choosing what to play. An
implementation that does otherwise still conforms, as long as it follows
the documents. It comes from MSFP's
[notes for implementers](https://github.com/msfp-io/msfp-spec/blob/main/spec/v0/implementers.md), made by
[proposal 17](https://github.com/msfp-io/msfp-spec/blob/main/proposals/0017-neutrality.md), whose media sections
moved here with
[proposal 19](https://github.com/msfp-io/msfp-spec/blob/main/proposals/0019-msfp-media.md); the notes on MSFP's
own rules (limits, certificates, scans, pairings) stay there.

**The principle.** The language carries facts in outside vocabularies
(IANA media types, RFC 6381, ITU-T H.273, the DASH role scheme,
MusicBrainz) and, where none exists, in the
[registry](../registry.md), with open lists and one rule for values
a receiver doesn't know ([base section 3](base.md#3-unknown-values)).
Implementations map their media server's names to these; the language
doesn't map for them. A new media server or codec needs no change of the
specification; a new codec is a registry entry. ffmpeg's names are where
many registry tokens come from, not a vocabulary of the language.

What Overfin does is said of its version at the time of writing; its
code is the reference for what it does now. Where a note describes
Overfin between servers, MSFP is its carrier.

## Contents

1. [Catalog](#catalog)
2. [Facts from a media server](#facts-from-a-media-server)
3. [Choosing, on the caller](#choosing-on-the-caller)
4. [Video](#video)
5. [Playback](#playback)
6. [Media](#media)
7. [Music](#music)

## Catalog

### Library types

A library carries no kind ([listing section 2](listing.md#2-libraries)):
the keys of its titles say what it holds. A caller whose media
server wants a type for each library (Jellyfin's collection types
`movies`, `tvshows`, `music`, `mixed`, say) works it out from the
titles: films only, `movies`; series only, `tvshows`; music only,
`music`; several, `mixed`. An empty library is typed by its first
titles.

### Other identifiers

A film or a series keyed under `tmdb` carries no `ids`
([listing section 4.1](listing.md#41-same-title-same-key)): a caller that wants its IMDb or TheTVDB ID asks TMDB for the title's
`external_ids`, once per title, kept. For a music track keyed under
`mb`, MusicBrainz gives the recording's ISRCs from `mbrecording`, and the
AcoustID service its AcoustIDs.

### Language codes

Media servers often give a track's language as the file says it: an ISO
639-2/B code (`fre`, `ger`, `chi`) or a 639-2/T one (`fra`, `deu`,
`zho`). [Base section 2.4](base.md#24-language-tags) has them sent as the
ISO 639-1 code (`fr`, `de`, `zh`); the cases of `languageCodes` in
[vectors/v0/strict.json](https://github.com/msfp-io/msfp-spec/blob/main/vectors/v0/strict.json) cover the common
ones.

### Schemes

The schemes are in the [registry](../registry.md). A server that holds a
series under TheTVDB's ID only (anime, often) keys it under `tvdb`, and
names its TMDB ID in `ids.tmdb` once it knows it; a caller that
holds the same show under `tmdb` then joins the two
([listing section 4.1](listing.md#41-same-title-same-key)).

### Decoding safely

Images from a source (the image of a `local` title,
[listing section 4.4](listing.md#44-the-image-of-a-local-title-image);
preview sheets and pictures in the content parts) are untrusted input,
handed to image decoders that have a long history of flaws. Advice:

- **Check before decoding.** Read the type and the size from the header
  (a PNG's IHDR, a JPEG's frame header), by the content, whatever the
  `Content-Type`, and refuse what is out of bounds before any decoder
  sees it. The checks of listing section 4.4 are written so that a
  header alone decides.
- **The JPEG DNL marker.** A JPEG frame header may give a height of 0,
  leaving the height to a DNL marker after the first scan. Few files use
  it, and decoders handle it unevenly: the height isn't known when the
  buffers are sized. The listing's bounds (1 to 4,096 pixels, from the
  header) refuse such a file; an implementation should not make an
  exception for it.
- **Bound the decoder.** Decode with a cap on pixels and memory, in a
  decoder kept up to date, and, where the platform allows, in a separate
  process.
- **Re-encode.** Serve your people a copy you encoded yourself, in the
  same format, with no metadata carried over (EXIF, comments, colour
  profiles beyond what the picture needs): only the pixels reach them.
- **Never pass the source's bytes on**, and never show the source's URL.

## Facts from a media server

How a source turns what its media server or ffprobe reports
into the facts the content parts ask for. The tokens are the
[registry](../registry.md)'s; its crosswalk gives the names other
sources use.

### Colour: ffmpeg's names to H.273

`colour` carries ITU-T H.273 code points
([video section 3.6](video.md#36-colour-and-dynamic-range)). ffprobe prints
ffmpeg's names for them (`color_primaries`, `color_transfer`,
`color_space`); each name stands for one code point. `unknown`,
`unspecified` and `reserved` are left out, as is any value 2.

| ffmpeg's name | H.273 | Field |
|---------------|-------|-------|
| `bt709` | 1 | primaries, transfer, matrix |
| `bt470m` | 4 | primaries, transfer (also read `gamma22`) |
| `bt470bg` | 5 | primaries, transfer (also read `gamma28`), matrix |
| `smpte170m` | 6 | primaries, transfer, matrix |
| `smpte240m` | 7 | primaries, transfer, matrix |
| `film` | 8 | primaries |
| `bt2020` | 9 | primaries |
| `smpte428` (also read `smpte428_1`) | 10 | primaries |
| `smpte431` | 11 | primaries |
| `smpte432` | 12 | primaries |
| `jedec-p22` (also read `ebu3213`) | 22 | primaries |
| `linear` | 8 | transfer |
| `log100` (also read `log`) | 9 | transfer |
| `log316` (also read `log_sqrt`) | 10 | transfer |
| `iec61966-2-4` | 11 | transfer |
| `bt1361e` | 12 | transfer |
| `iec61966-2-1` (also read `srgb`) | 13 | transfer |
| `bt2020-10` | 14 | transfer |
| `bt2020-12` | 15 | transfer |
| `smpte2084` | 16 | transfer (PQ, HDR10's) |
| `smpte428` | 17 | transfer |
| `arib-std-b67` | 18 | transfer (HLG) |
| `gbr` (also read `rgb`) | 0 | matrix |
| `fcc` | 4 | matrix |
| `ycgco` | 8 | matrix |
| `bt2020nc` | 9 | matrix |
| `bt2020c` | 10 | matrix |
| `smpte2085` | 11 | matrix |
| `chroma-derived-nc` | 12 | matrix |
| `chroma-derived-c` | 13 | matrix |
| `ictcp` | 14 | matrix |
| `ipt-c2` | 15 | matrix |
| `ycgco-re` | 16 | matrix |
| `ycgco-ro` | 17 | matrix |

ffprobe prints the first name; the others are spellings ffmpeg also
reads. From libavutil's `pixfmt.h` and the names `av_color_*_name`
gives; a name not here is mapped by the same file. ffprobe's `color_range` is
`tv` for limited range (`fullRange: false`) and `pc` for full range
(`fullRange: true`); `unknown` leaves `fullRange` out. ffprobe reads
the VUI, and the container's colour where the stream has none; for the
alternative transfer characteristics SEI (broadcast HLG often signals
14 in the VUI and 18 there), a source reads the stream's side
data or the SEI itself.

### Building `codecs`

`codecs` is the stream's RFC 6381 string, required for `h264`, `hevc`,
`av1` and `vp9` on video and `aac` and `dts` on audio
([video section 3.5](video.md#35-names)). Two ways to
build it.

**From the file's records** (exact). In MP4 the sample entry names the
4CC and its box holds the rest: `avcC` (profile, constraint flags and
level, its bytes 1 to 3), `hvcC` (profile space, tier, profile,
compatibility flags, constraint bytes, level), `av1C` (profile, level,
tier, bit depth, monochrome, chroma subsampling), `vpcC` (profile,
level, bit depth, chroma subsampling, colour), `esds` (the object type
and, for AAC, the audio object type of its AudioSpecificConfig), `ddts`
(the DTS flavour). A
Matroska file's CodecPrivate holds the same records for H.264, HEVC and
AV1, and the AudioSpecificConfig for AAC; VP9's CodecPrivate holds its
profile, level, bit depth and chroma subsampling when the muxer wrote
them, else the first frame's header gives them. On Matroska or MPEG-TS
the string is the one the stream would have in ISO BMFF: `avc1`,
`hvc1`, `av01`, `vp09`, `mp4a`. A small parser of these records is
enough; few libraries build RFC 6381 strings.

**From ffprobe** (`-show_streams`), where the records aren't read:

| Codec | String | From ffprobe |
|-------|--------|--------------|
| `h264` | `avc1.PPCCLL`, hex | `profile` to `profile_idc`: Baseline and Constrained Baseline 66 (`42`), Main 77 (`4D`), Extended 88 (`58`), High 100 (`64`), High 10 110 (`6E`), High 4:2:2 122 (`7A`), High 4:4:4 Predictive 244 (`F4`); `CC`, the constraint flags, `00` when unknown (Constrained Baseline: `40`); `level` is `level_idc` (41 is `29`) |
| `hevc` | `hvc1.P.F.TL.C` | `profile` to `general_profile_idc` (Main 1, Main 10 2, Main Still Picture 3, Rext 4); `F`, the compatibility flags, only the profile's own bit when unknown (`2` for Main, `4` for Main 10, `10` for Rext); `T` is `L` when the tier is unknown; `level` is `general_level_idc` (`L153`); the constraint bytes (`B0` on most streams), required from profile 4 on, come only from the records |
| `av1` | `av01.P.LLT.DD` | `profile` (Main 0, High 1, Professional 2), `level` (`seq_level_idx`, two digits), tier `M` when unknown, bit depth from `pix_fmt` (`08`, `10`, `12`); a stream that isn't 4:2:0 takes the long form, with its chroma subsampling (`.0.110` is 4:2:0, `.0.100` 4:2:2, `.0.000` 4:4:4) and its colour |
| `vp9` | `vp09.PP.LL.DD` | `profile` (`00` to `03`); the level, which ffprobe doesn't give, guessed from size and frame rate; bit depth from `pix_fmt`; a stream that isn't 4:2:0 takes the long form, with chroma subsampling `02` (4:2:2) or `03` (4:4:4) |
| `aac` | `mp4a.40.A` | `profile` to the audio object type: LC 2, HE-AAC 5, HE-AACv2 29, LD 23, ELD 39, xHE-AAC 42 |
| `dts` | `dtsc`, `dtsh`, `dtsl`, `dtse` | `profile`: DTS, DTS-ES and DTS 96/24 are `dtsc`; DTS-HD HRA and DTS-HD MA (with a core) `dtsh`; DTS Express `dtse`; a lossless stream with no core (Matroska's `A_DTS/LOSSLESS`) `dtsl` |

`codec_tag_string` tells `avc1` from `avc3` and `hvc1` from `hev1` in
MP4; elsewhere `avc1` and `hvc1` are sent. Media servers that keep less
(Jellyfin keeps a profile name and a level) have known gaps: H.264
High 10, 4:2:2 and 4:4:4, and HE-AAC v2, need the pixel format or the
channel layout to name the right profile; many report HE-AAC v2 as
HE-AAC, where the record tells. On Dolby Vision, `codecs` is
the base codec's, with the base 4CC of the file's Dolby Vision entry
(the [registry](../registry.md)'s table).

### Atmos and DTS:X: `objects`

Where each codec stores the object layer, for `objects`
([video section 3.3](video.md#33-streams-and-tracks)):

- **E-AC-3** (Dolby Atmos, JOC): `flag_ec3_extension_type_a` in the
  bitstream's `addbsi`; in MP4 the same flag in `dec3`. ffprobe prints
  the profile "Dolby Digital Plus + Dolby Atmos".
- **TrueHD** (Dolby Atmos): 4 substreams and the top bit of
  `substream_info` set in the major sync. ffprobe: "Dolby TrueHD + Dolby
  Atmos".
- **DTS-HD MA** (DTS:X): an XLL payload with the sync word `0x02000850`
  (DTS:X) or `0xF14000D0` (IMAX Enhanced). ffprobe: "DTS-HD MA + DTS:X"
  and "DTS-HD MA + DTS:X IMAX".

A caller whose players want Atmos in E-AC-3 named in the
codecs string (Apple's players read `ec+3`) writes `ec+3` itself from
`codecs` `ec-3` and `objects` `dolby-atmos`, in an HLS `CODECS` too,
beside `CHANNELS="16/JOC"` ([fetching section 3.1](fetching.md#31-hls-playlists)):
`ec+3` isn't a registered code, and `codecs` never carries it.

### Track titles to roles and flags

Tracks carry no titles. A source reads the flags first
(Matroska's FlagCommentary, FlagVisualImpaired, FlagHearingImpaired,
FlagForced and FlagOriginal; MP4's `kind` boxes), and only then, where
a flag is missing, a track's title:

| A title such as | Sent |
|-----------------|------|
| "Commentary", "Director's commentary" | `role` `commentary` |
| "Audio description", "AD", "Descriptive" | audio `role` `description` |
| "SDH", "CC", "Hearing impaired" | `hearingImpaired` `true` (never a `caption` role) |
| "Forced", "Foreign parts only" | `forced` `true` (never a `forced-subtitle` role) |
| "Easy reader" | subtitle `role` `easyreader` |
| anything else (a release group, a language name, "English") | nothing |

When it can't tell, it leaves `role` out: absent is the title's own
sound.

### A stream's bitrate

No stream carries its bitrate. The copy's overall rate, `size` × 8 /
`durationMs`, in kbit/s, bounds every stream in it: a caller
that needs a bitrate for a stream (a device's cap, a transcode's
target) uses it, and a source compares it with the cap for
`file` and `remux` ([playing section 2.2](playing.md#22-what-the-source-does)).
On music it runs high when the file holds cover art: a FLAC file with a
large picture shows a higher rate than its audio has.

## Choosing, on the caller

The caller chooses the copy and the tracks
([playing section 2.6](playing.md#26-choosing-the-copy-and-the-tracks)).
What follows were once the source's recommended defaults; they
are advice for the caller now.

### The order of copies

The source lists a title's copies in its order of preference,
best first, and the first plays when `play` names none. A reasonable
order: the copy of the greatest height first (for a picture wider than
16:9, the height of a 16:9 picture as wide: a 3840 × 1600 film counts
as 2160), then one with a high dynamic range before one without
(`colour.transfer` 16 or 18, a `dv` object, or a non-empty `hdr`), then
the one with more `hdr` entries; between copies equal on all three, the server's own
order. A copy without `video` comes after those with one.

### The copy and the audio

A caller picks, among the copies its device can play as they
are, or the ones it will ask to convert:

- **Languages.** Match the same tag first (`fr-CA` for `fr-CA`), then
  the same base language (`fr` for `fr-CA`), without case; look for the
  same tag in every copy before the base language in any (with `fr-CA`
  asked, a later copy with `fr-CA` wins over an earlier one with `fr`).
  For audio, match only the title's own sound: a track with no `role`,
  or `main` or `dub`; never a commentary, a description or a role it
  doesn't know.

| Wanted | Copy |
|--------|------|
| a language a copy's audio matches | the first copy whose audio matches |
| none, or no copy matches | the first copy |

| Wanted | Audio |
|--------|-------|
| a language a track matches | that track |
| none, or no track matches | the default audio: the track the file marks default, else its first audio track |

It names both in the request (`versionId`, `audioTrack`), and shows
what the answer says plays.

### The subtitles

| Wanted | Subtitles |
|--------|-----------|
| a track the viewer chose | that track, or none for "off" |
| a language a regular track matches | that track (a regular one before a forced one) |
| nothing, or no track matches | none, but the forced track below |

Whatever is shown, the forced track in the language of the audio
played, when the copy has one, is shown too. A track is fetched in the
form the source serves it apart
([video section 5.4](video.md#54-choosing-the-subtitles)), or burned in
only when the viewer's device can show none of its forms.

## Video

Notes for implementers of [video](video.md), moved out of its normative
sections. Nothing here is a rule.

**Filling `copies`** ([video section 3.2](video.md#32-copies)). Overfin,
as a source, fills `copies` from its index, which keeps each
version's streams, length and size as its media server reports them. A
media server's container and codec names are mapped by the source
to media types and the [registry](../registry.md)'s tokens
([video section 3.5](video.md#35-names)); a producer reading ffprobe
gets the codec and subtitle tokens as they are, from `codec_name`.

**Skip markers from other media servers**
([video section 3.4](video.md#34-chapters-and-skip-markers)). Credits
map to `outro`. A marker whose end the source doesn't know
(credits that run to the end) can end at the copy's `durationMs`. Some
media servers count a title as watched at the start of its last credits:
a caller finds them as the last `outro`.

**Theme songs and theme videos**
([video section 3.9](video.md#39-extras)). Some media servers play them
in the background each time a title's page opens. Played from a source,
each of those would be a playback on the source, like any other. A
caller that offers them may play them only when a viewer asks, or leave
them out; a source may keep them behind a switch of the operator's.

**Finding TMDB's numbers** ([video section 4.1](video.md#41-episode-order)).
A source whose files are numbered another way may find an
episode's TMDB numbers from its IMDb or TheTVDB ID: TMDB's lookup by
external ID gives the series, the season number and the episode number.
Once per episode, kept.

**Seek-bar previews** ([video section 5.5](video.md#55-seek-bar-previews)).
A media server that keeps one image per interval (BIF files) has them
tiled into sheets by the source. A set near 320 pixels wide is a
good choice: some 30 to 300 KB an episode. A source that keeps
its re-encoded sheets doesn't encode them again for each caller.

**Subtitles** ([video sections 6.3 to 6.5](video.md#63-webvtt)). The
WebVTT, ASS and PGS rules are Overfin's, as both source and caller, an empty PGS part included; Overfin converts DVD and DVB picture
subtitles to PGS as section 6.5 says.

## Playback

Notes for [playing](playing.md), not normative.

**Choosing a delivery.** A caller always chooses the copy
(`versionId`) and the audio (`audioTrack`), and sends `delivery` when its
device plays more than the baseline. A media server's "direct stream"
(video kept, audio converted) is a transcode with `videoCodec` `copy`;
its HDR and Dolby Vision fallbacks are a `range`
([playing section 2.7](playing.md#27-delivery)).

**Overfin's requests.** Since 2026-11-16, an `audioTrack` that isn't a
track of the copy counts as absent (before, the audio track was passed
to its media server as is). Its own apps' API, which is not MSFP, still
lowercases what they send.

**A remux that re-encodes.** A source can tell that a remux
re-encodes the video when its media server names the encoder of the job.
One that can't tell asks its media server for a remux only when the
media server copies the video.

**Overfin's playbacks.** Overfin's longest playback is 24 hours
([playing section 5](playing.md#5-a-playbacks-states-and-endings)). It
looks for expired playbacks every 30 seconds. After a playback ends, it
remembers why for an hour; `progress` gets `410` either way.

## Media

Notes for [fetching](fetching.md), not normative.

**Overfin's bounds.** Between servers, Overfin follows
[fetching sections 2.1 to 2.4](fetching.md#2-requests) on a peer's ticket. As
the caller, it gives a fetch 60 seconds to its status line and
headers, and 10 seconds each to connect and to finish TLS. It holds at
most 4 playlist and subtitle reads in memory at once across the server,
and 4 sheet reads. It runs 8 fetches at once per playback and 64 per
peer, on both sides, each with a queue as long, waited in for 10
seconds at most, then `503`; a playlist, a subtitle part, a PGS part or a
sheet is read whole within 2 minutes. The same stream route serves its
own people's browsers, on tickets of their own: there it answers `HEAD`
as `GET`, and passes on any single range its media server answers.
These notes describe Overfin before the revision of
[proposal 16](https://github.com/msfp-io/msfp-spec/blob/main/proposals/0016-version-0-revision.md): `405` to a
peer's `HEAD`, the file's headers and the new sizes are still to build.

**Overfin's HLS.** As the source, Overfin sends exactly the subset
of [fetching section 3.1](fetching.md#31-hls-playlists), without `#EXT-X-MEDIA`
so far. It rewrites its media server's HLS: master playlists name
`v<n>.m3u8`, media playlists `init.<ext>` (in `#EXT-X-MAP`) and
`seg<n>.<ext>`, where *n* may be negative and *ext* is `mp4`, `m4s`,
`ts`, `aac` or `mp3`; it keeps a segment's duration in `#EXTINF` but not
its title, drops every other tag and any tag holding `URI=` in any case,
and refuses a playlist of its media server with any other URI. As the
caller, it checks steps 1 to 8, and drops tags outside the
subset, and comments, before serving. It fetches any bare name the
viewer asks for. Steps 9 and 10, and playlists complete from the first
fetch, are new with
[proposal 16](https://github.com/msfp-io/msfp-spec/blob/main/proposals/0016-version-0-revision.md) and still to
build; so are the master playlist's attributes and `hvc1` in `mp4`
segments of [proposal 17](https://github.com/msfp-io/msfp-spec/blob/main/proposals/0017-neutrality.md).

**URLs from a ticket.** An engine builds the media URLs itself
([fetching section 1](fetching.md#1-the-urls)): what used to be URL checks
becomes URL building, from the stream root, the ticket and the fixed
names, with the counts of the answer and the catalog.

## Music

Notes for [music](music.md), not normative.

**Tag names.** Tagging tools (Picard, beets) write the recording MBID in
the tag named "MusicBrainz Track Id", and the release track's in
"MusicBrainz Release Track Id": a track key takes the second, `ids`'
`mbrecording` the first. Media servers don't always name their fields
after the tags. Jellyfin names them after MusicBrainz's meaning:
`MusicBrainzTrack` holds the release track, from "MusicBrainz Release
Track Id", and `MusicBrainzRecording` the recording, from "MusicBrainz
Track Id" (checked in its source, 2026-11-21). Navidrome's
`MbzReleaseTrackID` and `MbzRecordingID` read the same way. Jellyfin
keeps only the first MBID of a multi-valued tag, so a Jellyfin-based
source gives one artist key per track.

**The `compilation` tag** is iTunes' `cpil` and ID3's `TCMP`.

**MusicBrainz types.** MusicBrainz names them with capitals (`Album`,
`Audio drama`, `Mixtape/Street`); a source sends them
lowercased.

**A track's members** (`artists`, `artistNames`, dates, genres): a source compares each with its album's and leaves out those that
are equal. Most tracks of an album then carry none; a compilation's
carry their own artists.

**Media types and codecs.** A track's `mediaType` is read from the
file's first bytes where the source can (`fLaC` gives
`audio/flac`, `OggS` `audio/ogg`, an ISO BMFF `ftyp` such as `M4A `
`audio/mp4`), else mapped from its media server's container name
through the registry. ffprobe's `format_name` is a demuxer list
(`mov,mp4,m4a,3gp,3g2,mj2`), not a media type. `codec_name` gives the
codec token as ffprobe prints it. For AAC, ffprobe's `profile` (`LC`,
`HE-AAC`, `HE-AACv2`) gives `codecs`' object type: `mp4a.40.2`,
`mp4a.40.5`, `mp4a.40.29`.

**R128 to ReplayGain.** An EBU R128 gain (Opus's `R128_TRACK_GAIN`,
relative to −23 LUFS, in 1/256 dB) converts to ReplayGain 2.0's
reference as the value over 256, plus 5 dB.

**Gapless playback** needs a format whose padding the player knows: the
file as it is (FLAC, Opus, MP3 or AAC with its encoder delay tags),
rather than AAC converted track by track, which usually adds a short
silence at its start. With a queue, a caller can ask `file`
for the tracks its player plays and a conversion for the others only
(music section 5.2).

**Album art.** A public source by MusicBrainz ID serves it, such as the
Cover Art Archive: a release's cover at `/release/<mbid>/front` and a
release group's at `/release-group/<mbid>/front`, in sizes 250, 500 and
1200 pixels. It states no rate limit (checked 2026-11-17) but may
answer `503`.

**Lyrics.** OpenSubsonic's `structuredLyrics` also has `synced`,
`offset`, `displayArtist` and `displayTitle`, which MSFP Media doesn't send. A source applies an offset (an LRC `[offset:]` tag, or
OpenSubsonic's `offset`) to every `start` before sending; a caller built on OpenSubsonic sets `synced` from the lines' `start`, and
the display names from the track. Jellyfin keeps lyric times as
100-nanosecond ticks: divide by 10,000 for milliseconds.
