# jobhunt - Claude Code plugin implementation plan

## Context
A Claude Code plugin that takes a candidate from a free-form profile to reviewed, matched job postings:
resumes (JSON + PDF, multiple languages), job collection from curated companies/aggregators, company summaries,
a hard-skill ranking, and a job<->candidate match score. Job-related data lives in a pluggable **store** (Markdown
tables or Notion) that is the source of truth, so user edits there drive the next runs. Built fresh (job-hunter at
`D:\Projetos\job-hunter` is only a reference), Claude Code first, following portable rules so claude.ai can be added later.

## Decisions (from interview)
| Topic            | Decision                                                                                                                                                                                      |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Stores           | Platform-neutral data model; two stores: **Markdown tables** (local files) and **Notion** (official hosted MCP, OAuth). Store holds job-related data only (companies, jobs, ranking, match %) |
| Scripts          | Python >=3.11, **stdlib only** (config in TOML via `tomllib`), run from a venv in Claude Code                                                                                                 |
| PDF              | Typst via `pip install typst`; template reads resume JSON (`json(sys.inputs.data)`)                                                                                                           |
| Target           | Claude Code; portable design: I/O through MCP/built-in tools, scripts are pure computation                                                                                                    |
| Candidate skills | Read from the canonical resume JSON (`skills[].keywords`) in the workspace; never stored in a store; no alias data                                                                            |
| Company details  | WebSearch + WebFetch; Firecrawl scrape only as fallback                                                                                                                                       |
| Skill names      | `resume-build`, `jobs-find`, `sources-profile`, `jobs-skills`, `jobs-match` (+ `init`, `run`)                                                                                                 |
| Test workspace   | `D:\Projetos\jobhunt\.workspace\` (gitignored)                                                                                                                                                |
| Test data        | The user's real profile + 5 companies from `D:\Projetos\job-hunter\jobs\companies.md`; exact paths in `.workspace/TEST-DATA.md` (gitignored, personal)                                        |
| Git              | Local repo only; commit only when asked                                                                                                                                                       |

Defaults (changeable in `jobhunt.toml`): remote-only, post age 6 months, languages `en`,`pt`; contact info (phone/email/url)
only from env/`.env`, never written to a store or repo files; match % = required skills the candidate has / total required skills.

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
.workspace/  (gitignored)             # jobhunt.toml, profile.md, .env, .venv/, resumes/, data/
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
| **Company**   | `name` (unique)  | `name` U, `website` U, `careers_page` U, `status` U (`active` / `not_interested`), `remarks` S (business, country, area, founded, reviews, sources - written by sources-profile)                                                                                                                                |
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
2. **`/jobhunt:init`** - create workspace venv, interview (store, roles, languages, hiring location, post age), write `jobhunt.toml`, run the store init, import companies seed (5 test companies). Verify: `.workspace/data/companies.md` with 5 rows; re-run is idempotent.
3. **`/jobhunt:resume-build`** - profile.md (any language) -> canonical JSON Resume (no fabrication; asks on gaps) -> per-language JSON -> Typst PDFs (`templates/resume.typ` + `strings/<lang>.json`, user override in workspace `templates/`). Verify: en/pt PDFs from your real profile, <=2 pages, ATS-friendly single column; review gate.
4. **`/jobhunt:jobs-find`** - read active companies; per source: ATS APIs (Lever/Ashby/Greenhouse, fetched directly), Gupy/custom via WebFetch->Firecrawl scrape (`onlyMainContent`, JSON extraction), Himalayas API; filters; dedupe vs stored jobs; `skill-extractor` (Haiku) batches write `required_skills` + `summary`; upsert jobs. Verify: jobs from all 5 companies + Himalayas; re-run adds no duplicates; status/notes survive re-run; credits reported.
5. **`/jobhunt:sources-profile`** - per company WebSearch+WebFetch (`company-researcher` agent), write `remarks`; skip companies with remarks unless asked to refresh. Verify: 5 companies with remarks and sources; unknown facts stated as unknown, never guessed.
6. **`/jobhunt:jobs-skills`** - read jobs excluding not-interested jobs/companies -> `rank.py` -> replace skill ranking. Verify: unit tests on fixtures; test that `rank.py` fields match `stores/STORE.md`; marking a company not interested changes counts on re-run.
7. **`/jobhunt:jobs-match`** - candidate skills from the canonical resume JSON + stored jobs -> `match.py` -> `match` (only candidate-related value written). Verify: unit tests (100%, 0%, case/whitespace-insensitive names); test that `match.py` fields match `stores/STORE.md`; rebuilding the resume with a new skill raises affected matches.
8. **`/jobhunt:run`** - orchestrator: runs the steps in order with a review gate after each; jobs-find and sources-profile are incremental (skip stored URLs / profiled companies), jobs-skills and jobs-match always recompute. Verify: end-to-end on Markdown store; editing a row (e.g. a company to not interested) is reflected in ranking after re-run.
9. **Notion store** - add Notion MCP (`claude mcp add --transport http notion https://mcp.notion.com/mcp`, you do OAuth); spike: inspect MCP tool outputs, confirm top-level page creation and access scope; write `STORE.md`. MCP only (no REST fallback). Verify: `init` with `store = "notion"` creates "Job Hunt" + 3 DBs; `run` end-to-end gives the same results as Markdown; Notion edits picked up on re-run.
10. **Packaging** - `/plugin marketplace add D:\Projetos\jobhunt` + `/plugin install jobhunt@jobhunt` in a fresh folder; exclude `tests/` from the published plugin (method to be determined); README usage/customization docs. Verify: fresh install -> `/jobhunt:init` works with both stores; installed plugin has no `tests/`.

## Progress
Update this section at the end of every step.

- **Step 0 - done.** Python 3.12.10 installed per-user via winget (`%LOCALAPPDATA%\Programs\Python\Python312\python.exe`; a new terminal may still resolve `python` to the Microsoft Store stub).
- **Step 1 - done.** Lean approach adopted: data model in `stores/STORE.md`, Markdown writes via `stores/markdown/upsert.py`, 9 unit tests passing, dev venv with `typst==0.15.2`. Not verified: plugin loading in Claude Code (`claude` CLI not on PATH); to check in step 10. Nothing committed.
  - Revised after step 1: `upsert.py` and its tests removed; the LLM manages the Markdown files directly. User edits surviving writes is now verified in the real tests of steps 2, 4 and 8.
- **Next: step 2 (`/jobhunt:init`)** - only when the user says to start.

## Verification (overall)
- `.venv\Scripts\python -m unittest discover -s tests` after every step (scripts are pure functions over fixtures).
- Each step's real test above, run in `.workspace/` and KEPT afterwards (never deleted or cleaned up) so the user can check it, with the user reviewing the data files/Notion and PDFs before moving on. No throwaway temp workspaces for real tests.
- No personal data in tracked files: `git status` / grep for profile name and contact info before any commit.
