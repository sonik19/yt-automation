#!/usr/bin/env python3
"""Checks run on every pull request. Run locally: python3 .github/scripts/check.py

Looks only at files git tracks, so `git add` new files first. Needs no keys and no network.
"""
import ast
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 1_000_000
MAX_IMAGE_BYTES = 5_000_000  # pictures for the docs, in docs/images/
THIRD_PARTY = {"PIL"}  # the engine uses the standard library and Pillow only
MEDIA = {".mp3", ".mp4", ".wav", ".mov", ".m4a", ".webm", ".mkv"}
FORBIDDEN = re.compile(r"(^|/)(\.env(\..*)?|\.youtube-token\.json|client_secret[^/]*\.json)$")
SECRETS = {
    "Google API key": r"AIza[0-9A-Za-z_-]{35}",
    "Google OAuth client secret": r"GOCSPX-[0-9A-Za-z_-]{20,}",
    "Google access token": r"ya29\.[0-9A-Za-z_-]{20,}",
    "Google refresh token": r"\b1//[0-9A-Za-z_-]{30,}",
    "ElevenLabs key": r"\bsk_[0-9a-f]{40,}",
    "Anthropic key": r"sk-ant-[0-9A-Za-z_-]{20,}",
    "GitHub token": r"\b(gh[pousr]_[0-9A-Za-z]{36}|github_pat_[0-9A-Za-z_]{40,})",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
}
errors = []


def fail(path, text):
    errors.append(f"{path}: {text}")


def check_file(rel, local_modules):
    path = ROOT / rel
    if FORBIDDEN.search(rel):
        fail(rel, "key or token files must not be committed")
    if path.suffix.lower() in MEDIA:
        fail(rel, "audio and video files don't belong in the repo")
    limit = MAX_IMAGE_BYTES if rel.startswith("docs/images/") else MAX_BYTES
    if path.stat().st_size > limit:
        fail(rel, f"larger than {limit:,} bytes")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return  # binary, e.g. an image
    for name, pattern in SECRETS.items():
        if re.search(pattern, text):
            fail(rel, f"looks like it contains a {name}")  # never print the match
    if path.suffix == ".json":
        try:
            json.loads(text)
        except ValueError as e:
            fail(rel, f"invalid JSON: {e}")
    elif path.suffix == ".sh":
        r = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True)
        if r.returncode:
            fail(rel, r.stderr.strip())
    elif path.suffix == ".py":
        try:
            tree = ast.parse(text, rel)
        except SyntaxError as e:
            fail(rel, f"line {e.lineno}: {e.msg}")
            return
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module]
            else:
                continue
            for top in {n.split(".")[0] for n in names}:
                if top not in sys.stdlib_module_names | THIRD_PARTY | local_modules:
                    fail(rel, f"line {node.lineno}: new dependency '{top}' (standard library and Pillow only)")


def check_new_channel():
    """Create a channel folder from the templates, refresh it, and ask its engine for the status."""
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "my channel"  # with a space: paths must be quoted everywhere
        init = str(ROOT / "tools" / "init_channel.py")
        for cmd in (["create", str(dest)], ["update", str(dest)]):
            run([sys.executable, init, *cmd], ROOT)
        if (dest / "tools" / "pipeline.py").exists():
            run([sys.executable, "tools/pipeline.py", "status"], dest)
        for rel in ("channel.json", "pipeline-config.json", "channel/style.md", "CLAUDE.md", ".env"):
            if not (dest / rel).exists():
                fail("tools/init_channel.py", f"create didn't make {rel}")


def run(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
    if r.returncode:
        fail(" ".join(Path(c).name for c in cmd[1:3]), (r.stderr or r.stdout).strip()[-1500:])


def main():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    files = [f for f in out.split("\0") if f and (ROOT / f).is_file()]
    py = [Path(f) for f in files if f.endswith(".py")]
    local_modules = {p.stem for p in py} | {p.parent.name for p in py}  # modules and their folders
    for f in files:
        check_file(f, local_modules)
    check_new_channel()
    for e in errors:
        print(f"FAIL {e}")
    print(f"{len(files)} files checked, {len(errors)} problem(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
