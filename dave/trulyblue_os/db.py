from __future__ import annotations

import sqlite3
from collections import Counter
from typing import Any


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        create table if not exists assets (
            id text primary key,
            name text not null,
            mime_type text not null,
            drive_url text,
            path text,
            media_kind text not null,
            persona text not null,
            category text not null,
            format_fit text not null,
            postable integer not null,
            updated_at text default current_timestamp
        )
        """
    )
    conn.execute(
        """
        create table if not exists asset_intelligence (
            asset_id text primary key,
            asset_name text not null,
            fingerprint text not null,
            drive_url text,
            drive_path text,
            mime_type text not null,
            media_kind text not null,
            category text not null,
            persona text not null,
            format_fit text not null,
            content_role text not null,
            edit_capabilities_json text not null,
            postable integer not null,
            indexed_at text not null
        )
        """
    )
    conn.execute(
        """
        create table if not exists approval_records (
            workflow_id text primary key,
            run_id text not null,
            asset_name text not null,
            status text not null,
            payload_json text not null,
            scheduled_for text,
            updated_by text,
            created_at text default current_timestamp,
            updated_at text default current_timestamp,
            unique(run_id, asset_name)
        )
        """
    )
    conn.execute(
        """
        create table if not exists research_runs (
            run_id text primary key,
            worker_name text not null,
            research_type text not null,
            summary_json text not null,
            report_json_path text,
            report_markdown_path text,
            created_at text default current_timestamp
        )
        """
    )
    conn.commit()


def upsert_assets(conn: sqlite3.Connection, assets: list[dict[str, Any]]) -> None:
    rows = [
        (
            asset["id"],
            asset["name"],
            asset["mime_type"],
            asset.get("drive_url", ""),
            asset.get("path", ""),
            asset["media_kind"],
            asset["persona"],
            asset["category"],
            asset["format_fit"],
            1 if asset.get("postable") else 0,
        )
        for asset in assets
    ]
    conn.executemany(
        """
        insert into assets (
            id, name, mime_type, drive_url, path, media_kind, persona, category, format_fit, postable
        ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        on conflict(id) do update set
            name=excluded.name,
            mime_type=excluded.mime_type,
            drive_url=excluded.drive_url,
            path=excluded.path,
            media_kind=excluded.media_kind,
            persona=excluded.persona,
            category=excluded.category,
            format_fit=excluded.format_fit,
            postable=excluded.postable,
            updated_at=current_timestamp
        """,
        rows,
    )
    conn.commit()


def _count_by(conn: sqlite3.Connection, column: str) -> dict[str, int]:
    allowed = {"media_kind", "persona", "category"}
    if column not in allowed:
        raise ValueError(f"Unsupported count column: {column}")
    return dict(conn.execute(f"select {column}, count(*) from assets group by {column}").fetchall())


def get_asset_counts(conn: sqlite3.Connection) -> dict[str, Any]:
    total = conn.execute("select count(*) from assets").fetchone()[0]
    return {
        "total_assets": total,
        "by_media_kind": _count_by(conn, "media_kind"),
        "by_persona": _count_by(conn, "persona"),
        "by_category": _count_by(conn, "category"),
    }
