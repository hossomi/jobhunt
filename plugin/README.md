# Job Hunt

A Claude plugin for job hunting.

**You provide:**
- Your profile with basic information, education and work experience, as detailed as you can.
- A list of job sources (companies and aggregators) to search.
- Your target role!

**Claude generates:**
- Resumes in various languages highlighting your best skills.
- A list of jobs for the target role, matched against your skills, for you to evaluate and apply.
- A ranking of the most required skills among the jobs found.
- A list of short company profiles.

The jobs, skill ranking and company profiles are kept in a **store** that you can review and edit before the next step. The supported stores are:
- Markdown (local files)
- Notion

## Skills

**Resume:**
- `resume-build`: built resumes from a free-form candidate profile.

**Jobs:**
- `jobs-find`: find jobs from curated company careers pages and aggregators, and generate short profiles of their companies.
- `jobs-skills`: rank hard skills most required by jobs.
- `jobs-match`: match jobs against the candidate's skills.
- `jobs-apply`: review new jobs one at a time.

## Requirements

- Python 3.11+ (the plugin creates a virtual environment in your workspace).
- Firecrawl (optional, for pages that need JavaScript rendering).
