"""What a carrier gives MSFP Media's checks: the contract.

MSFP Media leaves to its carrier how a call reaches the source, who may
call and fetch, its limits and its refusal over them, its own purposes,
and whether it takes a capability list (base, playing 2.2 and 2.8,
fetching 4). The checks (checks.MediaChecks) reach the source only
through self.carrier, an object of this interface. MSFP's suite gives
one built on its signed calls (msfp-spec, conformance/msfpconf/carrier.py);
a player's API gives another (player mode).

An answer, as call() and play() return it, has:

- status: the HTTP status, an int;
- body: the bytes of the body;
- json: the body read as base.parse_ijson reads it, or None when it
  isn't JSON;
- problem_type(): the type member of a problem body, or None;
- short(): a line saying what it was, for a check's detail.

The interface, each member as the checks use it:

- root: the stream root, ending in /: media URLs are <root><ticket>/<name>
  (fetching 1).
- call(name, body): makes the call name (libraries, titles, image,
  play, progress, stop, previews, lyrics) with body, a dict sent as
  JSON or bytes sent exactly; returns an answer.
- play(body): a play as call("play", body) makes it, paced as the
  carrier needs (MSFP: below core 8.3's play limit, a signed 429
  waited out once).
- get(url, headers=(), method="GET", limit=...): fetches a media URL
  with the headers the carrier sets and these; returns (status,
  headers as (name, value) pairs, body read to limit bytes).
- get_timed(url, headers=(), seconds=..., limit=...): the same fetch,
  read for at most seconds: (status, headers, [(seconds since the
  request, bytes read so far), ...]), for a download's pace.
- expect(a, status, typ=None): a when it is an answer of this status
  (and problem type), carried as the carrier carries answers (MSFP:
  signed by the server, I-JSON, no null); raises report.Fail otherwise.
  It records a, as seen() does.
- seen(a): records an answer the carrier vouches for (MSFP checks at
  the end that every one was signed).
- carried(a): whether a is carried as the carrier carries answers
  (MSFP: signed by the server's key); a refusal that isn't is no
  refusal of the source.
- carried_word: the word the checks' texts say an answer carried so with
  (MSFP: "signed", as in "a signed 404"); "" for none ("a 404").
- limits_word, limits_holder, caller_word, source_word, peer_word,
  refused_headers_word: the carrier's words for what the checks' texts
  say in MSFP's (MSFP_WORDS: "the pairing's" streams, "a pairing" whose
  streams are used, "viewer's server", "owning server", "this peer",
  "browser headers" refused on a fetch); a carrier without them gets the
  defaults (the carrier's, a caller, caller, source, this caller, none).
- limits(): the carrier's limits for this caller (playing 2.2), as a
  caller keeps them: streams (absent: none), transcodes, bitrateKbps,
  downloads, downloadsPerDay, downloadKbps (0: none), or None when it
  states none.
- limit_refusal: (status, problem type), the carrier's refusal over its
  limits, or with a limit of 0 (MSFP: (409, "stream-limit-reached")).
- refused_headers: (name in a detail, header, value) for each request
  header the carrier refuses a fetch for, with 404 (fetching 4; MSFP:
  Origin, Sec-Fetch-Site, Sec-Fetch-Mode). () for none.
- purposes: the carrier's own purposes of play, {name: {"deliveries":
  the deliveries it takes, "keep": a function (answer, kept) adding the
  members a caller keeps of its answer}}, for the readers of
  playback.py ({} for none). MSFP: scan.
- answer_problems(j, purpose): the problems of a play answer j by the
  carrier's own rules for its purposes (MSFP: a scan's scanBytes), a
  list of text.
- play_cases(): the carrier's own cases of play requests, in
  playing.json's form (call, text, valid, status), from its vectors;
  PB1 sends its malformed ones (400) with MSFP Media's (MSFP: the
  refused capability list, the scan's forms).
- checks(point, **context): runs the carrier's own checks at a point of
  the Media checks' run, so that they report in their place: after the
  libraries' L1 ("libraries"), after the titles ("titles",
  libraries=the IDs read), between the stream limit's checks
  ("limits", title=), after the downloads ("playing", title=). A
  carrier with none does nothing.

The run itself is the suite's (checks.MediaChecks says what it gives:
check, parts_on, note_default, the operator)."""


MSFP_WORDS = (("limits_word", "the pairing's"), ("limits_holder", "a pairing"), ("caller_word", "viewer's server"),
              ("source_word", "owning server"), ("peer_word", "this peer"), ("refused_headers_word", "browser headers"))


class Carrier:
    """The interface, with the defaults of a carrier that adds nothing.
    A carrier sets root and implements the calls."""

    limit_refusal = None
    carried_word = ""
    limits_word = "the carrier's"
    limits_holder = "a caller"
    caller_word = "caller"
    source_word = "source"
    peer_word = "this caller"
    refused_headers_word = ""
    refused_headers = ()
    purposes = {}

    @property
    def root(self):
        raise NotImplementedError

    def call(self, name, body):
        raise NotImplementedError

    def play(self, body):
        return self.call("play", body)

    def get(self, url, headers=(), method="GET", limit=80 * 1024 * 1024):
        raise NotImplementedError

    def get_timed(self, url, headers=(), seconds=12.0, limit=80 * 1024 * 1024):
        raise NotImplementedError

    def expect(self, a, status, typ=None):
        raise NotImplementedError

    def seen(self, a):
        pass

    def carried(self, a):
        raise NotImplementedError

    def refused_malformed(self, a):
        """Whether a is the carrier's refusal of a malformed body: a 400 it
        carries. A carrier whose path holds the body's ID may also answer
        404 when that ID is missing or malformed (player mode)."""
        return a.status == 400 and self.carried(a)

    def limits(self):
        return None

    def answer_problems(self, j, purpose):
        return []

    def play_cases(self):
        return []

    def checks(self, point, **context):
        pass
