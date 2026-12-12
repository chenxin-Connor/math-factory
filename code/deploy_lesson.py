"""Upload a finished lesson to the course server and confirm the public URL.

The connection comes from the shell environment (``~/.bashrc``): SH_SERVER_HOST,
SH_SERVER_PORT and SSH_SERVER_PRIVATE_PATH. None of them is ever printed.

    .conda-env/bin/python code/deploy_lesson.py lesson-02
    .conda-env/bin/python code/deploy_lesson.py lesson-02 --check   # URL only, no upload
"""
import argparse
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST, PORT, KEY = "SH_SERVER_HOST", "SH_SERVER_PORT", "SSH_SERVER_PRIVATE_PATH"
REMOTE = "/www/wwwroot/math-course"
PUBLIC = "https://xlab.xbotgo.cn/math-course"
NAMES = ("lesson.mp4", "lesson.srt")


def connection():
    values = {name: os.environ.get(name, "") for name in (HOST, PORT, KEY)}
    if not all(values.values()):
        # The variables are set for interactive shells only; ask one for them.
        found = subprocess.run(
            ["bash", "-ic", 'printf "%s\\n" "$' + '" "$'.join((HOST, PORT, KEY)) + '"'],
            capture_output=True, text=True)
        lines = found.stdout.strip().splitlines()[-3:]
        if len(lines) == 3:
            values = dict(zip((HOST, PORT, KEY), lines))
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise SystemExit("Missing server settings in the environment: " + ", ".join(missing))
    key = values[KEY]
    if key.startswith("~"):
        key = os.path.expanduser(key)
    if not Path(key).is_file():
        raise SystemExit(f"{KEY} does not point at a readable key file")
    return values[HOST], values[PORT], key


def remote_size(url):
    request = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(request, timeout=20) as answer:
        return int(answer.headers.get("Content-Length", 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("lesson")
    parser.add_argument("--check", action="store_true", help="only confirm the public URL")
    args = parser.parse_args()
    folder = ROOT / "newvideo" / args.lesson
    for name in NAMES:
        if not (folder / name).is_file():
            raise SystemExit(f"{folder / name} is missing: build the lesson first")
    sizes = {name: (folder / name).stat().st_size for name in NAMES}
    if not args.check:
        host, port, key = connection()
        target = f"root@{host}:{REMOTE}/{args.lesson}/"
        subprocess.run(
            ["ssh", "-i", key, "-P", port, "-o", "StrictHostKeyChecking=accept-new",
             f"root@{host}", f"mkdir -p {REMOTE}/{args.lesson}"], check=True)
        subprocess.run(
            ["scp", "-q", "-i", key, "-P", port, *(str(folder / name) for name in NAMES), target],
            check=True)
        print(f"uploaded {args.lesson}")
    for name in NAMES:
        url = f"{PUBLIC}/{args.lesson}/{name}"
        size = remote_size(url)
        state = "ok" if size == sizes[name] else f"MISMATCH (remote {size}, local {sizes[name]})"
        print(f"{url}  {size} bytes  {state}")
        if size != sizes[name]:
            sys.exit(1)


if __name__ == "__main__":
    main()
