#!/usr/bin/env python3
"""Export assistant markdown from a Grok session without re-emitting via the LLM."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote


MARKER_START = "<!-- doc-export:start -->"
MARKER_END = "<!-- doc-export:end -->"


def grok_home() -> Path:
    return Path(os.environ.get("GROK_HOME", Path.home() / ".grok"))


def encoded_cwd(cwd: str) -> str:
    return quote(os.path.abspath(cwd), safe="")


def resolve_chat_history(
    *,
    cwd: str,
    session_id: str | None,
    transcript: str | None,
) -> Path:
    if transcript:
        p = Path(transcript).expanduser()
        if p.is_dir():
            p = p / "chat_history.jsonl"
        if not p.is_file():
            raise FileNotFoundError(f"transcript not found: {p}")
        return p

    base = grok_home() / "sessions" / encoded_cwd(cwd)
    if not base.is_dir():
        raise FileNotFoundError(f"no Grok sessions for cwd={cwd!r} under {base}")

    if session_id:
        candidate = base / session_id / "chat_history.jsonl"
        if not candidate.is_file():
            raise FileNotFoundError(f"session {session_id} missing chat_history.jsonl")
        return candidate

    candidates = list(base.glob("*/chat_history.jsonl"))
    if not candidates:
        raise FileNotFoundError(f"no chat_history.jsonl under {base}")
    return max(candidates, key=lambda p: p.stat().st_mtime)


def assistant_text_from_record(record: dict) -> str:
    if record.get("type") != "assistant":
        return ""

    content = record.get("content")
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and block.get("text"):
                parts.append(str(block["text"]))
        return "".join(parts).strip()

    return ""


def load_assistant_messages(path: Path) -> list[str]:
    messages: list[str] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = assistant_text_from_record(record)
            if text:
                messages.append(text)
    return messages


def extract_markers(text: str) -> str:
    if MARKER_START in text and MARKER_END in text:
        start = text.index(MARKER_START) + len(MARKER_START)
        end = text.index(MARKER_END)
        return text[start:end].strip()
    return text


def select_message(
    messages: list[str],
    which: str,
    *,
    index: int,
    contains: str,
    min_chars: int,
) -> tuple[str, int]:
    if not messages:
        raise ValueError("no assistant text messages in transcript")

    if which == "markers":
        for i in range(len(messages) - 1, -1, -1):
            if MARKER_START in messages[i] and MARKER_END in messages[i]:
                return extract_markers(messages[i]), i
        raise ValueError(f"no message contains {MARKER_START} … {MARKER_END}")

    if which == "index":
        if index < 0 or index >= len(messages):
            raise ValueError(f"index {index} out of range (0..{len(messages) - 1})")
        return messages[index], index

    if which == "contains":
        if not contains:
            raise ValueError("--contains is required when --which contains")
        for i in range(len(messages) - 1, -1, -1):
            if contains in messages[i]:
                return messages[i], i
        raise ValueError(f"no assistant message contains {contains!r}")

    if which == "longest":
        i = max(range(len(messages)), key=lambda j: len(messages[j]))
        return messages[i], i

    if which == "last":
        i = len(messages) - 1
        return messages[i], i

    if which == "last-substantial":
        for i in range(len(messages) - 1, -1, -1):
            if len(messages[i]) >= min_chars:
                return messages[i], i
        raise ValueError(f"no assistant message with length >= {min_chars}")

    raise ValueError(f"unknown --which {which!r}")


def apply_template(template_path: Path | None, body: str, title: str, out_path: Path) -> str:
    if template_path and template_path.is_file():
        tpl = template_path.read_text(encoding="utf-8")
    else:
        tpl = (
            "---\n"
            "title: {{TITLE}}\n"
            "date: {{DATE}}\n"
            "status: draft\n"
            "source: grok-chat-export\n"
            "---\n\n"
            "{{BODY}}\n"
        )

    rendered = (
        tpl.replace("{{TITLE}}", title)
        .replace("{{DATE}}", date.today().isoformat())
        .replace("{{OUT_PATH}}", str(out_path))
        .replace("{{BODY}}", body)
    )
    return rendered


def strip_existing_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        m = re.match(r"---\n.*?\n---\n", text, flags=re.DOTALL)
        if m:
            return text[m.end() :].lstrip()
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="Output .md path")
    parser.add_argument("--title", default="", help="Document title (frontmatter)")
    parser.add_argument("--cwd", default=os.getcwd(), help="Workspace cwd for session lookup")
    parser.add_argument("--session-id", default="", help="Grok session UUID")
    parser.add_argument("--transcript", default="", help="Path to chat_history.jsonl or session dir")
    parser.add_argument(
        "--which",
        default="last-substantial",
        choices=["last", "last-substantial", "longest", "index", "contains", "markers"],
    )
    parser.add_argument("--index", type=int, default=-1, help="Assistant message index (with --which index)")
    parser.add_argument("--contains", default="", help="Substring match (with --which contains)")
    parser.add_argument("--min-chars", type=int, default=300, help="Min length for last-substantial")
    parser.add_argument("--template", default="", help="Optional template file with {{TITLE}} {{DATE}} {{BODY}}")
    parser.add_argument(
        "--strip-frontmatter",
        action="store_true",
        help="Remove leading YAML frontmatter from extracted body before templating",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print stats only, do not write")
    args = parser.parse_args(argv)

    out_path = Path(args.out).expanduser()
    if not args.title:
        args.title = out_path.stem.replace("-", " ")

    history = resolve_chat_history(
        cwd=args.cwd,
        session_id=args.session_id or None,
        transcript=args.transcript or None,
    )
    messages = load_assistant_messages(history)
    body, msg_index = select_message(
        messages,
        args.which,
        index=args.index if args.index >= 0 else len(messages) - 1,
        contains=args.contains,
        min_chars=args.min_chars,
    )

    if args.which == "markers":
        body = extract_markers(body)
    elif MARKER_START in body and MARKER_END in body:
        body = extract_markers(body)

    if args.strip_frontmatter:
        body = strip_existing_frontmatter(body)

    template_path = Path(args.template).expanduser() if args.template else None
    default_tpl = Path(__file__).resolve().parent.parent / "templates" / "doc-with-frontmatter.md.tpl"
    if template_path is None and default_tpl.is_file():
        template_path = default_tpl

    document = apply_template(template_path, body, args.title, out_path)

    if args.dry_run:
        print(f"transcript={history}")
        print(f"assistant_messages={len(messages)}")
        print(f"selected_index={msg_index} chars={len(body)} lines={body.count(chr(10)) + 1}")
        print(f"out={out_path}")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(document, encoding="utf-8")
    lines = document.count("\n") + 1
    print(f"Wrote {out_path} ({lines} lines, {len(document)} bytes)")
    print(f"source={history} message_index={msg_index} rule={args.which}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)