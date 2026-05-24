# /add-photo Workflow

Retroactively add a hero image to an existing recipe. Triggered when the user invokes:

- `/add-photo "{recipe title}"`
- `/add-photo {partial title match}`

This workflow does not call `/add-recipe`'s extraction chain — it's strictly a user-paste flow.

## Step 1: Find the recipe file

The vault root is `{VAULT_ROOT}\`. Walk it recursively for `*.md` files (excluding `attachments/`, `_*.py`, `_*.md`, `README.md`, `Recipe Template.md`, etc.).

Match the user-supplied query against the recipe `title:` frontmatter field (case-insensitive substring match) and the filename stem.

Result handling:
- **Zero matches** → reply: `No recipe found matching "<query>". Check the title and try again.` Stop.
- **One match** → proceed to Step 2 with that file.
- **Multiple matches** → list them with their folder paths and ask the user to pick one. Wait for the answer. Don't guess.

## Step 2: Read current frontmatter

Load the matched file. Confirm it has YAML frontmatter (between leading `---` lines). If not, tell the user the file is malformed and stop — `/add-photo` shouldn't fix broken structure.

Note the current state:
- Has `image:` already set AND attachment file exists → ask user to confirm overwrite before proceeding.
- Has `image_missing: true` → this is the expected case; proceed silently.
- Has neither → also fine; just adding a photo.

## Step 3: Prompt for the image

Reply with exactly this message and wait for the next user message:

> Paste a photo for **{recipe title}**, or reply `skip` to abort.

## Step 4: Handle the response

After the user's next message, classify it:

| User response | Action |
|---|---|
| Image attachment (PNG, JPEG, WebP, HEIC) | Continue to Step 5 |
| Plain text `skip` (case-insensitive) | Reply `Aborted. No changes to <file>.` Stop. |
| Plain text URL | Treat as a Step 1 source URL — invoke `scripts/extract_image.py --url <url> --slug <slug>` |
| Anything else | Reply `That didn't look like an image. Aborting — re-run /add-photo when ready.` Stop. |

### How to receive a pasted image

When a user pastes an image into the agent, it appears as an image content block. Save it to a platform-temp path first (e.g., `$TMPDIR/add-photo-{timestamp}.{ext}` on Unix, `%TEMP%\add-photo-{timestamp}.{ext}` on Windows) using the write-file tool with the raw bytes. Then pass that path to the script via `--user-image`.

If the image is in a format the write-file tool cannot persist (rare — most agents give a path or readable bytes), ask the user to attach it as a file instead.

## Step 5: Save the image

Invoke the extractor in user-image mode (replace `$SKILL_DIR` with the absolute path where you installed this skill):

```
python $SKILL_DIR/scripts/extract_image.py \
  --user-image <temp-path> \
  --slug <kebab-slug-of-title>
```

The script resizes (if needed), re-encodes (HEIC → JPG), saves to `attachments/{slug}.{ext}` with collision handling, and returns:

```json
{"ok": true, "path": "attachments/foo.jpg", "method": "user-provided"}
```

If `ok: false`, surface the `reason` to the user and stop.

## Step 6: Update the recipe file

Patch the frontmatter:
- **Remove** `image_missing: true` if present
- **Add or replace** `image: attachments/{filename}`
- **Set** `image_source: user-provided`

Insert the embed `![[attachments/{filename}]]` immediately after the closing `---` of frontmatter (with one blank line before the next body content), if not already present.

Preserve all other frontmatter fields, their order, and their quoting style. Don't reformat unrelated fields.

## Step 7: Confirm

Reply with a concise summary:

```
✅ Added photo to **<recipe title>**
- Saved: attachments/<filename> (<dimensions>, <file size>)
- File: <relative path>
```

Clean up the temp image file from Step 4.

## Anti-patterns

- **Don't run auto-extraction in this flow.** `/add-photo` is strictly user-paste. If the user wanted scraping, they'd re-run `/add-recipe` (or run a dedicated backfill script).
- **Don't silently overwrite existing image files.** If `attachments/{slug}.{ext}` exists from a previous photo on the same recipe, use the collision-suffix logic (`-2`, `-3`) — the old file stays in case the user prefers it.
- **Don't proceed without a confirmed match.** When the title query is ambiguous, always ask before editing.
