from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha1
from typing import Any


def normalize_text(text: str) -> str:
    return "\n".join(" ".join(line.split()) for line in text.strip().splitlines()).strip()


def stable_hash(*parts: str, length: int = 12) -> str:
    raw = "|".join(parts).encode("utf-8")
    return sha1(raw).hexdigest()[:length]


@dataclass(frozen=True)
class MessageRecord:
    kind: str
    date: str
    time: str
    author: str
    text: str
    source_image: str
    thread_id: str | None = None
    id: str | None = None
    time_inferred: bool = False
    meta: dict[str, Any] = field(default_factory=dict)

    def with_id(self) -> "MessageRecord":
        if self.id:
            return self
        msg_id = stable_hash(
            self.kind,
            self.thread_id or "",
            self.date,
            self.time,
            self.author,
            normalize_text(self.text),
        )
        return MessageRecord(**{**asdict(self), "id": msg_id})

    def to_dict(self) -> dict[str, Any]:
        return asdict(self.with_id())


@dataclass(frozen=True)
class ThreadFixture:
    thread_id: str
    parent_author: str
    parent_time: str
    parent_text: str
    date: str
    messages: list[MessageRecord]


def make_thread_id(date: str, time: str, author: str, text: str) -> str:
    compact_date = date.replace("-", "")
    compact_time = time.replace(":", "")
    author_slug = "".join(ch for ch in author if ch.isalnum()) or "unknown"
    return f"thr_{compact_date}_{compact_time}_{author_slug}_{stable_hash(text, length=8)}"

