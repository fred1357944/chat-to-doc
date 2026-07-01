---
name: chat-to-doc
description: >
  Save assistant markdown already produced in the current chat by extracting from Grok
  session files (chat_history.jsonl)—do NOT re-Write the full body. Triggers: 存成 md,
  寫成文件, 存檔, save as markdown, export to docs, 從對話複製, chat-to-doc.
---

# chat-to-doc

**IRON RULE:** If the user wants a `.md` and the content already appeared in this session, **run the export script**. Do not paste or `Write` the long body again (token waste + drift).

## Gate (agent)

1. User asks to persist as document (`存成.md`, `寫成文件`, `存檔`, etc.).
2. **Prefer export** when the target content was already an assistant reply in this session.
3. **Downgrade to Write/generate** only when: no Grok session on disk, user wants a *new* summary, or user explicitly says rewrite/精簡.

## One command (default)

From repo root (`--cwd` defaults to `pwd`):

```bash
python3 ~/.grok/skills/chat-to-doc/scripts/export_chat_to_md.py \
  --out docs/TARGET.md \
  --title "Human title" \
  --which last-substantial
```

| `--which` | Use when |
|-----------|----------|
| `last-substantial` (default) | Skip short acks ("已寫入"); take last reply ≥ `--min-chars` (300) |
| `longest` | Big report / analysis in the thread |
| `contains` | `--contains "## 專案診斷"` — match section heading |
| `index` | `--index 1` — Nth assistant text message (0-based) |
| `markers` | Body wrapped in `<!-- doc-export:start/end -->` |

Optional: `--session-id UUID`, `--transcript path/to/chat_history.jsonl`, `--strip-frontmatter`, `--dry-run`.

## Agent workflow

1. Parse **out path** and **title** from user message (default title = filename stem).
2. Pick **selection rule**: default `last-substantial`; if user said "剛才那份商業化建議" use `contains` or `longest`; if markers present use `markers`.
3. Run script; on success reply briefly: path, line count, `message_index`, rule — **no body in chat**.
4. On failure (`error: no assistant message…`): ask one clarifying question OR use `--dry-run` to list indices; last resort `Write`.

## Placeholders

Template: `templates/doc-with-frontmatter.md.tpl` — `{{TITLE}}`, `{{DATE}}`, `{{OUT_PATH}}`, `{{BODY}}`.

Override with `--template path/to.tpl`.

## Paths

See `references/grok-sessions.md`. Latest session for current cwd = default when `--session-id` omitted.

## Claude Code (optional)

Same script under `~/.claude/skills/chat-to-doc/`. Grok `chat_history.jsonl` is v1; Claude JSONL export can be added later—until then, pass `--transcript` if user provides a path.

## Anti-patterns

- Rewriting the document in chat then `Write` — forbidden for existing content.
- Paraphrasing on export — script copies bytes verbatim.
- Silent failure — always print script stderr or suggest `--which index` + `--dry-run`.