"""Rank the required skills of a search's jobs.

Usage: rank.py <jobs file> [--inactive <company>]...

The jobs file is a JSON array of job records (company, status, required_skills). Jobs with status `ignored`
or of an inactive company are left out. Prints a JSON object: {"jobs": <jobs counted>, "ranking": [skill rank
records: skill, rank, jobs]}. `jobs` of a skill is the percentage of counted jobs requiring it; equal percentages
share a rank (1, 1, 3). Skill names are matched ignoring case and repeated whitespace. No network access.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

JOB_FIELDS = ["company", "status", "required_skills"]
RANK_FIELDS = ["skill", "rank", "jobs"]
EXCLUDED_STATUS = "ignored"


def key(name):
    return " ".join(name.split()).casefold()


def counted(jobs, inactive):
    inactive = {key(c) for c in inactive}
    return [j for j in jobs if j.get("status") != EXCLUDED_STATUS and key(j.get("company") or "") not in inactive]


def rank(jobs):
    """Skill rank records, most required first."""
    counts = Counter()
    spellings = {}
    for job in jobs:
        seen = set()
        for name in job.get("required_skills") or []:
            name = " ".join(name.split())
            k = key(name)
            if not k:
                continue
            spellings.setdefault(k, Counter())[name] += 1
            if k not in seen:
                seen.add(k)
                counts[k] += 1
    total = len(jobs)
    # Most used spelling; ties go to the first one seen.
    names = {k: max(c, key=c.get) for k, c in spellings.items()}
    ordered = sorted(counts, key=lambda k: (-counts[k], names[k].casefold()))
    records = []
    for i, k in enumerate(ordered):
        pct = round(100 * counts[k] / total)
        r = records[-1]["rank"] if records and records[-1]["jobs"] == pct else i + 1
        records.append({"skill": names[k], "rank": r, "jobs": pct})
    return records


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("jobs_file")
    ap.add_argument("--inactive", action="append", default=[], help="Inactive company name (repeatable).")
    args = ap.parse_args(argv)
    try:
        jobs = json.loads(Path(args.jobs_file).read_text(encoding="utf-8"))
        if not isinstance(jobs, list):
            raise ValueError("expected a JSON array of jobs")
    except (OSError, ValueError) as e:
        print(f"error: {args.jobs_file}: {e}", file=sys.stderr)
        return 1
    jobs = counted(jobs, args.inactive)
    json.dump({"jobs": len(jobs), "ranking": rank(jobs)}, sys.stdout, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
