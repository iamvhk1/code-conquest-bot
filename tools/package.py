#!/usr/bin/env python3
"""Zip the bot for upload and check it against the submission rules.

    python tools/package.py              # mybot/ -> dist/mybot.zip
    python tools/package.py otherbot

Rules (rules page "Submitting your bot"): bot.cmd at the top, zip <= 1 MB, unzipped <= 2 MB,
<= 50 files, no symlinks, no '..' paths. Debug flags and caches are left out.
"""
import os
import re
import sys
import zipfile

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SKIP_DIRS = {"__pycache__", ".cq", "logs", "node_modules"}
SKIP_FILES = {".log_commands", "replay.json", "results.json"}
SKIP_EXT = {".pyc", ".pyo", ".log"}
MAX_ZIP, MAX_UNZIPPED, MAX_FILES = 1024 * 1024, 2 * 1024 * 1024, 50


def main():
    bot = os.path.join(KIT, sys.argv[1] if len(sys.argv) > 1 else "mybot")
    name = os.path.basename(bot.rstrip("/\\"))
    files = []
    for root, dirs, fnames in os.walk(bot):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for f in sorted(fnames):
            p = os.path.join(root, f)
            if f in SKIP_FILES or os.path.splitext(f)[1] in SKIP_EXT:
                continue
            if os.path.islink(p):
                sys.exit("symlinks are not allowed: " + p)
            files.append(p)

    problems = []
    if not os.path.exists(os.path.join(bot, "bot.cmd")):
        problems.append("bot.cmd missing")
    total = sum(os.path.getsize(p) for p in files)
    if len(files) > MAX_FILES:
        problems.append("%d files (max %d)" % (len(files), MAX_FILES))
    if total > MAX_UNZIPPED:
        problems.append("%.2f MB unzipped (max 2 MB)" % (total / 1048576.0))

    world_py = os.path.join(bot, "core", "world.py")
    if os.path.exists(world_py) and re.search(r"^USE_PRECOMPUTED_MINES\s*=\s*True", open(world_py).read(), re.M):
        print("NOTE: USE_PRECOMPUTED_MINES is True. Only submit that if the organisers said it's allowed.")

    os.makedirs(os.path.join(KIT, "dist"), exist_ok=True)
    out = os.path.join(KIT, "dist", name + ".zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, os.path.relpath(p, bot).replace(os.sep, "/"))     # bot.cmd at the top of the zip
    size = os.path.getsize(out)
    if size > MAX_ZIP:
        problems.append("zip is %.2f MB (max 1 MB)" % (size / 1048576.0))

    print("%s: %d files, %.0f KB unzipped, %.0f KB zipped" % (out, len(files), total / 1024.0, size / 1024.0))
    for p in files:
        print("   ", os.path.relpath(p, bot))
    if problems:
        print("NOT READY:\n  " + "\n  ".join(problems))
        return 1
    print("OK: within the submission limits. Upload it on the Submit page and choose Python.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
