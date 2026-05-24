# Examples

These files show what the skill produces for two real-world inputs.

| File | Source | Notes |
|---|---|---|
| `sample-web-recipe.md` | Web blog (JSON-LD Recipe schema) | Image auto-extracted via `og:image` chain |
| `sample-reel-recipe.md` | Facebook reel (login-walled) | Body recovered via user-paste fallback; image scraped via `facebookexternalhit` UA |

Look at the YAML frontmatter to understand the contract. The skill's `vault-tools/audit_recipes.py` validates that every recipe in your vault conforms.
