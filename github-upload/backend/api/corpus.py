# -*- coding: utf-8 -*-
"""知识库构建接口：统计、文档预览、导入重建。"""
from fastapi import APIRouter, Depends, HTTPException

from .. import auth, database
from ..nlp import corpus
from ..schemas import ImportIn

router = APIRouter(
    prefix="/api/corpus",
    tags=["核心功能1-语料库与知识库"],
    dependencies=[Depends(auth.get_current_user)],
)


@router.get("/stats")
def stats():
    s = database.get_stats()
    from ..nlp.retrieval import get_retriever
    s.update(get_retriever().stats())
    return {"ok": True, "data": s}


@router.get("/documents")
def documents(limit: int = 50):
    return {"ok": True, "items": corpus.corpus_preview(limit)}


@router.get("/documents/{doc_id}")
def document_detail(doc_id: str):
    doc = corpus.get_document_detail(doc_id)
    if not doc:
        raise HTTPException(404, "文档不存在或已被移除")
    return {"ok": True, "data": doc}


@router.get("/chunks")
def chunks(limit: int = 10):
    data = database.load_chunks()[:limit]
    return {"ok": True, "items": data}


@router.post("/rebuild")
def rebuild(_admin=Depends(auth.require_admin)):
    try:
        return {"ok": True, "message": "知识库与索引重建完成", "data": corpus.build_corpus(verbose=True)}
    except Exception as exc:  # pragma: no cover
        raise HTTPException(500, f"重建失败：{exc}")


@router.post("/import")
def import_doc(payload: ImportIn, _admin=Depends(auth.require_admin)):
    try:
        data = corpus.import_document(payload.title, payload.content, payload.category, payload.source)
        return {"ok": True, "message": "文档已导入并完成索引更新", "data": data}
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:  # pragma: no cover
        raise HTTPException(500, f"导入失败：{exc}")
