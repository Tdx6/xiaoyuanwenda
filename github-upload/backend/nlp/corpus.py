# -*- coding: utf-8 -*-
"""核心功能一：校园语料库与知识库构建。
流程：语料加载 -> 文本清洗 -> 句子切分 -> 定长分块(带重叠) -> 入库 -> 索引重建。
"""
import json
import re
from typing import Any, Dict, List, Optional

from .. import config, database
from .segmentation import CAMPUS_WORDS, refresh_custom_dict


def clean_text(text: str) -> str:
    """去除不可见字符、统一空白与中文标点间距。"""
    text = text.replace("\u3000", " ").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return text.strip()


def split_sentences(text: str) -> List[str]:
    """按中文句末标点切句，保留标点。"""
    parts = re.split(r"(?<=[。！？；])", text)
    return [p.strip() for p in parts if p and p.strip()]


def chunk_text(text: str, title: str, doc_id: str,
               size: int = config.CHUNK_SIZE,
               overlap: int = config.CHUNK_OVERLAP) -> List[Dict[str, Any]]:
    """句子级滑窗分块：保证语义完整，同时保留重叠上下文。"""
    sentences = split_sentences(clean_text(text))
    chunks: List[Dict[str, Any]] = []
    buf = ""
    for sent in sentences:
        if len(buf) + len(sent) <= size:
            buf += sent
            continue
        if buf:
            chunks.append(buf)
            buf = buf[-overlap:] + sent if overlap else sent
        else:
            chunks.append(sent[:size])
            buf = sent[size - overlap:] if len(sent) > size else ""
        while len(buf) > size:
            chunks.append(buf[:size])
            buf = buf[size - overlap:]
    if buf.strip():
        chunks.append(buf)
    return [
        {
            "chunk_id": f"{doc_id}-C{i + 1:02d}",
            "doc_id": doc_id,
            "title": title,
            "category": "",
            "seq": i + 1,
            "content": c.strip(),
        }
        for i, c in enumerate(chunks)
    ]


def build_corpus(verbose: bool = False) -> Dict[str, Any]:
    """从原始 JSON 构建全量知识库，返回统计信息。"""
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    refresh_custom_dict()
    database.init_db()
    with open(config.CORPUS_FILE, "r", encoding="utf-8") as f:
        raw_docs = json.load(f)

    # 以数据库为准保留已有内容：管理员编辑过的文档、导入文档都不会被重建覆盖；
    # deleted_docs 作为墓碑，保证已删除文档不会从原始 JSON 中复活。
    tombstones = set(database.load_tombstones())
    db_docs = {
        d["doc_id"]: d for d in database.load_documents()
        if d["doc_id"] not in tombstones
    }
    db_chunks: Dict[str, List[Dict[str, Any]]] = {}
    for c in database.load_chunks():
        db_chunks.setdefault(c["doc_id"], []).append(c)

    def from_db(d: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": d["doc_id"], "title": d["title"], "category": d["category"],
            "source": d.get("source") or "系统语料", "content": d["content"],
            "chunk_count": d["chunk_count"],
        }

    documents: List[Dict[str, Any]] = []
    all_chunks: List[Dict[str, Any]] = []
    raw_ids: set = set()
    for doc in raw_docs:
        raw_ids.add(doc["id"])
        if doc["id"] in tombstones:
            continue
        if doc["id"] in db_docs:
            documents.append(from_db(db_docs[doc["id"]]))
            all_chunks.extend(db_chunks.get(doc["id"], []))
            continue
        content = clean_text(doc["content"])
        chunks = chunk_text(content, doc["title"], doc["id"])
        for c in chunks:
            c["category"] = doc["category"]
        record = dict(doc)
        record["content"] = content
        record["chunk_count"] = len(chunks)
        documents.append(record)
        all_chunks.extend(chunks)

    # 数据库中存在但原始 JSON 中没有的文档（导入或管理员新建）
    for doc_id, d in db_docs.items():
        if doc_id in raw_ids:
            continue
        documents.append(from_db(d))
        all_chunks.extend(db_chunks.get(doc_id, []))

    with open(config.CHUNKS_FILE, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
    database.init_db()
    database.replace_corpus(documents, all_chunks)

    # 延迟导入，避免循环依赖；必须更新全局单例，否则运行中的检索器仍持有旧索引
    from .retrieval import get_retriever
    get_retriever().build(all_chunks)

    stats = database.get_stats()
    stats["categories"] = len({d["category"] for d in documents})
    if verbose:
        print(f"[corpus] documents={stats['documents']} chunks={stats['chunks']} "
              f"categories={stats['categories']}")
    return stats


def import_document(title: str, content: str, category: str = "自定义",
                    source: str = "用户导入") -> Dict[str, Any]:
    """导入单篇文档：清洗、分块、入库并增量更新检索索引。"""
    content = clean_text(content)
    if len(content) < 10:
        raise ValueError("文档内容过短，至少需要 10 个字符")
    existing_ids = {d["doc_id"] for d in database.load_documents()}
    n = 1
    while f"DOC-IMP-{n:03d}" in existing_ids:
        n += 1
    doc_id = f"DOC-IMP-{n:03d}"
    chunks = chunk_text(content, title, doc_id)
    for c in chunks:
        c["category"] = category
    doc = {"id": doc_id, "title": title, "category": category,
           "source": source, "content": content, "chunk_count": len(chunks)}
    database.init_db()
    database.append_document(doc, chunks)

    from .retrieval import get_retriever
    # 重建全局单例的索引，确保导入后立刻能被检索与问答命中
    get_retriever().build(database.load_chunks())

    return {"doc_id": doc_id, "title": title, "category": category,
            "chunk_count": len(chunks), "char_count": len(content)}


def get_document_detail(doc_id: str) -> Optional[Dict[str, Any]]:
    """返回单篇文档全文及其知识块，供前端点击文档/证据时查看。"""
    database.init_db()
    for doc in database.load_documents():
        if doc["doc_id"] == doc_id:
            chunks = [
                c for c in database.load_chunks() if c["doc_id"] == doc_id
            ]
            return {**doc, "chunks": chunks}
    return None


def corpus_preview(limit: int = 5) -> List[Dict[str, Any]]:
    docs = database.load_documents()
    return [
        {"doc_id": d["doc_id"], "title": d["title"], "category": d["category"],
         "source": d.get("source", ""), "created_at": d.get("created_at", ""),
         "chunk_count": d["chunk_count"],
         "preview": d["content"][:80] + ("…" if len(d["content"]) > 80 else "")}
        for d in docs[:limit]
    ]


def update_document(doc_id: str, title: str, content: str, category: str,
                    source: str = "管理员编辑") -> Dict[str, Any]:
    """管理员编辑文档：按新正文重新分块、入库并刷新检索索引。"""
    if not get_document_detail(doc_id):
        raise ValueError("文档不存在或已被移除")
    content = clean_text(content)
    if len(content) < 10:
        raise ValueError("文档内容过短，至少需要 10 个字符")
    chunks = chunk_text(content, title, doc_id)
    for c in chunks:
        c["category"] = category
    doc = {"id": doc_id, "title": title, "category": category,
           "source": source, "content": content, "chunk_count": len(chunks)}
    database.init_db()
    database.update_document(doc, chunks)

    from .retrieval import get_retriever
    get_retriever().build(database.load_chunks())
    return {"doc_id": doc_id, "title": title, "category": category,
            "chunk_count": len(chunks), "char_count": len(content)}


def delete_document(doc_id: str) -> Dict[str, Any]:
    """管理员删除文档：同步移除知识块并刷新检索索引，重建语料时不会复活。"""
    detail = get_document_detail(doc_id)
    if not detail:
        raise ValueError("文档不存在或已被移除")
    removed = len(detail.get("chunks", []))
    database.init_db()
    database.delete_document(doc_id)

    from .retrieval import get_retriever
    get_retriever().build(database.load_chunks())
    return {"doc_id": doc_id, "deleted_chunks": removed}


__all__ = ["CAMPUS_WORDS", "build_corpus", "chunk_text", "clean_text",
           "import_document", "update_document", "delete_document",
           "corpus_preview", "get_document_detail"]
