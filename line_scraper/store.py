from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .export_markdown import export_markdown
from .models import stable_hash


class CrawlStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.execute(
            """
            create table if not exists messages (
              id text primary key,
              kind text not null,
              date text not null,
              time text not null,
              author text not null,
              text text not null,
              thread_id text,
              source_image text,
              payload text not null
            )
            """
        )
        self.conn.commit()

    def add_messages(self, records: list[dict[str, Any]]) -> int:
        count = 0
        for record in records:
            record = dict(record)
            msg_id = record.get("id") or stable_hash(
                record.get("kind", ""),
                record.get("thread_id") or "",
                record.get("date", ""),
                record.get("time", ""),
                record.get("author", ""),
                record.get("text", ""),
            )
            record["id"] = msg_id
            cur = self.conn.execute(
                """
                insert or ignore into messages
                (id, kind, date, time, author, text, thread_id, source_image, payload)
                values (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg_id,
                    record.get("kind", ""),
                    record.get("date", ""),
                    record.get("time", ""),
                    record.get("author", ""),
                    record.get("text", ""),
                    record.get("thread_id"),
                    record.get("source_image"),
                    json.dumps(record, ensure_ascii=False),
                ),
            )
            count += cur.rowcount
        self.conn.commit()
        return count

    def records(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("select payload from messages order by date, time, id").fetchall()
        return [json.loads(row[0]) for row in rows]

    def export_markdown(self, out_dir: Path) -> None:
        export_markdown(self.records(), out_dir)

    def close(self) -> None:
        self.conn.close()

