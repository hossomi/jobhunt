# jobhunt - Claude Code plugin implementation plan

## Context
A Claude Code plugin that takes a candidate from a free-form profile to reviewed, matched job postings:
resumes (YAML + PDF, multiple locales), job collection from curated companies/aggregators, company summaries,
a hard-skill ranking, and a job<->candidate match score. Job-related data lives in a pluggable **store** (Markdown
tables or Notion) that is the source of truth, so user edits there drive the next runs. Built fresh (job-hunter at
`D:\Projetos\job-hunter` is only a reference), Claude Code first, following portable rules so claude.ai can be added later.

## Decisions (from interview)
| Topic            | Decision                                                                                                                                                                                      |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Stores           | Platform-neutral data model; two stores: **Markdown tables** (local files) and **Notion** (official hosted MCP, OAuth). Store holds job-related data only (companies, jobs, ranking, match %) |
| Scripts          | Python >=3.11, **stdlib only** (config in TOML via `tomllib`), run from a venv in Claude Code                                                                                                 |
| PDF              | Typst via `pip install typst`; template reads YAML resume (`yaml(bytes(sys.inputs.data))`)                                                                                                    |
| Target           | Claude Code; portable design: I/O through MCP/built-in tools, scripts are pure computation                                                                                                    |
| Candidate skills | Read from the canonical YAML resume (`skills[].keywords`) in the workspace; never stored in a store; no alias data                                                                            |
| Company details  | WebSearch + WebFetch; Firecrawl scrape only as fallback                                                                                                                                       |
| Skill names      | `resume-build`, `jobs-find` (includes company profiles), `jobs-skills`, `jobs-match` (+ `init`, `run`)                                                                                        |
| Test workspace   | `D:\Projetos\jobhunt\.workspace\` (gitignored)                                                                                                                                                |
| Test data        | The user's real data, gathered in `.workspace/` while testing each skill (gitignored, personal)                                                                                               |
| Git              | Local repo only; commit only when asked                                                                                                                                                       |

Only fully remote jobs are searched (not configurable). Defaults (changeable in `jobhunt.toml`): post age 6 months, resume locales `en`,`pt`; contact info (phone/email/url)
only from env vars (`CONTACT_*`), then `[contact]` in `jobhunt.local.toml`, then `jobhunt.toml` (read by `render.py` only), never written to a store or repo files; match % = required skills the candidate has / total required skills.

Test companies (one per access type): Zippi (Lever), Sardine (Ashby), Customer.io (Greenhouse), Bemobi (Gupy, scrape),
Sympla (inhire, custom page). Plus aggregator Himalayas (public API).

## Repo layout (`D:\Projetos\jobhunt`)
```
.claude-plugin/plugin.json            # name "jobhunt"
.claude-plugin/marketplace.json       # repo is its own marketplace
skills/<skill>/SKILL.md (+ templates/, references)
agents/job-finder.md, company-researcher.md, skill-extractor.md   # model: haiku
skills/<skill>/*.py                   # single-file stdlib scripts only where exact results matter (rank.py, match.py)
stores/STORE.md                       # data model (field tables) + store operations
stores/markdown/STORE.md              # Markdown tables store; reads and writes done by the LLM
stores/notion/STORE.md            # Notion store via the Notion MCP (mapping table + operations)
requirements.txt                      # typst
tests/  (unittest) + tests/fixtures/  # synthetic data only
.workspace/  (gitignored)             # jobhunt.toml, jobhunt.local.toml, profile.md, .venv/, resumes/, data/
README.md  CLAUDE.md  .gitignore
```
Lean approach (revised after step 1): the LLM handles environment setup, config and reads from SKILL.md instructions; no
CLI, no JSON Schemas. ATS APIs are fetched by the LLM (WebFetch/curl), not a script.

### Python virtual environments (Claude Code)
- **Dev venv**: `D:\Projetos\jobhunt\.venv` (gitignored) for unit tests and Typst during development.
- **User venv**: created by `/jobhunt:init` in the user's workspace (`<workspace>/.venv`), never in `${CLAUDE_PLUGIN_ROOT}`
  (replaced on plugin updates). Dependencies from `requirements.txt` at the plugin root.
- Skills always call the venv interpreter (`<workspace>/.venv/Scripts/python.exe` / `.venv/bin/python`); if missing, the skill creates it.
- claude.ai (later): no venv; system Python + `pip install -r requirements.txt` in the sandbox.

## Data model (platform-neutral, defined in `stores/STORE.md`)
Skills and scripts only work with these entities as JSON records; they never reference store-specific names.

| Entity        | Key              | Fields (owner: S = system, U = user)                                                                                                                                                                                                                                                                            |
| ------------- | ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Company**   | `name` (unique)  | `name` U, `website` U, `careers_page` U, `status` U (`active` / `not_interested`), `remarks` S (business, country, area, founded, reviews, sources - written by jobs-find)                                                                                                                                      |
| **Job**       | `url` (unique)   | `title` S, `url` S, `company` S (-> Company.name), `source` S, `location` S, `remote` S, `posted` S, `summary` S (short summary, not the full posting), `required_skills` S (list; alternatives all listed), `match` S, `status` U (`new` / `to_review` / `applied` / `rejected` / `not_interested`), `notes` U |
| **SkillRank** | `skill` (unique) | `skill`, `jobs`, `rank`, `rare` - all S; baseline skills excluded (flagged by skill-extractor, dropped by `rank.py`); no candidate data                                                                                                                                                                         |

- ATS type is derived from `careers_page` at runtime, not stored.
- System fields are recomputed on each run; user fields are never written by skills (except defaults on record creation).
- Skill names: the skill-extractor is given the resume's skill names and the skill names already stored, and must reuse an exact name when it is the same skill (e.g. "k8s" -> "Kubernetes").

## Stores
**Contract (`stores/STORE.md`)** - every skill uses only: init, read, upsert (by key, never overwriting user fields of
existing records), replace (skill rank only). `jobhunt.toml` `store = "markdown" | "notion"` selects the store; store settings under `[stores.<name>]`.

**Markdown tables (`stores/markdown/`)**
- One file per entity in `<workspace>/data/`: `companies.md`, `jobs.md`, `skill-ranking.md`, each a single Markdown table (header = field labels), editable in any editor.
- Reads and writes: the LLM, following `stores/markdown/STORE.md` (validates, escapes `|`, preserves user cells, extra columns, row order and surrounding text). No script.

**Notion (`stores/notion/`)**
- `STORE.md` has a table mapping each entity to a database and each field to a property type (title, select, multi-select, relation Job.company -> Companies by page ID, so renaming a company keeps its jobs).
- It also explains how to perform each operation with the Notion MCP and convert results to/from neutral records (format fixed in the Notion spike).
- init creates a new top-level private page "Job Hunt" (fallback: asks for a parent page) with Companies, Jobs and Skill ranking databases; IDs saved in `jobhunt.toml` `[stores.notion]`. Skills MUST only touch those IDs and never search, read or modify other Notion pages.

## Steps (each = implement -> unit tests -> real test -> your review before next)
Skills are tested on the Markdown store (no external setup); the Notion store gets its own step once the pipeline works.

0. **Prerequisites** - Python >=3.11 (`winget install Python.Python.3.12`, you approve/run); confirm Firecrawl tools present. Verify: `python --version`.
1. **Scaffold + Markdown store** - git init, dev venv + `requirements.txt`, plugin/marketplace manifests, `.gitignore` (`.venv/`, `.workspace/`, `.env`), README/CLAUDE.md, `stores/STORE.md` (data model + operations), `stores/markdown/upsert.py` + `STORE.md`. Verify: unit tests for upsert.py (escaping, upsert keeps user cells, invalid input writes nothing, fields in sync with STORE.md); `import typst` in venv; `claude --plugin-dir D:\Projetos\jobhunt` lists `/jobhunt:*` skills.
2. **`/jobhunt:init`** - create workspace venv, interview (store, roles, locales, hiring location, post age), write `jobhunt.toml`, run the store init, import companies seed (5 test companies). Verify: `.workspace/data/companies.md` with 5 rows; re-run is idempotent.
3. **`/jobhunt:resume-build`** - profile.md (any language) -> canonical English YAML resume in JSON Resume structure (`resumes/<slug>-en.yaml`; no fabrication; asks on gaps) -> per-locale YAML translations -> render-ready working copies in a temp dir -> `render.py` (Typst; reads contact info itself: env vars > `jobhunt.local.toml` > `jobhunt.toml`; reports page count) -> PDFs (`templates/basic.typ` + `locales/<locale>.yaml`, user overrides in workspace `templates/` and `locales/`). Verify: en/pt PDFs from your real profile, <=2 pages, ATS-friendly single column; review gate.
4. **`/jobhunt:jobs-find`** - read active companies; per source: ATS APIs (Lever/Ashby/Greenhouse, fetched directly), Gupy/custom via WebFetch->Firecrawl scrape (`onlyMainContent`, JSON extraction), Himalayas API; filters; dedupe vs stored jobs; `skill-extractor` (Haiku) batches write `required_skills` + `summary`; upsert jobs. Phases: (1) normalize companies - fill missing `website`/`careers_url` (system fields) by web search, before searching; (2) search jobs; for aggregator jobs, follow the posting (apply link, redirects) to the original ATS or company page and use that as the job `url` (aggregator link only as fallback), so it dedupes against the same job found via the company's careers page, and a company created from it gets that board as `careers_url`; (3) profile companies - per company with new jobs and no `remarks` (incl. companies created from aggregator jobs), WebSearch+WebFetch in the `company-researcher` agent (Haiku), write `remarks`; option to refresh existing profiles; a failed profile does not fail the search (reported, retried next run). Verify: jobs from all companies + aggregators; re-run adds no duplicates; aggregator jobs link to the original posting when one exists; status/notes survive re-run; companies with only a name get website/careers URL; companies with new jobs get remarks with sources; unknown facts stated as unknown, never guessed; credits reported.
5. **Merged into step 4** (company profiles, formerly `sources-profile`).
6. **`/jobhunt:jobs-skills`** - read jobs excluding not-interested jobs/companies -> `rank.py` -> replace skill ranking. Verify: unit tests on fixtures; test that `rank.py` fields match `stores/STORE.md`; marking a company not interested changes counts on re-run.
7. **`/jobhunt:jobs-match`** - candidate skills from the canonical YAML resume (parsed with `typst.eval`, no YAML dependency) + stored jobs -> `match.py` -> `match` (only candidate-related value written). Verify: unit tests (100%, 0%, case/whitespace-insensitive names); test that `match.py` fields match `stores/STORE.md`; rebuilding the resume with a new skill raises affected matches.
8. **`/jobhunt:run`** - orchestrator: runs the steps in order with a review gate after each; jobs-find is incremental (skips stored URLs and profiled companies), jobs-skills and jobs-match always recompute. Verify: end-to-end on Markdown store; editing a row (e.g. a company to not interested) is reflected in ranking after re-run.
9. **Notion store** - add Notion MCP (`claude mcp add --transport http notion https://mcp.notion.com/mcp`, you do OAuth); spike: inspect MCP tool outputs, confirm top-level page creation and access scope; write `STORE.md`. MCP only (no REST fallback). Verify: `init` with `store = "notion"` creates "Job Hunt" + 3 DBs; `run` end-to-end gives the same results as Markdown; Notion edits picked up on re-run.
10. **Packaging** - `/plugin marketplace add D:\Projetos\jobhunt` + `/plugin install jobhunt@jobhunt` in a fresh folder; exclude `tests/` from the published plugin (method to be determined); README usage/customization docs. Verify: fresh install -> `/jobhunt:init` works with both stores; installed plugin has no `tests/`.

## Progress
Update this section at the end of every step.

- **Step 0 - done.** Python 3.12.10 installed per-user via winget (`%LOCALAPPDATA%\Programs\Python\Python312\python.exe`; a new terminal may still resolve `python` to the Microsoft Store stub).
- **Step 1 - done.** Lean approach adopted: data model in `stores/STORE.md`, Markdown writes via `stores/markdown/upsert.py`, 9 unit tests passing, dev venv with `typst==0.15.2`. Not verified: plugin loading in Claude Code (`claude` CLI not on PATH); to check in step 10. Nothing committed.
  - Revised after step 1: `upsert.py` and its tests removed; the LLM manages the Markdown files directly. User edits surviving writes is now verified in the real tests of steps 2, 4 and 8.
- **Step 2 - done.** `skills/init/SKILL.md`: workspace = current directory (unless the user names another); venv; interview -> `jobhunt.toml` (`store`, `[search]` roles/hiring_locations/max_post_age, `[resume]` locales, `[stores.markdown]` data_dir, from `skills/init/templates/jobhunt.toml`); store init; company import from any file/pasted list (descriptions dropped, `remarks` never seeded, user confirms). Real test in `.workspace/`: venv + typst ok, `jobhunt.toml`, 3 store files, `companies.md` with 5 rows; re-run idempotent (no writes). No scripts, so no unit tests. Nothing committed.
  - Revised after step 2: job source endpoints live only in `jobhunt.toml` (no API doc in the plugin): `[sources.aggregators]` (Gupy, LinkedIn, Himalayas search) and `[sources.ats]` (16 ATS, imported from job-hunter `find-jobs/apis.md`), URL templates with placeholders. jobs-find (step 4) reads them from there.
  - For step 4 (user request): jobs-find fills a company's missing `careers_url`/`website` when the user gave only a name. Both are system fields in `stores/STORE.md`.
  - Revised after step 2: `sources-profile` merged into `jobs-find` (step 4); step 5 dropped.
- **Step 3 - done.** `skills/resume-build/`: `SKILL.md`, `rules.md` (content rules, YAML resume, working copy), `render.py` (overrides: env `RESUME__<PATH>` > `[resume.<path>]` in `jobhunt.local.toml` > `jobhunt.toml`; template config from `TEMPLATE__` > `[template]`; reports `{"pdf", "pages"}`), `templates/basic.typ` + `templates/preview/` (sample inputs, Tinymist preview via `.vscode/settings.json`), `locales/en.yaml`, `pt.yaml` (`code`, `name`, strings, skill and language levels). Shipped templates and locales are copied to `<workspace>/` if missing and only the copies are used. init now also creates `jobhunt.local.toml`. 12 unit tests passing. Real test in `.workspace/`: `resumes/marcelo-hossomi-en.yaml`, `-pt.yaml` and `Marcelo Hossomi (English|Português).pdf`, 2 pages each, approved. Nothing committed.
  - Open: `rules.md` says to append years to skills with a 5+ year track record, but in the real test the user chose to append them only to Java and Spring Boot; old `.workspace/resumes/resume-en.yaml` and `resume.pdf` not deleted; `render.py --check` passes missing files; `en.yaml` certificates heading is singular ("Certification").
- **Next: step 4 (`/jobhunt:jobs-find`)** - only when the user says to start.

## Verification (overall)
- `.venv\Scripts\python -m unittest discover -s tests` after every step (scripts are pure functions over fixtures).
- Each step's real test above, run in `.workspace/` and KEPT afterwards (never deleted or cleaned up) so the user can check it, with the user reviewing the data files/Notion and PDFs before moving on. No throwaway temp workspaces for real tests.
- No personal data in tracked files: `git status` / grep for profile name and contact info before any commit.
