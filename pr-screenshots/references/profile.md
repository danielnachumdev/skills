# pr-screenshots profile

Each consumer repo owns `pr-screenshots.yaml` (repo root, or `scripts/pr-screenshots.yaml`). The skill CLI reads that file. CLI flags override the same values.

Dummy data only. Never point a profile at prod, a live operator database, or a real home directory.

## Commands

From the repo root, after `capa install`:

```bash
SKILL=.cursor/skills/pr-screenshots/scripts/pr-screenshots
$SKILL list-shots
$SKILL demo up
$SKILL capture /tmp/pr-shots --shots tasks
$SKILL demo down
$SKILL proof /tmp/pr-proof --shots task-detail
$SKILL attach 12 --manifest /tmp/pr-proof/manifest.txt
```

`.claude/skills/pr-screenshots/scripts/pr-screenshots` is the same CLI.

Capture only the surfaces the current PR changes. Proof writes `before-` / `after-` files and `manifest.txt`. Attach uses `gh pr edit --attach` into the PR body. Do not use `gh pr comment --attach` for Proof. Finish the Proof layout with the order in `SKILL.md`.

## Top-level keys

| Key | Role |
| --- | --- |
| `name` | Product id used in messages |
| `urls` | Web/API defaults, env override names, health paths |
| `auth` | `none`, or form login selectors and dummy credentials |
| `theme` | localStorage keys, allowed themes/locales, optional preferences PATCH |
| `capture` | Viewports, readiness JS, state env, proof layouts |
| `stack` | Isolated demo processes, seed command, exports |
| `shots` | Named surfaces. `alias` points at another shot |

## Shots

```yaml
shots:
  tasks:
    path: /
  task-detail:
    path: /tasks/{detail_task_id}
    note: needs seed detail_task_id
  login:
    path: /
    auth: logged_out
    themes: each
  people:
    alias: collaborators
```

`{placeholders}` come from the seed `state.json`, or from `capture.value_envs`.

Optional shot fields:

- `auth: logged_out` — clear the session and capture signed out
- `themes: each` — one logged-out shot per theme; otherwise logged-out shots are captured once
- `alone: true` — refuse to combine with other shots
- `stack_flag: pending` — proof/demo applies `stack.flags.pending`
- `prepare` — actions before capture, currently `sqlite` updates whose database must sit inside the demo directory
- `steps` — `click`, `click_any`, `click_any_optional`, `fill`, `fill_any`
- `capture: viewport` — viewport PNG; hash paths default to viewport after scrolling the id into view

`--extra name:/path` adds a temporary shot. `--click` / `--fill` run after the page opens. Proof applies those to the after capture; `--before-click` / `--before-fill` apply to before.

## Stack

`stack` starts throwaway processes on free ports, seeds dummy data, and writes `env.sh`.

```yaml
stack:
  demo_root: /tmp/example-demo
  ports: {api: 8100, web: 5200}
  ready_timeout: 90
  db_name: example.db
  mkdir: [artifacts]
  prepare:
    - cwd: services/api
      unless: services/api/.venv/bin/example
      command: [uv, sync, --frozen, --group, dev]
    - node_modules: services/web
      bin: vite
      env: EXAMPLE_NODE_MODULES
  before_start:
    - cwd: services/api
      command: ["{code_root}/services/api/.venv/bin/alembic", upgrade, head]
      env:
        DATABASE_URL: "sqlite:///{db}"
  services:
    - name: api
      cwd: services/api
      command: ["{code_root}/services/api/.venv/bin/example"]
      health: "{api_url}/api/health"
      env:
        PORT: "{api_port}"
        DATABASE_URL: "sqlite:///{db}"
    - name: web
      cwd: services/web
      command: [npm, run, dev, --, --host, "127.0.0.1", --port, "{web_port}", --strictPort]
      health: "{web_url}/"
      env:
        VITE_API_PROXY: "{api_url}"
  seed:
    when: after_ready
    command: [python3, scripts/seed_demo.py]
    env:
      EXAMPLE_API_URL: "{api_url}"
      EXAMPLE_DEMO_STATE: "{state}"
  exports:
    EXAMPLE_WEB_URL: "{web_url}"
    EXAMPLE_API_URL: "{api_url}"
    EXAMPLE_DEMO_STATE: "{state}"
```

Placeholders available while the stack starts: `code_root`, `feature_root`, `demo_dir`, `state`, `home`, `db`, `api_port`, `web_port`, `api_url`, `web_url`.

Relative command paths resolve in the revision being served, then in the feature checkout. That lets a before worktree reuse the feature profile and seed adapter when the older revision does not have them yet.

`refuse_home: .raft` refuses a demo home that resolves to `~/.raft`.

`seed.when` is `after_ready` (default) for an API seeder, or `before_start` when the server reads a home directory that must already exist.

`stack.state.lookup` can fill `state.json` from a local JSON API after the processes are healthy.

`stack.flags.<name>.after_seed` runs only when that flag is requested.

## CLI overrides

`--web-url`, `--api-url`, `--state`, `--themes`, `--locale`, `--layout`, `--viewport`, `--shots`, `--crop`, and the env names declared in the profile override the file. Profile values are the defaults. Proof uses one theme unless `--themes` asks for more. Capture both light and dark only when the visual change depends on theme.

After capture, crop a PNG with `pr-screenshots crop IMAGE --region top` or `--box x,y,w,h`. Crop does not need the demo stack or a profile.
