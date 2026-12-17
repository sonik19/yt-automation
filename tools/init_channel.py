#!/usr/bin/env python3
"""Create a channel folder, or refresh the engine in one.

  init_channel.py create DEST      make DEST with the engine (tools/), the folder layout and the templates
                                   (channel.json, pipeline-config.json, .env, channel/style.md, CLAUDE.md)
  init_channel.py update DEST      copy this engine's tools/ over DEST/tools/ (after a plugin update);
                                   channel files, keys and videos are never touched
  init_channel.py check DEST       say what's missing in DEST (keys filled or empty, music, font, logo, skills)

The engine is copied, not linked: scheduled jobs then keep working when the plugin updates or moves,
and each channel can stay on the engine version it was tested with until `update`.
Existing files are never overwritten by `create`. Keys are reported as filled or empty, never shown.
"""
import filecmp
import json
import os
import shutil
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
ENGINE = PLUGIN / "tools"
TEMPLATES = PLUGIN / "templates"
FOLDERS = ["scripts", "research", "music", "videos/thumbnails", "videos/shorts", "build", "brandkit/fonts",
           "channel", "logs", "audits", "analytics"]
SKIP_NAMES = {".DS_Store", "brand_assets.py", "VERSION"}  # brand_assets.py is one channel's own logo script
YT_SKILLS = ["yt-script", "yt-shorts", "yt-package", "yt-seo", "yt-chapters", "yt-viral", "yt-audit"]


def copy_engine(dest):
    target = dest / "tools"
    if target.resolve() == ENGINE.resolve():
        print("  engine: this folder is the engine's own checkout; nothing to copy")
        return
    changed = []
    for src in ENGINE.rglob("*"):
        rel = src.relative_to(ENGINE)
        if src.is_dir() or src.name in SKIP_NAMES or src.suffix == ".pyc" or "__pycache__" in rel.parts:
            continue
        out = target / rel
        if not out.exists() or not filecmp.cmp(src, out, shallow=False):
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, out)
            changed.append(str(rel))
    version = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text()).get("version", "?")
    (target / "VERSION").write_text(version + "\n")
    print(f"  engine {version}: {len(changed)} file(s) copied" + (f" ({', '.join(changed[:8])}"
                                                                  f"{' ...' if len(changed) > 8 else ''})" if changed else ""))


def write_new(path, text, mode=None):
    if path.exists():
        print(f"  kept     {path.name} (already there)")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if mode:
        os.chmod(path, mode)
    print(f"  created  {path.name}")


def create(dest):
    dest.mkdir(parents=True, exist_ok=True)
    for f in FOLDERS:
        (dest / f).mkdir(parents=True, exist_ok=True)
    copy_engine(dest)
    write_new(dest / "channel.json", (TEMPLATES / "channel.json").read_text())
    write_new(dest / "pipeline-config.json", (TEMPLATES / "pipeline-config.json").read_text())
    write_new(dest / ".env", (TEMPLATES / "env.template").read_text(), 0o600)
    write_new(dest / ".gitignore", (TEMPLATES / "gitignore").read_text())
    write_new(dest / "channel" / "style.md", (TEMPLATES / "channel" / "style.md").read_text())
    write_new(dest / "channel" / "pronunciation.json", json.dumps(
        {"#1": 'Add "written as in the script": "said by the voice" pairs for words the voice gets wrong; '
               'they are applied in order'}, indent=1) + "\n")
    write_new(dest / "CLAUDE.md", (TEMPLATES / "CLAUDE.md").read_text())
    print(f"\nChannel folder ready: {dest}\nNext: fill in channel.json and channel/style.md, and the keys in .env.")


def check(dest):
    def line(ok, text):
        print(f"  {'ok     ' if ok else 'MISSING'} {text}")
        return ok
    ok = True
    ok &= line((dest / "tools" / "pipeline.py").exists(), "engine (tools/)")
    ch = json.loads((dest / "channel.json").read_text()) if (dest / "channel.json").exists() else None
    ok &= line(ch is not None, "channel.json")
    if ch:
        line(ch.get("name") not in (None, "", "My Channel"), f"channel name ({ch.get('name')})")
        line(bool(ch.get("niche")), "niche")
        ttf = dest / ch.get("fonts", {}).get("headline", {}).get("ttf", "")
        ok &= line(ttf.is_file(), f"headline font file ({ttf.relative_to(dest) if ttf.is_relative_to(dest) else ttf})")
        line((dest / ch.get("logo", "")).is_file(), f"logo ({ch.get('logo')}), used on the end card")
    style = dest / "channel" / "style.md"
    line(style.exists() and "{NICHE}" not in style.read_text(), "channel/style.md filled in")
    env = {}
    if (dest / ".env").exists():
        for raw in (dest / ".env").read_text().splitlines():
            if "=" in raw and not raw.lstrip().startswith("#"):
                k, v = raw.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    for key, need in [("ELEVENLABS_API_KEY", True), ("ELEVENLABS_VOICE_ID", True), ("PIXABAY_API_KEY", True),
                      ("YOUTUBE_CLIENT_ID", True), ("YOUTUBE_CLIENT_SECRET", True), ("YOUTUBE_API_KEY", False), ("NTFY_TOPIC", False), ("CLAUDE_CODE_OAUTH_TOKEN", False)]:
        filled = bool(env.get(key))
        if need:
            ok &= line(filled, f"{key} {'filled' if filled else 'empty'}")
        else:
            print(f"  {'ok     ' if filled else 'optional'} {key} {'filled' if filled else 'empty'}")
    ok &= line((dest / ".youtube-token.json").exists(), "YouTube sign-in (.youtube-token.json; `upload.py auth`)")
    tracks = sorted(p.stem for p in (dest / "music").glob("*.mp3"))
    ok &= line(len(tracks) >= 3, f"music tracks in music/ ({', '.join(tracks) or 'none'})")
    skills = Path.home() / ".claude" / "skills"
    have = [s for s in YT_SKILLS if (skills / s / "SKILL.md").exists()]
    ok &= line(len(have) == len(YT_SKILLS), f"YouTube skills in ~/.claude/skills ({len(have)}/{len(YT_SKILLS)}: "
                                            f"missing {', '.join(set(YT_SKILLS) - set(have)) or 'none'})")
    line((Path.home() / ".claude" / "youtube" / "voice.md").exists(), "voice profile ~/.claude/youtube/voice.md")
    for tool in ("ffmpeg", "claude"):
        ok &= line(bool(shutil.which(tool)) or (tool == "claude" and (Path.home() / ".local/bin/claude").exists()), tool)
    try:
        import PIL  # noqa: F401
        line(True, "Pillow")
    except ImportError:
        ok &= line(False, "Pillow (pip install pillow)")
    free = shutil.disk_usage(dest).free / 1024 ** 3
    cfg = dest / "pipeline-config.json"
    max_gb = json.loads(cfg.read_text()).get("cleanup", {}).get("max_gb", 100) if cfg.exists() else 100
    ok &= line(free >= 15, f"disk: {free:.0f} GB free (a video needs about 2.5 GB while it's made; "
                           f"the folder may use {max_gb} GB, cleanup.max_gb)")
    print("\nAll set." if ok else "\nSome required pieces are missing (above).")
    return ok


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("create", "update", "check"):
        sys.exit(__doc__)
    dest = Path(sys.argv[2]).expanduser().resolve()
    if sys.argv[1] == "create":
        create(dest)
    elif sys.argv[1] == "update":
        if not (dest / "channel.json").exists() and not (dest / "tools").exists():
            sys.exit(f"{dest} isn't a channel folder (no channel.json).")
        copy_engine(dest)
    else:
        sys.exit(0 if check(dest) else 1)


if __name__ == "__main__":
    main()
