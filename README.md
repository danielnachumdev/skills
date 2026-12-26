# skills

Personal [Cursor](https://cursor.com) / [Agent Skills](https://agentskills.io) library for [danielnachumdev](https://github.com/danielnachumdev).

Each skill is a directory at the repo root with a `SKILL.md` (YAML frontmatter + instructions). Consumer repos install skills with [capa](https://capa.sh/). Symlink or copy is the fallback.

## Skills

| Skill | Purpose |
| ----- | ------- |
| [`async`](async/) | Offload the current task to a background Task subagent so the main chat stays free |
| [`triage-board`](triage-board/) | Batch many decisions via a local web UI (`scripts/` example board; `references/` write-up) |
| [`writing-python`](writing-python/) | Conventions for writing and refactoring Python (SRP, strategy/gateway layout, clean imports) |
| [`pr-screenshots`](pr-screenshots/) | Profile-driven light/dark UI PR Proof screenshots, demo stacks, and PR-body attach |

## Install

### capa (primary)

Install the [capa](https://capa.sh/) CLI (macOS/Linux: `curl -LsSf https://capa.sh/install.sh | sh`). In the consumer repo:

```bash
capa init   # if the repo has no capabilities.yaml yet
capa add danielnachumdev/skills@async
capa add danielnachumdev/skills@triage-board
capa add danielnachumdev/skills@writing-python
capa add danielnachumdev/skills@pr-screenshots
capa install
```

Or declare the same sources in `capabilities.yaml` and run `capa install`:

```yaml
skills:
  - id: async
    type: github
    def:
      repo: danielnachumdev/skills@async
```

capa writes each skill into the configured providers’ skill directories (Cursor: `.cursor/skills/<name>/`). After a change lands on this repo’s default branch, run `capa install` or `capa upgrade` in the consumer repo. Non-interactive installs need `capa install --yes`.

### Manual (secondary)

Symlink or copy each skill folder into a skills directory the agent scans (personal `~/.cursor/skills/`, or project `.cursor/skills/`). Skip `~/.cursor/skills-cursor/` — that is Cursor’s built-in skills tree.

```bash
mkdir -p ~/.cursor/skills
ln -sfn /path/to/skills/async ~/.cursor/skills/async
ln -sfn /path/to/skills/triage-board ~/.cursor/skills/triage-board
ln -sfn /path/to/skills/writing-python ~/.cursor/skills/writing-python
ln -sfn /path/to/skills/pr-screenshots ~/.cursor/skills/pr-screenshots
```

Or copy instead of symlink for a snapshot. Restart or refresh the agent session if a newly linked skill does not appear.

## Issues

[`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/) — feature request (Background / Motivation / Requirements / AC) and industry-standard bug report. Blank issues stay enabled.

## CI

Thin [`.github/workflows/ci.yml`](.github/workflows/ci.yml):

1. **`CI / CI`** — `danielnachumdev/actions` hygiene (`allow-empty: true`; markdown-only repo)
2. **`Validate skills / Validate skills`** — reusable [`validate-skills.yml`](https://github.com/danielnachumdev/actions/blob/main/.github/workflows/validate-skills.yml) (skills-ref + Cursor frontmatter allowlist)

Dependabot auto-merge waits on both. Semver / CD are omitted (no versioned artifacts).

## Add a skill

1. Create `<name>/SKILL.md` at the repo root (`name` = directory name).
2. Required frontmatter: `name` (lowercase, hyphens OK, max 64) and `description` (max 1024; what + when).
3. Optional Agent Skills Spec fields: `license`, `compatibility`, `metadata`, `allowed-tools`.
4. Cursor-only extensions (kept in source; stripped only for skills-ref in CI): `disable-model-invocation`, `paths`, `icon`, `color`. Prefer `disable-model-invocation: true` when the skill should load only when named explicitly.
5. Validate locally from an [actions](https://github.com/danielnachumdev/actions) checkout: `./scripts/validate_skills.sh /path/to/skills`
6. Open a PR; both required checks should pass.

Maintainer / agent details: [`AGENTS.md`](AGENTS.md).
