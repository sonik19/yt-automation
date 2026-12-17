#!/usr/bin/env python3
"""Check that the API keys in .env work. Never prints the keys themselves.

Makes one short test clip in the cloned voice (about 50 ElevenLabs credits),
checks that word timings for captions come back with it, and runs one stock
footage search (Pixabay, plus Pexels if a key is set).

Usage: python3 tools/check_setup.py
"""
import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
TEST_AUDIO = ROOT / "output" / "setup-test.mp3"
TEST_LINE = "Hey, it's me. If you can hear this, the setup works."
USER_AGENT = "yt-videos-setup-check/1.0"


def load_env(path):
    values = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def request(url, headers, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, **headers})
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.headers


def explain(err):
    """Turn an HTTPError into a short message, using the API's own error text when present."""
    body = err.read().decode(errors="replace")
    try:
        detail = json.loads(body).get("detail", "")
        if isinstance(detail, dict):
            detail = detail.get("message", "")
    except Exception:
        detail = body.strip()[:200]
    return f"HTTP {err.code}" + (f": {detail}" if detail else "")


def notify(title, message):
    """Tell the creator something: a macOS banner on a Mac, and a push to the ntfy app when .env has
    NTFY_TOPIC (optionally NTFY_SERVER, default https://ntfy.sh, and NTFY_TOKEN for a protected topic).
    Never raises: a notification that can't be sent is not worth failing a run over."""
    import subprocess
    if sys.platform == "darwin":
        esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')  # noqa: E731
        subprocess.run(["osascript", "-e", f'display notification "{esc(message)}" with title "{esc(title)}"'],
                       capture_output=True)
    try:
        env = load_env(ENV_FILE) if ENV_FILE.exists() else {}
        topic = env.get("NTFY_TOPIC")
        if not topic:
            return
        server = env.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
        # ntfy reads the title from a header, which must be latin-1; keep it ASCII
        headers = {"Title": title.encode("ascii", "replace").decode(), "User-Agent": USER_AGENT}
        if env.get("NTFY_TOKEN"):
            headers["Authorization"] = f"Bearer {env['NTFY_TOKEN']}"
        req = urllib.request.Request(f"{server}/{urllib.parse.quote(topic)}", data=message.encode(),
                                     headers=headers)
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:  # noqa: BLE001
        print(f"  (notification not sent: {type(e).__name__})", file=sys.stderr)


def report(ok, message):
    print(f"  {'ok  ' if ok else 'FAIL'} {message}")
    return ok


def check_elevenlabs(env):
    key = env.get("ELEVENLABS_API_KEY")
    voice_id = env.get("ELEVENLABS_VOICE_ID")
    model_id = env.get("ELEVENLABS_MODEL_ID") or "eleven_v4"
    if not key:
        return report(False, "ELEVENLABS_API_KEY is empty in .env")
    headers = {"xi-api-key": key}
    ok = True

    try:
        raw, _ = request("https://api.elevenlabs.io/v1/user/subscription", headers)
        sub = json.loads(raw)
        used, limit = sub.get("character_count", 0), sub.get("character_limit", 0)
        report(True, f"ElevenLabs key works. Plan: {sub.get('tier')}, "
                     f"credits used this month: {used:,} of {limit:,}")
    except urllib.error.HTTPError as e:
        ok = report(False, f"ElevenLabs account check: {explain(e)} "
                           f"(if the key is restricted, give it User: Read)")

    if not voice_id:
        return report(False, "ELEVENLABS_VOICE_ID is empty in .env")
    try:
        raw, _ = request(f"https://api.elevenlabs.io/v1/voices/{urllib.parse.quote(voice_id)}", headers)
        voice = json.loads(raw)
        report(True, f"Voice found: \"{voice.get('name')}\" ({voice.get('category')})")
    except urllib.error.HTTPError as e:
        ok = report(False, f"Voice lookup: {explain(e)} "
                           f"(check the voice ID, or give the key Voices: Read)")

    try:
        raw, _ = request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{urllib.parse.quote(voice_id)}/with-timestamps"
            f"?output_format=mp3_44100_128",
            headers,
            {"text": TEST_LINE, "model_id": model_id},
        )
        result = json.loads(raw)
        audio = base64.b64decode(result["audio_base64"])
        TEST_AUDIO.parent.mkdir(exist_ok=True)
        TEST_AUDIO.write_bytes(audio)
        report(True, f"Test clip saved: {TEST_AUDIO.relative_to(ROOT)} ({len(audio) // 1024} KB, model {model_id})")
        alignment = result.get("alignment") or {}
        ok = report(bool(alignment.get("characters")),
                    "Word timings for captions came back" if alignment.get("characters")
                    else "No word timings came back with this model, captions will need another route") and ok
    except urllib.error.HTTPError as e:
        ok = report(False, f"Text to speech: {explain(e)} "
                           f"(if the key is restricted, give it Text to Speech access)")
    return ok


def check_pixabay(key):
    # Pixabay only accepts the key inside the request address, so this URL is never printed.
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": key, "q": "coffee shop", "per_page": 3})
    try:
        raw, headers = request(url, {})
        total = json.loads(raw).get("totalHits", 0)
        remaining = headers.get("X-RateLimit-Remaining", "?")
        return report(True, f"Pixabay key works. Test search found {total:,} videos; "
                            f"{remaining} requests left this minute")
    except urllib.error.HTTPError as e:
        return report(False, f"Pixabay search: {explain(e)}")


def check_pexels(key):
    try:
        raw, headers = request(
            "https://api.pexels.com/videos/search?query=coffee%20shop&per_page=1",
            {"Authorization": key},
        )
        total = json.loads(raw).get("total_results", 0)
        remaining = headers.get("X-Ratelimit-Remaining", "?")
        return report(True, f"Pexels key works. Test search found {total:,} videos; "
                            f"{remaining} requests left this month")
    except urllib.error.HTTPError as e:
        return report(False, f"Pexels search: {explain(e)}")


def check_stock(env):
    """Pixabay is the main source. Pexels paused new API keys in Oct 2026, so it's optional."""
    results = []
    if env.get("PIXABAY_API_KEY"):
        results.append(check_pixabay(env["PIXABAY_API_KEY"]))
    if env.get("PEXELS_API_KEY"):
        results.append(check_pexels(env["PEXELS_API_KEY"]))
    if not results:
        return report(False, "PIXABAY_API_KEY is missing or empty in .env")
    return any(results)


def main():
    if not ENV_FILE.exists():
        sys.exit(f"No .env file at {ENV_FILE}")
    env = load_env(ENV_FILE)
    print("ElevenLabs")
    eleven_ok = check_elevenlabs(env)
    print("Stock footage")
    stock_ok = check_stock(env)
    print()
    print("All set." if eleven_ok and stock_ok else "Some checks failed, see above.")
    sys.exit(0 if eleven_ok and stock_ok else 1)


if __name__ == "__main__":
    main()
