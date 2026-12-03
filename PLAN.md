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
| Company details  | Web search + fetch tools; a Markdown scraping tool (e.g. Firecrawl) only as fallback, never named in skills                                                                                   |
| Skill names      | `resume-build`, `jobs-find` (includes company profiles), `jobs-skills`, `jobs-match` (+ `init`, `run`)                                                                                        |
| Searches         | One role + hiring locations + post age (weeks) per Search record, named `<role>-<locations>`; own jobs and skill ranking; shared companies; reruns only since last run                        |
| Test workspace   | `D:\Projetos\jobhunt\.workspace\` (gitignored)                                                                                                                                                |
| Test data        | The user's real data, gathered in `.workspace/` while testing each skill (gitignored, personal)                                                                                               |
| Git              | Local repo only; commit only when asked                                                                                                                                                       |

Only fully remote jobs are searched (not configurable). Defaults (changeable in `jobhunt.toml`): post age 1 week (per search), resume locales `en`,`pt`; resume property overrides (e.g. contact info)
from env vars (`RESUME__<PATH>`), then `[resume.<path>]` in `jobhunt.local.toml`, then `jobhunt.toml` (read by `render.py` only), never written to a store or repo files; match % = required skills the candidate has / total required skills.

Test companies (one per access type): Zippi (Lever), Sardine (Ashby), Customer.io (Greenhouse), Bemobi (Gupy, scrape),
Sympla (inhire, custom page). Plus aggregator Himalayas (public API).

## Repo layout (`D:\Projetos\jobhunt`)
```
.claude-plugin/plugin.json            # name "jobhunt"
.claude-plugin/marketplace.json       # repo is its own marketplace
skills/<skill>/SKILL.md (+ templates/, references)
agents/job-scraper.md, company-researcher.md, skill-extractor.md   # model: haiku; job-scraper only for pages without API
skills/<skill>/*.py                   # single-file stdlib scripts only where exact results matter (parse.py, rank.py, match.py)
stores/STORE.md                       # data model (field tables) + store operations
stores/markdown/STORE.md              # Markdown tables store; reads and writes done by the LLM
stores/notion/STORE.md            # Notion store via the Notion MCP (mapping table + operations)
requirements.txt                      # typst
tests/  (unittest) + tests/fixtures/  # synthetic data only
.workspace/  (gitignored)             # jobhunt.toml, jobhunt.local.toml, profile.md, .venv/, resumes/, data/
README.md  CLAUDE.md  .gitignore
```
Lean approach (revised after step 1): the LLM handles environment setup, config and reads from SKILL.md instructions; no
CLI, no JSON Schemas. ATS and aggregator APIs are fetched by the LLM (curl to a temp file); `parse.py` (no network) turns the saved responses into job records.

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
| **Search**    | `name` (unique)  | `name`, `role`, `hiring_locations`, `max_post_age`, `last_run` - all S (written from the jobs-find arguments)                                                                                                                                                                                                   |
| **Company**   | `name` (unique)  | `name` U, `website` U, `careers_page` U, `status` U (`active` / `not_interested`), `remarks` S (business, country, area, founded, reviews, sources - written by jobs-find)                                                                                                                                      |
| **Job**       | `url` (unique)   | `title` S, `url` S, `company` S (-> Company.name), `source` S, `location` S, `remote` S, `posted` S, `summary` S (short summary, not the full posting), `required_skills` S (list; alternatives all listed), `match` S, `status` U (`new` / `to_review` / `applied` / `rejected` / `not_interested`), `notes` U |
| **SkillRank** | `skill` (unique) | `skill`, `jobs`, `rank`, `rare` - all S; baseline skills left out by skill-extractor; no candidate data                                                                                                                                                                                                         |

- Job and SkillRank records belong to a search (keys unique within it).
- ATS type is derived from `careers_page` at runtime, not stored.
- System fields are recomputed on each run; user fields are never written by skills (except defaults on record creation).
- Skill names: the skill-extractor is given the resume's skill names and the skill names already stored, and must reuse an exact name when it is the same skill (e.g. "k8s" -> "Kubernetes").

## Stores
**Contract (`stores/STORE.md`)** - every skill uses only: init, read, upsert (by key, never overwriting user fields of
existing records), replace (skill rank only). `jobhunt.toml` `store = "markdown" | "notion"` selects the store; store settings under `[stores.<name>]`.

**Markdown tables (`stores/markdown/`)**
- One file per entity in `<workspace>/data/`: `companies.md`, `searches.md`, `<search>/jobs.md`, `<search>/skill-ranking.md`, each a single Markdown table (header = field labels), editable in any editor.
- Reads and writes: the LLM, following `stores/markdown/STORE.md` (validates, escapes `|`, preserves user cells, extra columns, row order and surrounding text). No script.

**Notion (`stores/notion/`)**
- `STORE.md` has a table mapping each entity to a database and each field to a property type (title, select, multi-select, relation Job.company -> Companies by page ID, so renaming a company keeps its jobs).
- It also explains how to perform each operation with the Notion MCP and convert results to/from neutral records (format fixed in the Notion spike).
- init creates a new top-level private page "Job Hunt" (fallback: asks for a parent page) with Companies and Searches databases, plus Jobs and Skill ranking databases per search; IDs saved in `jobhunt.toml` `[stores.notion]`. Skills MUST only touch those IDs and never search, read or modify other Notion pages.

## Steps (each = implement -> unit tests -> real test -> your review before next)
Skills are tested on the Markdown store (no external setup); the Notion store gets its own step once the pipeline works.

0. **Prerequisites** - Python >=3.11 (`winget install Python.Python.3.12`, you approve/run); confirm Firecrawl tools present. Verify: `python --version`.
1. **Scaffold + Markdown store** - git init, dev venv + `requirements.txt`, plugin/marketplace manifests, `.gitignore` (`.venv/`, `.workspace/`, `.env`), README/CLAUDE.md, `stores/STORE.md` (data model + operations), `stores/markdown/upsert.py` + `STORE.md`. Verify: unit tests for upsert.py (escaping, upsert keeps user cells, invalid input writes nothing, fields in sync with STORE.md); `import typst` in venv; `claude --plugin-dir D:\Projetos\jobhunt` lists `/jobhunt:*` skills.
2. **`/jobhunt:init`** - create workspace venv, interview (store, locales, sources), write `jobhunt.toml`, run the store init, import companies seed (5 test companies). Verify: `.workspace/data/companies.md` with 5 rows; re-run is idempotent.
3. **`/jobhunt:resume-build`** - profile.md (any language) -> canonical English YAML resume in JSON Resume structure (`resumes/<slug>-en.yaml`; no fabrication; asks on gaps) -> per-locale YAML translations -> render-ready working copies in a temp dir -> `render.py` (Typst; applies resume overrides itself: env vars > `jobhunt.local.toml` > `jobhunt.toml`; reports page count) -> PDFs (`templates/basic.typ` + `locales/<locale>.yaml`, user overrides in workspace `templates/` and `locales/`). Verify: en/pt PDFs from your real profile, <=2 pages, ATS-friendly single column; review gate.
4. **`/jobhunt:jobs-find`** - pick or create a search (role + hiring locations from arguments, name derived from them, max post age in weeks, default 1; saved as a Search record; store init per search; reruns only look for postings since `last_run`); help the user add permission rules (`Bash(curl *)`, `WebFetch`, scraper MCP tool) to `<root>/.claude/settings.local.json`, since plugin agents can't change permission modes; (1) normalize companies - fill missing `website`/`careers_url` by web search, set `careers_url` to the ATS board when found; (2) search jobs - ATS and aggregator APIs via curl + `parse.py` (one parser per template source), pages without API via `job-scraper` agents (Haiku, best available tool, never raw HTML); filters (remote, role/seniority, hiring location, post age, open); normalized titles; dedupe vs stored jobs; aggregator jobs replaced by the original posting when found; `skill-extractor` (Haiku) batches write `summary`, `required_skills`, `additional_skills` (baseline skills left out); upsert jobs and companies created from aggregator jobs; (3) profile companies - per company with new jobs and no `remarks`, `company-researcher` agent (Haiku), write `remarks`; option to refresh existing profiles; a failed profile does not fail the search (reported, retried next run). Verify: `parse.py` unit tests per format + record fields match `stores/STORE.md`; jobs from all companies + aggregators; two searches keep separate jobs; re-run adds no duplicates; aggregator jobs link to the original posting when one exists; status/notes survive re-run; companies with only a name get website/careers URL; companies with new jobs get remarks with sources; unknown facts stated as unknown, never guessed; paid usage reported.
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
  - Revised after step 3: `rules.md` asks the user which skills get the years of a long track record; `en` certificates heading made plural ("Certifications"); old `.workspace/resumes/resume-en.yaml` and `resume.pdf` deleted. Accepted as is: `render.py --check` passes missing files.
- **Step 4 - done.** Implemented, real tests done, reviewed by the user. Nothing committed.
  - Done: `skills/jobs-find/SKILL.md` (8 steps: search, permissions, companies, jobs, skills, store, company profiles, report; never names Firecrawl: "best available tool", never raw HTML); `skills/jobs-find/parse.py` (`parse.py <format> <files>... --out <dir> --prefix <id> [--url <request url>]`, one parser per template source, writes posting texts to `<out>/<prefix>-<n>.txt`, prints records without text); agents `job-scraper` (pages without API only), `skill-extractor` (leaves baseline skills out; no baseline flag stored), `company-researcher`; `tests/test_parse.py` (synthetic sample responses per format in `tests/fixtures/jobs-find/`, record fields vs `stores/STORE.md`, formats vs template sources). 41 tests passing.
  - Decisions in this step: named searches (Search entity in `stores/STORE.md`: `name`, `role`, `hiring_locations`, `max_post_age` in weeks (default 1), `last_run`); one role per search; `name` = `<role>-<location 1>-...` slug; jobs and skill ranking per search (Markdown: `data/<search>/jobs.md`, `skill-ranking.md`; `searches.md` and `companies.md` shared); filters from arguments (removed `[search]` from the `jobhunt.toml` template and the init interview); reruns only keep postings from `last_run` on (cutoff = later of today - max_post_age weeks and `last_run`). Permissions: plugin agents ignore `permissionMode` and plugins can't ship rules, so the skill helps add allow rules (`Bash(curl *)`, `WebFetch`, scraper MCP tool) to `<root>/.claude/settings.local.json` after user approval.
  - Real test state (`.workspace/`): permissions added to `.claude/settings.local.json` (repo root, for the dev session) and `.workspace/.claude/settings.local.json`. Search `senior-software-engineer-brazil-latam` (role `senior software engineer`, hiring locations Brazil, LATAM, max post age 4 weeks = the user's "1 month").
  - First run done on 2026-12-03 (cutoff 2026-11-05; `last_run` = 2026-12-03): 39 jobs in `data/senior-software-engineer-brazil-latam/jobs.md` (LinkedIn 19, Himalayas 15, Sympla 3 via job-scraper, Gupy 2; ATS boards 0 matching), 34 companies created, 5 websites filled, 35 company profiles written. User choices for this run only: role variations = generic, backend, full stack and DevOps; capped at about 40 newest postings to save cost (LinkedIn fetched to start=200 per location, Himalayas all 21 pages). `parse.py` verified on live data for Greenhouse, Lever, Ashby, Gupy, Himalayas and LinkedIn; other formats unverified.
  - Fixes after the first run: role titles also searched in each resume locale's language; Himalayas `seniority={seniority}` (values `Entry-level`, `Mid-level`, `Senior`, `Manager`, `Director`, `Executive`; barely narrows results) and regions skipped (country only); page limit 5 pages per week since the cutoff, per listing; Himalayas 10+ countries -> `Worldwide`; record `id` removed, records identified by `url` (skill-extractor returns `url`; `--prefix` only names text files); `parse.py linkedin` raises on blocked pages (anti-bot script, HTTP 429) and names the file; skill retries blocked pages 3 times. 44 tests passing.
  - Known issues: Himalayas ignores `sort=recent` on search (relevance order); LinkedIn and Himalayas keyword matching is loose (hundreds of results); skill-extractor once swapped two postings' results (Localiza/Webmotors), fixed by hand; aggregators may list recruiters (Jobbol, Jobgether, Remotebase, talent's club) as the company.
  - Rerun done on 2026-12-03 (cutoff = `last_run` = same day, page limit 5): verified no duplicate URLs (2 known LinkedIn postings dropped), the 39 earlier rows byte-identical incl. user edits (status, notes, Updated), inactive company (Canonical) skipped. 15 new LinkedIn jobs stored (most were same-day postings left out of the first run by its cap, plus the new Portuguese title query) and 12 companies created and profiled. User decisions: no profile refresh for companies without new jobs; company `remarks` are 3-4 sentences of natural prose without sources (agent returns sources separately, not stored; all 47 remarks rewritten); company-researcher also returns the careers page (ATS board preferred), and step 3 only web-searches careers pages of user-added, unprofiled companies; page limit at least 1 week.
  - Note: plugin agent definitions are loaded at session start, so agent edits need a new session to take effect (this session passed the new rules in the prompts).
  - Second search done on 2026-12-03: `senior-backend-engineer-brazil` (Brazil, max post age 1 week, cutoff 2026-11-26, page limit 5), own `jobs.md` and `skill-ranking.md` (empty until `/jobhunt:jobs-skills`), shared `companies.md`. 56 jobs (LinkedIn 31, Himalayas 16, job-scraper 9: Sympla 2, SOUTH SYSTEM 4, Startaideia 2, FullStack 1); ATS boards and Gupy 0 matching. 18 companies created and profiled. CI&T `careers_url` set to its Lever board (found by job-scraper). Two LinkedIn 429s recovered on the first retry. Firecrawl: about 47 credits (job-scraper).
  - Aggregator vs original check: neither aggregator gives the original posting (Himalayas `applicationLink` points back to Himalayas; LinkedIn guest pages hide the apply link behind sign-in), so aggregator URLs are kept unless the company's board has the posting. Checked by hand: Himalayas `pubDate` is 1-3 days after the original (Memed and Intelipost on Gupy, CI&T on Lever), so older postings pass the cutoff; these 3 were dropped. Chainlink's Ashby posting API returns 404 although its board page works (its posting dated 2026-07-27).
  - Issues seen in this run (not fixed yet): job-scraper renamed companies (`South`, `Starta`; mapped back to the stored names); one Himalayas posting listed under two companies (HostGator and Newfold Digital, identical text; kept once); same company and title dedupe merged different postings (SOUTH SYSTEM; fixed after review: also needs nearly the same text, or for stored jobs a text matching the stored summary and skills); some careers pages only partly read (Nortal, DBC, Varonis, Adobe, Jobii "load more").
  - After review: aggregator dates accepted as the posting date (may lag the original); identical postings under different company names merged; partly read careers pages are warned about in the report (accepted limitation). Deferred: agent definitions tested in a new session; `parse.py` formats not yet seen live.
  - User cell fixed: Tenarai `Updated`. Reviewed by the user; job-scraper now returns the company names it is given.
  - Obsolete `.workspace/data/jobs.md`, `skill-ranking.md` and the `[search]` section of `.workspace/jobhunt.toml` deleted.
  - Note: the user edited `skills/init/SKILL.md` after the search changes; read it before touching init.
- **Step 6 - done.** Reviewed by the user. Nothing committed.
  - `skills/jobs-skills/SKILL.md` (search, rank, rare skills, store with **replace**, report) and `rank.py` (`rank.py <jobs file> [--inactive <company>]...`: leaves out `ignored` jobs and inactive companies; `jobs` = % of counted jobs requiring the skill, rounded; equal % share a rank (1, 1, 3); names matched ignoring case and whitespace, most used spelling kept). `rare` is marked by the LLM (few jobs, e.g. <= 10%, but specialized and valuable). `tests/test_rank.py`: 10 tests, incl. fields and the `ignored` status vs `stores/STORE.md`. 54 tests passing.
  - User decision: only `required_skills` count (not `additional_skills`).
  - Real test (skill followed by hand: plugin skills load at session start): `senior-software-engineer-brazil-latam` 51 of 54 jobs counted (Pomelo `ignored`, Canonical inactive), 162 skills, 15 rare; `senior-backend-engineer-brazil` 56 jobs, 171 skills, 22 rare. WARN for < 50 jobs not triggered.
  - After review: REST is not a baseline skill; added to the user's resumes (Backend, Advanced) and both PDFs rebuilt with the step 3 selections (2 pages each).
- **Step 7 - implemented, awaiting review.** Nothing committed.
  - `skills/jobs-match/SKILL.md` (search, match, store `match` only, report) and `match.py` (`match.py <resume yaml> <jobs file>`: candidate skills = `skills[].keywords` of all levels, read with `typst.eval`; match = required share + additional share / 5, rounded %, as in `stores/STORE.md`; an empty list's term is left out, `null` when both are empty; names matched ignoring case and whitespace). `tests/test_match.py`: 12 tests, incl. fields vs `stores/STORE.md`. 66 tests passing.
  - Real test (followed by hand): `match` written for 54 + 56 jobs, only the Match % cells changed (checked per row), user cells kept (Tenarai applied, Pomelo ignored, EY note). Best: Tenarai 186% / 175%. One job without skills (Jobgether, `null`). Resume without REST vs with REST: exactly the jobs listing REST rose (11 and 27), none fell.
  - Review: additional skills now add at most 20 points (additional share / 5), as the full share let jobs with few additional skills outrank better required matches. Stored `match` values still use the old formula until the next run.
  - Observation: the additional term favored jobs with few additional skills (e.g. 2 of 2 adds 100 points), and alternatives stored as required skills (e.g. Java, Kotlin, Go) lower the required share (kept as is: precision is not a requirement for now).

## Verification (overall)
- `.venv\Scripts\python -m unittest discover -s tests` after every step (scripts are pure functions over fixtures).
- Each step's real test above, run in `.workspace/` and KEPT afterwards (never deleted or cleaned up) so the user can check it, with the user reviewing the data files/Notion and PDFs before moving on. No throwaway temp workspaces for real tests.
- No personal data in tracked files: `git status` / grep for profile name and contact info before any commit.
