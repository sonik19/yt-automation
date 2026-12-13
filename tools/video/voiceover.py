#!/usr/bin/env python3
"""Generate the narration for a script, one ElevenLabs request per segment, with character timings.

Writes build/NAME/voice/sNN.mp3 + sNN.json (alignment) and build/NAME/timeline.json with the start and
end of every beat. Segments that already exist are reused, so re-running costs nothing.

Usage: python3 tools/video/voiceover.py 01-accidental-inventions
"""
import base64
import json
import subprocess
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_setup import ENV_FILE, explain, load_env, request  # noqa: E402
from video.beats import ROOT, load, spoken  # noqa: E402

GAP_BETWEEN_SEGMENTS = 0.6  # seconds of silence between segments


def segment_text(segment):
    """Spoken text for a segment, plus where each beat starts and ends in it."""
    text, spans = "", []
    for beat in segment["beats"]:
        if text:
            text += " "
        start = len(text)
        text += spoken(beat["text"])
        spans.append((start, len(text)))
    return text, spans


def synthesize(env, text, previous_text, next_text):
    url = (f"https://api.elevenlabs.io/v1/text-to-speech/{env['ELEVENLABS_VOICE_ID']}/with-timestamps"
           f"?output_format=mp3_44100_192")
    body = {"text": text, "model_id": env.get("ELEVENLABS_MODEL_ID") or "eleven_v4",
            "previous_text": previous_text, "next_text": next_text}
    raw, _ = request(url, {"xi-api-key": env["ELEVENLABS_API_KEY"]}, body, timeout=300)
    return json.loads(raw)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    return float(out.stdout.strip())


def main():
    name = sys.argv[1]
    env = load_env(ENV_FILE)
    segments = load(name)
    out = ROOT / "build" / name / "voice"
    out.mkdir(parents=True, exist_ok=True)
    texts = [segment_text(s) for s in segments]

    timeline, t = [], 0.0
    for i, segment in enumerate(segments):
        text, spans = texts[i]
        mp3, info = out / f"{segment['id']}.mp3", out / f"{segment['id']}.json"
        if not mp3.exists():
            try:
                result = synthesize(env, text, texts[i - 1][0] if i else "",
                                    texts[i + 1][0] if i + 1 < len(texts) else "")
            except urllib.error.HTTPError as e:
                sys.exit(f"{segment['id']}: {explain(e)}")
            mp3.write_bytes(base64.b64decode(result["audio_base64"]))
            info.write_text(json.dumps({"text": text, "alignment": result["alignment"]}))
            print(f"  {segment['id']} {segment['title']}: {len(text)} chars")
        align = json.loads(info.read_text())["alignment"]
        starts, ends = align["character_start_times_seconds"], align["character_end_times_seconds"]
        length = duration(mp3)

        beats = []
        for j, (a, b) in enumerate(spans):
            # cut between beats halfway through the pause between them
            begin = 0.0 if j == 0 else (ends[spans[j - 1][1] - 1] + starts[a]) / 2
            finish = length if j == len(spans) - 1 else (ends[b - 1] + starts[spans[j + 1][0]]) / 2
            beat = segment["beats"][j]
            beats.append({"id": beat["id"], "start": round(t + begin, 3), "end": round(t + finish, 3),
                          "note": beat["note"], "text": beat["text"]})
        timeline.append({"id": segment["id"], "title": segment["title"], "start": round(t, 3),
                         "end": round(t + length, 3), "audio": str(mp3.relative_to(ROOT)), "beats": beats})
        t += length + GAP_BETWEEN_SEGMENTS

    (ROOT / "build" / name / "timeline.json").write_text(json.dumps(timeline, indent=1))
    print(f"Total narration: {int(t // 60)}:{t % 60:04.1f}")


if __name__ == "__main__":
    main()
