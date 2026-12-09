# `jobhunt`

Claude plugin.

## Rules

- **LLM over scripts.** The LLM does what it does reliably from skill instructions (environment setup, reading files, writing small files). Use scripts only where exact results matter (calculations).
- **Simple scripts.** Use Python 3.11+ standard library. MUST be single files.
- **Low dependencies.** The only runtime dependency is `typst` (see `requirements.txt`). ASK before adding any dependency.
- **Portability.** Support both Claude Code and claude.ai sandbox. Scripts MUST NOT use network.
- **Non-personal.** All personal data is input from the user. MUST NOT keep in the repo: profiles, resumes and contact info.
- **Unified data model.** The data model and store operations are defined once in `stores/STORE.md`. Skills use only those field names and operations, never store-specific names outside `stores/`. Scripts that hard-code fields MUST have a test checking them against `stores/STORE.md`.
- (Claude Code only) Python scripts MUST be run with the workspace venv interpreter (`<workspace>/.venv`), never a global one, and never write into `${CLAUDE_PLUGIN_ROOT}`.

## Structure

| Folder            | Description                                                                         |
| ----------------- | ----------------------------------------------------------------------------------- |
| `.claude-plugin/` | Marketplace manifest (the repo is its own marketplace).                             |
| `plugin/`         | The published plugin (`${CLAUDE_PLUGIN_ROOT}`). Only files in it are installed.     |
| `plugin/skills/`  | Plugin skills.                                                                      |
| `plugin/agents/`  | Plugin agents.                                                                      |
| `plugin/stores/`  | Supported data stores.                                                              |
| `tests/`          | Tests. MUST NOT be published, so it stays outside `plugin/`.                        |

Paths in rules and skills (e.g. `stores/STORE.md`) are relative to `plugin/`.

## Conventions

- Markdown files not written by skills SHOULD be formatted (e.g. aligned tables).
- MUST NOT use special symbols (e.g. prefer `>=` instead of `≥`).

## Development

```powershell
python -m venv .venv
.venv\Scripts\pip install -r plugin\requirements.txt
.venv\Scripts\python -X pycache_prefix=.venv\pycache -m unittest discover -s tests
```

**Implementation plan, decisions and progress: [PLAN.md](PLAN.md).**
- MUST read it before working.
- MUST implement one step at a time and only when the user says to start it. update its progress section at the end of each step.
- Delete PLAN.md when finished.

**All data used for integration testing, which might include personal data, MUST be in `.workspace/` and gitignored. Unit test fixtures may be in the test folder.**
