#!/usr/bin/env python3
"""Upload a finished video and its Shorts to YouTube with the Data API v3.

Everything goes up as PRIVATE first. Making a video public is a separate step
(`schedule`), done after you've looked at it in Studio (Checks, Content ID).

The plan for each video lives in scripts/NAME/upload.json (written by `init`,
edited by you). What actually happened (video ids, finished steps, the
resumable-upload session) goes to scripts/NAME/upload-state.json, so a re-run
never uploads the same file twice and an interrupted upload picks up where it
stopped.

Usage:
  python3 tools/youtube/upload.py auth                    # one-time sign-in in the browser
  python3 tools/youtube/upload.py init NAME --title "..." # draft upload.json from videos/ + upload.md
  python3 tools/youtube/upload.py check NAME              # validate upload.json, send nothing
  python3 tools/youtube/upload.py upload NAME [ITEM ...]  # ITEM = main or a Short's id; default all
  python3 tools/youtube/upload.py status NAME             # processing / privacy state from YouTube
  python3 tools/youtube/upload.py schedule NAME [ITEM ...]# set publishAt (needs prechecks ticked)
  python3 tools/youtube/upload.py publish NAME [ITEM ...] # make public now (prechecks ticked, processed)
  python3 tools/youtube/upload.py replace NAME [ITEM ...] # delete own private, unscheduled drafts before re-upload

Keys: YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in .env (a "Desktop app"
OAuth client). The refresh token is kept in .youtube-token.json (mode 600).
Tokens, secrets and authorized request URLs are never printed.
"""
import argparse
import base64
import hashlib
import http.server
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from channel import NAME as CHANNEL_NAME  # noqa: E402
from check_setup import ENV_FILE, ROOT, load_env  # noqa: E402

TOKEN_FILE = ROOT / ".youtube-token.json"
USER_AGENT = "yt-videos-uploader/1.0"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",   # captions, playlists, videos.update
    "https://www.googleapis.com/auth/yt-analytics.readonly",  # for the later analytics step
]
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3"
CHUNK = 8 * 1024 * 1024  # must be a multiple of 256 KiB
MAX_RETRIES = 8


# ---------------------------------------------------------------- auth

def client(env=None):
    env = env or load_env(ENV_FILE)
    cid, secret = env.get("YOUTUBE_CLIENT_ID"), env.get("YOUTUBE_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit("YOUTUBE_CLIENT_ID or YOUTUBE_CLIENT_SECRET is empty in .env "
                 "(create a Desktop-app OAuth client in Google Cloud Console).")
    return cid, secret


def post_form(url, fields):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(),
                                 headers={"User-Agent": USER_AGENT,
                                          "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            j = json.loads(body)
            msg = f"{j.get('error')}: {j.get('error_description', '')}"
        except Exception:
            msg = body[:200]
        sys.exit(f"Google sign-in failed (HTTP {e.code}) {msg}")


def headless():
    """No browser on this machine (a server over SSH): sign in from another device instead."""
    return sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def cmd_auth(args):
    cid, secret = client()
    paste = getattr(args, "no_browser", False) or headless()
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)
    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] != state:
                self.send_response(400); self.end_headers()
                self.wfile.write(b"State mismatch. Close this tab and run auth again.")
                return
            result["code"] = q.get("code", [""])[0]
            result["error"] = q.get("error", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Done. You can close this tab.".encode()
                             if result["code"] else b"Sign-in was cancelled.")

        def log_message(self, *a):
            pass

    server = None if paste else http.server.HTTPServer(("127.0.0.1", 0), Handler)
    redirect = "http://127.0.0.1:8765" if paste else f"http://127.0.0.1:{server.server_port}"
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": redirect, "response_type": "code",
        "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent",
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
    })
    if paste:
        print("No browser here, so sign in on any other device (your laptop or phone):\n\n"
              f"1. Open this address there and pick the channel's account ({CHANNEL_NAME}):\n\n{url}\n\n"
              "2. After you allow access, the browser goes to a page that doesn't load (127.0.0.1:8765).\n"
              "   That's expected. Copy the whole address from its address bar and paste it here.\n")
        answer = input("Address: ").strip()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(answer).query)
        if q.get("state", [""])[0] != state:
            sys.exit("That address isn't from this sign-in (state mismatch). Run auth again.")
        result = {"code": q.get("code", [""])[0], "error": q.get("error", [""])[0]}
    else:
        print("Opening Google sign-in in your browser. Pick the channel's account "
              f"({CHANNEL_NAME}) when asked.\nIf no browser opens, paste this address into one "
              "(or stop and run `upload.py auth --no-browser`):\n")
        print(url + "\n")
        webbrowser.open(url)
    deadline = time.time() + 300
    while server and "code" not in result:  # other requests (a favicon, a stray tab) are answered and ignored
        server.timeout = max(deadline - time.time(), 0.1)
        server.handle_request()
        if "code" not in result and time.time() >= deadline:
            sys.exit("No answer from the browser within 5 minutes.")
    if server:
        server.server_close()
    if not result["code"]:
        sys.exit(f"Sign-in not completed ({result.get('error') or 'no code'}).")

    tok = post_form(TOKEN_URL, {
        "code": result["code"], "client_id": cid, "client_secret": secret,
        "redirect_uri": redirect, "grant_type": "authorization_code", "code_verifier": verifier,
    })
    if "refresh_token" not in tok:
        sys.exit("Google returned no refresh token. Remove the app's access at "
                 "myaccount.google.com/permissions and run auth again.")
    TOKEN_FILE.write_text(json.dumps({"refresh_token": tok["refresh_token"],
                                      "scope": tok.get("scope", "")}))
    os.chmod(TOKEN_FILE, 0o600)
    yt = YouTube()
    ch = yt.call("GET", "/channels", {"part": "snippet", "mine": "true"})
    names = [c["snippet"]["title"] for c in ch.get("items", [])]
    print(f"Signed in. Token saved to {TOKEN_FILE.name}. Channel: {', '.join(names) or '(none found)'}")


class YouTube:
    def __init__(self):
        if not TOKEN_FILE.exists():
            sys.exit("Not signed in yet: run `python3 tools/youtube/upload.py auth` first.")
        self.cid, self.secret = client()
        self.refresh = json.loads(TOKEN_FILE.read_text())["refresh_token"]
        self.access, self.expires = None, 0

    def token(self):
        if not self.access or time.time() > self.expires - 60:
            tok = post_form(TOKEN_URL, {"client_id": self.cid, "client_secret": self.secret,
                                        "refresh_token": self.refresh, "grant_type": "refresh_token"})
            self.access, self.expires = tok["access_token"], time.time() + tok.get("expires_in", 3600)
        return self.access

    def raw(self, method, url, data=None, headers=None, timeout=120, retries=MAX_RETRIES):
        """One authorized request. Returns (status, headers, body). Raises HTTPError on >= 400 except 308."""
        for attempt in range(retries):
            h = {"User-Agent": USER_AGENT, "Authorization": f"Bearer {self.token()}", **(headers or {})}
            req = urllib.request.Request(url, data=data, headers=h, method=method)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return resp.status, resp.headers, resp.read()
            except urllib.error.HTTPError as e:
                if e.code == 308:
                    return 308, e.headers, b""
                if e.code == 401 and attempt == 0:
                    self.access = None
                    continue
                if e.code in (500, 502, 503, 504) and attempt < retries - 1:
                    time.sleep(min(2 ** attempt, 60))
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt < retries - 1:
                    time.sleep(min(2 ** attempt, 60))
                    continue
                raise
        raise RuntimeError("unreachable")

    def call(self, method, path, params, body=None):
        url = API + path + "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        try:
            _, _, out = self.raw(method, url, data,
                                 {"Content-Type": "application/json; charset=UTF-8"} if data else None)
        except urllib.error.HTTPError as e:
            sys.exit(f"{method} {path} failed: {api_error(e)}")
        return json.loads(out) if out else {}


def api_error(e):
    body = e.read().decode(errors="replace")
    try:
        err = json.loads(body)["error"]
        reasons = ", ".join(x.get("reason", "") for x in err.get("errors", []))
        return f"HTTP {e.code} {err.get('message', '')}" + (f" ({reasons})" if reasons else "")
    except Exception:
        return f"HTTP {e.code} {body[:200]}"


# ---------------------------------------------------------------- manifest

def paths(name):
    d = ROOT / "scripts" / name
    if not d.is_dir():
        sys.exit(f"No folder scripts/{name}")
    return d / "upload.json", d / "upload-state.json"


def load_manifest(name):
    mpath, spath = paths(name)
    if not mpath.exists():
        sys.exit(f"No {mpath.relative_to(ROOT)}: run `upload.py init {name} --title ...` first.")
    m = json.loads(mpath.read_text())
    state = json.loads(spath.read_text()) if spath.exists() else {}
    return m, state, spath


def save_state(spath, state):
    tmp = spath.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(spath)


def items(m, wanted=None):
    """[(item_id, item_dict)] for main and every Short, filtered by ids if given."""
    out = [("main", m["main"])] + [(s["id"], s) for s in m.get("shorts", [])]
    if wanted:
        unknown = set(wanted) - {i for i, _ in out}
        if unknown:
            sys.exit(f"Unknown item(s): {', '.join(sorted(unknown))}. Known: {', '.join(i for i, _ in out)}")
        out = [(i, it) for i, it in out if i in wanted]
    return out


def text_of(it, key):
    """A field given inline (key) or as a file path (key_file)."""
    if it.get(key) is not None:
        return it[key]
    if it.get(key + "_file"):
        return (ROOT / it[key + "_file"]).read_text().strip()
    return None


def tags_of(it):
    t = it.get("tags")
    if t is None and it.get("tags_file"):
        t = (ROOT / it["tags_file"]).read_text()
    if isinstance(t, str):
        t = [x.strip() for x in t.split(",") if x.strip()]
    return t or []


def publish_time(m, it):
    """Absolute datetime for an item's publish_at. '+2d' / '+6h' count from main's publish_at."""
    v = it.get("publish_at")
    if not v:
        return None
    rel = re.fullmatch(r"\+(\d+)([dh])", v)
    if rel:
        base = publish_time(m, m["main"]) if it is not m["main"] else None
        if not base:
            raise ValueError(f"{v!r} is relative, but main has no absolute publish_at")
        n = int(rel.group(1))
        return base + (timedelta(days=n) if rel.group(2) == "d" else timedelta(hours=n))
    dt = datetime.fromisoformat(v)
    if dt.tzinfo is None:
        raise ValueError(f"publish_at {v!r} needs a time zone, e.g. 2026-12-12T17:00:00+01:00")
    return dt


def body_for(m, it, with_publish=False, public=False):
    d = m.get("defaults", {})
    snippet = {
        "title": it["title"],
        "description": text_of(it, "description") or "",
        "tags": tags_of(it),
        "categoryId": str(it.get("category_id", d.get("category_id", "27"))),
        "defaultLanguage": d.get("language", "en"),
        "defaultAudioLanguage": d.get("language", "en"),
    }
    status = {
        "privacyStatus": "public" if public else "private",
        "selfDeclaredMadeForKids": bool(d.get("made_for_kids", False)),
        "containsSyntheticMedia": d.get("contains_synthetic_media"),
        "embeddable": d.get("embeddable", True),
        "license": d.get("license", "youtube"),
        "publicStatsViewable": d.get("public_stats_viewable", True),
    }
    if with_publish:
        status["publishAt"] = publish_time(m, it).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"snippet": snippet, "status": status}


def tag_length(tags):
    # YouTube counts a tag with a space as if quoted, plus a comma between tags.
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(len(tags) - 1, 0)


def validate(m, wanted=None, for_schedule=False):
    problems, warnings = [], []
    d = m.get("defaults", {})
    if d.get("contains_synthetic_media") not in (True, False):
        problems.append("defaults.contains_synthetic_media must be true or false (YouTube's "
                        "altered/synthetic content flag; decide it once for the channel)")
    for iid, it in items(m, wanted):
        p = f"[{iid}]"
        f = ROOT / it.get("file", "")
        if not it.get("file") or not f.is_file():
            problems.append(f"{p} video file missing: {it.get('file')}")
        title = it.get("title") or ""
        if not title:
            problems.append(f"{p} no title")
        if len(title) > 100:
            problems.append(f"{p} title is {len(title)} characters (max 100)")
        desc = text_of(it, "description") or ""
        for field, val in (("title", title), ("description", desc)):
            if "<" in val or ">" in val:
                problems.append(f"{p} {field} contains < or >, which YouTube rejects")
        if len(desc.encode()) > 5000:
            problems.append(f"{p} description is {len(desc.encode())} bytes (max 5000)")
        tl = tag_length(tags_of(it))
        if tl > 500:
            problems.append(f"{p} tags total {tl} characters (max 500)")
        for key, limit in (("thumbnail", 2 * 1024 * 1024),):
            if it.get(key):
                tf = ROOT / it[key]
                if not tf.is_file():
                    problems.append(f"{p} {key} missing: {it[key]}")
                elif tf.stat().st_size > limit:
                    problems.append(f"{p} {key} is over 2 MB")
        if it.get("captions") and not (ROOT / it["captions"]).is_file():
            problems.append(f"{p} captions file missing: {it['captions']}")
        try:
            when = publish_time(m, it)
        except ValueError as e:
            # A relative time with no base date only matters when scheduling.
            if for_schedule or "relative" not in str(e):
                problems.append(f"{p} {e}")
            when = None
        if for_schedule:
            if not when:
                problems.append(f"{p} no publish_at")
            elif when < datetime.now(timezone.utc) + timedelta(minutes=15):
                problems.append(f"{p} publish_at {when.isoformat()} is in the past or under 15 minutes away")
        elif iid == "main" and not it.get("thumbnail"):
            warnings.append(f"{p} no thumbnail set")
    if for_schedule:
        open_checks = [c["text"] for c in m.get("prechecks", []) if not c.get("done")]
        for c in open_checks:
            problems.append(f"precheck not ticked: {c}")
    return problems, warnings


# ---------------------------------------------------------------- commands

def cmd_check(args):
    m, state, _ = load_manifest(args.name)
    problems, warnings = validate(m, args.items or None)
    for iid, it in items(m, args.items or None):
        size = (ROOT / it["file"]).stat().st_size / 1e6 if (ROOT / it.get("file", "")).is_file() else 0
        done = state.get(iid, {})
        try:
            when = publish_time(m, it)
        except ValueError:
            when = None
        print(f"{iid:14} {size:7.1f} MB  {it.get('title', '')!r}")
        print(f"{'':14} video id: {done.get('video_id', '-')}, steps done: "
              f"{', '.join(done.get('done', [])) or '-'}, publish: {when.isoformat() if when else '-'}")
    if args.verbose:
        for iid, it in items(m, args.items or None):
            print(f"\n--- {iid} request body ---")
            print(json.dumps(body_for(m, it), indent=2, ensure_ascii=False))
    for w in warnings:
        print(f"warning: {w}")
    for pr in problems:
        print(f"PROBLEM: {pr}")
    open_checks = [c["text"] for c in m.get("prechecks", []) if not c.get("done")]
    if open_checks:
        print(f"{len(open_checks)} precheck(s) still open (they block `schedule`, not `upload`).")
    print("OK" if not problems else f"{len(problems)} problem(s).")
    return 0 if not problems else 1


def resumable_upload(yt, m, iid, it, st, spath, state):
    f = ROOT / it["file"]
    total = f.stat().st_size
    session = st.get("session")
    if session and st.get("session_size") != total:
        session = None  # file changed since the session started
    if not session:
        meta = json.dumps(body_for(m, it)).encode()
        url = (UPLOAD_API + "/videos?" + urllib.parse.urlencode(
            {"uploadType": "resumable", "part": "snippet,status",
             "notifySubscribers": str(m.get("defaults", {}).get("notify_subscribers", True)).lower()}))
        try:
            _, headers, _ = yt.raw("POST", url, meta, {
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(total), "X-Upload-Content-Type": "video/mp4"})
        except urllib.error.HTTPError as e:
            sys.exit(f"[{iid}] could not start upload: {api_error(e)}")
        session = headers["Location"]
        st.update(session=session, session_size=total, session_started=now())
        save_state(spath, state)
        offset = 0
    else:
        offset = upload_offset(yt, session, total)
        if isinstance(offset, dict):
            return offset
        print(f"[{iid}] resuming at {offset / 1e6:.1f} of {total / 1e6:.1f} MB")

    failures = 0
    with f.open("rb") as fh:
        while True:
            fh.seek(offset)
            chunk = fh.read(CHUNK)
            end = offset + len(chunk) - 1
            try:
                # No blind resend: after an error, ask the session how much it has (Google's advice).
                code, headers, out = yt.raw("PUT", session, chunk, {
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {offset}-{end}/{total}"}, timeout=300, retries=1)
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    st.pop("session", None); save_state(spath, state)
                    sys.exit(f"[{iid}] upload session expired; run upload again to start over.")
                if e.code not in (500, 502, 503, 504) or failures >= MAX_RETRIES:
                    sys.exit(f"[{iid}] upload failed at {offset}: {api_error(e)} "
                             f"(run upload again to resume)")
                failures += 1
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if failures >= MAX_RETRIES:
                    sys.exit(f"[{iid}] network error at {offset}: {e} (run upload again to resume)")
                failures += 1
            else:
                failures = 0
            if failures:
                time.sleep(min(2 ** failures, 60))
                offset = upload_offset(yt, session, total)
                if isinstance(offset, dict):
                    return offset
                continue
            if code in (200, 201):
                print(f"\r[{iid}] uploaded {total / 1e6:.1f} MB          ")
                return json.loads(out)
            rng = headers.get("Range")
            offset = int(rng.split("-")[1]) + 1 if rng else 0
            print(f"\r[{iid}] {offset * 100 // total:3d}%  {offset / 1e6:.1f} / {total / 1e6:.1f} MB",
                  end="", flush=True)


def upload_offset(yt, session, total):
    """Ask a resumable session how much it has. Returns an int offset, or the video dict if finished."""
    try:
        code, headers, out = yt.raw("PUT", session, b"", {"Content-Range": f"bytes */{total}",
                                                         "Content-Length": "0"})
    except urllib.error.HTTPError as e:
        sys.exit(f"could not resume upload session: {api_error(e)} "
                 f"(delete 'session' from upload-state.json to start over)")
    if code in (200, 201):
        return json.loads(out)
    rng = headers.get("Range")
    return int(rng.split("-")[1]) + 1 if rng else 0


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def mark(st, step, spath, state):
    st.setdefault("done", [])
    if step not in st["done"]:
        st["done"].append(step)
    save_state(spath, state)


def set_thumbnail(yt, vid, path):
    data = (ROOT / path).read_bytes()
    ctype = "image/png" if path.lower().endswith(".png") else "image/jpeg"
    url = UPLOAD_API + "/thumbnails/set?" + urllib.parse.urlencode({"videoId": vid, "uploadType": "media"})
    yt.raw("POST", url, data, {"Content-Type": ctype, "Content-Length": str(len(data))})


def insert_captions(yt, vid, path, language, name):
    boundary = "----ytpipeline" + secrets.token_hex(12)
    meta = json.dumps({"snippet": {"videoId": vid, "language": language, "name": name,
                                   "isDraft": False}}).encode()
    srt = (ROOT / path).read_bytes()
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode() + meta +
            f"\r\n--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n".encode() + srt +
            f"\r\n--{boundary}--\r\n".encode())
    url = UPLOAD_API + "/captions?" + urllib.parse.urlencode({"part": "snippet", "uploadType": "multipart"})
    yt.raw("POST", url, body, {"Content-Type": f"multipart/related; boundary={boundary}",
                               "Content-Length": str(len(body))})


def cmd_upload(args):
    m, state, spath = load_manifest(args.name)
    if (ROOT / "PIPELINE_PAUSED").exists():
        sys.exit("PIPELINE_PAUSED exists in the project folder; remove it to upload.")
    problems, _ = validate(m, args.items or None)
    if problems:
        for pr in problems:
            print(f"PROBLEM: {pr}")
        sys.exit("Fix upload.json first (see `check`).")
    yt = YouTube()
    d = m.get("defaults", {})
    for iid, it in items(m, args.items or None):
        st = state.setdefault(iid, {})
        if "video" not in st.get("done", []):
            video = resumable_upload(yt, m, iid, it, st, spath, state)
            st["video_id"] = video["id"]
            st["uploaded"] = now()
            st.pop("session", None); st.pop("session_size", None); st.pop("session_started", None)
            mark(st, "video", spath, state)
            print(f"[{iid}] private video: https://youtu.be/{video['id']}")
        vid = st["video_id"]
        steps = [
            ("thumbnail", it.get("thumbnail"), lambda: set_thumbnail(yt, vid, it["thumbnail"])),
            ("captions", it.get("captions"), lambda: insert_captions(
                yt, vid, it["captions"], d.get("language", "en"), it.get("captions_name", "English"))),
            ("playlist", it.get("playlist_id") or (d.get("playlist_id") if iid == "main" else None),
             lambda: yt.call("POST", "/playlistItems", {"part": "snippet"}, {"snippet": {
                 "playlistId": it.get("playlist_id") or d.get("playlist_id"),
                 "resourceId": {"kind": "youtube#video", "videoId": vid}}})),
        ]
        for step, wanted, run in steps:
            if not wanted or step in st.get("done", []):
                continue
            try:
                run()
            except urllib.error.HTTPError as e:
                print(f"[{iid}] {step} failed: {api_error(e)} (run upload again to retry this step)")
                continue
            mark(st, step, spath, state)
            print(f"[{iid}] {step} set")
    print("\nAll uploads are private. Look them over in Studio (Checks tab for Content ID and "
          "copyright), then run `schedule`.")


def cmd_status(args):
    m, state, _ = load_manifest(args.name)
    ids = {iid: state[iid]["video_id"] for iid, _ in items(m, args.items or None)
           if state.get(iid, {}).get("video_id")}
    if not ids:
        sys.exit("Nothing uploaded yet.")
    yt = YouTube()
    res = yt.call("GET", "/videos", {"part": "status,processingDetails,snippet",
                                     "id": ",".join(ids.values())})
    by_id = {v["id"]: v for v in res.get("items", [])}
    for iid, vid in ids.items():
        v = by_id.get(vid)
        if not v:
            print(f"{iid:14} {vid}  NOT FOUND (deleted?)")
            continue
        s, pd = v["status"], v.get("processingDetails", {})
        extra = s.get("rejectionReason") or s.get("failureReason") or ""
        print(f"{iid:14} https://youtu.be/{vid}  {s['privacyStatus']:8} upload={s['uploadStatus']} "
              f"processing={pd.get('processingStatus', '?')} publishAt={s.get('publishAt', '-')} {extra}")


def cmd_schedule(args):
    m, state, spath = load_manifest(args.name)
    problems, _ = validate(m, args.items or None, for_schedule=True)
    targets = items(m, args.items or None)
    for iid, _ in targets:
        if not state.get(iid, {}).get("video_id"):
            problems.append(f"[{iid}] not uploaded yet")
    if problems:
        for pr in problems:
            print(f"PROBLEM: {pr}")
        sys.exit("Nothing scheduled.")
    yt = YouTube()
    for iid, it in targets:
        st = state[iid]
        body = body_for(m, it, with_publish=True)
        # videos.update replaces whole parts, so the snippet is resent too.
        yt.call("PUT", "/videos", {"part": "snippet,status"}, {"id": st["video_id"], **body})
        st["publish_at"] = body["status"]["publishAt"]
        mark(st, "scheduled", spath, state)
        local = publish_time(m, it)
        print(f"[{iid}] goes public {local.isoformat()}  https://youtu.be/{st['video_id']}")


def cmd_publish(args):
    """Make uploaded items public now. Same gates as schedule, minus the publish time,
    plus: YouTube must have finished processing each video."""
    m, state, spath = load_manifest(args.name)
    if (ROOT / "PIPELINE_PAUSED").exists():
        sys.exit("PIPELINE_PAUSED exists in the project folder; remove it to publish.")
    problems, _ = validate(m, args.items or None)
    problems += [f"precheck not ticked: {c['text']}" for c in m.get("prechecks", []) if not c.get("done")]
    targets = items(m, args.items or None)
    ids = {}
    for iid, _ in targets:
        vid = state.get(iid, {}).get("video_id")
        if not vid:
            problems.append(f"[{iid}] not uploaded yet")
        else:
            ids[iid] = vid
    yt = YouTube() if ids else None
    if ids:
        res = yt.call("GET", "/videos", {"part": "status,processingDetails", "id": ",".join(ids.values())})
        by_id = {v["id"]: v for v in res.get("items", [])}
        for iid, vid in ids.items():
            v = by_id.get(vid)
            if not v:
                problems.append(f"[{iid}] video {vid} not found on YouTube")
                continue
            s, pd = v["status"], v.get("processingDetails", {})
            if s.get("uploadStatus") != "processed" or pd.get("processingStatus", "succeeded") != "succeeded":
                problems.append(f"[{iid}] still processing (upload={s.get('uploadStatus')}, "
                                f"processing={pd.get('processingStatus')}); try again in a few minutes")
            for step in ("thumbnail", "captions"):
                it = dict(targets)[iid]
                if it.get(step) and step not in state[iid].get("done", []):
                    problems.append(f"[{iid}] {step} not set yet (run upload again)")
    if problems:
        for pr in problems:
            print(f"PROBLEM: {pr}")
        sys.exit("Nothing published.")
    for iid, it in targets:
        st = state[iid]
        yt.call("PUT", "/videos", {"part": "snippet,status"}, {"id": st["video_id"], **body_for(m, it, public=True)})
        st["published"] = now()
        mark(st, "public", spath, state)
        print(f"[{iid}] PUBLIC  https://youtu.be/{st['video_id']}")


def cmd_replace(args):
    """Delete this tool's own PRIVATE, unscheduled uploads of the given items so `upload` sends the new
    render. Refuses any video that is public, unlisted or scheduled: those are never deleted."""
    m, state, spath = load_manifest(args.name)
    targets = [iid for iid, _ in items(m, args.items or None) if state.get(iid, {}).get("video_id")]
    if not targets:
        print("Nothing uploaded to replace.")
        return 0
    yt = YouTube()
    res = yt.call("GET", "/videos", {"part": "status", "id": ",".join(state[i]["video_id"] for i in targets)})
    by_id = {v["id"]: v["status"] for v in res.get("items", [])}
    for iid in targets:
        vid = state[iid]["video_id"]
        s = by_id.get(vid)
        if s and (s.get("privacyStatus") != "private" or s.get("publishAt")):
            sys.exit(f"[{iid}] {vid} is {s.get('privacyStatus')}"
                     f"{' and scheduled' if s.get('publishAt') else ''}; replace only deletes private drafts.")
    for iid in targets:
        vid = state[iid]["video_id"]
        if vid in by_id:
            yt.call("DELETE", "/videos", {"id": vid})
        state.setdefault("replaced", []).append({"item": iid, "video_id": vid, "at": now()})
        state.pop(iid)
        save_state(spath, state)
        print(f"[{iid}] deleted private draft {vid}; run upload to send the new render")
    return 0


# ---------------------------------------------------------------- init

def parse_shorts(upload_md, name):
    """Shorts for NAME from videos/shorts/upload.md: '## Day N: FILE.mp4', '**Title:**', '**Description:**'."""
    text = upload_md.read_text()
    shorts = []
    for m in re.finditer(r"^## Day (\d+): (" + re.escape(name) + r"-([\w-]+)\.mp4)[^\n]*\n(.*?)(?=^## |^# |\Z)",
                         text, re.S | re.M):
        day, fname, sid, block = int(m.group(1)), m.group(2), m.group(3), m.group(4)
        title = re.search(r"^\*\*Title:\*\*\s*(.+)$", block, re.M)
        desc = re.search(r"^\*\*Description:\*\*\s*\n(.*?)(?:\n\s*\n|\Z)", block, re.S | re.M)
        shorts.append({
            "id": sid, "file": f"videos/shorts/{fname}",
            "title": title.group(1).strip() if title else "",
            "description": desc.group(1).strip() if desc else "",
            "publish_at": f"+{day}d",
        })
    return shorts


def cmd_init(args):
    mpath, _ = paths(args.name)
    if mpath.exists() and not args.force:
        sys.exit(f"{mpath.relative_to(ROOT)} exists (use --force to overwrite).")
    v = f"videos/{args.name}"
    def opt(p):
        return p if (ROOT / p).is_file() else None
    manifest = {
        "defaults": {
            "language": "en",
            "category_id": "27",
            "made_for_kids": False,
            "contains_synthetic_media": None,
            "notify_subscribers": True,
            "playlist_id": None,
        },
        "main": {
            "file": f"{v}.mp4",
            "title": args.title or "",
            "description_file": opt(f"{v}-description.txt"),
            "tags_file": opt(f"{v}-tags.txt"),
            "thumbnail": opt(f"videos/thumbnails/{args.name}.jpg"),
            "captions": opt(f"{v}.srt"),
            "publish_at": None,
        },
        "shorts": parse_shorts(ROOT / "videos/shorts/upload.md", args.name),
        "prechecks": [{"text": "Listened through the final mp4", "done": False}],
    }
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {mpath.relative_to(ROOT)} with {len(manifest['shorts'])} Short(s). "
          f"Fill in contains_synthetic_media, publish_at and prechecks, then run check.")


def main():
    if os.environ.get("YT_PIPELINE_WRITER") or os.environ.get("DIME_WRITER"):
        sys.exit("upload.py can't run inside the writer (YT_PIPELINE_WRITER is set).")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth").add_argument("--no-browser", action="store_true",
                                        help="sign in from another device and paste the address back (servers)")
    p = sub.add_parser("init"); p.add_argument("name"); p.add_argument("--title"); p.add_argument("--force", action="store_true")
    for c in ("check", "upload", "status", "schedule", "publish", "replace"):
        p = sub.add_parser(c); p.add_argument("name"); p.add_argument("items", nargs="*")
        if c == "check":
            p.add_argument("-v", "--verbose", action="store_true", help="print the request bodies")
    args = ap.parse_args()
    fn = {"auth": cmd_auth, "init": cmd_init, "check": cmd_check, "upload": cmd_upload,
          "status": cmd_status, "schedule": cmd_schedule, "publish": cmd_publish, "replace": cmd_replace}[args.cmd]
    sys.exit(fn(args) or 0)


if __name__ == "__main__":
    main()
