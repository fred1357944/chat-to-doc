# Grok session files (export source)

- Base: `$GROK_HOME/sessions` (default `~/.grok/sessions`)
- Group: URL-encoded absolute cwd → e.g. `/Users/me/proj` → `%2FUsers%2Fme%2Fproj`
- Session: `<group>/<session-id>/chat_history.jsonl`

**Preferred export source:** `chat_history.jsonl` — full assistant `content` text per turn.

**Authoritative for resume:** `updates.jsonl` (chunk stream). This skill does not reassemble chunks unless you add that fallback later.

Docs: `~/.grok/docs/user-guide/17-sessions.md`

Optional markers in assistant replies:

```markdown
<!-- doc-export:start -->
… body to save …
<!-- doc-export:end -->
```

Use `--which markers` to extract only that region.