# chat-to-doc

Save **already-generated** assistant markdown from a Grok session file—without asking the LLM to `Write` the body again.

[繁體中文介紹與討論過程 →](blog/zh-TW-從對話存檔不必再付一次-token.md)

## Why

When you say 「存成 .md」 after a long reply, many agents re-emit the full document in a `Write` tool call. That costs roughly **1.5k–2k extra output tokens** for a ~4k-character Chinese markdown file—and the text may **drift** from what you saw in chat.

`chat-to-doc` reads Grok’s on-disk `chat_history.jsonl`, extracts the assistant message you want, applies an optional frontmatter template, and writes the file. The model only runs a short shell command.

## Requirements

- Python 3.10+
- [Grok Build](https://github.com/xai-org/grok-cli) (or compatible) sessions under `$GROK_HOME/sessions` (default `~/.grok/sessions`)

## Quick start

```bash
python3 scripts/export_chat_to_md.py \
  --cwd "$(pwd)" \
  --out docs/my-note.md \
  --title "My note" \
  --which longest
```

### Selection rules (`--which`)

| Value | Meaning |
|--------|---------|
| `last-substantial` (default) | Last assistant reply with length ≥ `--min-chars` (300) |
| `longest` | Longest assistant reply in the session |
| `contains` | Last reply containing `--contains "substring"` |
| `index` | `--index N` (0-based assistant text message) |
| `markers` | Extract `<!-- doc-export:start -->` … `<!-- doc-export:end -->` |

Other flags: `--session-id`, `--transcript path/to/chat_history.jsonl`, `--template`, `--strip-frontmatter`, `--dry-run`.

## Install as an agent skill

Copy the skill into your agent skills directory:

```bash
# Grok Build
mkdir -p ~/.grok/skills/chat-to-doc
cp -R skill/SKILL.md scripts templates references ~/.grok/skills/chat-to-doc/

# Claude Code (optional)
mkdir -p ~/.claude/skills/chat-to-doc
cp -R skill/SKILL.md scripts templates references ~/.claude/skills/chat-to-doc/
```

Invoke with phrases like: **存成 md**, **寫成文件**, **save as markdown**, **從對話複製**.

## Session layout

See [references/grok-sessions.md](references/grok-sessions.md). Grok docs: `~/.grok/docs/user-guide/17-sessions.md`.

## Blog

- [從對話存檔，不必再付一次 token（繁中）](blog/zh-TW-從對話存檔不必再付一次-token.md)

## License

MIT — see [LICENSE](LICENSE).