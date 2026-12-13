#!/usr/bin/env python3
"""Generate an instrumental background track with Eleven Music and save it to music/.

Saves NAME.mp3 plus NAME.txt with the prompt, so a track can be regenerated later.

Usage: python3 tools/make_music.py NAME SECONDS "PROMPT"
"""
import json
import sys
import urllib.error

from check_setup import ENV_FILE, ROOT, explain, load_env, request

MODEL_ID = "music_v2_5"


def credits_used(headers):
    raw, _ = request("https://api.elevenlabs.io/v1/user/subscription", headers)
    return json.loads(raw).get("character_count", 0)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    name, seconds, prompt = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    out = ROOT / "music" / f"{name}.mp3"
    if out.exists():
        sys.exit(f"{out.relative_to(ROOT)} already exists, pick another name")

    headers = {"xi-api-key": load_env(ENV_FILE)["ELEVENLABS_API_KEY"]}
    before = credits_used(headers)
    try:
        audio, _ = request(
            "https://api.elevenlabs.io/v1/music?output_format=mp3_44100_192",
            headers,
            {"prompt": prompt, "music_length_ms": seconds * 1000,
             "model_id": MODEL_ID, "force_instrumental": True},
            timeout=600,
        )
    except urllib.error.HTTPError as e:
        sys.exit(f"Music generation failed: {explain(e)}")

    out.parent.mkdir(exist_ok=True)
    out.write_bytes(audio)
    out.with_suffix(".txt").write_text(prompt + "\n")
    print(f"Saved {out.relative_to(ROOT)} ({len(audio) // 1024} KB)")
    print(f"Credits used: {credits_used(headers) - before:,}")


if __name__ == "__main__":
    main()
