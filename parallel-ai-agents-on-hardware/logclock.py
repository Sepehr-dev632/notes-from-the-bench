#!/usr/bin/env python3
"""logclock - do the times an agent wrote in its log match the clock?

    python logclock.py worklog.md [...] [--limit 20] [--all]

Reads every committed Markdown heading that contains HH:MM (two digits, 24 h) and compares the
last time in it with the commit that added the line (git blame). Two things must both be true
before a heading is reported:

1. The time lies after the commit, up to 12 h, also across midnight.
2. "It means the day before" is no way out: 24 h earlier the file had not reached its previous
   commit yet, and the line was not in that commit. So 17:00 committed at 09:00 the next day
   passes, unless the log was also committed in between.

A line from the first commit of the file has no previous commit. It is counted as "cannot be
judged". What remains uncertain: a heading about something that happened before the previous
commit but was written later. Times are local time of the commit. Standard library + git.
MIT license.
"""
import argparse
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

TIME = re.compile(r"(?<![\d:.])([01]\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?![\d:])")


def blame(path):
    """Yield (line number, commit, local commit time, time of the file's previous commit, text)."""
    folder, name = os.path.split(os.path.abspath(path))

    def git(*args):
        r = subprocess.run(["git", "-C", folder, *args, "--", name], capture_output=True)
        if r.returncode:
            sys.exit(f"{path}: {r.stderr.decode('utf-8', 'replace').strip()}")
        return r.stdout.decode("utf-8", "replace")

    out = git("blame", "--line-porcelain", "HEAD")      # HEAD: line endings on disk do not matter
    commits = [line.split() for line in git("log", "--format=%H %ct").splitlines()]
    previous = {new[0]: int(old[1]) for new, old in zip(commits, commits[1:])}
    sha = number = when = zone = None
    for line in out.split("\n"):
        if line.startswith("\t"):
            local = timezone(timedelta(hours=int(zone[:3]), minutes=int(zone[0] + zone[3:])))
            before = datetime.fromtimestamp(previous[sha], local) if sha in previous else None
            yield number, sha[:7], datetime.fromtimestamp(when, local), before, line[1:]
        elif re.match(r"[0-9a-f]{40} \d+ \d+", line):
            sha, _, number = line.split()[:3]
            number = int(number)
        elif line.startswith("committer-time "):
            when = int(line.split()[1])
        elif line.startswith("committer-tz "):
            zone = line.split()[1]


def ahead(hour, minute, commit_time):
    """Minutes the written time lies after the commit; negative = before."""
    diff = hour * 60 + minute - commit_time.hour * 60 - commit_time.minute
    return (diff + 720) % 1440 - 720


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--limit", type=int, default=5, help="minutes ahead that are still accepted (default 5)")
    ap.add_argument("--all", action="store_true", help="print every heading with a time")
    a = ap.parse_args(argv)
    bad = 0
    for path in a.logs:
        rows, wrong, unknown = [], [], 0
        for number, sha, when, before, text in blame(path):
            found = TIME.findall(text) if text.startswith("#") else []
            if found:
                hour, minute = map(int, found[-1])
                diff = ahead(hour, minute, when)
                rows.append((diff, number, sha, when, f"{hour:02d}:{minute:02d}"))
                if diff > a.limit:
                    day_before = when + timedelta(minutes=diff - 1440)
                    if before is None:
                        unknown += 1
                    elif day_before < before - timedelta(minutes=a.limit):
                        wrong.append(rows[-1])
        bad += len(wrong)
        worst = max((r[0] for r in wrong), default=0)
        print(f"{os.path.basename(path)}: {len(rows)} headings with a time, {len(wrong)} written after "
              f"their own commit, worst {worst} min, {unknown} cannot be judged")
        for diff, number, sha, when, written in rows if a.all else wrong:
            print(f"  line {number:4d}  written {written}  committed {when:%m-%d %H:%M} {sha}  {diff:+5d} min")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
