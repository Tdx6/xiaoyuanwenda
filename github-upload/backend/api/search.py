# -*- coding: utf-8 -*-
"""语义/关键词混合检索接口。"""
from fastapi import APIRouter, Depends, HTTPException

from .. import auth
from ..nlp.retrieval import get_retriever
from ..schemas import SearchIn

router = APIRouter(
    prefix="/api/search",
    tags=["核心功能3-混合检索"],
    dependencies=[Depends(auth.get_current_user)],
)


@router.post("/query")
def search(payload: SearchIn):
    try:
        hits = get_retriever().search(payload.query, payload.top_k, payload.mode)
        return {"ok": True, "query": payload.query, "mode": payload.mode,
                "count": len(hits), "items": hits}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, str(exc))


@router.get("/index-info")
def index_info():
    return {"ok": True, "data": get_retriever().stats()}
