# Store contract

A store holds the job-related data of a workspace: companies, jobs and the skill ranking. It is the source of truth: skills always read the current records before computing, so user edits made in the store are picked up on the next run. Candidate data (profile, resumes, candidate skills) is never written to a store, except the per-job `match`.

The store is selected by `store` in `<workspace>/jobhunt.toml`:

| Store      | Docs                                    |
| ---------- | --------------------------------------- |
| `markdown` | [markdown/STORE.md](markdown/STORE.md)  |
| `notion`   | `notion/STORE.md` (not implemented yet) |

## Data model

Records are JSON objects using the field names below. Owner `system` fields are written by skills; owner `user` fields belong to the user and are never overwritten by skills (they only get their default when a record is created). Empty values (`null`, `""`, `[]`) mean "no value".

### Company

Key: `name` (unique, matched ignoring case and repeated whitespace).

| Field         | Label       | Type    | Owner  | Values / default | Description                                                                          |
| ------------- | ----------- | ------- | ------ | ---------------- | ------------------------------------------------------------------------------------ |
| `name`        | Name        | text    | user   |                  | Company name.                                                                        |
| `website`     | Website     | text    | system |                  | Company website URL.                                                                 |
| `careers_url` | Careers URL | text    | system |                  | Careers page or ATS job board URL.                                                   |
| `active`      | Active      | boolean | user   | Default: `true`  | Whether the company is searched and counted.                                         |
| `remarks`     | Remarks     | text    | system |                  | Business, country, area, founding date, employee reviews and other relevant remarks. |

### Job

Key: `url` (unique).

| Field               | Label             | Type    | Owner  | Values / default                                           | Description                                                                                                                    |
| ------------------- | ----------------- | ------- | ------ | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `title`             | Title             | text    | system |                                                            | Job title as posted.                                                                                                           |
| `url`               | URL               | text    | system |                                                            | Posting URL.                                                                                                                   |
| `company`           | Company           | text    | system |                                                            | Company `name`.                                                                                                                |
| `location`          | Location          | text    | system |                                                            | Location or hiring region as posted.                                                                                           |
| `remote`            | Remote            | boolean | system |                                                            | Fully remote.                                                                                                                  |
| `posted`            | Posted            | date    | system |                                                            | Posting date, if announced.                                                                                                    |
| `summary`           | Summary           | text    | system |                                                            | Job summary (1-2 short sentences).                                                                                             |
| `required_skills`   | Required skills   | list    | system |                                                            | Required hard skills (includes all alternatives).                                                                              |
| `additional_skills` | Additional skills | list    | system |                                                            | Additional "nice-to-have" skills.                                                                                              |
| `match`             | Match %           | integer | system | >= 0. Can be > 100 if the candidate has additional skills. | (Required skills the candidate has) / (required skills) + (additional skills the candidate has) / (additional skills)          |
| `status`            | Status            | choice  | user   | `new` (default), `applied`, `completed`, `ignored`         | Review status. `completed` means the process ended, most likely in rejection. `ignored` means the candidate is not interested. |
| `updated`           | Updated           | date    | user   |                                                            | Last update (recruiter replied, interview done, etc).                                                                          |
| `notes`             | Notes             | text    | user   |                                                            | Candidate notes.                                                                                                               |

### Skill rank

Key: `skill` (unique). No user fields, so it is always rewritten as a whole. Baseline skills (expected of any professional in the field, e.g. Git) are excluded.

| Field   | Label  | Type    | Owner  | Values / default | Description                        |
| ------- | ------ | ------- | ------ | ---------------- | ---------------------------------- |
| `skill` | Skill  | text    | system |                  | Skill name.                        |
| `rank`  | Rank   | integer | system | >= 1             | 1 = required by most jobs.         |
| `jobs`  | Jobs % | integer | system | 0-100            | Share of jobs requiring the skill. |
| `rare`  | Rare   | boolean | system |                  | Rare but valuable skill.           |

## Operations

| Operation | Behavior                                                                                                                                                                   |
| --------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| init      | Create the entity containers (tables, databases) if missing. Idempotent.                                                                                                   |
| read      | Read all records of an entity.                                                                                                                                             |
| upsert    | Create records whose key is new (with defaults). For existing records, write only the system fields present in the input (`null` clears one); never overwrite user fields. |
| replace   | Replace all records of an entity without user fields (skill rank).                                                                                                         |

Each store document says how to perform these operations.
