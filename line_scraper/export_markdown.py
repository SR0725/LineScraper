from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_records_from_truth(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    records: list[dict[str, Any]] = []
    for _image_name, fixture in data["images"].items():
        records.extend(fixture.get("main_messages", []))
        records.extend(fixture.get("thread_messages", []))
    return records


def record_key(record: dict[str, Any]) -> tuple[str, str, str, str, str, str]:
    return (
        record.get("kind", ""),
        record.get("thread_id") or "",
        record.get("date", ""),
        record.get("time", ""),
        record.get("author", ""),
        normalize_text(record.get("text", "")),
    )


def normalize_text(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines()).strip()


def dedupe_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str, str, str, str]] = set()
    out: list[dict[str, Any]] = []
    for record in records:
        key = record_key(record)
        if key in seen:
            continue
        seen.add(key)
        out.append(record)
    return out


def sort_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Python sorting is stable, so messages with the same minute keep their
    # original screenshot/annotation order instead of being reordered by author.
    return sorted(records, key=lambda r: (r.get("date", ""), r.get("time", "")))


def render_main_md(records: list[dict[str, Any]]) -> str:
    main_records = sort_records([r for r in dedupe_records(records) if r.get("kind") == "main_message"])
    lines = ["# 主討論區", ""]
    for record in main_records:
        lines.extend(render_message(record, include_thread=True))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_thread_md(thread_id: str, records: list[dict[str, Any]]) -> str:
    thread_records = sort_records(
        [r for r in dedupe_records(records) if r.get("kind") == "thread_message" and r.get("thread_id") == thread_id]
    )
    lines = [f"# 討論串 {thread_id}", ""]
    for record in thread_records:
        lines.extend(render_message(record, include_thread=False))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_message(record: dict[str, Any], *, include_thread: bool) -> list[str]:
    author = record.get("author", "")
    date = record.get("date", "")
    time = record.get("time", "")
    text = normalize_text(record.get("text", ""))
    lines = [f"## {date} {time} {author}", ""]
    lines.extend(text.splitlines())
    if include_thread and record.get("thread_id"):
        lines.extend(["", f"討論串：{record['thread_id']}"])
    return lines


def export_markdown(records: list[dict[str, Any]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    threads_dir = out_dir / "threads"
    threads_dir.mkdir(exist_ok=True)

    unique = dedupe_records(records)
    (out_dir / "main.md").write_text(render_main_md(unique), encoding="utf-8")

    thread_ids = sorted({r["thread_id"] for r in unique if r.get("kind") == "thread_message" and r.get("thread_id")})
    for thread_id in thread_ids:
        (threads_dir / f"討論串-{thread_id}.md").write_text(render_thread_md(thread_id, unique), encoding="utf-8")


def compare_dirs(actual: Path, expected: Path) -> dict[str, Any]:
    actual_files = sorted(p.relative_to(actual) for p in actual.rglob("*.md"))
    expected_files = sorted(p.relative_to(expected) for p in expected.rglob("*.md"))
    if actual_files != expected_files:
        return {
            "ok": False,
            "reason": "file_list_mismatch",
            "actual_files": [str(p) for p in actual_files],
            "expected_files": [str(p) for p in expected_files],
        }

    for rel in expected_files:
        a = (actual / rel).read_text(encoding="utf-8")
        e = (expected / rel).read_text(encoding="utf-8")
        if a != e:
            return {"ok": False, "reason": "content_mismatch", "file": str(rel)}
    return {"ok": True, "files": [str(p) for p in expected_files]}
