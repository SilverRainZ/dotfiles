# dotfiles

Personal machine configuration managed as symlinks. `deploy.sh` (or `make deploy`) links everything into place; configs are edited here, never at the symlink target.

## Layout

| Path | Deployed to | Contents |
|---|---|---|
| `home/` | `~/` | Dotfiles: shell (`.*shrc`, `.profile`), `.gitconfig`, `.vimrc` |
| `config/` | `~/.config/` | XDG app configs: sway, kitty, tmux, nvim, waybar, mako, yazi, pi, ... |
| `bin/` | `~/bin` | User scripts |
| `agents/` | via `deploy.sh` | aifiles Git submodule: shared instructions, agent definitions, skills and prompts |
| `.agents/skills/` | auto-loaded by pi | Repo-local pi skills (e.g. `dotfiles-git-commit`) |
| `archpkgs.txt` | — | Explicitly installed Arch packages; refresh with `make update-archpkgs` |

Initialize `agents/` with `git submodule update --init --recursive` before deployment.
`deploy.sh` checks the submodule before creating links; it never updates or fetches it.
All deployment is owned by dotfiles; aifiles has no separate deployment script.

- `agents/AGENTS.md` supplies Pi, Codex, Claude, Gemini, OpenCode and Mimocode instructions through the existing links.
- `agents/skills/<name>/` → `~/.agents/skills/<name>/` and `~/.claude/skills/<name>/` (own skills, one symlink each).
- `agents/agents/` supplies `~/.agents/agents/`.
- `agents/skill-lock.json` → `~/.agents/.skill-lock.json` (manifest of npx-installed third-party skills; restore explicitly with `npx skills experimental_install`).
- `config/pi/prompts` and `config/opencode/commands` link to `agents/prompts/`; Mimocode reuses the OpenCode commands.

Third-party skills installed via npx are not vendored — only the lock file is tracked.
Own or locally modified skills live in `agents/skills/`, including their scripts and tests.
Application settings, extensions and user commands stay in dotfiles; project-specific instructions and `.agents/skills/` also stay here.
Deployment refuses to overwrite ordinary files or links to different sources and preserves unrelated skills.

## Commits

Follow the `dotfiles-git-commit` skill: one intent per commit, `<scope>: <description>` subjects, show the commit plan and wait for approval. Co-author lines per the `model-co-authors` skill.

Commit shared-asset changes inside `agents/` first, then update the submodule pointer in dotfiles. The referenced aifiles commit must be available on its remote before publishing the parent commit. A standalone `~/git/aifiles` checkout does not share uncommitted changes with the submodule.

Keep runtime state out of the repo: `config/pi/mcp.log`, `config/pi/intercom/`, and similar live in `.gitignore`, not history.

## Validation

- `python -m unittest discover -s tests -p 'test_*.py'`: isolated deployment tests using local Git/submodule fixtures and a synthetic HOME.
- `python -m unittest discover -s agents/skills/tmux-preview/tests`: skill integration tests.
- `node --test tests/*.test.mjs`: Pi extension tests, when present.
- `bash -n deploy.sh`; run ShellCheck when available.

## Application Configuration Preference

### pi (`config/pi/`)

- Install/remove extensions with `pi install` / `pi remove`; packages stay pinned in `settings.json`, and every change is committed with its reason.
- Reputable plugins only (the awesome-pi curated list is the reference); nothing that oversteps (auto-commit/push, opaque tool re-registration). Prefer pure render-layer extensions (`registerToolRenderer`) over ones that replace built-in tools.
- Prefer config files under `config/pi/` over environment variables; when a plugin only reads env vars, put them in `home/.profile`.
- After editing `settings.json` with Python's `json.dump`, re-append the trailing newline (`json.dump` strips it).
- Changes apply on `/reload`; `home/.profile` changes need a new shell.
