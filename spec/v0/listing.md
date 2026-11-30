# MSFP Media version 0: listing

**Draft.**

Listing says which libraries a source lets a caller see, which titles
they hold, and the rules every title key follows. It builds on the
[base](base.md). The content parts, [video](video.md) and
[music](music.md), define the kinds of title, their keys and what each
title carries. Its calls are `libraries`, `titles` and `image`; the
carrier says how each reaches the source, which libraries and titles
the caller may see, and which content parts are in use between the two.

The words "must", "must not" and "should" carry their usual meaning in
specifications.

## Contents

1. [Terms](#1-terms)
2. [Libraries](#2-libraries)
   1. [Library IDs](#21-library-ids)
   2. [What the caller keeps](#22-what-the-caller-keeps)
3. [Titles](#3-titles)
   1. [Paging and ordering](#31-paging-and-ordering)
   2. [Whole list or changes](#32-whole-list-or-changes)
   3. [What the caller keeps of each title](#33-what-the-caller-keeps-of-each-title)
   4. [Copies](#34-copies)
   5. [Extras](#35-extras)
   6. [Filters: `kind` and `under`](#36-filters-kind-and-under)
4. [Title keys](#4-title-keys)
   1. [Same title, same key](#41-same-title-same-key)
   2. [Opaque parts of a key](#42-opaque-parts-of-a-key)
   3. [Titles no public source knows: the description](#43-titles-no-public-source-knows-the-description)
   4. [The image of a `local` title: `image`](#44-the-image-of-a-local-title-image)
5. [Security considerations](#5-security-considerations)
6. [Open questions](#6-open-questions)

## 1. Terms

- **Library**: a collection of titles on a source, with an ID and a
  name.
- **What the caller may see**: the libraries, and the titles in them,
  the carrier lets this caller see on this source. The carrier decides
  it; the source enforces it; the caller can't widen it.
- **Copy**: one version of a title as the source holds it (a file, or
  several files played in order), described in the title's `copies` by
  its content part.
- **Title key**: the text that names a title (section 4). Its form is
  defined by a content part.
- **Scheme**: the source of the identifier in a title key, or of an
  identifier in `ids`. The [registry](../registry.md) lists them; each
  content part defines the key forms of its own: `tmdb` (The Movie
  Database) and `tvdb` (TheTVDB) for [video](video.md#4-title-keys), `mb`
  (MusicBrainz) for [music](music.md#2-title-keys), and `local`, the
  source's own, for both (section 4.3).
- **Content part**: a document that names one kind of content's titles
  and says how they play: `video` and `music` in version 0
  ([base section 1](base.md#1-terms)).

## 2. Libraries

`libraries`. The caller asks which libraries it may see on the source.

Request: `{}`. No fields.

Answer `200`:

| Field | Type | Content |
|-------|------|---------|
| `libraries` | array of library | the libraries the caller may see, possibly empty |

A carrier may add members to the answer (MSFP adds the source's name
and its limits).

Library:

| Field | Type | Content |
|-------|------|---------|
| `id` | string | the library's ID: 1 to 64 characters of `A–Z a–z 0–9 _ -` |
| `name` | string | its name, text |

A library has no kind: the keys of its titles say what it holds
(section 3). A caller types an empty library by its first titles.

### 2.1 Library IDs

A library ID is chosen by the source and means nothing outside it. It
must not be, contain, or be computable by a caller from, any identifier
of the media server, a file, a path or a name. A keyed MAC of such an
identifier, under a secret the source keeps, satisfies this; a plain
hash doesn't.

A library ID is stable: the same library keeps the same ID across
restarts, renames, upgrades and, where the source can tell it is the
same library, a change of media server. An ID is never reused for
another library.

The ID may be the same toward every caller, or differ per caller. A
caller must not compare library IDs across sources.

Recommended practice, not required: a random value (at least 96 bits,
base64url), stored with the library when the source first shows it to
a caller, and kept with the source's other state. Unlike a MAC of the
media server's ID, a stored value survives a change of media server:
the operator (or an import) maps the old library to the new one.

**Every identifier a source sends** follows the first paragraph of
this section: library IDs, version IDs
([playing section 2.3](playing.md#23-the-answer)), playback IDs and
tickets ([playing](playing.md#2-play),
[fetching](fetching.md#41-the-tickets-form)). None may be, contain, or
be computable from, an identifier of the media server, a file, a path
or a name. Track IDs (`a<n>`, `s<n>`) are positions, not identifiers:
they have only the forms `a<n>` and `s<n>`
([playing section 2.1](playing.md#21-the-request)), and no other rule
for identifiers applies to them.

### 2.2 What the caller keeps

- at most 200 libraries;
- entries whose `id` breaks the form above are skipped; of two libraries
  with the same `id`, the first;
- names cleaned as in [base section 2.1](base.md#21-text-encodings),
  cut to 80 code points (`?` when empty);
- members of the wrong JSON type ([base section 2.2](base.md#22-json)): a
  `libraries` that isn't an array fails the answer (the caller treats
  the source as unreachable and keeps what it had); an entry of
  `libraries` that isn't an object, or whose `id` isn't a string, is
  skipped; a library's `name` that isn't a string counts as absent
  (`?`).

Refusals: `404` `not-found` when the body isn't a JSON object; `500`;
and the carrier's.

## 3. Titles

`titles`. The caller reads which titles the libraries it may see hold,
a page at a time. It can ask only for what changed since its last
reading.

Request:

| Field | Type | Required | Content |
|-------|------|----------|---------|
| `libraries` | array of string | no | library IDs; those the caller may not see are ignored; absent: every library the caller may see |
| `kind` | string | no | only titles of this kind (section 3.6) |
| `under` | string | no | only titles under this title key (section 3.6); at most 512 bytes |
| `after` | string | no | the page starts after this title key; `""` for the first page; at most 512 bytes |
| `since` | integer | no | the `seq` of a former reading, to get only what changed; 0 or absent for the whole list; a negative one is answered like 0 |

Answer `200`:

| Field | Type | Content |
|-------|------|---------|
| `titles` | array of title | the page; absent counts as empty |
| `next` | string, optional | where the next page starts (pass it as `after`); absent after the last page |
| `changes` | boolean, optional | `true`: the answer holds only changes since `since` |
| `gone` | array of string, optional | with `changes`: title keys no longer held |
| `seq` | integer, optional | the source's catalog change number now; ask `since` it next time |

Title:

| Field | Type | Content |
|-------|------|---------|
| `key` | string | the title key (section 4); the kind of title is the one it names |
| `library` | string | one of the requested libraries that holds it (of those the caller may see, when `libraries` is absent): when several do, the one whose ID comes first in byte order |

A title carries, besides, the members its content part defines for the
kind its key names: [video section 3](video.md#3-titles) for films, series, seasons,
episodes and extras,
[music section 3](music.md#3-what-a-title-carries) for artists, albums
and tracks.

Language tags, wherever a title or a track carries one, follow
[base section 2.4](base.md#24-language-tags).

### 3.1 Paging and ordering

- Titles come in ascending byte order of `key`. A page holds the titles
  with keys strictly greater than `after`.
- A page is bounded twice: it holds at most 5,000 titles, and its answer
  body is at most 3 MiB (3,145,728 bytes) of JSON. The source ends
  the page early when the next title would pass either bound. In a
  changes answer, `titles` and `gone` together hold at most 5,000 keys,
  taken in one byte order, within the same 3 MiB.
- A title that alone would pass 3 MiB is not sent. (The bounds of the
  content parts keep a title far below it.)
- In a whole-list answer, `next` is the last key of the page, and is set
  whenever titles remain after it, whether the page is full or was ended
  early. It is absent after the last title.
- In a changes answer, `next` is set when there may be more changes after
  the page. A changes page may hold fewer than 5,000 titles and still
  have a `next`.
- A page need not be full. Ending early is allowed, not required: a
  whole-list page may hold fewer titles than either bound allows and
  still have a `next`.
- In a changes answer, `next` may be any string. The caller checks
  nothing of it but the stop rule below.
- The caller stops when `next` is absent, empty, or not greater than its
  `after`. A short page with a `next` is no end: the caller asks on.
- The source never sends a `next` over 512 bytes, the bound of
  `after`. A caller that gets one passes it back as it is; the request is
  refused (section 3.3), and the reading fails (section 3.2).
- A caller accepts any answer within the carrier's bound for an answer
  (MSFP's is 4 MiB); the 3 MiB bound is the source's, and leaves room
  for the rest of the answer.

Test cases: `titlePages` in
[vectors/v0/listing.json](../../vectors/v0/listing.json), for a carrier
whose bound for an answer is the file's answerBound.

### 3.2 Whole list or changes

- The source answers with changes only when `since` is above 0, it
  still keeps its change log back to `since`, `since` isn't above its
  current `seq`, what the caller may see hasn't changed since `since`,
  and the request has no `under` (section 3.6). Otherwise it answers
  with the whole list, whatever `since` was. A change of what the caller
  may see, and a change of which content parts are in use between the
  two, count as such changes: they force a whole reading. A source that
  keeps a change log gives each one a number there, so that a `since`
  from before it gets the whole list.
- A caller asks with `since` only when `libraries` is exactly the set of
  the reading that gave that `seq` (or absent in both), and `kind` is
  the same; otherwise it asks for the whole list.
- The first page decides which kind of reading it is, and its `seq` is
  the one the caller keeps. Every later page of the same reading must
  have the same `changes` value. The caller treats a mix as a failure.
- After a whole-list reading, the caller drops every title of that
  source it didn't see in the reading's pages, among those the reading
  covers (section 3.6). After a changes reading, it keeps `titles` (new
  or changed) and drops `gone`. With `kind`, a changes answer's `gone`
  holds only keys of that kind.
- A reading counts only once its last page is read. A whole-list reading
  that fails halfway (a failed answer, no answer, its time used up)
  changes nothing: the caller keeps the list of its last complete reading
  and drops the pages it read.
- A title has changed when anything sent for it changes: its `library`, its description (section 4.3), or any member its content
  part adds (video's `copies`, `place`, `with` and `ids`, music's
  descriptions and copies). A change of its copies is a change of the
  title (section 3.4). A changes reading sends it again, whole.
- A source that sends no `seq` gets asked for the whole list every
  time.
- `seq` is an opaque positive counter. Only the source gives it a
  meaning.
- A source should keep its change log at least 30 days. A caller should
  read every source's titles at most every 30 minutes, and at once when
  what it reads of one changes; it should give a reading 5 minutes. A
  carrier may set other spacings for its callers.

### 3.3 What the caller keeps of each title

Anything else is skipped, title by title:

- the key parses as a title key of a content part in use between the
  two, is in canonical form (section 4), and its kind and scheme are
  ones that part defines;
- `library` is one of the libraries it asked for (one it may see, when
  it sent no `libraries`);
- the members the content part defines are kept as that part says
  ([video section 3.1](video.md#31-what-the-caller-keeps),
  [music section 3.2](music.md#32-what-the-caller-keeps)); a bad member
  is skipped, not the whole title, unless the part says otherwise;
- `gone` keys over 256 bytes are skipped (section 4: no key is longer).

Members of the wrong JSON type ([base section 2.2](base.md#22-json)):

- `titles` or `gone` that isn't an array, `next` that isn't a string,
  `changes` that isn't a boolean, or `seq` that isn't an integer fails
  the answer: the caller treats the source as unreachable and keeps what
  it had. Skipping one of them could end a reading early or mix the
  kinds of reading, and the caller would then drop titles the source
  still holds.
- An entry of `titles` that isn't an object, or whose `key` or `library`
  isn't a string, is skipped.
- A member a content part defines, of the wrong type, is read as that
  part says.
- An entry of `gone` that isn't a string is skipped.

Refusals: `404` `not-found` when the body isn't valid JSON, or
`libraries` is present and isn't an array of strings, or `kind` or
`under` is present and isn't a string, or `kind` isn't a token, or `after` is present and isn't
a string, or `under` or `after` is over 512 bytes, or `since` isn't an integer; `500`; and the carrier's.

### 3.4 Copies

A film, an episode, an extra (section 3.5) or a music track describes its
copies in `titles`: their length, media type, streams and tracks, as its
content part defines them ([video section 3.2](video.md#32-copies) for
films, episodes and extras, [music section 3.3](music.md#33-a-tracks-copies)
for tracks). A caller builds its library from them before anyone plays.

- **Media info comes from the listing only.** A caller must not read a
  source's file, nor start a playback, to learn what a copy is: every
  read would start a playback on the source. What its media server
  would read from a local file, it takes from the copy in `titles`. A
  carrier may add one exception of its own (MSFP's scan access).
- **A change of a title's copies** (a copy added, removed, replaced, or
  its `etag` changed) is a change of the title: a changes reading sends
  the title again, whole (section 3.2).
- **`play`'s answer and the listing disagreeing** (the copy changed
  since the last reading): the answer wins for that playback
  ([playing section 2.3](playing.md#23-the-answer)), and the caller
  reads the source's titles again, with `since`, as soon as the spacing
  of section 3.2 allows.

### 3.5 Extras

Trailers, featurettes and the like are titles of their own in `titles`,
of kind `extra`, each keyed under the title it belongs to (a film, a
series or a season): `movie/tmdb/348/x/<opaque>`.
[Video sections 3.9](video.md#39-extras) and [4.6](video.md#46-extras-keys)
define them, their types and their keys.

- An extra is listed, ordered and paged like any title (section 3.1): its
  key's byte order puts it after the title it is under, and not
  necessarily on the same page.
- A source sends an extra only while it sends the title it is under, in
  the same `library`. When that title goes, its extras go too, each in
  `gone`.
- A caller shows an extra only under its title. An extra whose title it
  doesn't hold from that source, at the end of a reading, it keeps
  hidden until the title comes.

### 3.6 Filters: `kind` and `under`

Both are optional; with neither, `titles` lists every title of the
libraries asked for. With one or both, it lists only the titles that
pass every filter given, in the order and pages of section 3.1.

- **`kind`**: a kind of title, as the content parts name them: `movie`,
  `series`, `season`, `episode`, `extra` ([video](video.md#4-title-keys)),
  `artist`, `album`, `track` ([music](music.md#2-title-keys)). Only the
  titles whose key names that kind are listed. A token that isn't a kind
  of a content part in use between the two gives an empty list, not a
  refusal; a value that isn't a token is a malformed body (section 3.3).
- **`under`**: a title key. Only the titles directly under that title
  are listed:

  | `under` names | The titles under it |
  |---------------|---------------------|
  | a film | its extras |
  | a series | its seasons, its extras, and its episodes keyed by an absolute number (`a<number>`, [video section 4.4](video.md#44-the-tvdb-scheme)) |
  | a season | its episodes (those keyed under the season's key, and those keyed by their TMDB episode ID whose `place.season` is the season's number, [video section 4.1](video.md#41-episode-order)), and its extras |
  | an album | its tracks: those whose `album` is that key ([music section 3](music.md#3-what-a-title-carries)) |
  | an artist | the albums whose `artists` name it |
  | any other title | none |

  A key the source doesn't hold, or one the caller may not see, gives an
  empty list, as a key no title is under does. `under` is not checked
  against the key forms: the source lists what is under that exact
  string.
- **Readings with filters.** A reading with filters covers only the
  titles that pass them: after a whole-list reading, the caller drops
  only the titles of those filters it didn't see. With `under`, the
  answer is always the whole list (section 3.2): a title can move from
  one season to another (a new `place`), and a short list is cheap to
  read whole. With `kind` alone, changes readings work as without it,
  for titles of that kind: a title never changes kind, since its key
  names it.
- **Extras** pass a filter on their own key: `kind` `extra` lists every
  extra; `under` a film lists that film's.

Test cases: `titleRequests` in
[vectors/v0/listing.json](../../vectors/v0/listing.json), with the
titles of its `titleOffer`: requests with and without filters, and
those refused.

## 4. Title keys

Titles are named by identifiers from a public source, or, for titles no
public source knows, by an opaque identifier the source chooses
(section 4.3): never by files, paths or the media server's item IDs. A
title key is ASCII text: a name for the kind, the scheme, and the
identifier, joined by `/`, followed by what the content part adds (a
season's or an episode's place in its series, an extra's opaque part).
The content parts define the kinds and the key forms; the
[registry](../registry.md) lists the schemes, which kinds each keys, and
where its key forms are defined:

| Content part | Kinds | Schemes, in order of preference | Example | Defined in |
|--------------|-------|---------------------------------|---------|------------|
| `video` | `movie`, `series`, `season`, `episode`, `extra` | `tmdb`, `tvdb`, `local` | `movie/tmdb/949`, `series/tvdb/81189/a12` | [video section 4](video.md#4-title-keys) |
| `music` | `artist`, `album`, `track` | `mb`, `local` | `album/mb/<mbid>` | [music section 2](music.md#2-title-keys) |

- **A new scheme is a registry entry**, not a new version of a part. A
  receiver skips the keys of a scheme it doesn't know, and ignores the
  `ids` of a scheme it doesn't know.
- **`local`** is the source's own identifier, for titles no public
  source knows. It never names the same title on two sources
  (section 4.1), and is sent only to a caller the carrier lets see
  `local` titles (section 4.3).
- **A source should key a title under the first scheme of its part's
  list that can name it**: under TMDB whenever it can, under TVDB
  otherwise, under `local` only when no public source names it. Sources
  that do so pick the same key for the same title, where one exists.
  Where two sources still key one title under two schemes, `ids` join
  them (section 4.1).

- Keys are canonical: each content part gives one form for each title. A
  key in another form is a different string, and the receiver skips it.
- **A title key is at most 256 bytes.** Every form the content parts give
  fits (the longest today, an extra of a `local` season,
  `series/local/<64>/s9999/x/<64>`, is 150 bytes); a content part never
  defines a longer one. A receiver skips a longer key, in `titles` and in
  `gone` alike.
- A receiver skips keys of a kind or a scheme it doesn't know, and keys
  of a content part that isn't in use between the two (section 3.3).
- A title no scheme of its content part can name is not sent; nor is a
  `local` title to a caller the carrier doesn't let see them
  (section 4.3).
- Each content part says which of its kinds `play` takes
  ([playing section 2.4](playing.md#24-what-the-content-parts-add)).

### 4.1 Same title, same key

Two titles are the same when their keys are equal, byte for byte. A
caller uses this to tell that a source's title is one it already has,
or to carry watched state across.

- **Across schemes**, a caller may also match a title through its
  `ids`: other identifiers of the same title, by scheme, in the forms
  the [registry](../registry.md#ids-schemes) gives. One title may have
  two keys on two sources, `tmdb` on one and `tvdb` on the other; `ids`
  join them. A series keyed `series/tvdb/<n>` with `ids.tmdb` *m* and
  one keyed `series/tmdb/<m>` are the same show. `tmdb` is in `ids` so
  that a title keyed under another scheme can name its TMDB ID once TMDB
  has it. They are still two titles, each played from its own key.
- **Which titles carry `ids`.** On video, only episodes (of the `tmdb` and
  `tvdb` schemes) and series keyed under `tvdb`; never seasons or extras; not films and series keyed under `tmdb`, whose other
  identifiers TMDB's lookup by key gives, nor `local` titles. On music,
  only `mb` titles: `mbreleasegroup` on albums and `mbrecording` on
  tracks. The content parts give the details
  ([video section 4.3](video.md#43-other-identifiers),
  [music section 3.1](music.md#31-other-identifiers)), the
  [registry](../registry.md#ids-schemes) the forms.
- **A `local` key never matches** another source's title, even an equal
  key: it is equal only to the same key from the same source. A caller
  never matches a `local` title through `ids` either, and never compares
  `local` keys across sources.

### 4.2 Opaque parts of a key

Where a key holds an opaque part (the identifier of a `local` title,
an extra's part after `x/`), it has the form of a library ID: 1 to 64
characters of `A–Z a–z 0–9 _ -`, compared byte for byte. It follows the
rule of section 2.1: chosen by the source, it must not be, contain, or
be computable by a caller from, any identifier of the media server, a
file, a path or a name (a keyed MAC under a secret the source keeps, or
a stored random value, satisfies this). It is stable, so that what a
caller keeps of the title follows it, and never reused for another
title. It may differ per caller.

Test cases: `opaqueKeyParts` in
[vectors/v0/listing.json](../../vectors/v0/listing.json).

### 4.3 Titles no public source knows: the description

A title no public source names has nothing a caller could look up. So
a `local` title of the kinds its content part names carries a small
description, sent by the source, beside the members of section 3:

| Field | Type | Content |
|-------|------|---------|
| `name` | string | its name, text, at most 128 characters, unless the content part gives its own bound (music: 256) |
| `year` | integer, optional | its year, 1800 to 9999 |
| `image` | boolean, optional | `true`: the source has one image of the title to give |

- `name` is required, except for the kinds a content part names by
  their place alone (video's seasons and numbered episodes, say); the
  content parts say which of their kinds carry it. A `local` title
  without one, where one is required, or whose `name` is empty once
  cleaned, is skipped.
- `name` is untrusted text, cleaned as
  [base section 2.1](base.md#21-text-encodings) says, cut to 128 code
  points (or to the content part's own bound: music keeps 256), never markup. What protects it is the carrier's choice of who
  may see `local` titles: a carrier must let a source keep them from
  every caller, and must say how a source's operator allows them
  (MSFP: off by default, allowed by the operator server by server). While a
  caller may not see them, the source leaves its `local` titles out of
  `titles`, as if it couldn't name them; a change of that choice is a
  change of what the caller may see (section 3.2).
- `image` is asked for with the `image` call (section 4.4), and fetched
  under that answer's short ticket, no playback, as
  [fetching section 3.4](fetching.md#34-subtitles-fonts-sheets-and-images)
  says.
- A caller shows the description as the source's, never as data from a
  public source, and never sends it on to anyone else.
- `year` that isn't an integer in range, or `image` that isn't a
  boolean, counts as absent.

The description is defined here because both content parts use it. A
content part may give it to other titles of its own, with its own bounds
(music describes every title, and gives an artist with no public picture
an image this way). Outside what this section and the content parts
give, metadata beyond keys stays out of `titles`.

Test cases: `localTitles` in
[vectors/v0/video.json](../../vectors/v0/video.json) and
[vectors/v0/music.json](../../vectors/v0/music.json).

### 4.4 The image of a `local` title: `image`

`image`. The caller asks for the one image of a `local` title whose
description says `image: true` (section 4.3): a film or a series of
[video](video.md), an artist or an album of [music](music.md). A source
answers `image` while a content part with `local` titles is in use
between the two, for the titles of the parts in use.

Request:

| Field | Type | Required | Content |
|-------|------|----------|---------|
| `title` | string | yes | the key of a `local` title, as the source sent it in `titles` |

Answer `200`:

| Field | Type | Content | What the caller requires or does |
|-------|------|---------|----------------------------------|
| `ticket` | string | a ticket of the answer's own, made as every ticket is ([fetching section 4.1](fetching.md#41-the-tickets-form)) | `^[A-Za-z0-9_-]{1,64}$`; otherwise the answer is refused, and there is no image |

- The answer carries no URL. The caller builds it from the source's
  stream root and the ticket: `<stream root><ticket>/image`
  ([fetching section 1](fetching.md#1-the-urls)), so that it never
  fetches an address the source wrote. The ticket works for 10 minutes
  from the answer, for that URL only, and is no playback: it counts
  against no limit of the carrier's and gets no `progress` or `stop`.
- The source refuses with the carrier's refusal when no content part
  with `local` titles is in use between the two, checked before the
  body (MSFP: `404` `not-supported`); `400` when the body isn't I-JSON,
  isn't an object, or its `title` is missing or isn't a string; `404`
  for any other `title`: one the caller may not see, one that isn't
  `local`, one of a part not in use, one of a kind without an image
  (only films, series, artists and albums have one), or one without an
  image; and may refuse with the carrier's refusal when asked too often
  (MSFP: `429` `rate-limited`).
- The image is a JPEG or a PNG of at most 1 MiB (1,048,576 bytes; an
  image of exactly that size is accepted), 1 to 4,096 pixels wide and
  tall, as its header says. The caller reads it whole, refuses it past
  1 MiB, checks from its header, before decoding, that it is a JPEG or a
  PNG (by its content, whatever its `Content-Type`) within those sizes,
  and re-encodes it in the same format, so that only its pixels reach
  its people. It keeps the image, marked as the source's, with the
  title, and asks again only when the title changes.
- A caller asks for one image at a time per source, and waits after a
  refusal for asking too often as the carrier says.

Test cases: `localImages` in
[vectors/v0/listing.json](../../vectors/v0/listing.json).

## 5. Security considerations

- **A hostile source** can make the caller store a long title list, and
  look those titles up at the outside services the content parts name
  (TMDB, TheTVDB, MusicBrainz and the public sources of pictures).
  Callers cap what they keep (section 3.3) and should cap the total per
  source.
- **Hostile answers.** Treat every name and key as untrusted input: clean
  names, parse keys strictly, never show text as markup.
- **Descriptions and images** of `local` titles are the source's words
  and pictures, reaching the caller's people: a caller cleans the name,
  checks an image's type and size before decoding it, decodes it with
  bounds (the [notes](notes.md#decoding-safely) give advice), and
  serves its people a copy of its own, never the source's URL.
- **Copies** describe the source's files closely (sizes, tracks,
  lengths). They are what a viewer would learn by playing. They carry
  no names, so no file name or release group reaches a caller through
  them.
- **Library IDs** give a caller nothing about the source's layout
  (section 2.1). The same holds of every ID the documents define.
- **What the caller may see** is the carrier's to decide and the
  source's to enforce: a caller can't widen it, and a filter
  (section 3.6) never shows more than the same request without it.

## 6. Open questions

1. **`libraries` optional in `titles`** (section 3) is new: absent means
   every library the caller may see. For the owner's review.
2. **The filters** (section 3.6) are new. Writing choices, for the
   owner's review: `kind` takes one kind, not a list; `under` lists the
   titles directly under a key, by the table of section 3.6 (a series'
   seasons, a season's episodes, an album's tracks, an artist's albums,
   and the extras of a film, a series or a season); a request with
   `under` is always answered with the whole list, since an episode can
   move between seasons; an unknown `kind` or an `under` that names
   nothing gives an empty list, not a refusal.

The choices made while MSFP version 0 was written, for the rules that
moved here, stay listed in MSFP's
[catalog open questions](https://github.com/msfp-io/msfp-spec/blob/main/spec/v0/catalog.md#7-open-questions).
