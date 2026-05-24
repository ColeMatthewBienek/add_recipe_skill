# add-recipe — Obsidian Recipe Capture Skill

A portable, agent-platform-agnostic skill for capturing recipes from the web, YouTube, TikTok, Instagram Reels, Facebook Reels, and Vimeo into an [Obsidian](https://obsidian.md) vault. The skill produces a consistently formatted markdown file with:

- YAML frontmatter (title, source, creator, servings, times, macros, tags, image)
- Auto-detected tags across `cuisine/`, `protein/`, `diet/`, `method/`, `type/`, `prep/` namespaces
- A hero image extracted from JSON-LD, OpenGraph, Twitter card, YouTube thumbnail, or article `<img>` — with a quality filter (size, dimensions, aspect ratio)
- A user-paste fallback when auto-extraction fails (`/add-photo "{title}"`)
- A separate workflow for short-form social video (captions → linked blog → on-screen text → user prompt) that never bypasses login walls

The skill is a **router**: `SKILL.md` parses arguments and detects the URL type, then loads only the relevant workflow reference. A typical run touches one workflow file plus `image-extraction.md`, `tagging-rules.md`, `vault-structure.md`, and `file-format.md`.

## Status

Built and refined against a real, ~200-recipe Obsidian vault. The audit scripts in `vault-tools/` validate that the skill's tag rules stay in sync with what's on disk.

## Why this exists

Recipe sites are increasingly hostile to scraping and pollute the actual recipe with ads, life-stories, and SEO filler. Social video is even worse — there's no structured data at all. This skill encodes the heuristics needed to extract a clean recipe regardless of source, store it in a queryable form, and never silently make up missing data.

## Quick start

### 1. Install Python dependencies

```bash
pip install -r requirements.txt
```

Required: `requests`, `beautifulsoup4`, `Pillow`. Optional: `pillow-heif` (for HEIC images from iPhone).

### 2. Set your vault root

```bash
# macOS / Linux
export RECIPE_VAULT_ROOT="$HOME/Documents/Obsidian/MyRecipes"

# Windows PowerShell
$env:RECIPE_VAULT_ROOT = "D:\Obsidian Vault\MyRecipes"
```

Inside the vault, the skill expects this folder layout (created on demand):

```
$RECIPE_VAULT_ROOT/
├── Air Fryer/
├── Baked Food/
├── Cast Iron Pan/
├── Deserts/                 # intentionally misspelled — see vault-structure.md
├── Fried foods/
├── Instant Pot/
├── Other/
├── Spices and Sauces/
├── Stovetop/
├── Wok/
└── attachments/             # all hero images live here
```

Folder names are documented in [references/vault-structure.md](references/vault-structure.md).

### 3. Install the skill into your agent

See [docs/AGENTS.md](docs/AGENTS.md) for platform-specific install instructions. Summary:

| Platform | Install location |
|---|---|
| Claude Code | `~/.claude/skills/add-recipe/` |
| Claude.ai (custom skills) | Upload as a project skill |
| Cursor | `.cursor/rules/` (paste `SKILL.md` as a project rule) |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Cline / Roo Code | Custom instruction block referencing `SKILL.md` |
| Generic LLM agent | Treat `SKILL.md` as the system prompt; load `references/*.md` on demand |

### 4. Invoke

In any agent that supports your skill:

```
/add-recipe https://www.marionskitchen.com/pad-kra-pao/
/add-recipe meal-prep https://www.youtube.com/watch?v=abc123
/add-photo "Pork & Holy Basil Stir-fry"
```

Or via natural language:

```
add this to my recipes: https://...
save this recipe to my vault
add a photo to my Chicken Tikka Masala
```

## Repo layout

```
add_recipe_skill/
├── SKILL.md                       # Entry point — router
├── references/                    # Workflow + rules
│   ├── web-workflow.md            # Web recipe extraction (JSON-LD → og → article)
│   ├── video-workflow.md          # YouTube long-form & Shorts
│   ├── reel-workflow.md           # IG / TikTok / Facebook / Vimeo reels
│   ├── add-photo-workflow.md      # /add-photo command flow
│   ├── image-extraction.md        # Image priority chain + quality filter
│   ├── tagging-rules.md           # Cuisine/protein/diet/method/type/prep rules
│   ├── tag-vocabulary.md          # Manual tag shorthand → canonical map
│   ├── vault-structure.md         # Folder taxonomy
│   ├── file-format.md             # YAML + body markdown template
│   └── edge-cases.md              # Paywalls, multi-recipe videos, HEIC, etc.
├── scripts/
│   ├── extract_image.py           # Hero image extractor (CLI, JSON output)
│   ├── yt_fetch.py                # YouTube metadata + description (no browser)
│   └── yt_transcript_grabber.js   # YouTube transcript scraper (browser-injected)
├── vault-tools/                   # Optional — run inside your vault
│   ├── audit_recipes.py           # Read-only tag audit; emits _AUDIT_REPORT.md
│   └── apply_fixes.py             # Apply audit fixes with backup + rollback
├── examples/                      # Sample input/output pairs
├── docs/
│   ├── AGENTS.md                  # Platform-specific install + tool mapping
│   ├── CONFIG.md                  # All config knobs (env vars, paths)
│   └── ARCHITECTURE.md            # How the router + reference files compose
├── requirements.txt
├── LICENSE
└── README.md
```

## Configuration

All knobs are documented in [docs/CONFIG.md](docs/CONFIG.md). The two you'll always set:

| Env var | What it controls |
|---|---|
| `RECIPE_VAULT_ROOT` | Absolute path to your Obsidian vault root (the parent of `Air Fryer/`, `Baked Food/`, …). Used by `scripts/extract_image.py` for the default `--attach-dir`, and substituted into `{VAULT_ROOT}` references in the skill text. |

The scripts also accept explicit paths via CLI flags — env var is just the default.

## Limitations & honesty about scope

- **Login-walled content stays walled.** The reel workflow does *not* bypass Facebook/Instagram/TikTok login gates. When a reel is private or login-walled, it falls through to a user-paste prompt. This is a deliberate choice — see [references/reel-workflow.md](references/reel-workflow.md) ("Constraint: public content only").
- **Audio transcription is a last resort.** Most cooking reels put the recipe in the caption or a linked blog. Narration usually skips exact measurements. The skill prefers captions/links over transcripts, and flags any vague quantities as `extraction_confidence: low`.
- **Tagging is conservative.** The skill would rather under-tag than mis-tag — see the "universal tagging principles" in `references/tagging-rules.md`. Run `vault-tools/audit_recipes.py` periodically to find drift.
- **Folder structure is opinionated.** It mirrors the maintainer's actual vault. Fork and edit `references/vault-structure.md` if you organize differently.

## Validation

To verify the package installs cleanly on a fresh machine:

```bash
git clone https://github.com/ColeMatthewBienek/add_recipe_skill.git
cd add_recipe_skill
pip install -r requirements.txt
export RECIPE_VAULT_ROOT="/tmp/test-vault"
mkdir -p "$RECIPE_VAULT_ROOT"/{Baked\ Food,Wok,Stovetop,attachments}
python scripts/extract_image.py --url https://www.marionskitchen.com/pad-kra-pao/ --slug pad-kra-pao
ls "$RECIPE_VAULT_ROOT/attachments"
```

A successful run prints a JSON line like `{"ok": true, "path": "attachments/pad-kra-pao.jpg", "method": "og:image", ...}` and creates the file.

## License

MIT — see [LICENSE](LICENSE).

## Contributing

This is a personal project shared as a portable reference. PRs welcome for:

- New cuisine/protein/diet keyword signals (open an issue with the recipe URL you tagged)
- Additional reel platforms (the workflow's priority chain is platform-shaped)
- Audit-script improvements
- Better tooling for agent platforms not yet documented in `docs/AGENTS.md`
