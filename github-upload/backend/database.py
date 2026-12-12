# -*- coding: utf-8 -*-
"""SQLite 数据访问层：文档、知识块、问答日志、用户、会话与删除标记。"""
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from . import config


@contextmanager
def get_conn():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(config.DB_FILE), timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                doc_id      TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                category    TEXT NOT NULL,
                source      TEXT,
                content     TEXT NOT NULL,
                chunk_count INTEGER DEFAULT 0,
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id    TEXT PRIMARY KEY,
                doc_id      TEXT NOT NULL,
                title       TEXT NOT NULL,
                category    TEXT NOT NULL,
                seq         INTEGER NOT NULL,
                content     TEXT NOT NULL,
                FOREIGN KEY (doc_id) REFERENCES documents(doc_id)
            );
            CREATE TABLE IF NOT EXISTS query_logs (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                query       TEXT NOT NULL,
                intent      TEXT,
                hit_count   INTEGER DEFAULT 0,
                answer      TEXT,
                username    TEXT DEFAULT '',
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role          TEXT NOT NULL DEFAULT 'user',
                display_name  TEXT NOT NULL DEFAULT '',
                status        INTEGER NOT NULL DEFAULT 1,
                created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token      TEXT PRIMARY KEY,
                user_id    INTEGER NOT NULL,
                expires_at REAL NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS deleted_docs (
                doc_id TEXT PRIMARY KEY,
                deleted_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
            CREATE INDEX IF NOT EXISTS idx_logs_time ON query_logs(created_at);
            CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
            """
        )
        # 兼容旧数据库：早期 query_logs 无 username 列
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(query_logs)").fetchall()}
        if "username" not in cols:
            conn.execute("ALTER TABLE query_logs ADD COLUMN username TEXT DEFAULT ''")


# ---------------- 用户与会话 ----------------
def count_users() -> int:
    with get_conn() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])


def insert_user(username: str, password_hash: str, role: str,
                display_name: str = "") -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO users(username,password_hash,role,display_name) VALUES(?,?,?,?)",
            (username, password_hash, role, display_name or username),
        )
        return int(cur.lastrowid)


def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return dict(row) if row else None


def list_users() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id,username,role,display_name,status,created_at FROM users ORDER BY id"
        ).fetchall()
    return [dict(r) for r in rows]


def update_user(user_id: int, fields: Dict[str, Any]) -> None:
    allowed = {"role", "status", "display_name", "password_hash"}
    items = {k: v for k, v in fields.items() if k in allowed}
    if not items:
        return
    sql = "UPDATE users SET " + ",".join(f"{k}=?" for k in items) + " WHERE id=?"
    with get_conn() as conn:
        conn.execute(sql, (*items.values(), user_id))


def delete_user(user_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))


def create_session(user_id: int, token: str, expires_at: float) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO sessions(token,user_id,expires_at) VALUES(?,?,?)",
            (token, user_id, expires_at),
        )


def get_session(token: str) -> Optional[Dict[str, Any]]:
    import time
    with get_conn() as conn:
        row = conn.execute(
            "SELECT s.token,s.expires_at,u.id,u.username,u.role,u.display_name,u.status "
            "FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?", (token,)
        ).fetchone()
    if not row:
        return None
    data = dict(row)
    if data["expires_at"] < time.time() or data["status"] != 1:
        return None
    return data


def delete_session(token: str) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token=?", (token,))


def purge_sessions(user_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))


def count_admins() -> int:
    with get_conn() as conn:
        return int(conn.execute(
            "SELECT COUNT(*) FROM users WHERE role='admin' AND status=1"
        ).fetchone()[0])


# ---------------- 语料与知识块 ----------------
def replace_corpus(documents: List[Dict[str, Any]], chunks: List[Dict[str, Any]]) -> None:
    """全量重建语料表与知识块表（索引构建时调用）。"""
    with get_conn() as conn:
        conn.execute("DELETE FROM chunks")
        conn.execute("DELETE FROM documents")
        for d in documents:
            conn.execute(
                "INSERT INTO documents(doc_id,title,category,source,content,chunk_count) VALUES(?,?,?,?,?,?)",
                (d["id"], d["title"], d["category"], d.get("source", ""), d["content"], d.get("chunk_count", 0)),
            )
        for c in chunks:
            conn.execute(
                "INSERT INTO chunks(chunk_id,doc_id,title,category,seq,content) VALUES(?,?,?,?,?,?)",
                (c["chunk_id"], c["doc_id"], c["title"], c["category"], c["seq"], c["content"]),
            )


def append_document(doc: Dict[str, Any], chunks: List[Dict[str, Any]]) -> None:
    """向知识库追加单篇文档（导入接口调用）。"""
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO documents(doc_id,title,category,source,content,chunk_count) VALUES(?,?,?,?,?,?)",
            (doc["id"], doc["title"], doc["category"], doc.get("source", ""), doc["content"], len(chunks)),
        )
        conn.execute("DELETE FROM chunks WHERE doc_id=?", (doc["id"],))
        for c in chunks:
            conn.execute(
                "INSERT INTO chunks(chunk_id,doc_id,title,category,seq,content) VALUES(?,?,?,?,?,?)",
                (c["chunk_id"], c["doc_id"], c["title"], c["category"], c["seq"], c["content"]),
            )
        conn.execute("DELETE FROM deleted_docs WHERE doc_id=?", (doc["id"],))


def update_document(doc: Dict[str, Any], chunks: List[Dict[str, Any]]) -> None:
    """替换已有文档的正文、元信息与知识块。"""
    with get_conn() as conn:
        conn.execute(
            "UPDATE documents SET title=?,category=?,source=?,content=?,chunk_count=? WHERE doc_id=?",
            (doc["title"], doc["category"], doc.get("source", ""), doc["content"], len(chunks), doc["id"]),
        )
        conn.execute("DELETE FROM chunks WHERE doc_id=?", (doc["id"],))
        for c in chunks:
            conn.execute(
                "INSERT INTO chunks(chunk_id,doc_id,title,category,seq,content) VALUES(?,?,?,?,?,?)",
                (c["chunk_id"], c["doc_id"], c["title"], c["category"], c["seq"], c["content"]),
            )


def delete_document(doc_id: str) -> None:
    """删除文档并记录墓碑，避免重建语料时被原始 JSON 恢复。"""
    with get_conn() as conn:
        conn.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE doc_id=?", (doc_id,))
        conn.execute("INSERT OR REPLACE INTO deleted_docs(doc_id) VALUES(?)", (doc_id,))


def load_tombstones() -> List[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT doc_id FROM deleted_docs").fetchall()
    return [r["doc_id"] for r in rows]


def load_chunks() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT chunk_id,doc_id,title,category,seq,content FROM chunks ORDER BY doc_id,seq"
        ).fetchall()
    return [dict(r) for r in rows]


def load_documents() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT doc_id,title,category,source,content,chunk_count,created_at FROM documents ORDER BY doc_id"
        ).fetchall()
    return [dict(r) for r in rows]


def get_stats() -> Dict[str, int]:
    with get_conn() as conn:
        docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        logs = conn.execute("SELECT COUNT(*) FROM query_logs").fetchone()[0]
    return {"documents": docs, "chunks": chunks, "query_logs": logs}


def log_query(query: str, intent: str, hit_count: int, answer: str,
              username: str = "") -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO query_logs(query,intent,hit_count,answer,username) VALUES(?,?,?,?,?)",
            (query[:500], intent, hit_count, answer[:1000], username or ""),
        )


def recent_logs(limit: int = 10) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT query,intent,hit_count,substr(answer,1,120) AS answer,username,created_at "
            "FROM query_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def category_distribution() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT category,COUNT(*) AS count FROM documents GROUP BY category ORDER BY count DESC"
        ).fetchall()
    return [dict(r) for r in rows]
