from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS scans (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at_utc TEXT NOT NULL,
  filename TEXT,
  input_path TEXT,
  score REAL NOT NULL,
  features_json TEXT NOT NULL,
  model TEXT NOT NULL,
  params_json TEXT NOT NULL,
  report_path TEXT,
  ela_path TEXT,
  overlay_path TEXT
);

CREATE INDEX IF NOT EXISTS idx_scans_created_at ON scans(created_at_utc);
"""


@dataclass(frozen=True)
class ScanRow:
    id: int
    created_at_utc: str
    filename: str | None
    input_path: str | None
    score: float
    features: dict
    model: str
    params: dict
    report_path: str | None
    ela_path: str | None
    overlay_path: str | None


def init_db(db_path: str | Path) -> None:
    p = Path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(p)) as con:
        con.executescript(SCHEMA_SQL)


def insert_scan(
    db_path: str | Path,
    *,
    created_at_utc: str,
    filename: str | None,
    input_path: str | None,
    score: float,
    features: dict,
    model: str,
    params: dict,
    artifact_paths: dict[str, str] | None = None,
) -> int:
    init_db(db_path)
    art = artifact_paths or {}
    with sqlite3.connect(str(db_path)) as con:
        cur = con.execute(
            """
            INSERT INTO scans(
              created_at_utc, filename, input_path, score,
              features_json, model, params_json,
              report_path, ela_path, overlay_path
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created_at_utc,
                filename,
                input_path,
                float(score),
                json.dumps(features, ensure_ascii=False),
                model,
                json.dumps(params, ensure_ascii=False),
                art.get("report_path"),
                art.get("ela_path"),
                art.get("overlay_path"),
            ),
        )
        con.commit()
        return int(cur.lastrowid)


def list_scans(db_path: str | Path, limit: int = 50) -> list[ScanRow]:
    if not Path(db_path).exists():
        return []
    with sqlite3.connect(str(db_path)) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            """
            SELECT id, created_at_utc, filename, input_path, score,
                   features_json, model, params_json,
                   report_path, ela_path, overlay_path
            FROM scans
            ORDER BY created_at_utc DESC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
    out: list[ScanRow] = []
    for r in rows:
        out.append(
            ScanRow(
                id=int(r["id"]),
                created_at_utc=str(r["created_at_utc"]),
                filename=r["filename"],
                input_path=r["input_path"],
                score=float(r["score"]),
                features=json.loads(r["features_json"] or "{}"),
                model=str(r["model"]),
                params=json.loads(r["params_json"] or "{}"),
                report_path=r["report_path"],
                ela_path=r["ela_path"],
                overlay_path=r["overlay_path"],
            )
        )
    return out

