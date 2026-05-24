# File Format

This file describes the markdown format for recipes saved to the Obsidian vault. Every recipe — web or video sourced — uses one of the two templates below. Load this file in SKILL.md Step 4 before writing.

## Two templates: web source vs. video source

The body format is identical for both source types. The frontmatter differs: video sources add `video_url`, `creator`, and (when stated) `calories` and `protein` fields.

### Web source template

```markdown
---
title: "Recipe Title (Alternate Name)"
tags:
  - cuisine/thai
  - protein/pork
  - diet/spicy
  - method/wok
  - method/stir-fry
  - type/main-dish
source: "https://example.com/recipe-url"
date_added: YYYY-MM-DD
prep_time: X minutes
cook_time: X minutes
total_time: X minutes
servings: X
image: "attachments/{kebab-slug}.jpg"            # OMIT this line when image_missing: true
image_source: "scraped"                           # scraped | user-provided | generated | none
# image_missing: true                             # use this state when extraction failed (omit image:)
---
![[attachments/{kebab-slug}.jpg]]                 # OMIT this embed line when image_missing: true

## Description

1-2 sentence description of the dish.

## Ingredients

### Main
- ingredient with quantity and prep notes

### Sauce
- ingredient with quantity

### For Serving
- serving suggestions

## Instructions

1. **Step Label**: Detailed instruction for this step.

2. **Step Label**: Detailed instruction for this step.

3. **Step Label**: Detailed instruction for this step.

## Notes

### About [Key Ingredient or Technique]
- Relevant background info

### Tips
- Helpful tips and substitutions

### Source
Recipe from [Site Name] by [Author if available]
```

### Video source template

```markdown
---
title: "Recipe Title (Alternate Name)"
tags:
  - cuisine/thai
  - protein/pork
  - diet/spicy
  - method/wok
  - method/stir-fry
  - type/main-dish
source: "https://www.youtube.com/watch?v=ABC123"
video_url: "https://www.youtube.com/watch?v=ABC123"
creator: "Marion Grasby"
date_added: YYYY-MM-DD
prep_time: X minutes
cook_time: X minutes
total_time: X minutes
servings: X
calories: X                   # per serving, only if explicitly stated
protein: X                    # grams per serving, only if explicitly stated
image: "attachments/{kebab-slug}.jpg"            # OMIT this line when image_missing: true
image_source: "scraped"                           # scraped | user-provided | generated | none
# image_missing: true                             # use this state when extraction failed (omit image:)
---
![[attachments/{kebab-slug}.jpg]]                 # OMIT this embed line when image_missing: true

## Description

1-2 sentence description of the dish.

## Ingredients

### Main
- ingredient with quantity and prep notes

### Sauce
- ingredient with quantity

## Instructions

1. **Step Label**: Detailed instruction for this step.

2. **Step Label**: Detailed instruction for this step.

3. **Step Label**: Detailed instruction for this step.

## Notes

### About [Key Ingredient or Technique]
- Relevant background info from the video

### Tips
- Helpful tips and substitutions mentioned by the creator

### Source
Recipe from [Channel Name] · [Video Title]
```

## Critical formatting rules (apply to BOTH templates)

These rules exist because Obsidian and the vault audit script depend on consistent structure. Drift here breaks search filters and frontmatter queries.

- **YAML frontmatter uses quoted strings** for `title`, `source`, `video_url`, and `creator`. Numbers (`servings`, `calories`, `protein`) are unquoted.
- **`date_added` is today's date** in `YYYY-MM-DD` format.
- **Tags are indented with 2 spaces + `- ` prefix.** Not 4 spaces. Not tabs.
- **Tag order within frontmatter:** cuisine → protein → diet → method → type. Within each category, alphabetical.
- **Ingredients grouped under `### SubHeading`** lines. Use logical groupings — Main, Sauce, Marinade, For Serving, Garnish, etc. Don't dump everything into a single list when the source has groupings.
- **Instructions numbered with `**Bold Step Label**: detail`.** The bold label is required even for short steps; it makes the recipe scannable.
- **Notes section** has at least one of: About (background on key ingredient or technique), Tips (substitutions, troubleshooting), Source (attribution).
- **`calories` and `protein`** appear ONLY when the source explicitly states them per serving. Never estimate. If the source says "high protein" without numbers, the field is absent — don't put a string like "high" in there.
- **Hero image embedded.** Use Obsidian wiki-embed syntax `![[attachments/foo.jpg]]` on the line directly after the closing `---` of frontmatter, with one blank line before the first body heading. The image itself is fetched in **SKILL.md Step 1.5** via `scripts/extract_image.py` — see `references/image-extraction.md` for the full chain and quality filter. When extraction fails, omit both the `image:` line and the `![[...]]` embed line, and set `image_missing: true` plus `image_source: none` in frontmatter instead.
- **`image_source:` values.** One of: `scraped` (auto-extracted via the priority chain), `user-provided` (pasted in chat or via /add-photo), `generated` (AI-synthesized via a separate workflow), or `none` (when `image_missing: true`).

## Filename conventions

The filename is the recipe title with these adjustments:

- Title case is fine (mirrors the `title:` frontmatter)
- Special characters that Windows doesn't allow in filenames are removed: `\ / : * ? " < > |`
- Apostrophes (`'`) are kept — Windows allows them
- Em-dash and en-dash are kept
- Parenthetical alternates are kept: `BBQ Chicken Sheet Pan Pizza.md` or `Pork & Holy Basil Stir-fry (Pad Kra Pao).md`

## Unicode fractions

Use unicode fractions where the source uses fractional measurements:

- ½ ⅓ ⅔ ¼ ¾ ⅕ ⅖ ⅗ ⅘ ⅙ ⅚ ⅛ ⅜ ⅝ ⅞

These render correctly in Obsidian and look better than ASCII (`1/2`). Mixed numbers should use a space: `1½` not `1 1/2`.

## Done — return to SKILL.md

After writing the file, return to SKILL.md Step 5 (confirm to user).
