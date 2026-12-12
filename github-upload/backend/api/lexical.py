# -*- coding: utf-8 -*-
"""分词与关键词提取接口。"""
from fastapi import APIRouter, Depends, HTTPException

from .. import auth
from ..nlp import segmentation
from ..schemas import TextIn

router = APIRouter(
    prefix="/api/lexical",
    tags=["核心功能2-分词与关键词"],
    dependencies=[Depends(auth.get_current_user)],
)


@router.post("/analyze")
def analyze(payload: TextIn):
    try:
        return {"ok": True, "data": segmentation.analyze(
            payload.text, payload.top_k, payload.use_custom_dict)}
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, str(exc))


@router.post("/segment")
def segment(payload: TextIn):
    try:
        tokens = segmentation.tokenize(payload.text, payload.use_custom_dict)
        return {"ok": True, "data": {"token_count": len(tokens), "tokens": tokens[:300]}}
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, str(exc))


@router.post("/summary")
def summary(payload: TextIn):
    try:
        return {"ok": True, "data": {"summary": segmentation.summarize(payload.text)}}
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, str(exc))
