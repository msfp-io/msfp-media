"""Player mode: MSFP Media's checks of a source through a product's own
player API, the carrier between a product's players and its server
(MSFP Media base 1: "a product's own API"). No pairing, no signing: the
suite plays the caller, signed in already, with the headers a binding
file gives.

- The binding (read_binding, binding_problems): what the tester writes
  for the product: its base URL, each call's method and path, the
  headers carrying the sign-in, the stream root, the content parts on,
  whether the carrier takes a capability list, its limits and its
  refusal over them, and its bound for an answer. README.md, "Player
  mode", gives the format.
- PlayerCarrier: the carrier MSFP Media's checks run through
  (carrier.py is the contract), over the binding: plain HTTP(S), the
  token headers, none of MSFP's rules (no browser's headers refused, no
  signed answers, no purpose of its own).
- PlayerSuite: the run, MSFP Media's checks (checks.MediaChecks) and the
  capability list's (capabilities.CapabilityChecks)."""

import http.client
import json
import os
import re
import select
import ssl
import sys
import time
import urllib.parse

from .base import NotIJSON, dumps, has_null, is_int, parse_ijson
from .capabilities import CapabilityChecks
from .carrier import Carrier
from .checks import MediaChecks
from .copies import token
from .report import FAIL, PASS, SKIP, Fail, Result, Skip

FORMAT = 0                  # the binding format's version, its "msfpMediaBinding"
CALLS = ("libraries", "titles", "image", "play", "progress", "stop", "previews", "lyrics")
WITH_ID = ("progress", "stop")      # the calls whose body has the playback's id (MSFP Media playing 3, 4)
METHODS = ("POST", "PUT", "PATCH")
NO_BODY = ("libraries",)          # the calls whose request has no members (MSFP Media listing 2): GET allowed, no body sent
PARTS = ("video", "music")
LIMITS = (("streams", 0, 1000), ("transcodes", 0, 1000), ("bitrateKbps", 0, 10000000), ("downloads", 0, 1000),
          ("downloadsPerDay", 0, 100000), ("downloadKbps", 0, 10000000))
READ_AT_MOST = 64 * 1024 * 1024     # without answerBound, what the suite reads of an answer (not a bound it checks)
MEMBERS = ("msfpMediaBinding", "name", "base", "headers", "calls", "streamRoot", "parts",
           "capabilities", "answerBound", "limits", "limitRefusal")


# ---- the binding ---------------------------------------------------------------------------

def _url_problems(where, v, root=False):
    if not isinstance(v, str):
        return ["%s: a URL, as a string" % where]
    u = urllib.parse.urlsplit(v)
    out = []
    if u.scheme not in ("https", "http") or not u.hostname:
        out.append("%s: %r isn't an absolute https:// (or http://) URL" % (where, v))
    if u.query or u.fragment or "?" in v or "#" in v:
        out.append("%s: %r has a query or a fragment" % (where, v))
    if root and not v.endswith("/"):
        out.append("%s: %r doesn't end in / (media URLs are <stream root><ticket>/<name>)" % (where, v))
    if not root and v.endswith("/"):
        out.append("%s: %r ends in /: the calls' paths start with one" % (where, v))
    return out


def binding_problems(b):
    """Why a binding (parsed JSON) can't be used, as a list of lines; []
    when it can."""
    if not isinstance(b, dict):
        return ["the binding isn't a JSON object"]
    out = []
    for k in b:
        if k not in MEMBERS:
            out.append("fetchHeaders: removed; media fetches carry the ticket alone, the only credential a media URL "
                       "takes (MSFP Media fetching 1)" if k == "fetchHeaders" else
                       "%s: not a member of the binding format (a typo?); members: %s" % (k, ", ".join(MEMBERS)))
    if b.get("msfpMediaBinding") != FORMAT:
        out.append("msfpMediaBinding: must be %d, the format's version (got %s)" % (
            FORMAT, json.dumps(b.get("msfpMediaBinding")) if "msfpMediaBinding" in b else "nothing"))
    if not isinstance(b.get("name"), str) or not b.get("name", "").strip():
        out.append("name: the product's name, a non-empty string (shown in the report)")
    out += _url_problems("base", b.get("base"))
    out += _url_problems("streamRoot", b.get("streamRoot"), root=True)
    hs = b.get("headers", {})
    if not isinstance(hs, dict):
        out.append("headers: an object, header name -> value")
    else:
        for name, v in hs.items():
            if not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name):
                out.append("headers: %r isn't a header name" % name)
            if name.lower() in ("host", "content-length", "content-type", "transfer-encoding"):
                out.append("headers: %s is the suite's to set" % name)
            if isinstance(v, dict):
                extra = set(v) - {"env", "prefix"}
                if not isinstance(v.get("env"), str) or extra or not isinstance(v.get("prefix", ""), str):
                    out.append("headers: %s: a string, or {\"env\": NAME, \"prefix\": optional text}" % name)
            elif not isinstance(v, str):
                out.append("headers: %s: a string, or {\"env\": NAME, \"prefix\": optional text}" % name)
    calls = b.get("calls")
    if not isinstance(calls, dict) or not calls:
        out.append("calls: an object naming at least one call (%s)" % ", ".join(CALLS))
        calls = {}
    for name, c in calls.items():
        w = "calls.%s" % name
        if name not in CALLS:
            out.append("%s: no call of MSFP Media (%s)" % (w, ", ".join(CALLS)))
            continue
        if not isinstance(c, dict):
            out.append("%s: an object with method and path" % w)
            continue
        for k in c:
            if k not in ("method", "path", "idInBody"):
                out.append("%s.%s: not a member of a call (method, path, idInBody)" % (w, k))
        if c.get("method") == "GET" and name not in NO_BODY:
            out.append("%s.method: GET only for %s, whose request has no members; this call has a JSON body (%s)" % (
                w, " and ".join(NO_BODY), ", ".join(METHODS)))
        elif c.get("method") not in METHODS + ("GET",):
            out.append("%s.method: one of %s (a call has a JSON body), or GET for %s" % (
                w, ", ".join(METHODS), " and ".join(NO_BODY)))
        p = c.get("path")
        if not isinstance(p, str) or not p.startswith("/") or "?" in p or "#" in p:
            out.append("%s.path: a path starting with /, without a query" % w)
            continue
        holes = re.findall(r"\{[^}]*\}|[{}]", p)
        if any(h != "{id}" for h in holes) or len(holes) > 1:
            out.append("%s.path: %r: the only placeholder is {id}, once" % (w, p))
        if "{id}" in p:
            if name not in WITH_ID:
                out.append("%s.path: {id} only in %s (their body has the playback's id)" % (w, " and ".join(WITH_ID)))
            if not isinstance(c.get("idInBody"), bool):
                out.append("%s.idInBody: with {id} in the path, say whether the id stays in the body too (true or false)" % w)
        elif "idInBody" in c:
            out.append("%s.idInBody: only with {id} in the path" % w)
    if "capabilities" in b and not isinstance(b["capabilities"], bool):
        out.append("capabilities: true or false")
    parts = b.get("parts", [])
    if not isinstance(parts, list) or any(p not in PARTS for p in parts) or len(set(parts)) != len(parts):
        out.append("parts: the content parts on, an array of %s, each once" % " and ".join(PARTS))
    if "answerBound" in b and not (is_int(b["answerBound"]) and b["answerBound"] >= 65536):
        out.append("answerBound: the carrier's bound for an answer, in bytes, an integer of at least 65,536")
    if "limits" in b:
        lim = b["limits"]
        if not isinstance(lim, dict):
            out.append("limits: an object, as a caller keeps the carrier's limits")
        else:
            for k, v in lim.items():
                rng = next(((lo, hi) for f, lo, hi in LIMITS if f == k), None)
                if rng is None:
                    out.append("limits.%s: not a limit (%s)" % (k, ", ".join(f for f, _, _ in LIMITS)))
                elif not (is_int(v) and rng[0] <= v <= rng[1]):
                    out.append("limits.%s: an integer from %d to %d" % (k, rng[0], rng[1]))
        if "limitRefusal" not in b:
            out.append("limitRefusal: with limits, the carrier's refusal over them, {\"status\": 409, \"type\": ...}")
    if "limitRefusal" in b:
        r = b["limitRefusal"]
        if not (isinstance(r, dict) and set(r) == {"status", "type"} and is_int(r.get("status"))
                and 400 <= r["status"] <= 599 and token(r.get("type")) is not None):
            out.append("limitRefusal: {\"status\": a 4xx or 5xx, \"type\": the problem type, a token}")
        elif r["type"] in ("invalid-request", "not-found", "gone", "delivery-refused", "target-refused", "not-playable",
                           "playback-stopped", "internal-error", "server-busy", "unreachable", "ticket-refused"):
            out.append("limitRefusal: type %s is one of the language's (MSFP Media base 4: a carrier's type never is)"
                       % r["type"])
    return out


def read_binding(path):
    """The binding file at path, checked: (binding, problems)."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        return None, ["%s: %s" % (path, e)]
    try:
        b = parse_ijson(raw)
    except NotIJSON as e:
        return None, ["%s isn't I-JSON: %s" % (path, e)]
    return b, binding_problems(b)


def header_values(b, env=os.environ):
    """The binding's sign-in headers, with {"env": NAME} read from the
    environment: (pairs, problems)."""
    out, bad = [], []
    for name, v in (b.get("headers") or {}).items():
        if isinstance(v, dict):
            if v["env"] not in env:
                bad.append("headers: %s: the environment variable %s isn't set" % (name, v["env"]))
                continue
            v = v.get("prefix", "") + env[v["env"]]
        if "\r" in v or "\n" in v:
            bad.append("headers: %s: a line break in the value" % name)
            continue
        out.append((name, v))
    return out, bad


# ---- the carrier ---------------------------------------------------------------------------

class NotInBinding(Skip):
    """A call the binding leaves out: its checks are skipped."""


class Answer:
    """An answer of the product's API to a call."""

    def __init__(self, status, headers, body, over=False):
        self.status, self.headers, self.body, self.over = status, headers, body, over
        ct = [v for k, v in headers if k.lower() == "content-type"]
        self.media_type = ct[0].split(";")[0].strip().lower() if len(ct) == 1 else None
        self._json, self._json_error = None, None

    @property
    def json(self):
        if self._json is None and self._json_error is None:
            try:
                self._json = parse_ijson(self.body)
            except NotIJSON as e:
                self._json_error = str(e)
        return self._json

    @property
    def json_error(self):
        _ = self.json
        return self._json_error

    def problem_type(self):
        j = self.json
        return j.get("type") if isinstance(j, dict) else None

    def header(self, name):
        vals = [v for k, v in self.headers if k.lower() == name.lower()]
        return vals[0] if vals else None

    def short(self):
        t = self.problem_type() if self.status != 200 else None
        return "%s%s%s %r" % (self.status, " (over the answer bound)" if self.over else "", " " + t if t else "",
                              self.body[:120])


class PlayerCarrier(Carrier):
    """A product's player API, as the binding gives it."""

    def __init__(self, binding, headers, timeout=30):
        self.b = binding
        self.sign_in = list(headers)
        self.timeout = timeout
        self.calls = binding["calls"]
        self.capabilities = binding.get("capabilities", False)
        self.bound = binding.get("answerBound")
        lr = binding.get("limitRefusal")
        self.limit_refusal = (lr["status"], lr["type"]) if lr else None
        self.answers = []
        self._last_play = 0.0

    @property
    def root(self):
        return self.b["streamRoot"]

    def _conn(self, url, timeout=None):
        u = urllib.parse.urlsplit(url)
        port = u.port or (443 if u.scheme == "https" else 80)
        if u.scheme == "https":
            return http.client.HTTPSConnection(u.hostname, port, timeout=timeout or self.timeout,
                                               context=ssl.create_default_context())
        return http.client.HTTPConnection(u.hostname, port, timeout=timeout or self.timeout)

    @staticmethod
    def _origin(url):
        u = urllib.parse.urlsplit(url)
        return "%s://%s" % (u.scheme, u.netloc)

    def _target(self, url):
        """The request target, sent as the URL has it (a query included)."""
        return url[len(self._origin(url)):] or "/"

    def call(self, name, body):
        c = self.calls.get(name)
        if c is None:
            raise NotInBinding("skipped: %s not in the binding" % name)
        raw = dumps(body) if isinstance(body, (dict, list)) else body
        if c["method"] == "GET" and raw not in (b"{}", b""):
            raise NotInBinding("skipped: %s is bound to GET, which sends no body" % name)
        path, gap = c["path"], False
        if "{id}" in path:
            try:
                j = body if isinstance(body, dict) else parse_ijson(raw)
            except NotIJSON:
                j = None
            pid = j.get("id") if isinstance(j, dict) else None
            # The path's ID missing or not of a playback ID's form: the product's routing may answer 404.
            gap = not (isinstance(pid, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", pid))
            path = path.replace("{id}", urllib.parse.quote(pid, safe="") if isinstance(pid, str) else "")
            if not c["idInBody"] and isinstance(j, dict) and "id" in j:
                raw = dumps({k: v for k, v in j.items() if k != "id"})
        url = self.b["base"] + path
        conn = self._conn(url)
        try:
            conn.putrequest(c["method"], self._target(url), skip_accept_encoding=True)
            if c["method"] == "GET":        # no body: the request has no members
                raw = b""
            else:
                conn.putheader("Content-Type", "application/json")
            for k, v in self.sign_in:
                conn.putheader(k, v)
            if raw or c["method"] != "GET":
                conn.putheader("Content-Length", str(len(raw)))
            conn.endheaders(raw or None)
            r = conn.getresponse()
            limit = self.bound if self.bound else READ_AT_MOST
            data = r.read(limit + 1)
            hdrs = r.getheaders()
        finally:
            conn.close()
        a = Answer(r.status, hdrs, data[:limit + 1], over=bool(self.bound) and len(data) > self.bound)
        a.id_gap = gap
        return a

    def play(self, body):
        """A play; a 429 (a product's own rate limit, say) waited out once,
        for its Retry-After up to 2 minutes."""
        a = self.call("play", body)
        if a.status == 429:
            ra = a.header("Retry-After")
            wait = int(ra) if ra and ra.isdigit() and 0 < int(ra) <= 120 else 10
            time.sleep(wait)
            a = self.call("play", body)
        return a

    def _fetch(self, url, headers, method, timeout=90):
        if not url.startswith(self._origin(self.root) + "/"):
            raise ValueError("%s isn't under the stream root %s" % (url, self.root))
        conn = self._conn(url, timeout)
        conn.putrequest(method, self._target(url), skip_accept_encoding=True)
        for k, v in headers:        # never the sign-in: the ticket is a media URL's only credential (fetching 1)
            conn.putheader(k, v)
        conn.endheaders()
        return conn, conn.getresponse()

    def get(self, url, headers=(), method="GET", limit=80 * 1024 * 1024):
        conn, r = self._fetch(url, headers, method)
        try:
            data = b"" if method == "HEAD" else r.read(limit)
            return r.status, r.getheaders(), data
        finally:
            conn.close()

    def get_timed(self, url, headers=(), seconds=12.0, limit=80 * 1024 * 1024):
        t0 = time.time()
        conn, r = self._fetch(url, headers, "GET")
        try:
            marks, n = [(time.time() - t0, 0)], 0
            while n < limit and time.time() - t0 < seconds:
                b = r.read1(65536)
                if not b:
                    break
                n += len(b)
                marks.append((time.time() - t0, n))
            return r.status, r.getheaders(), marks
        finally:
            conn.close()

    def why_not_carried(self, a):
        if a.over:
            return "an answer of more than %d bytes, the binding's answerBound" % self.bound
        if a.status != 200 and a.media_type != "application/problem+json":
            return "a refusal that isn't a problem document (MSFP Media base 4: application/problem+json), " \
                   "media type %s" % (a.media_type or "none")
        return ""

    def carried(self, a):
        return not self.why_not_carried(a)

    def refused_malformed(self, a):
        """A 400 the product sends; or a 404 when the path's {id} came from
        a missing or malformed ID: its routing, not MSFP Media, answers."""
        if getattr(a, "id_gap", False) and a.status == 404:
            return True
        return a.status == 400 and self.carried(a)

    def seen(self, a):
        self.answers.append(a)

    def expect(self, a, status, typ=None):
        self.seen(a)
        if a.status != status:
            raise Fail("got %s; expected a %d%s" % (a.short(), status, " " + typ if typ else ""))
        why = self.why_not_carried(a)
        if why:
            raise Fail("the %d: %s" % (status, why))
        if status == 200:
            if a.json_error:
                raise Fail("the 200 isn't I-JSON (MSFP Media base 2.2): %s" % a.json_error)
            if not isinstance(a.json, dict):
                raise Fail("the 200 isn't a JSON object (MSFP Media base 2.2)")
            if has_null(a.json):
                raise Fail("the answer sends null (MSFP Media base 2.2: never a valid value)")
        elif typ is not None and a.problem_type() != typ:
            raise Fail("a %d of type %r; expected %r (MSFP Media base 4)" % (status, a.problem_type(), typ))
        return a

    def limits(self):
        """The binding's limits as a caller keeps them (carrier.py): None
        when it states none."""
        lim = self.b.get("limits")
        if not isinstance(lim, dict):
            return None
        out = dict(lim)
        for f in ("downloads", "downloadsPerDay", "downloadKbps"):
            out.setdefault(f, 0)
        if "transcodes" in out and "streams" in out and out["transcodes"] > out["streams"]:
            del out["transcodes"]
        out["offersDownloads"] = out["downloads"] > 0
        return out


# ---- the run -------------------------------------------------------------------------------

def media_sections(section):
    """A check's sections as player mode states them: MSFP Media's alone.
    A section named alone is MSFP's (its carrier's), which doesn't apply
    here."""
    kept = [p for p in section.split("; ") if p.startswith("MSFP Media")]
    return "; ".join(kept) or section


class PlayerSuite(MediaChecks, CapabilityChecks):
    def __init__(self, args, report, binding, headers, operator_hook=None):
        self.a = args
        self.r = report
        self.binding = binding
        self.carrier = PlayerCarrier(binding, headers)
        self.operator_hook = operator_hook
        self.libraries = []
        self.whole = None
        self.seq = None
        self.unclear = []
        self.defaults = []

    def skipped(self, cid):
        for x in (y.strip() for y in (getattr(self.a, "skip", "") or "").split(",")):
            if x and (cid == x or (cid.startswith(x) and not cid[len(x):len(x) + 1].isalpha())):
                return True
        return False

    def check(self, cid, section, title, fn, level="MUST", operator=False):
        """Runs a check as peer mode does; its sections MSFP Media's alone,
        its title and detail in this carrier's words (MediaChecks.said)."""
        section, title = media_sections(section), self.said(title)
        if self.skipped(cid):
            self.r.add(Result(cid, section, title, level, SKIP, "skipped by --skip", operator))
            return False
        try:
            out = fn()
            status, detail = (PASS, out) if isinstance(out, str) or out is None else out
        except Skip as e:
            status, detail = SKIP, str(e)
        except Fail as e:
            status, detail = FAIL, str(e)
        except (OSError, ValueError, http.client.HTTPException) as e:
            status, detail = FAIL, "%s: %s" % (type(e).__name__, e)
        self.r.add(Result(cid, section, title, level, status, self.said(detail or ""), operator))
        return status == PASS

    def need(self, part):
        if part not in self.parts_on():
            raise Skip("the content part %s is off (the binding's parts)" % part)

    def parts_on(self):
        """MSFP Media's parts on through this carrier: listing, fetching and
        playing (the catalog, media and playback of the checks' words), and
        the content parts the binding names."""
        return {"catalog", "media", "playback"} | set(self.binding.get("parts") or [])

    def note_default(self, section, text):
        if (section, text) not in self.defaults and len(self.defaults) < 50:
            self.defaults.append((section, text))

    def note_unclear(self, section, text):
        if (section, text) not in self.unclear:
            self.unclear.append((section, text))

    def can_ask_operator(self):
        if getattr(self.a, "no_operator", False):
            return False, "--no-operator"
        if self.operator_hook:
            return True, ""
        if getattr(self.a, "operator", False) or sys.stdin.isatty():
            return True, ""
        return False, "not run interactively (stdin isn't a terminal); pass --operator to run the operator steps anyway"

    def ask_operator(self, action, text, done, timeout=None):
        """Prints what the source's operator must do, then waits until
        done() is true, the time is up, or Enter is pressed."""
        timeout = timeout or getattr(self.a, "operator_timeout", 300)
        if self.operator_hook:
            self.operator_hook(action)
        else:
            self.r.note("OPERATOR, on the source under test: %s (waiting up to %d s; press Enter to skip)" % (text, timeout))
        end = time.time() + timeout
        while time.time() < end:
            if done():
                return True
            if not self.operator_hook and sys.stdin.isatty():
                r, _, _ = select.select([sys.stdin], [], [], 2)
                if r:
                    sys.stdin.readline()
                    return done()
            else:
                time.sleep(0.5 if self.operator_hook else 2)
        return done()

    def run(self):
        self.catalog_checks()
        self.playback_checks()
        self.capability_checks()
