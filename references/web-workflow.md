# Web Recipe Workflow

This file describes how to fetch and extract recipe data from web URLs (recipe blogs, cooking sites, etc.). For video URLs (YouTube, TikTok, Instagram Reels, Vimeo), use `references/video-workflow.md` instead.

After this workflow produces extracted recipe data, return to SKILL.md Step 2 (tagging) and continue from there.

## Step 1W: Fetch the recipe page

Use `web_fetch` to retrieve the page content:

```
web_fetch: [URL provided by user]
```

Recipe sites are usually well-behaved — most monetize via ads rather than paywalls, and `web_fetch` succeeds without anti-bot bypass. The known problem cases are NYT Cooking, Bon Appétit, America's Test Kitchen, and other paywalled outlets, plus a small set of sites behind aggressive Cloudflare or DataDome.

## Step 1W.5: Detect blocks (when web_fetch returns blocked content)

If `web_fetch` returns any of the following, the page is blocked and you need to escalate:

- HTTP status 403, 429, or 503
- A response body containing `cf-browser-verification`, `Just a moment`, `Checking your browser`, `Attention Required`, or similar bot-check strings
- A response under 2 KB (real recipe pages are 50–200 KB)
- A response with no recipe-shaped content: no `<h1>`, no ingredient-list elements, no JSON-LD `Recipe` payload

When blocked, tell the user what you found and offer the alternatives:

> The fetch for [URL] came back as [N bytes / Cloudflare challenge / HTTP 403]. The page is blocking direct fetches. Three options:
> 1. Paste the recipe text here — fastest
> 2. Use Claude in Chrome to load the page in your browser (slower, requires permission to drive the browser)
> 3. Skip — try a different URL for the same recipe (food blogs often have copies)

Don't escalate to Claude in Chrome silently. Browser automation is a meaningfully bigger ask than an HTTP fetch and should be opt-in.

If the user picks option 2 (Chrome), see `references/video-workflow.md` Step 1V for the tool-loading pattern. The same `tool_search` → `select_browser` → `tabs_context_mcp` → `navigate` → `get_page_text` chain works for any URL, not just YouTube. After getting the page text, return here for Step 2W.

## Step 2W: Extract recipe data

From the fetched page (or pasted text), extract:

- **Title** — Clean, descriptive recipe name. Include the common name and any alternate/native name in parentheses (e.g., `"Pork & Holy Basil Stir-fry (Pad Kra Pao)"`).
- **Description** — 1–2 sentence summary of the dish.
- **Ingredients** — Grouped into logical sub-sections (Main, Sauce, Marinade, For Serving, etc.).
- **Instructions** — Numbered steps, each with a bold label and clear directions.
- **Prep time, cook time, total time, servings.**
- **Notes** — Tips, substitutions, background info from the source.
- **Source URL** — The original URL.

### Where to look in the page

Modern recipe sites (anything built on WP Recipe Maker, Tasty Recipes, or similar plugins) embed structured data as JSON-LD in a `<script type="application/ld+json">` tag with `@type: "Recipe"`. This is the highest-fidelity source: it has clean ingredient lists, structured instructions, and explicit prep/cook/total times. Use it when present.

If JSON-LD isn't there, fall back to parsing the visible HTML — most recipe blogs use predictable class names (`.wp-block-recipe-card-ingredients`, `.tasty-recipes-instructions`, etc.). The page itself is also fine to read holistically when the structure is unusual.

### What about confidence checking?

Web sources do NOT need the confidence-gate logic that video sources require. Structured data on recipe sites is reliable enough to extract and save without a user-review step. The confidence gate (Step 4V in the video workflow) exists because spoken video transcripts often have vague quantities, missing technique details, or transcription errors — those problems don't apply to written recipe pages.

The exception: if a web fetch returned a paywalled page where you can see the title and description but not the ingredients, don't fabricate the missing parts. Tell the user the page was partially blocked and ask them to paste the rest, or skip the recipe.

## Done — return to SKILL.md for image extraction

You should now have:
- Title, description, ingredients (grouped), instructions (numbered with labels)
- Prep/cook/total time and servings (when stated)
- Notes from the source
- Source URL

Return to **SKILL.md Step 1.5** for hero image extraction (load `references/image-extraction.md` and invoke `scripts/extract_image.py --url <source-url> --slug <slug>`). After image extraction, continue to SKILL.md Step 2 (tagging).
