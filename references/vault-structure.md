# Vault Structure

This file describes the folder organization of the Obsidian recipe vault. Load this in SKILL.md Step 3 to pick the target folder for a new recipe.

## Vault root

```
{VAULT_ROOT}\
```

Recipes are saved as markdown files directly inside one of the category folders below. There's no nesting beyond that — every recipe is exactly one level deep from the vault root.

## Category folders

Pick based on the **primary** cooking method. If a recipe uses multiple methods, the primary one is the longest or most temperature-critical step (an air-fryer entrée that uses a stovetop pan to make sauce is still an Air Fryer recipe).

| Folder | When to use |
|---|---|
| `Air Fryer` | Primary cooking in air fryer |
| `Instant Pot` | Pressure cooker, Instant Pot, OR slow cooker (treated as synonymous in this vault) |
| `Wok` | Wok stir-fry dishes |
| `Stovetop` | General stovetop (pan, pot, skillet) |
| `Baked Food` | Oven-baked dishes (incl. sheet-pan dishes, casseroles, baked chicken, pizza) |
| `Fried foods` | Deep-fried dishes |
| `Cast Iron Pan` | Recipes specifically calling for cast iron |
| `Deserts` | Desserts (folder is misspelled — leave as-is) |
| `Spices and Sauces` | Standalone sauces, pastes, condiments, dressings |
| `Other` | Doesn't fit above (raw salads, no-cook, fermented things, etc.) |

### Slow cooker = Instant Pot (special rule)

Slow cooker recipes go in the `Instant Pot` folder with the `method/instant-pot` tag. The user treats these as synonymous because almost every Instant Pot has a slow-cook mode and almost every slow-cooker recipe can be adapted. If the title explicitly says "Slow Cooker [X]", add `method/slow-cooker` as a second method tag, but the folder is still `Instant Pot`.

### Misspelled folder name (don't fix it)

The desserts folder is `Deserts`, not `Desserts`. This typo predates the vault audit and is now baked into 30+ recipes' file paths. Don't fix it on a per-recipe basis — fixing one breaks Obsidian's existing wikilinks. If the user wants to rename the folder, that's a vault-wide migration handled separately.

## User overrides

If the user specifies a category in their `/add-recipe` request — examples:

- "add this to my wok recipes: ..."
- "save to spices and sauces: ..."
- "this should go in instant pot: ..."

— honor that over the auto-detected folder. The user knows their vault better than the cooking-method heuristic does.

## Auto-detection edge cases

A few cooking methods have non-obvious folder mappings:

- **Sheet-pan recipes** → `Baked Food` (sheet pan is bake-adjacent; no `Sheet Pan` folder exists)
- **No-cook recipes** (raw salads, ceviche, ice cream bases) → `Other`
- **Cold pasta salads** → `Other` (the pasta is cooked, but the assembly is cold and the dish is salad-shaped)
- **Pizza** → `Baked Food` (regardless of dough technique; pizza is fundamentally a baked dish)
- **Smoothies** → `Other` (the `Vitamix`/`Sodamaker` folders exist for some users but are rare in this vault)

If a recipe genuinely doesn't fit any folder, use `Other` and let the user move it manually if needed. Don't create new folders.

## Periodic vault maintenance

The vault root has two scripts for periodic tag-quality auditing:

- `_audit_recipes.py` — read-only scan that produces `_AUDIT_REPORT.md` and `_AUDIT_FIXES.json`. Run from the vault root: `python _audit_recipes.py .`
- `_apply_fixes.py` — applies fixes from the JSON, with backup, drift detection, and rollback. Run with `--dry-run` first to preview.

The audit script's tag rules should match the rules in `references/tagging-rules.md`. If you change one, change the other to keep them in sync — drift between them means the audit will flag recipes the skill considers correctly tagged.

If the user mentions tag rot, asks for an audit, or notices the vault has gotten messy, point them at these scripts or run them yourself.

## Done — return to SKILL.md

After picking the folder, return to SKILL.md Step 4 (write the file).
