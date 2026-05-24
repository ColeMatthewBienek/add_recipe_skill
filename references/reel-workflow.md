# Reel Recipe Workflow (Short-Form Social Video)

This file describes how to extract recipe data from short-form social video URLs: Instagram Reels & Posts, TikTok, Facebook Reels, and Vimeo. For YouTube long-form and Shorts, use `references/video-workflow.md`. For web recipes, use `references/web-workflow.md`.

The core insight: short-form cooking content is rarely worth transcribing from audio first. Creators put the recipe in **captions** (often verbatim), in **linked blog posts** (proper schema.org markup), or as **on-screen text overlays**. Audio transcription is a last resort, not the default.

Walk the priority chain below. Stop as soon as you have a complete, high-confidence recipe.

After this workflow produces extracted recipe data and clears the confidence gate, return to SKILL.md Step 2 (tagging) and continue from there.

## Constraint: public content only

Only use publicly available content or user-provided screenshots/files. Do not bypass logins, private accounts, rate limits, paywalls, or platform protections. If a reel is private, login-walled, or deleted, jump to Step 6R (ask the user) immediately.

## Table of contents

1. Step 1R — Classify the source
2. Step 2R — Caption / description (priority 1)
3. Step 3R — Linked original recipe page (priority 2)
4. Step 4R — Audio transcript (priority 3)
5. Step 5R — On-screen text / screenshot OCR (priority 4)
6. Step 6R — User clarification fallback (priority 5)
7. Step 7R — Normalize and build the RecipeDraft
8. Step 8R — Confidence check (gate for confirmation flow)
9. Step 9R — Frontmatter additions for reel sources

## Step 1R: Classify the source

Normalize the URL (strip tracking params, expand shorteners like `fb.watch/`) and identify the platform:

| URL pattern | Platform |
|---|---|
| `instagram.com/reel/`, `instagram.com/p/`, `instagram.com/tv/` | `instagram` |
| `tiktok.com/@*/video/`, `vm.tiktok.com/` | `tiktok` |
| `facebook.com/reel/`, `facebook.com/share/r/`, `fb.watch/`, `facebook.com/*/videos/` | `facebook` |
| `vimeo.com/` | `vimeo` |

Record platform and accessibility status. If the URL resolves to a login wall or "content not available" page, mark `accessibility: login-walled` and jump to Step 6R.

## Step 2R: Caption / description (priority 1)

This is usually the highest-confidence source. Creators who care about being followed write the recipe in the caption.

### Fetch strategy by platform

**TikTok** — The cleanest path. Most TikTok captions are accessible via standard page metadata:

1. Use the Claude in Chrome tools (load via `tool_search` with query `chrome browser navigate page javascript` — same pattern as video-workflow.md Step 2V).
2. `browser_batch`: navigate + `get_page_text`. The caption appears in visible page text near the video.
3. SPA retry caveat applies: TikTok is JS-heavy. If first `get_page_text` returns empty, call it again.

**Instagram Reels & Posts** — Trickier because IG aggressively gates content:

1. Try `browser_batch` navigate + `get_page_text` first. If the user is logged into IG in their browser, the caption renders.
2. If the page returns a login wall, do NOT attempt to bypass. Drop to Step 5R or 6R.
3. The caption is typically the first long text block after the username/handle.

**Facebook Reels** — Most hostile of the four:

1. `browser_batch` navigate + `get_page_text`. Some public reels render the caption inline; many do not.
2. If the page shows a login overlay, skip and try Step 3R (linked page) using whatever URL fragments are visible in metadata, then drop to Step 6R.

**Vimeo** — Usually easy. Caption/description is in `og:description` meta and in the page body. `get_page_text` is sufficient.

### What to extract from the caption

Parse the caption text for:
- Recipe title (often the first line or a bold/emoji-prefixed line)
- Ingredient list — look for line-broken lists, often prefixed with bullets, dashes, or emoji (•, –, 🥩, 🧄, etc.)
- Numbered or sequential steps (1. / 2. / Step 1 / "First, ..." / "Then, ...")
- Serving size, prep/cook time, temperature (when explicitly stated)
- Creator notes, tips, substitutions
- Any URLs (capture for Step 3R)

If the caption contains a complete recipe (ingredients with amounts + steps), you can proceed directly to Step 7R. Skip Steps 3R–6R.

If the caption is just a teaser ("Full recipe at the link!" or "Comment WORD for the recipe"), capture the title and any visible info, then continue to Step 3R.

## Step 3R: Linked original recipe page (priority 2)

If the caption contains a URL (or the creator's bio link is mentioned), this is almost always the best source — creators link to their own blog where the recipe lives in proper structured markup.

### Resolve and fetch

1. Extract URLs from the caption text. Common patterns: `https://...`, `bit.ly/...`, `linktr.ee/...`, `beacons.ai/...`.
2. If the URL is a link aggregator (Linktree, Beacons, Stan.store, etc.), `web_fetch` it and look for the link whose anchor text matches the recipe name or contains words like "recipe", "blog", "full recipe".
3. `web_fetch` the resolved recipe page.

### Parse the page

Prefer structured data over visible text:

1. **JSON-LD `schema.org/Recipe`** — search the fetched HTML for `<script type="application/ld+json">` blocks. Parse JSON, look for `@type: "Recipe"`. Fields you want: `name`, `recipeIngredient`, `recipeInstructions`, `recipeYield`, `prepTime`, `cookTime`, `totalTime`, `image`.
2. **Microdata** — `itemtype="http://schema.org/Recipe"` with `itemprop` attributes.
3. **OpenGraph** — `og:title`, `og:description`, `og:image` as fallbacks.
4. **Visible page text** — last resort. Many food blogs have a "Jump to Recipe" anchor; the structured recipe usually follows.

This step is the same logic as `references/web-workflow.md`. If a linked recipe page resolves cleanly, you can effectively hand off to that workflow — extract the recipe from the linked page exactly as if the user had passed that URL directly. Note both URLs in frontmatter (`source` = the linked page, `video_url` = the reel).

If no usable URL is in the caption, or all URLs 404, continue to Step 4R.

## Step 4R: Audio transcript (priority 3)

Only reach here if the caption was incomplete and there's no linked recipe page. Audio transcription is expensive in time and quality — narration typically skips exact measurements.

### Strategy

For **Vimeo and Facebook**, native captions are usually not available. Skip to Step 5R or 6R unless the user has explicitly enabled a local Whisper pipeline.

For **TikTok**, auto-generated captions exist when the creator enabled them:
1. In the Chrome tab, check if a CC button is visible on the video player.
2. If yes, use `javascript_tool` to scrape rendered caption text (similar pattern to `yt_transcript_grabber.js` but adapted for TikTok's DOM).
3. If no, skip to Step 5R.

For **Instagram Reels**, captions are sometimes auto-generated and visible as an overlay toggle:
1. Check for a "View captions" / closed-caption toggle on the player.
2. If present, scrape via `javascript_tool`. If absent, skip to Step 5R.

### What to extract from a transcript

If you got a transcript:
- Narrated quantities ("about a tablespoon", "two cloves of garlic")
- Order of operations ("first I'm going to...", "then I add...")
- Temperatures and timing ("bake at 400 for 20 minutes")
- Creator commentary about technique

**Hard rule (inherited from `video-workflow.md`):** narration often skips exact measurements. Mark every vague quantity ("a splash", "a good amount", "until it looks right") as an issue with `confidence: low` for that ingredient. Do not invent numbers.

If a transcript fills the gaps from Step 2R/3R, proceed to Step 7R. Otherwise continue to Step 5R or 6R.

## Step 5R: On-screen text / screenshot OCR (priority 4)

Useful when the creator displays ingredients as on-screen text overlays (very common in TikTok meal-prep content) or when the recipe is in the comments and the user provides a screenshot.

### Two paths

**User provided a screenshot:** Use Claude's native vision — read the image directly from `/mnt/user-data/uploads/` or the path the user shared. Extract visible text in reading order. This is fast and accurate; no OCR library needed.

**No screenshot, but on-screen text in the video:** This is where you'd sample frames and run OCR. Currently this skill does NOT have a frame-sampling pipeline — do not invent one. Instead, ask the user:

> The recipe appears to be in on-screen text overlays. Can you screenshot the frames with the ingredients and instructions and paste them here?

After receiving screenshots, extract text via vision and merge with whatever you already gathered.

## Step 6R: User clarification fallback (priority 5)

If after Steps 2R–5R the recipe is still incomplete (or the reel was inaccessible from the start), return the best partial draft to the user with targeted questions. Do not fabricate.

Template:

```
**Couldn't fully extract this reel.**

What I got:
- Title: [extracted or "?"]
- Source: [platform] reel by [creator or "unknown"]
- Caption available: [yes / no / partial]
- Linked recipe page: [URL or "none found"]

What's missing:
- [e.g., "Ingredient quantities — caption says 'some flour, an egg, etc.' with no amounts"]
- [e.g., "Cooking times and temperatures"]

To finish this, you can:
1. Paste the recipe directly into the chat
2. Paste a screenshot of the caption or recipe overlay
3. Share the creator's blog link if you know it
4. Tell me to skip this one
```

Wait for the user's input. Treat their response as a new source and re-enter the pipeline at the appropriate priority.

## Step 7R: Normalize and build the RecipeDraft

Assemble the gathered data into the internal draft structure. The schema (from the original spec):

```ts
type RecipeDraft = {
  title: string;
  sourceUrl: string;
  sourcePlatform: "instagram" | "tiktok" | "facebook" | "vimeo";
  creator?: string;
  imageUrl?: string;
  servings?: number;
  prepTimeMinutes?: number;
  cookTimeMinutes?: number;
  ingredients: Array<{
    raw: string;       // preserve the original line verbatim
    quantity?: string;
    unit?: string;
    item?: string;
    notes?: string;
  }>;
  instructions: string[];
  notes?: string[];
  confidence: "high" | "medium" | "low";
  issues: string[];
};
```

### Normalization rules

- **Preserve `raw` ingredient lines** verbatim. Parse `quantity`/`unit`/`item` only when explicit.
- **Split ingredients from instructions.** Don't merge "Add the salt to the pan" into the ingredient list.
- **Convert shorthand carefully:** `1/2 tsp` → `½ tsp` (use unicode fractions per skill convention), `350°F` stays as-is.
- **Steps are chronological and cookable.** If a step says "make the sauce" but no sauce-making instructions exist anywhere in the sources, that's an issue.
- **Creator tips go in `notes`,** not in core steps unless the tip is required for the recipe to work.
- **Tie temperatures and times to the relevant step,** not floating.
- **Track every issue.** Missing quantities, unclear servings, inaccessible sources, OCR uncertainty — all go in the `issues` array.

### Rank sources by reliability when scoring confidence

| Source quality | Confidence contribution |
|---|---|
| Linked blog with JSON-LD Recipe markup | highest |
| Full caption with quantities + steps | high |
| Transcript with exact quantities | medium |
| OCR / screenshot text | medium |
| Narration-only with vague measurements | low |
| User-pasted text (verbatim recipe) | high |

Final `confidence` is the floor of the contributing sources — if any required component came from a `low` source, the whole draft is `low`.

## Step 8R: Confidence check — gate for confirmation flow

Before tagging and saving, evaluate the draft. Confirmation is required if **any** of these fire:

| Trigger | Why |
|---|---|
| `confidence: low` | Self-evident |
| `issues` array is non-empty | Each issue is a known gap |
| ≥1 ingredient has a vague quantity ("a splash", "to taste") with no clarification | Unusable without amounts |
| Any instruction step is reduced to a label only with no how-to | Step is missing the how |
| Total time AND servings both undetermined | Two key frontmatter fields missing |
| Title was inferred rather than extracted | Filename matters |
| Multiple distinct recipes detected in one reel | User must pick which one |

If **none** fire, proceed straight to SKILL.md Step 2 (tagging). No confirmation needed.

If **any** fire, present the draft to the user for review BEFORE writing. Use the same format as `video-workflow.md` Step 5V (⚠️ flags on uncertain items, "Save as-is, edit, or cancel?").

### Multi-recipe reels

Compilation reels ("3 meal-prep lunches!") trigger the same confirmation as multi-recipe videos in `video-workflow.md`: ask before saving more than 2 recipes from one reel. Offer save-all / save-subset / save-one-as-test.

## Step 9R: Frontmatter additions for reel sources

Reel sources inherit the video-source frontmatter additions (full template in `references/file-format.md`), with one nuance:

- `video_url` — the reel URL
- `source` — if Step 3R resolved a linked blog page, this is that blog URL; otherwise same as `video_url`
- `creator` — the creator handle and/or display name (e.g., `@mealprepqueen / Sarah Chen`)
- `source_platform` — `instagram` | `tiktok` | `facebook` | `vimeo` (new field — helps audit scripts filter)
- `extraction_confidence` — `high` | `medium` | `low` (new field — auditable record of how trustworthy this entry is)
- `extraction_issues` — list of issue strings if any (new field — empty array if none)
- `calories` (optional) — per serving, only if explicitly stated
- `protein` (optional) — grams per serving, only if explicitly stated

The `source_platform`, `extraction_confidence`, and `extraction_issues` fields are new to the vault — they're already noted in the SKILL.md "Important notes" so the audit scripts can be updated to recognize them on the next pass.

## Done — return to SKILL.md for image extraction

You should now have:
- Title, description, ingredients (grouped, with `raw` lines preserved), instructions (numbered with labels)
- Servings and time fields (when stated)
- Notes from the creator
- Source URL, video_url, source_platform, creator
- `extraction_confidence` and `extraction_issues` populated honestly
- Optional calories/protein (when explicitly stated)
- All confidence-gate triggers either cleared or confirmed by the user

Return to **SKILL.md Step 1.5** for hero image extraction. For reel sources, the image priority is:

1. JSON-LD `image` field from a Step 3R linked page (highest quality)
2. `og:image` from the reel page itself
3. A still frame the user pastes
4. Graceful fallback — `image_missing: true`

Then continue to SKILL.md Step 2 (tagging).
