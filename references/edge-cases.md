# Edge Cases

This file documents rare situations the standard workflows can't handle cleanly. Load this only when one of the workflow files (`web-workflow.md`, `video-workflow.md`) explicitly points you here — don't read it preemptively.

## Video has no description recipe AND no transcript

Symptom: Step 2V Round Trip 1 returns a description with no recipe content (just affiliate links and a blurb), AND Round Trip 2 returns `{error: "no Show transcript button"}` or similar. This typically happens with very new uploads (auto-captions not generated yet), monetization-restricted videos, or videos with creator-disabled captions.

The confidence gate will fire on every step because there's no source for ingredients, technique, times, or servings. Don't try to extract anything — instead, ask the user how to proceed:

> The video [TITLE] doesn't have an accessible transcript and the description doesn't include a recipe card. Three options:
> 1. Cancel — skip this recipe
> 2. Save with `[needs detail from video]` placeholders — useful as a stub you fill in later
> 3. Tell me the recipe yourself (paste ingredients and steps) — I'll save with you as the source

## Video transcript is in non-English

Symptom: Round Trip 3 returns transcript text that's clearly not English. Common cases: Marion's Kitchen Thai-language uploads, Maangchi's Korean-narrated videos, French/Spanish/Italian regional cooking channels.

Read the transcript in the source language (you can — your training data covers most major languages). Translate ingredients and instructions into English for the vault file, since the user reads English. Note the original language in the source attribution:

```markdown
### Source
Recipe from [Channel Name] · "[Video Title]" (YouTube) · transcript translated from [language]
```

Don't translate the recipe title itself — keep both versions in the title field if the dish has a recognized native name:

```yaml
title: "Pad Kra Pao (ผัดกะเพรา)"
```

Or just the English version if the native name isn't well-known.

## Long video with multiple recipes (compilation videos)

Symptom: The transcript covers more than one distinct recipe. Examples: "5 Easy Chicken Dinners", "8 Sauces in 10 Minutes", "Meal Prep Sunday: 4 Lunches".

Confirmation is required before saving more than 2 recipes from one video, even with the user's earlier `/add-recipe` command. Saving 8+ files at once is a meaningful action that warrants a check.

Offer the user:

1. **Save all** — proceed with all recipes, one file each, in the appropriate folders
2. **Save a subset** — user picks which ones (often 1-2 caught their eye)
3. **Save one as a test first** — useful for unfamiliar channels; user can verify quality before committing

For compilations, the chapter timestamps in the YouTube description are usually the cleanest way to split. Each chapter's transcript range becomes one recipe.

## Web fetch returns a video page

Symptom: User passed a URL that didn't match the video-URL detection rules (Step 0), but `web_fetch` returned content suggesting it's actually a video. Examples: a recipe blog that embeds an Instagram Reel, a TikTok URL with a non-standard host, or YouTube URLs with unusual paths (`youtube.com/embed/...`).

Switch to the video workflow. Tell the user briefly:

> That URL is actually a video — switching to the video extraction path.

Then load `references/video-workflow.md` and continue from Step 1V.

## TikTok/Reels with minimal text

Symptom: Step 2V succeeds but the description is one sentence and there's no transcript (TikTok and Instagram don't reliably expose transcripts the way YouTube does). The on-screen text overlays are often the only recipe content.

For Claude in Chrome, try `get_page_text` to capture overlays — most platforms render overlay text as DOM elements, not just video frames. If that's empty, the on-screen content is in the video frames and Claude can't read it.

When this happens:

- Capture whatever the creator's caption says (usually a short hook + recipe summary)
- Save the recipe with placeholders for missing detail
- Confidence gate will fire — surface to user with a note that short-form video extraction is limited
- Suggest the user look at the video themselves and paste ingredients/steps

Short-form videos often skip explicit timing and servings entirely. Confidence gate firing is normal here, not an error.

## Web page is paywalled or behind aggressive bot protection

See `references/web-workflow.md` Step 1W.5 for the standard handling. If both `web_fetch` and Claude in Chrome (when the user opts in) fail, the recipe isn't extractable from this URL. Suggest:

- Pasting the recipe text directly
- Finding a different URL for the same recipe (food blogs frequently copy each other; the same recipe often exists on a non-paywalled site)
- Using the print version of the page (many sites have `?print=1` or `/print` URLs that bypass paywalls)

## Done — return to wherever you came from

This file is reference-only — no workflow continues from here. Return to the workflow file that pointed you here (`web-workflow.md` or `video-workflow.md`) and continue from where you left off.
