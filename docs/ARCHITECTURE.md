# Architecture

How the skill's pieces fit together. Read this if you're porting to a new agent platform or extending the workflow.

## The router pattern

`SKILL.md` is intentionally small. It does five things:

1. **Parses the user's invocation** (manual tags, URL or pasted text)
2. **Detects the source type** (web article / YouTube video / short-form reel / no-URL paste)
3. **Loads the matching workflow file** from `references/`
4. **Loads supporting references** (`image-extraction.md`, `tagging-rules.md`, `vault-structure.md`, `file-format.md`)
5. **Writes the final markdown** and confirms to the user

This keeps each invocation lean — a web recipe never loads `video-workflow.md`, a YouTube video never loads `web-workflow.md`. The reasoning is in `SKILL.md` itself.

## Execution flow

```
User invocation
   │
   ▼
SKILL.md (Step 0)
   ├─ parse manual tags  ──────► tag-vocabulary.md
   └─ classify URL
        │
        ├── youtube?  ────► references/video-workflow.md  ──► scripts/yt_fetch.py
        ├── reel?     ────► references/reel-workflow.md  ──► browser tools (if available)
        └── web/paste ────► references/web-workflow.md   ──► fetch/parse
        │
        ▼
   (recipe data extracted)
        │
        ▼
   references/image-extraction.md  ──► scripts/extract_image.py
        │
        ▼
   references/tagging-rules.md
        │
        ▼
   references/vault-structure.md  (pick folder)
        │
        ▼
   references/file-format.md  (write markdown)
        │
        ▼
   Confirmation message to user
```

## Reference files — when each gets loaded

| File | Loaded when |
|---|---|
| `web-workflow.md` | URL is a recipe blog or no URL was given |
| `video-workflow.md` | URL is youtube.com/watch, youtu.be/, youtube.com/shorts/ |
| `reel-workflow.md` | URL is tiktok.com, instagram.com/reel, facebook.com/reel, fb.watch, vimeo.com |
| `add-photo-workflow.md` | User invoked `/add-photo "{title}"` |
| `image-extraction.md` | Always — after the workflow has the recipe title and source HTML |
| `tagging-rules.md` | Always |
| `tag-vocabulary.md` | Step 0 — to resolve manual shorthand tags |
| `vault-structure.md` | Always — to pick the target folder |
| `file-format.md` | Always — for the YAML + body template |
| `edge-cases.md` | Only when a workflow file explicitly points at it |

## Scripts — what they do, when to invoke

| Script | Invoked from | Input | Output |
|---|---|---|---|
| `scripts/extract_image.py` | `image-extraction.md` Step 1 | URL + slug, OR user-image path + slug | JSON line on stdout: `{"ok": true, "path": "attachments/foo.jpg", "method": "og:image"}` |
| `scripts/yt_fetch.py` | `video-workflow.md` Step 2 | YouTube URL | JSON with `title`, `channel`, `description`, `duration_seconds` |
| `scripts/yt_transcript_grabber.js` | `video-workflow.md` Step 4 (in-browser injection) | (none — reads YouTube DOM) | Transcript text |

All scripts exit 0 even on failure. The agent reads the JSON `ok` field to decide whether to continue. This avoids one-error-aborts-the-whole-flow.

## Vault tools (optional, for vault maintenance)

| Script | Purpose |
|---|---|
| `vault-tools/audit_recipes.py` | Read-only scan of every recipe in `$RECIPE_VAULT_ROOT`. Produces `_AUDIT_REPORT.md` and `_AUDIT_FIXES.json`. |
| `vault-tools/apply_fixes.py` | Applies the JSON fixes with backup + rollback. Run with `--dry-run` first. |

These are not invoked by the skill itself. They're for periodic tag-quality maintenance. Run them every few months as your vault grows.

## Why JSON-line stdout for the scripts

Agents are good at reading JSON. They're bad at parsing arbitrary script output with mixed log lines and result data. Every script outputs exactly one JSON object on stdout (regardless of success/failure), with all other diagnostics on stderr.

## Why no monolithic implementation

An earlier version of this skill had everything in one 600-line `SKILL.md`. It worked, but:

- The agent loaded the entire file on every invocation — expensive on context tokens
- Adding a new platform (e.g., Facebook reels) meant editing the same file as the YouTube logic, creating merge conflicts during local iteration
- It was impossible to override one piece (e.g., just the tagging rules) without forking the whole skill

Splitting into a router + references made each piece testable, swappable, and small enough to fit in a single working-memory load.

## Adding a new source type

To support, say, Bluesky video posts:

1. Create `references/bluesky-workflow.md` mirroring `reel-workflow.md` 's structure
2. Add a row to `SKILL.md` Step 0b's URL-type table
3. (Optional) Add a fetcher script `scripts/bluesky_fetch.py` if the platform has a stable JSON API
4. Add Bluesky to `references/edge-cases.md` if there's anything weird about it

The pattern is intentionally extensible. The router + reference split means new platforms are additive, not invasive.

## Adding a new agent platform

See [docs/AGENTS.md](AGENTS.md). The summary: add a row to the "Tool mapping" table, document the install procedure, and verify that the skill's references resolve.
