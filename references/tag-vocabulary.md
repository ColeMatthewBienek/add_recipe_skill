# Manual Tag Vocabulary

Shorthand tokens the user can pass on the `/add-recipe` command line. These get expanded to fully-qualified tags and merged with auto-detected tags (deduped).

To add a new shorthand: append one row to the table below. No code changes required — SKILL.md Step 0 reads this file.

## Shorthand → tag map

| Shorthand token | Expands to | Notes |
|---|---|---|
| `meal-prep` | `prep/meal-prep` | Recipe is batch-cookable and stores well. See `tagging-rules.md` for the full criteria. |

## How matching works

- Tokens are matched **case-insensitively** against the "Shorthand token" column.
- Tokens that don't match any row are **not silently dropped** — they trigger a confirmation prompt (see SKILL.md Step 0).
- Manual tags **add to** auto-detected tags; they never replace them. Duplicates are removed after merge.

## Adding a new shorthand

1. Decide the fully-qualified tag (e.g., `prep/freezer-friendly`).
2. If the namespace (`prep/`) is new, add it to `_audit_recipes.py`'s `VALID_PREPS`-style set.
3. If the tag itself is new within an existing namespace, document its criteria in `tagging-rules.md`.
4. Add a row to the table above.

The shorthand should be the obvious lowercase-kebab form of the tag's last segment (e.g., `prep/meal-prep` → `meal-prep`). When the obvious form would collide with a different namespace's shorthand, qualify it (e.g., `prep-quick` vs. `method-quick`).
