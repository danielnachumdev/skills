---
name: pr-screenshots
description: >-
  Capture PII-safe UI PR Proof screenshots from a repo-local
  pr-screenshots.yaml profile, then attach them to the pull request body.
  Use when a PR changes a SPA surface, when Proof screenshots are required,
  or when asked for before/after UI captures.
---

# PR screenshots

Shared engine for UI PR Proof. The repo keeps a small profile and its own
seed or serve adapters. This skill owns capture, isolated demo stacks,
before/after proof, and attach.

Read [`references/profile.md`](references/profile.md) before writing or
changing a profile. Run `capa install` so the CLI is present. Do not copy
the engine into the consumer repo.

## When to use

Any PR that changes SPA appearance or interaction needs Proof screenshots
of **those changed surfaces only**. Do this while opening or finishing the
PR. Skip only when there is no UI delta.

One theme is enough for ordinary visual Proof. Capture both light and dark
only when the change is theme-specific, such as colors, contrast, or a
dark-mode layout bug. Pass `--themes light dark` in that case.

Finish Proof in this order. Do not stop after `attach`.

1. Capture **before** (merge-base) and **after** (the PR branch) of the same
   changed surfaces. Label captions `Before — …` and `After — …`.
2. Attach those screenshots into the PR **description** Proof section with
   the skill `attach` command (`gh pr edit --attach`). Never use
   `gh pr comment --attach` for Proof screenshots.
3. Rewrite the Proof section into a table with the uploaded
   `user-attachments` URLs. Before is the left column and After is the
   right column. Use one row per surface, theme, and layout. When a surface
   is new and has no before shot, put `—` in the Before cell.

| Before | After |
| --- | --- |
| ![Before — settings light](before-url) | ![After — settings light](after-url) |
| — | ![After — onboarding light](after-url) |

`attach` writes one image per line. That stack is not the finished Proof
section.

## CLI

After `capa install`, from the consumer repo root:

```bash
SKILL=.cursor/skills/pr-screenshots/scripts/pr-screenshots
$SKILL list-shots
$SKILL proof /tmp/pr-proof --shots task-detail
$SKILL proof /tmp/pr-proof --shots task-detail --click "Edit"
$SKILL attach <PR> --manifest /tmp/pr-proof/manifest.txt
```

After `attach`, rewrite the Proof section into the table from the order
above.

Use `.claude/skills/pr-screenshots/scripts/pr-screenshots` when that tree is
the one installed. The profile is `pr-screenshots.yaml` at the repo root, or
`scripts/pr-screenshots.yaml`.

After-only capture, when a stack should stay up:

```bash
$SKILL demo up
$SKILL capture /tmp/pr-shots --shots tasks
$SKILL demo down
```

`--shots` is required. `--extra name:/path` covers a route that is not in
the catalog yet. A new route that lands on `main` gets a permanent profile
entry in the same PR.

Capture and Proof write full-page PNGs by default. After looking at those
images, crop the changed region in place. The demo stack can already be
down. Crop each before or after file on its own.

```bash
$SKILL crop /tmp/pr-proof/after-settings-light.png --region top
$SKILL crop /tmp/pr-proof/after-settings-light.png --box 80,360,1280,420 --pad 16
$SKILL crop --list-regions
```

`--box` is `x,y,w,h` in pixels. A `%` suffix is relative to the image size.
`--region` aliases include `top`, `bottom`, `left`, `right`, `center`,
`top-half`, `bottom-half`, `top-third`, `middle`, and `bottom-third`.
Pass `--crop` to `capture` or `proof` only when the region is already known.
That applies the same spec to every shot in the run.

CLI flags override the profile: `--themes`, `--locale`, `--layout`,
`--layouts`, `--viewport`, `--web-url`, `--api-url`, `--state`, `--crop`.

## Safety

- Dummy data only (`*@example.com`, fictional names, documentation IPs).
- Never point the stack at prod, a shared operator database, or a real home.
- Screenshots stay under `/tmp`. Do not commit PNGs that contain private data.
- `demo up` and `proof` pick free ports and a throwaway data directory.

## Consumer repo

Keep:

- `pr-screenshots.yaml` — urls, auth, theme, shots, and the local stack
- product seed and serve adapters referenced by that profile
- an AGENTS.md pointer to this skill and the profile

Delete copied screenshot engines. The repo depends on `capa install` for
this skill.
