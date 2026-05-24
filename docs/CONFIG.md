# Configuration

Every configurable value in the skill, with default, where it's read, and how to override.

## `RECIPE_VAULT_ROOT` (env var)

The absolute path to your Obsidian vault. The skill writes recipe markdown files into category subfolders here, and saves hero images under `{RECIPE_VAULT_ROOT}/attachments/`.

- **Read by:** `scripts/extract_image.py` (default for `--attach-dir`)
- **Referenced as:** `{VAULT_ROOT}` placeholder in `SKILL.md` and `references/*.md`
- **Default if unset:** `./attachments` (relative — useful for testing only)

```bash
# macOS / Linux
export RECIPE_VAULT_ROOT="$HOME/Obsidian/Recipes"

# Windows PowerShell
$env:RECIPE_VAULT_ROOT = "D:\Obsidian\Recipes"

# Windows cmd.exe
set RECIPE_VAULT_ROOT=D:\Obsidian\Recipes
```

Required for normal operation. If you don't set this, the skill will write to `./attachments/` in whatever directory the agent was launched from — convenient for dry-runs but not useful day-to-day.

## Image extraction tunables (`scripts/extract_image.py`)

Hardcoded constants at the top of the script. Edit if your taste differs from the maintainer's defaults.

| Constant | Default | Purpose |
|---|---|---|
| `MIN_BYTES` | `15 * 1024` (15 KB) | Reject candidates smaller than this — most are tracking pixels or icons |
| `MIN_DIM` | `300` | Reject images narrower or shorter than this — won't render well as hero |
| `MIN_ASPECT` / `MAX_ASPECT` | `0.5` / `2.5` | Reject very-narrow or very-tall images (sidebars, banners) |
| `LONG_EDGE` | `1200` | Resize the long edge to this if the source is bigger |
| `MAX_DL_BYTES` | `10 * 1024 * 1024` (10 MB) | Abort downloads larger than this |
| `TIMEOUT` | `20` (seconds) | HTTP timeout per request |
| `UA` | A Chrome desktop UA | Most recipe sites serve different (sometimes degraded) HTML to generic clients |

## CLI overrides

Both Python scripts accept arguments that override env defaults:

```bash
python scripts/extract_image.py \
  --url https://example.com/recipe \
  --slug my-recipe \
  --attach-dir /custom/path/attachments
```

```bash
python scripts/yt_fetch.py https://www.youtube.com/watch?v=ABC123
```

## Vault folder names

The folder taxonomy is in [references/vault-structure.md](../references/vault-structure.md). The skill auto-picks a folder from the cooking method, but you can override per-recipe by saying "add this to my wok recipes" or similar.

If you reorganize your vault, edit `references/vault-structure.md` to match. The skill's folder picker reads it on every invocation.

## Tag namespaces

Tag rules live in [references/tagging-rules.md](../references/tagging-rules.md) and shorthand mappings in [references/tag-vocabulary.md](../references/tag-vocabulary.md). To add a new shorthand (e.g., `freezer-friendly`):

1. Add a row to `tag-vocabulary.md`.
2. If the canonical tag is in a new namespace (e.g., `prep/freezer-friendly`), document the criteria in `tagging-rules.md` under a new section.
3. Update `vault-tools/audit_recipes.py` to recognize the new tag.

## Frontmatter fields

The full schema is in [references/file-format.md](../references/file-format.md). To add a custom field (e.g., `cuisine_subregion`):

1. Add it to both templates in `file-format.md`.
2. Update `vault-tools/audit_recipes.py` to allow the new field.

## Image source labels

The `image_source` frontmatter field accepts: `scraped`, `user-provided`, `generated`, `none`. See [references/image-extraction.md](../references/image-extraction.md#frontmatter-contract) for full semantics. Add new values only if you have a parallel pipeline (e.g., a Flux/SDXL image generator).
