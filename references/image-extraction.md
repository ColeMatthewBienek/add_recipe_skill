# Image Extraction

This file defines how the `add-recipe` skill obtains a hero image for each recipe. Read this whenever you're about to write a recipe to the vault — every recipe should have an image, and this file is the single source of truth for how to get one.

## Why this matters

A recipe vault without photos is a glorified text file. The user explicitly wants every recipe to have a hero image. This file's job is to make that happen reliably across web articles, video sources, and edge cases where automated extraction fails.

A missing image is recoverable later (via `image_missing: true` flag and the `/add-photo` command). A *wrong* image (logo, tracking pixel, generic placeholder) is worse than no image because the user won't notice until they look at the recipe. **Be conservative — if the candidate image fails the quality filter, treat it as a miss and fall through to the next step.**

## Extraction priority chain

Walk this chain top-to-bottom. Stop at the first candidate that passes the **quality filter** (defined below). Do not try later steps if an earlier one succeeded.

### Step 1: JSON-LD Recipe schema

Look for `<script type="application/ld+json">` tags in the page HTML. Parse each one as JSON. Find any object where `@type` is `"Recipe"` (or an array containing `"Recipe"`). Extract the `image` field.

The `image` field may be:
- A string URL: `"image": "https://example.com/photo.jpg"`
- An array of URLs: `"image": ["https://example.com/photo-1x1.jpg", "https://example.com/photo-4x3.jpg"]` — pick the highest-resolution one (usually the last in the array, or the one with the largest dimensions if specified)
- An ImageObject: `"image": {"@type": "ImageObject", "url": "https://example.com/photo.jpg", "width": 1200, "height": 800}` — use the `url` field

This is the most reliable source because Google requires it for recipe rich snippets, so any SEO-conscious recipe blog will have it.

### Step 2: Open Graph image

If JSON-LD didn't yield a usable image, look for:

```html
<meta property="og:image" content="https://...">
```

Also check `og:image:url` and `og:image:secure_url` variants. Near-universal on recipe sites; usually a clean hero photo sized for social sharing.

### Step 3: Twitter card image

If og:image is missing or fails the quality filter, look for:

```html
<meta name="twitter:image" content="https://...">
```

Also `twitter:image:src`. Lower hit rate than og:image but useful as a backup on some sites.

### Step 4: YouTube thumbnail (video sources only)

For URLs matching `youtube.com/watch?v=...`, `youtu.be/...`, or `youtube.com/shorts/...`:

1. Extract the video ID
2. Try `https://img.youtube.com/vi/{VIDEO_ID}/maxresdefault.jpg`
3. If that returns 404, fall back to `https://img.youtube.com/vi/{VIDEO_ID}/hqdefault.jpg`
4. If that also fails (rare), try `https://img.youtube.com/vi/{VIDEO_ID}/mqdefault.jpg`

`maxresdefault.jpg` works for about 95% of YouTube videos. `hqdefault.jpg` works for essentially all of them. Always download — don't hot-link, even though these URLs are stable, because YouTube can rotate.

For TikTok, Instagram Reels, and Vimeo: there's no equivalent reliable thumbnail URL pattern. Try og:image first (most of these sites provide it), then fall through to user prompt.

### Step 5: First large `<img>` in article content

Last automated resort. Walk the `<article>` or `<main>` element (or `<div class="recipe">`, `<div class="post-content">`, etc.) for `<img>` tags. Apply these filters:

- Width ≥ 400px AND height ≥ 400px (check `width`/`height` attributes, or fetch and measure if not specified)
- Not matching any of these patterns in `src`, `alt`, or surrounding class names:
  - `logo`, `icon`, `avatar`, `banner`, `header`, `footer`
  - `ad-`, `advertisement`, `sponsor`
  - `placeholder`, `default`, `loading`
  - `pixel`, `1x1`, `tracking`
- File extension is image-like (`.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`)

Take the first `<img>` that passes. If none pass, this step yields nothing.

This step is intentionally last because it's the lowest-confidence source — a lot of sites embed sidebar ads, related-post thumbnails, and author photos inside the article element. The filters above catch most but not all.

### Step 6: Prompt user (graceful fallback)

If Steps 1–5 all yield nothing, **do not block the recipe save**. Save the recipe with `image_missing: true` in frontmatter, then include this line in the confirmation message:

> ⚠️ No image found. Paste one now to add it, or run `/add-photo "{recipe-title}"` later.

If the user pastes an image in their next message, treat it as a user-provided image (see "User-provided images" below). If they reply with anything else, leave `image_missing: true` and continue normally — the user can fix it later via Dataview query + batch run.

## Quality filter

Apply to every candidate image **after downloading it**, before accepting it. A candidate must pass *all* of these:

| Check | Threshold | Why |
|---|---|---|
| File size | ≥ 15 KB | Anything under this is almost certainly a placeholder, icon, or tracking pixel |
| Dimensions | ≥ 300 × 300 px | Smaller images don't render well as recipe heros |
| Aspect ratio | between 0.5 and 2.5 | Very narrow or very tall images are usually banners or sidebars, not food photos |
| MIME type | starts with `image/` | Reject HTML error pages disguised as images |
| Downloads successfully | HTTP 200 status, full payload | Skip 404s, 403s, and partial downloads |

If a candidate fails any check, treat that step as a miss and fall through to the next step in the chain.

## Resize and save

Once a candidate passes the quality filter:

1. **Resize:** If the image is larger than 1200px on its long edge, resize so the long edge is 1200px. Preserve aspect ratio. If already smaller, leave as-is.
2. **Re-encode:** JPEG quality 80 for `.jpg`/`.jpeg` sources. Leave PNG, WebP, and GIF in their original format.
3. **Filename:** Use the kebab-case slug of the recipe title. Preserve the source extension (`.jpg`, `.png`, `.webp`). On collision: append `-2`, `-3`, etc.
4. **Save to:** `{VAULT_ROOT}/attachments\{filename}`

Example filenames:
- `slow-cooker-chicken-tikka-masala.jpg`
- `pad-kra-pao-pork.webp`
- `air-fryer-salmon-2.jpg` (if `air-fryer-salmon.jpg` already exists)

## User-provided images

When the user pastes an image in chat (either as a primary response to a Step 6 prompt, or via the `/add-photo` command), the flow is:

1. Read the image bytes from the chat message
2. Apply resize step (skip the quality filter — user-provided images are trusted)
3. Save to `attachments/{slug}.{ext}` using the same filename rules
4. Update the recipe's frontmatter:
   - Add or update `image: attachments/{filename}`
   - Set `image_source: user-provided`
   - **Remove** the `image_missing: true` flag if present
5. Insert `![[attachments/{filename}]]` immediately after the frontmatter's closing `---` line if not already present

Format handling for pasted images:
- PNG (default for screenshots): save as `.png`
- JPEG: save as `.jpg`
- WebP: save as `.webp`
- HEIC (iPhone): convert to `.jpg` (Obsidian doesn't render HEIC reliably)

## Frontmatter contract

Every recipe written by this skill should have one of these states:

**Image found via auto-extraction:**
```yaml
image: attachments/slow-cooker-chicken-tikka-masala.jpg
image_source: scraped
```

**Image provided by user paste:**
```yaml
image: attachments/slow-cooker-chicken-tikka-masala.jpg
image_source: user-provided
```

**Image generated by AI (Flux/SDXL pass, separate workflow):**
```yaml
image: attachments/slow-cooker-chicken-tikka-masala.jpg
image_source: generated
```

**No image available yet:**
```yaml
image_missing: true
image_source: none
```

Note: when `image_missing: true` is present, the `image:` field should be omitted. When an image is later added (via `/add-photo`), remove `image_missing` and add `image:` in the same edit.

## Body embed

Immediately after the closing `---` of frontmatter, insert a blank line and then the image embed:

```markdown
---
title: "..."
image: attachments/slow-cooker-chicken-tikka-masala.jpg
image_source: scraped
---

![[attachments/slow-cooker-chicken-tikka-masala.jpg]]

## Description
...
```

If `image_missing: true`, skip the embed. When the image is later added via `/add-photo`, insert the embed in the same edit that updates the frontmatter.

## Rate limiting and politeness

When fetching candidate images during web extraction:

- Use a realistic User-Agent: `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36`
- One image fetch per recipe is the norm — no rate limiting needed for single-recipe `/add-recipe` invocations
- For batch operations (backfill, multi-URL adds): add a 1.5-second delay between recipes to avoid hammering source sites
- Respect 429 Too Many Requests with exponential backoff (skip the recipe, log, move on after 2 retries)

## Anti-patterns to avoid

These have caused problems in past iterations:

1. **Don't hot-link** — never store remote URLs in `image:` frontmatter. Always download. Sites change URLs, go offline, or restructure paths; hot-linked images break silently.
2. **Don't accept the first candidate without quality filtering** — recipe sites often have a logo or social-share image at og:image that's smaller/different from the actual recipe photo. Filter first.
3. **Don't block the recipe save on image extraction** — if all paths fail, save with `image_missing: true` and report gracefully. Don't trap the user in a paste loop.
4. **Don't infer filenames from URLs** — recipe URLs often have query strings, hashes, or generic names like `1200x675.jpg`. Always derive filename from the recipe title.
5. **Don't overwrite existing attachments without the `-2` suffix** — two unrelated recipes called "Chicken Curry" should produce two separate image files, not silently overwrite each other.
6. **Don't fetch images larger than 10 MB** — abort the download if Content-Length exceeds this. Some sites serve absurdly large originals.

## Audit integration

The vault audit script at `{VAULT_ROOT}\_audit_recipes.py` should recognize:

- `image:` as a valid frontmatter field, with value matching `attachments/{filename}.{ext}`
- `image_source:` as a valid frontmatter field, with values `scraped`, `user-provided`, `generated`, or `none`
- `image_missing:` as a valid frontmatter field, with boolean value
- That `image:` and `image_missing: true` are mutually exclusive — flag any recipe that has both
- That every `image:` path points to a file that actually exists in `attachments/` — flag broken references
