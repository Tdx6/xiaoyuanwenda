# -*- coding: utf-8 -*-
"""RAG 智能问答接口。"""
from fastapi import APIRouter, Depends, HTTPException, Request

from .. import auth, database
from ..nlp import rag
from ..nlp.retrieval import get_retriever
from ..schemas import QaIn

router = APIRouter(
    prefix="/api/qa",
    tags=["核心功能4-RAG智能问答"],
    dependencies=[Depends(auth.get_current_user)],
)


@router.post("/ask")
def ask(payload: QaIn, request: Request):
    try:
        hits = get_retriever().search(payload.question, payload.top_k, "hybrid")
        result = rag.answer(payload.question, hits, use_llm=payload.use_llm)
        token = request.headers.get("Authorization", "")[7:].strip()
        session = database.get_session(token)
        database.log_query(payload.question, "qa", len(hits), result["answer"],
                           session["username"] if session else "")
        return {"ok": True, "question": payload.question, "retrieved": hits, **result}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, str(exc))


@router.get("/history")
def history(limit: int = 10):
    return {"ok": True, "items": database.recent_logs(limit)}
