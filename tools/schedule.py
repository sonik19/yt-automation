#!/usr/bin/env python3
"""Install, remove or show the four scheduled jobs that run this channel folder unattended.

  run      every day      pipeline.py run               (makes, uploads and schedules the next video)
  catchup  every day      pipeline.py run --resume-only (finishes failed or waiting videos)
  audit    every day      pipeline.py audit             (does nothing unless this month's audit is missing)
  cleanup  monthly        cleanup.py                    (deletes old published media over the size limit)

macOS: launchd agents in ~/Library/LaunchAgents (com.<slug>.<job>), logs in ~/Library/Logs/<slug>-<job>.log;
times are the Mac's local time. A run missed while the Mac slept happens on wake.
Linux: systemd user timers in ~/.config/systemd/user (<slug>-<job>.timer), with the channel's time zone,
and linger on so they run with nobody logged in; logs via journalctl --user -u <slug>-<job>.

Times come from pipeline-config.json "jobs" (defaults below); the slug from channel.json.

Usage: python3 tools/schedule.py install|remove|status [--dry-run]
"""
import json
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from channel import NAME, ROOT, SLUG  # noqa: E402

JOBS = {
    "pipeline": ("tools/pipeline.py run", "run"),
    "catchup": ("tools/pipeline.py run --resume-only", "catchup"),
    "audit": ("tools/pipeline.py audit", "audit"),
    "cleanup": ("tools/cleanup.py", "cleanup"),
}
DEFAULT_TIMES = {"run": "01:00", "catchup": "10:00", "audit": "11:00", "cleanup": "03:00", "cleanup_day": 1}


def settings():
    cfg_file = ROOT / "pipeline-config.json"
    cfg = json.loads(cfg_file.read_text()) if cfg_file.exists() else {}
    return {**DEFAULT_TIMES, **cfg.get("jobs", {})}, cfg.get("timezone", "UTC")


def hm(text):
    h, m = text.split(":")
    return int(h), int(m)


def python():
    return shutil.which("python3") or sys.executable


# ---------------------------------------------------------------- macOS

def mac_agents():
    times, _ = settings()
    agents = Path.home() / "Library" / "LaunchAgents"
    logs = Path.home() / "Library" / "Logs"
    path_env = ":".join(dict.fromkeys([str(Path(python()).parent), str(Path.home() / ".local/bin"),
                                       "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]))
    out = {}
    for job, (cmd, key) in JOBS.items():
        label = f"com.{SLUG}.{job}"
        q = str(ROOT).replace("'", "'\\''")
        missing = (f"osascript -e 'display notification \"The channel folder is not there (disk not connected?), "
                   f"so the {job} run was skipped.\" with title \"{NAME}\"'")
        caffeinate = "/usr/bin/caffeinate -i " if job != "cleanup" else ""
        shell = (f"ROOT='{q}'; if [ ! -d \"$ROOT/tools\" ]; then {missing}; exit 0; fi; "
                 f"cd \"$ROOT\" && exec {caffeinate}{python()} {cmd}")
        h, m = hm(times[key])
        when = {"Hour": h, "Minute": m}
        if job == "cleanup":
            when["Day"] = int(times["cleanup_day"])
        log = str(logs / f"{SLUG}-{job}.log")
        out[agents / f"{label}.plist"] = (label, plistlib.dumps({
            "Label": label, "ProgramArguments": ["/bin/zsh", "-c", shell],
            "EnvironmentVariables": {"PATH": path_env}, "StartCalendarInterval": when,
            "StandardOutPath": log, "StandardErrorPath": log}))
    return out


def mac(action, dry):
    uid = os.getuid()
    for path, (label, data) in mac_agents().items():
        if action == "status":
            r = subprocess.run(["launchctl", "print", f"gui/{uid}/{label}"], capture_output=True, text=True)
            print(f"  {label:<36} {'loaded' if r.returncode == 0 else 'not loaded'}  ({path})")
            continue
        if dry:
            print(f"  would {action} {label}" + (f":\n{data.decode()}" if action == "install" else ""))
            continue
        subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
        if action == "remove":
            path.unlink(missing_ok=True)
            print(f"  removed {label}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        r = subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(path)], capture_output=True, text=True)
        print(f"  installed {label}" + ("" if r.returncode == 0 else f" (launchctl: {r.stderr.strip()})"))


# ---------------------------------------------------------------- Linux (systemd user timers)

def linux_units():
    times, tz = settings()
    out = {}
    for job, (cmd, key) in JOBS.items():
        unit = f"{SLUG}-{job}"
        day = f"*-*-{int(times['cleanup_day']):02d}" if job == "cleanup" else "*-*-*"
        calendar = f"{day} {times[key]}:00 {tz}"
        out[f"{unit}.service"] = f"""[Unit]
Description={NAME}: {job}
After=network-online.target
Wants=network-online.target
ConditionPathExists={ROOT}/tools

[Service]
Type=oneshot
WorkingDirectory={ROOT}
Environment=PATH={Path.home()}/.local/bin:/usr/local/bin:/usr/bin:/bin
Environment=PYTHONUNBUFFERED=1
ExecStart={python()} {cmd}
TimeoutStartSec=12h
Nice=5
"""
        out[f"{unit}.timer"] = f"""[Unit]
Description={NAME}: {job} ({calendar})

[Timer]
OnCalendar={calendar}
Persistent=true

[Install]
WantedBy=timers.target
"""
    return out


def linux(action, dry):
    d = Path.home() / ".config" / "systemd" / "user"
    units = linux_units()
    timers = [u for u in units if u.endswith(".timer")]
    if action == "status":
        subprocess.run(["systemctl", "--user", "list-timers", f"{SLUG}-*", "--no-pager"])
        return
    if dry:
        for name, text in units.items():
            print(f"--- {d / name}\n{text}")
        return
    if action == "remove":
        subprocess.run(["systemctl", "--user", "disable", "--now", *timers], capture_output=True)
        for name in units:
            (d / name).unlink(missing_ok=True)
        subprocess.run(["systemctl", "--user", "daemon-reload"])
        print(f"  removed {', '.join(timers)}")
        return
    d.mkdir(parents=True, exist_ok=True)
    for name, text in units.items():
        (d / name).write_text(text)
    # keep user timers running while nobody is logged in (asks for sudo if needed)
    linger = subprocess.run(["loginctl", "show-user", os.environ.get("USER", ""), "-p", "Linger"],
                            capture_output=True, text=True).stdout.strip()
    if linger != "Linger=yes":
        subprocess.run(["sudo", "loginctl", "enable-linger", os.environ.get("USER", "")])
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", *timers], check=True)
    subprocess.run(["systemctl", "--user", "list-timers", f"{SLUG}-*", "--no-pager"])


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    action = args[0] if args else "status"
    if action not in ("install", "remove", "status"):
        sys.exit(__doc__)
    dry = "--dry-run" in sys.argv
    print(f"{NAME} ({ROOT}): {action}")
    if sys.platform == "darwin":
        mac(action, dry)
    elif sys.platform.startswith("linux"):
        linux(action, dry)
    else:
        sys.exit("Only macOS (launchd) and Linux (systemd) are supported.")


if __name__ == "__main__":
    main()
