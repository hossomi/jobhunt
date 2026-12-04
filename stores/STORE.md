# Store contract

A store holds the job-related data of a workspace: companies, searches, and the jobs and skill ranking of each search. It is the source of truth: skills always read the current records before computing, so user edits made in the store are picked up on the next run. Candidate data (profile, resumes, candidate skills) is never written to a store, except the per-job `match`.

The store is selected by `store` in `<root>/jobhunt.toml`:

| Store      | Docs                                    |
| ---------- | --------------------------------------- |
| `markdown` | [markdown/STORE.md](markdown/STORE.md)  |
| `notion`   | `notion/STORE.md` (not implemented yet) |

## Data model

Records are JSON objects using the field names below. Owner `system` fields are written by skills; owner `user` fields belong to the user and are never overwritten by skills (they only get their default when a record is created). The one exception is `/jobhunt:jobs-apply`, which writes a job's `status`, `updated` and `notes` as the user tells it, and may replace a job's `url` with its original posting's (same record, updated in place). Empty values (`null`, `""`, `[]`) mean "no value".

### Company

Key: `name` (unique, matched ignoring case and repeated whitespace).

| Field         | Label       | Type    | Owner  | Values / default | Description                                                                          |
| ------------- | ----------- | ------- | ------ | ---------------- | ------------------------------------------------------------------------------------ |
| `name`        | Name        | text    | user   |                  | Company name.                                                                        |
| `website`     | Website     | text    | system |                  | Company website URL.                                                                 |
| `careers_url` | Careers URL | text    | system |                  | Careers page or ATS job board URL.                                                   |
| `active`      | Active      | boolean | user   | Default: `true`  | Whether the company is searched and counted.                                         |
| `remarks`     | Remarks     | text    | system |                  | Business, country, area, founding date, employee reviews and other relevant remarks. |

### Search

Key: `name` (unique). A named search: its jobs and skill ranking are kept apart from other searches', so searches for different roles or locations never overwrite each other. Companies are shared by all searches.

| Field              | Label            | Type    | Owner  | Values / default | Description                                                                                                                                       |
| ------------------ | ---------------- | ------- | ------ | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`             | Name             | text    | system |                  | `<role>-<location 1>-<location 2>-...`, in lowercase, without accents, non-alphanumerics as `-` (e.g. `senior-software-engineer-brazil-latam`). |
| `role`             | Role             | text    | system |                  | Target job title, with seniority.                                                                                                                 |
| `hiring_locations` | Hiring locations | list    | system |                  | Countries or regions the candidate can be hired from (not the company's location).                                                                |
| `max_post_age`     | Max post age     | integer | system | >= 1. Default: 1 | Weeks. Older postings are skipped.                                                                                                                |
| `last_run`         | Last run         | date    | system |                  | Last time jobs were searched. Reruns only look for postings from this date on.                                                                    |

### Job

Key: `url` (unique within a search). Belongs to a search.

| Field               | Label             | Type    | Owner  | Values / default                                        | Description                                                                                                                                                                                   |
| ------------------- | ----------------- | ------- | ------ | ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `title`             | Title             | text    | system |                                                         | Job title as posted.                                                                                                                                                                          |
| `url`               | URL               | text    | system |                                                         | Posting URL.                                                                                                                                                                                  |
| `company`           | Company           | text    | system |                                                         | Company `name`.                                                                                                                                                                               |
| `location`          | Location          | text    | system |                                                         | Location or hiring region as posted.                                                                                                                                                          |
| `remote`            | Remote            | boolean | system |                                                         | Fully remote.                                                                                                                                                                                 |
| `posted`            | Posted            | date    | system |                                                         | Posting date, if announced.                                                                                                                                                                   |
| `summary`           | Summary           | text    | system |                                                         | Job summary (1-2 short sentences), with the salary when the posting states it.                                                                                                                |
| `required_skills`   | Required skills   | list    | system |                                                         | Required hard skills (includes all alternatives).                                                                                                                                             |
| `additional_skills` | Additional skills | list    | system |                                                         | Additional "nice-to-have" skills.                                                                                                                                                             |
| `match`             | Match %           | integer | system | 0 to 120. > 100 if the candidate has additional skills. | (Required skills the candidate has) / (required skills) + (additional skills the candidate has) / (additional skills) / 5. Skills of the lower half of the resume skill levels count as half. |
| `status`            | Status            | choice  | user   | `new` (default), `applied`, `completed`, `ignored`      | Review status. `completed` means the process ended, most likely in rejection. `ignored` means the candidate is not interested.                                                                |
| `updated`           | Updated           | date    | user   |                                                         | Last update (recruiter replied, interview done, etc).                                                                                                                                         |
| `notes`             | Notes             | text    | user   |                                                         | Candidate notes.                                                                                                                                                                              |

### Skill rank

Key: `skill` (unique within a search). Belongs to a search. No user fields, so it is always rewritten as a whole. Baseline skills (expected of any professional in the field, e.g. Git) are excluded.

| Field   | Label  | Type    | Owner  | Values / default | Description                        |
| ------- | ------ | ------- | ------ | ---------------- | ---------------------------------- |
| `skill` | Skill  | text    | system |                  | Skill name.                        |
| `rank`  | Rank   | integer | system | >= 1             | 1 = required by most jobs.         |
| `jobs`  | Jobs % | integer | system | 0-100            | Share of jobs requiring the skill. |
| `rare`  | Rare   | boolean | system |                  | Rare but valuable skill.           |

## Operations

| Operation | Behavior                                                                                                                                                                                     |
| --------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| init      | Create the entity containers (tables, databases) if missing. Idempotent. Without a search: companies and searches. With a search: its jobs and skill ranking.                                |
| read      | Read all records of an entity.                                                                                                                                                               |
| upsert    | Create records whose key is new (with defaults). For existing records, write only the system fields present in the input (`null` clears one); never overwrite user fields (except as above). |
| replace   | Replace all records of an entity without user fields (skill rank).                                                                                                                           |

Operations on jobs and skill ranks take the search name and only touch that search's records. Each store document says how to perform these operations.
