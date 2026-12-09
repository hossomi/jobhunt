"""Match the candidate's skills against a search's jobs.

Usage: match.py <resume yaml> <jobs file> --locale <locale yaml>

The resume is the canonical YAML resume; the candidate's skills are its `skills[].keywords` (all levels). The locale
file is the resume's locale file; its `skill-levels` list the levels from high to low. Skills of the lower half of the
levels (e.g. Practical in [Advanced, Proficient, Practical]) count as half a skill; a skill listed at several levels
counts at its highest. The jobs file is a JSON array of job records (url, required_skills, additional_skills). Prints a
JSON array of {"url", "match"}: match = (required skills the candidate has) / (required skills) + (additional skills
the candidate has) / (additional skills) / 5, as a rounded percentage (additional skills add at most 20). A term is
left out when its list is empty; match is null when both are. Skill names are matched ignoring case and repeated
whitespace. No network access.
"""

import argparse
import json
import sys
from pathlib import Path

JOB_FIELDS = ["url", "required_skills", "additional_skills", "match"]
ADDITIONAL_WEIGHT = 0.2
LOW_LEVEL_WEIGHT = 0.5


def key(name):
    return " ".join(str(name).split()).casefold()


def parse_yaml(path):
    import typst

    text = Path(path).read_text(encoding="utf-8")
    return json.loads(typst.eval(b"", "yaml(bytes(sys.inputs.text))", sys_inputs={"text": text}, format="json"))


def low_levels(levels):
    """The lower half of the levels (high to low): the last one of 3, the last two of 4."""
    levels = [key(level) for level in levels or []]
    return set(levels[(len(levels) + 1) // 2:])


def candidate_skills(resume, levels=()):
    """{skill key: weight}: 1, or half for skills of the lower half of the levels; the highest weight wins."""
    low = low_levels(levels)
    skills = {}
    for group in resume.get("skills") or []:
        weight = LOW_LEVEL_WEIGHT if key(group.get("level") or "") in low else 1
        for keyword in group.get("keywords") or []:
            if key(keyword):
                skills[key(keyword)] = max(weight, skills.get(key(keyword), 0))
    return skills


def share(skills, candidate):
    names = {key(s) for s in skills or [] if key(s)}
    return sum(candidate.get(name, 0) for name in names) / len(names) if names else None


def match(job, candidate):
    required = share(job.get("required_skills"), candidate)
    additional = share(job.get("additional_skills"), candidate)
    if required is None and additional is None:
        return None
    return round(100 * ((required or 0) + ADDITIONAL_WEIGHT * (additional or 0)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("resume")
    ap.add_argument("jobs_file")
    ap.add_argument("--locale", required=True, help="locale file with the skill-levels, high to low")
    args = ap.parse_args(argv)
    try:
        levels = parse_yaml(args.locale).get("skill-levels")
        if not levels:
            raise ValueError("no skill-levels found")
    except Exception as e:
        print(f"error: {args.locale}: {e}", file=sys.stderr)
        return 1
    try:
        resume = parse_yaml(args.resume)
        candidate = candidate_skills(resume, levels)
        if not candidate:
            raise ValueError("no skills[].keywords found")
    except Exception as e:
        print(f"error: {args.resume}: {e}", file=sys.stderr)
        return 1
    try:
        jobs = json.loads(Path(args.jobs_file).read_text(encoding="utf-8"))
        if not isinstance(jobs, list):
            raise ValueError("expected a JSON array of jobs")
    except (OSError, ValueError) as e:
        print(f"error: {args.jobs_file}: {e}", file=sys.stderr)
        return 1
    json.dump([{"url": j.get("url"), "match": match(j, candidate)} for j in jobs], sys.stdout, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
