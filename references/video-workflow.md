# Video Recipe Workflow (Claude in Chrome)

This file describes how to fetch and extract recipe data from video URLs (YouTube, TikTok, Instagram Reels, Vimeo). For web URLs, use `references/web-workflow.md` instead.

Video extraction goes through the **Claude in Chrome** extension. You navigate the user's connected browser to the video, capture metadata from the page, extract the transcript, and parse recipe content from spoken dialogue. No script invocation, no frame sampling, no audio transcription.

After this workflow produces extracted recipe data and clears the confidence gate, return to SKILL.md Step 2 (tagging) and continue from there.

## Table of contents

1. Step 1V — YouTube fast path (Python, no Chrome)
2. Step 2V — Load Chrome tools (only when fast path is insufficient)
3. Step 3V — Gather source material via Chrome (transcript / non-YouTube videos)
4. Step 4V — Extract recipe data (never invent)
5. Step 5V — Confidence check (gate for confirmation flow)
6. Step 6V — Frontmatter additions for video sources

## Step 1V: YouTube fast path (Python, no Chrome)

**For YouTube URLs only** (`youtube.com/watch`, `youtu.be/`, `youtube.com/shorts/`), try the Python fast path before touching Chrome:

```
python $SKILL_DIR/scripts/yt_fetch.py <url>
```

This returns one JSON line with `title`, `channel`, `upload_date`, `duration_seconds`, and the **full description** in one HTTP GET — no SPA wait, no JS execution, no browser permission prompt. The description is pulled from `ytInitialPlayerResponse.videoDetails.shortDescription` embedded in the page HTML.

**Critical correction to a prior version of this doc:** the JSON-LD `VideoObject` payload on YouTube watch pages frequently has an *empty* `description` field. Don't rely on JSON-LD for the description — use `ytInitialPlayerResponse.videoDetails.shortDescription`, which `yt_fetch.py` does.

### When the fast path is enough

If the description contains a recipe card (ingredients with amounts + a method section — most cooking channels do this), you have everything you need. Skip Step 2V/3V entirely and go straight to Step 4V (extract) → Step 5V (confidence check). Cooking channels that put recipes in descriptions: Marion's Kitchen, Chef Jack Ovens, Joshua Weissman, ChefSteps, most "meal prep" channels.

### When you still need Chrome

Fall through to Steps 2V/3V if any of these hold:
- The URL is **not** YouTube (TikTok, Instagram Reels, Vimeo — none of these have a public-HTML shortDescription)
- `yt_fetch.py` returned `{"ok": false, ...}` (rare — typically only for age-gated or region-blocked videos)
- The description is < 200 chars or has no recipe-shaped content (ingredients + steps), AND you need the transcript to extract the recipe

When falling through, run the fast path *first anyway* — even an empty description gives you the title and channel without needing a Chrome round trip for them.

## Step 2V: Load Chrome tools

Call `tool_search` with the query **`chrome browser navigate page javascript`** (the broader query is important — `chrome browser navigate` alone misses `javascript_tool`, forcing a second ToolSearch round-trip). The relevant tools for this workflow:

- `Claude in Chrome:list_connected_browsers` — list connected browsers
- `Claude in Chrome:select_browser` — pick the browser by deviceId
- `Claude in Chrome:tabs_context_mcp` — get the current tab group (call once, with `createIfEmpty: true` if no tabs exist)
- `Claude in Chrome:tabs_create_mcp` — open a new tab so you don't disturb whatever the user has open
- `Claude in Chrome:navigate` — go to a URL
- `Claude in Chrome:get_page_text` — pull the page including the JSON-LD payload YouTube embeds
- `Claude in Chrome:javascript_tool` — execute JS in the page (used for transcript extraction)
- `Claude in Chrome:browser_batch` — combine navigate + get_page_text in one round trip

If the tools fail to load (extension not installed, no browser connected), tell the user once and stop:

> This is a video URL. Video extraction uses the Claude Chrome extension. Make sure the extension is installed and a browser is connected, then re-run this command.

Do NOT fall back to guessing video contents from the URL or video title alone.

### Browser selection

After `list_connected_browsers`, confirm with the user which browser to use before calling `select_browser` — even when only one browser is connected. This is a Claude in Chrome safety rule. Do this once per session; subsequent calls in the same session don't need re-confirmation.

## Step 3V: Gather source material via Chrome

You're here because Step 1V's Python fast path was insufficient (non-YouTube URL, or YouTube with no recipe in the description and a transcript is needed). The Chrome path is **3 round trips total** for transcript extraction, regardless of video length.

### Round trip 1 — navigate and get visible page text

Use `browser_batch` to combine the navigate with `get_page_text`:

```
browser_batch:
  - navigate { tabId, url: <user URL> }
  - get_page_text { tabId }
```

**SPA retry caveat:** YouTube is a single-page app. The first `get_page_text` after `navigate` often returns `"No text content found. Page may contain only images, videos, or canvas-based content."` because the page hasn't finished rendering. If you get this, call `get_page_text` once more (no batch needed) — the second call almost always succeeds.

For YouTube specifically, prefer `yt_fetch.py` (Step 1V) over `get_page_text` for the description. The visible page text only includes the truncated description (first ~2 sentences before the "...more" expander). The JSON-LD `VideoObject` on YouTube watch pages has an *empty* `description` field — don't try to pull the description from there.

For TikTok / Instagram Reels / Vimeo, `get_page_text` is your primary source.

### `javascript_tool` returns that contain long text or many URLs

The Claude in Chrome safety filter (`[BLOCKED: Cookie/query string data]`) trips on `javascript_tool` returns that look like cookie / query-string payloads — which long YouTube descriptions can resemble. Mitigations, in preference order:

1. **Always return short summaries from `javascript_tool`**, never the full extracted text. Have the JS write the payload to disk via a Blob download (as `yt_transcript_grabber.js` does for transcripts) and read it back via Filesystem.
2. If you need to inspect a value, return only the length and first ~200 chars.
3. If a return still gets blocked, drop to `yt_fetch.py` or a direct Python HTTP fetch — the page is public, no auth needed.

### Round trip 2 — extract transcript and download

Use the script at `scripts/yt_transcript_grabber.js`. Run its contents via `javascript_tool`:

```
javascript_tool: <contents of scripts/yt_transcript_grabber.js>
```

The script clicks the "Show transcript" button, waits for segments to render, builds a transcript string, triggers a Blob download with a **timestamped filename** (`yt_tx_<Date.now()>.txt`), and returns `{filename, length, segments, downloaded: true}`.

**Why timestamped filenames matter.** Without a unique name per call, Chrome may silently fail to overwrite an existing same-named file from a previous session. The JS still resolves with `downloaded: true` but the disk file isn't updated, leading to reading a stale (or empty) transcript. Always use the `filename` returned by the JS for the read-back.

The script's return value will look like:

```json
{
  "filename": "yt_tx_1778289673150.txt",
  "length": 10785,
  "segments": 246,
  "downloaded": true
}
```

If instead you get `{error: "no Show transcript button"}` or `{error: "transcript did not render"}`, captions are likely disabled or YouTube's DOM has changed. Fall back: rely on whatever description text Step 1V (`yt_fetch.py`) already produced. If that has a full recipe card, proceed to Step 4V and let the confidence gate decide. Otherwise jump to `references/edge-cases.md` (the "Video has no description recipe and no transcript" case).

### Round trip 3 — read transcript via Filesystem

```
Filesystem:read_text_file → $DOWNLOADS/<filename returned by JS>
```

`$DOWNLOADS` is the platform's downloads directory (`~/Downloads` on macOS/Linux, `%USERPROFILE%\Downloads` on Windows). If the agent doesn't know the user profile, list the home directory once with the filesystem tool to find it. Don't ask the user.

**Sanity check (cheap, optional):** Before reading, call `Filesystem:get_file_info` on the path. If `size` is 0, the download silently failed — most likely Chrome blocked the auto-download or wrote to a different filename. Re-trigger the JS with a fresh timestamp.

### Why this pattern beats the alternatives

- vs. paginated `window.__tFull.slice(start, end)` calls through `javascript_tool`: that's 16+ round trips for a 30k-char transcript, and `javascript_tool`'s return value caps around 1000 chars so even short transcripts get truncated. Don't do this.
- vs. clicking "Show more" then `get_page_text`: skipped — JSON-LD already has the full description.
- vs. running a Whisper script for audio: no audio extraction, no API calls, and YouTube's native captions are accurate enough.

### Pinned comment

Don't go hunting through comments unless the description and transcript leave something unclear. Most cooking videos put recipe details in the description.

## Step 4V: Extract recipe data — never invent

Source priority, highest fidelity to lowest:

1. **Recipe card / ingredient list in the description** — the creator's deliberate written recipe. Always trust this first.
2. **Pinned comment** — only check if the description left something unclear.
3. **Transcript** — spoken instructions in the creator's words. Fills in technique details when the description has step labels but no how-to.
4. **Title and metadata** — fallback context only (channel, date, etc.).

Extract:

- **Title** — Common name + alternate/native name in parens if applicable.
- **Description** — 1–2 sentence summary.
- **Ingredients** — Grouped logically (Marinade / Sauce / Main / For Serving / etc.).
- **Instructions** — Numbered steps with bold labels.
- **Prep / cook / total time** — Only if stated. Leave blank otherwise.
- **Servings** — Only if stated. Leave blank otherwise.
- **Notes** — Tips, substitutions, background from the creator.
- **Source URL** — The video URL.
- **Creator / Channel** — From the page.

### Hard rule: do not guess at quantities, times, temperatures, or technique details

If the description lists step labels but not the technique (e.g., "Step 6: Coat and fry the riblets" with no detail), pull the technique from the transcript using the matching timestamp range. If the transcript also doesn't cover it, the step body is left as `[needs detail from video]` and the confidence gate fires.

Inferring "standard practice" from training data is forbidden. Fabricated technique details (wrong oil temperature, wrong marinate time, wrong reduction stage) are unsafe and pollute the vault with content that was never in the source. Better to flag the gap and let the user fill it.

### Common transcription artifact corrections

YouTube auto-captions have predictable error patterns. Auto-fix these when you see them:

- `964` / `9 6 4` → `96/4` (lean ground beef ratio)
- `localal` / `local cal` / `low cal cal` → `low cal`
- `KBY jack` → `Monterey Jack`
- `worchers` / `worchester` → `Worcestershire`
- `Frenheit` / `Fhe` / `Fh` → `Fahrenheit`
- `colelaw` → `coleslaw`
- `fusili` → `fusilli`

Read in context to confirm before applying — these are conservative pattern matches, not creative reinterpretations.

## Step 5V: Confidence check — gate for confirmation flow

Before tagging and saving, score the extraction. Confirmation is required if **any** of these fire:

| Trigger | Why |
|---|---|
| ≥1 ingredient has a vague quantity ("a splash", "to taste") with no on-page clarification | Unusable without amounts |
| Any instruction step is reduced to a label only, with no technique details from any source | Step is missing the how |
| Total time AND servings both undetermined | Two key frontmatter fields missing |
| Title is unclear or you had to invent one | Filename matters |
| Cook switched dishes mid-video / video covers multiple recipes | User must pick which one |

If **none** fire, proceed straight to SKILL.md Step 2 (tagging). No confirmation needed.

If **any** fire, present the extracted recipe to the user for review BEFORE writing:

```
**Extracted from video — please review** (low-confidence items flagged with ⚠️)

Title: [extracted title]
Servings: [value or "⚠️ undetermined"]
Total time: [value or "⚠️ undetermined"]

Ingredients:
- 2 tbsp soy sauce
- ⚠️ "a splash" of fish sauce (could not determine amount)
- 3 cloves garlic
...

Instructions:
1. **Press the mushrooms**: [needs detail from video] ⚠️
2. **Make the garlic water**: [transcript content here]
...

Save as-is, edit, or cancel?
```

Wait for the user's response. On "save as-is" (with placeholders intact) or "edit then save" (after the user provides edits), continue to SKILL.md Step 2.

### Multi-recipe videos

Compilation videos like "8 sauces in 10 minutes" or "5 chicken meals" trigger a separate confirmation: ask before saving more than 2 recipes from one video. Even with the user's earlier `/add-recipe` command, saving 8+ files at once is a meaningful action that warrants a check. Offer:

- Save all
- Save a subset the user picks
- Save one as a test first

## Step 6V: Frontmatter additions for video sources

Video sources get extra frontmatter fields. The full template lives in `references/file-format.md`, but the video-specific additions are:

- `video_url` — the original video URL (same as `source` for videos)
- `creator` — the cook or channel name
- `calories` (optional) — per serving, only if explicitly stated by the creator
- `protein` (optional) — grams per serving, only if explicitly stated

Don't add per-step timestamp links unless the transcript was used and you have actual timestamps. Don't fabricate timestamps.

## Done — return to SKILL.md for image extraction

You should now have:
- Title, description, ingredients (grouped), instructions (numbered with labels)
- Servings and time fields (when stated)
- Notes from the creator
- Source URL, video_url, creator
- Optional calories/protein (when explicitly stated)
- All confidence-gate triggers either cleared or confirmed by the user

Return to **SKILL.md Step 1.5** for hero image extraction (load `references/image-extraction.md` and invoke `scripts/extract_image.py --url <video-url> --slug <slug>` — the script handles the YouTube tier chain automatically). After image extraction, continue to SKILL.md Step 2 (tagging).
