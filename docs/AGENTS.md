# Installing add-recipe on different agent platforms

The skill itself is just markdown and Python — there's nothing Claude-specific in `SKILL.md` or the references. What changes between platforms is *how the skill gets loaded* and *what tools the agent calls during execution*.

This guide walks through five environments. Pick yours, follow the install, then jump to [Tool mapping](#tool-mapping) to understand how the workflow translates.

## Claude Code (Anthropic CLI)

```bash
git clone https://github.com/ColeMatthewBienek/add_recipe_skill.git ~/.claude/skills/add-recipe
```

The frontmatter at the top of `SKILL.md` (`name: add-recipe`, `description: ...`) is what Claude Code uses to auto-trigger the skill when the user types `/add-recipe` or pastes a recipe URL.

Set your vault root:

```bash
# Add to your shell rc
export RECIPE_VAULT_ROOT="$HOME/Documents/Obsidian/MyRecipes"
```

Verify:

```bash
ls ~/.claude/skills/add-recipe/SKILL.md
```

In a Claude Code session, type `/add-recipe` and a URL — Claude Code will find the skill via its frontmatter.

## Claude.ai (web/desktop, custom Skills)

1. In Claude.ai, go to **Settings → Skills → Create Skill**.
2. Upload `SKILL.md` as the skill file.
3. Upload the contents of `references/` and `scripts/` as supporting files (Claude.ai loads them via Skill tool calls).
4. Skills cannot read environment variables in this environment. You'll need to edit `SKILL.md` and replace `{VAULT_ROOT}` with your actual vault path, *and* publish the skill to a sandbox that has filesystem access to that path (typically a project workspace).

If your Claude.ai setup doesn't have filesystem access at the vault path, the skill can still generate the recipe markdown — you'll just copy/paste the output into Obsidian manually.

## Cursor

Cursor uses `.cursor/rules/*.mdc` files as project rules. To make `add-recipe` available in a Cursor project:

```bash
mkdir -p .cursor/rules
cp ~/path/to/add_recipe_skill/SKILL.md .cursor/rules/add-recipe.mdc
```

Add a frontmatter `globs:` line at the top to trigger on recipe-like inputs, or `alwaysApply: false` for manual invocation:

```yaml
---
description: Add web recipes and cooking videos to Obsidian vault
alwaysApply: false
---
```

Cursor doesn't auto-load the `references/` folder. Either:
- (a) reference paths to the files in `SKILL.md` and let Cursor's "read file" tool pull them on demand, or
- (b) inline the most-used references (`tagging-rules.md`, `file-format.md`) into `add-recipe.mdc` for cuts on round-trips.

## GitHub Copilot (Chat / Workspaces)

Copilot reads `.github/copilot-instructions.md` for repo-scoped instructions. For an Obsidian vault repo:

```bash
mkdir -p .github
cat path/to/add_recipe_skill/SKILL.md >> .github/copilot-instructions.md
```

Copilot's tool surface is more limited than Claude Code — there's no skill-routing system. You'll invoke the workflow manually by pasting `SKILL.md` into the chat as a system prompt, or by asking Copilot to follow the rules in `.github/copilot-instructions.md` step by step.

## Generic LLM agent (OpenAI Assistants, custom MCP host, Llama-based runner, etc.)

The skill is structured so it can be driven by any agent that has:

- Filesystem tools (`Read`, `Write`, `Edit`, `Glob`, `Grep`) or equivalents
- HTTP fetch (`WebFetch` or curl-like)
- (Optional) Web search for finding mirror posts when a primary source is gated
- (Optional) Browser automation for SPA-heavy sites (TikTok, Instagram)

Minimum integration:

1. Load `SKILL.md` into the agent's system prompt or context window.
2. When the user invokes the skill, the agent reads `SKILL.md`, classifies the URL, and reads the corresponding `references/*.md`.
3. The agent runs `scripts/extract_image.py` and `scripts/yt_fetch.py` via shell tool.
4. The agent writes the resulting markdown to `$RECIPE_VAULT_ROOT/{Category}/{Recipe Title}.md`.

See [docs/ARCHITECTURE.md](ARCHITECTURE.md) for the full execution flow.

## Tool mapping

The skill text uses Claude Code's tool names (`Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash`, `WebFetch`, `WebSearch`). For other platforms, the mapping is straightforward:

| Claude Code | Cursor / Codex | Generic |
|---|---|---|
| `Read` | `read_file` | open file, slice lines |
| `Write` | `write_file` | create/overwrite file |
| `Edit` | `edit_file` (search/replace) | apply patch |
| `Glob` | `find_files` | recursive glob |
| `Grep` | `grep_search` | recursive grep |
| `Bash` | `run_terminal_cmd` | shell exec |
| `WebFetch` | `web_search` + URL read | HTTP GET + extract |
| `WebSearch` | `web_search` | search engine query |

Browser-automation tools (`mcp__Claude_in_Chrome__*` in Claude Code, `browser_*` in Cursor) are only needed for the *transcript-grabber* fallback in `references/video-workflow.md` and for the *caption-from-page* path in `references/reel-workflow.md`. The skill is designed so both fall through gracefully when browser tools are unavailable — you'll just get more user-prompt fallbacks for short-form video.

## What gets "Claude-specific" if you read carefully

The skill text references a few Claude-specific affordances that you may want to adapt:

1. **`/add-recipe` slash command** — only Claude Code interprets this natively. On other platforms, expand to the full text "add this recipe: {url}" or define an alias in your agent harness.
2. **Skill auto-trigger via frontmatter description** — Claude Code reads the `description:` field to decide when to invoke. Cursor/Copilot need explicit invocation.
3. **`browser_batch` and `mcp__Claude_in_Chrome__*` tool names** — these appear in workflow files where the agent might need to navigate a SPA. Replace with your platform's browser-automation tools.

Search the `references/` files for these names if you're porting to a new platform — they're rare and well-isolated.
