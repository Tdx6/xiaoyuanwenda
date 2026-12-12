# -*- coding: utf-8 -*-
"""核心功能四（必选）：RAG 检索增强问答 / 文本生成。
本地模式：对召回片段做句子级抽取式生成并拼接出处，完全离线可用。
在线模式：可选接入 OpenAI 兼容模型 API（不配置即不调用）。
"""
import json
import math
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List

from .. import config
from .retrieval import cut


def _build_context(hits: List[Dict[str, Any]], max_chars: int = config.MAX_CONTEXT_CHARS) -> str:
    parts = []
    used = 0
    for h in hits:
        block = f"【{h['title']}】{h['content']}"
        if used + len(block) > max_chars:
            break
        parts.append(block)
        used += len(block)
    return "\n".join(parts)


def _extractive_answer(query: str, hits: List[Dict[str, Any]]) -> str:
    """按查询词覆盖度与检索排序对候选句打分，生成带出处的答案。"""
    q_terms = set(cut(query))
    candidates = []
    seen = set()
    for rank, h in enumerate(hits[:4]):
        sentences = [s.strip() for s in re.split(r"(?<=[。！？])", h["content"]) if len(s.strip()) >= 8]
        for s in sentences:
            if s in seen:      # 相邻知识块存在重叠，去重避免重复句
                continue
            seen.add(s)
            overlap = len(q_terms & set(cut(s)))
            if overlap == 0 and rank > 0:
                continue
            score = overlap / math.sqrt(len(s) + 1) + (4 - rank) * 0.15
            candidates.append((score, s, h["title"]))
    if not candidates:
        return "未能从检索结果中提取到有效信息。"
    candidates.sort(key=lambda x: x[0], reverse=True)
    picked = candidates[:4]
    picked.sort(key=lambda x: (x[2], x[1]))
    body = "".join(s for _, s, _ in picked)
    sources = "；".join(dict.fromkeys(t for _, _, t in picked))
    return f"根据学校相关规定：{body}\n\n（信息来源：{sources}）"


def _llm_answer(query: str, context: str) -> str:
    """可选在线生成：调用 OpenAI 兼容 Chat Completions 接口。"""
    if not config.LLM_API_KEY:
        raise RuntimeError("未配置 LLM_API_KEY")
    payload = {
        "model": config.LLM_MODEL,
        "messages": [
            {"role": "system", "content": "你是校园智能助手。只依据给定资料回答，不要编造；回答简洁并注明出处。"},
            {"role": "user", "content": f"资料：\n{context}\n\n问题：{query}"},
        ],
        "temperature": 0.2,
        "max_tokens": 500,
    }
    req = urllib.request.Request(
        f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {config.LLM_API_KEY}"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


def answer(query: str, hits: List[Dict[str, Any]], use_llm: bool = False) -> Dict[str, Any]:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("问题不能为空")
    if not hits:
        return {
            "answer": "抱歉，校园知识库中未检索到与该问题直接相关的内容。建议更换关键词，或联系对应部门咨询。",
            "sources": [], "mode": "no-hit", "confidence": 0.0,
            "context_chars": 0, "llm_used": False,
        }

    context = _build_context(hits)
    mode = "local-extractive"
    llm_used = False
    if use_llm and config.LLM_API_KEY:
        try:
            text = _llm_answer(query, context)
            mode = "llm-rag"
            llm_used = True
        except (urllib.error.URLError, KeyError, TimeoutError, RuntimeError, json.JSONDecodeError):
            text = _extractive_answer(query, hits)
    else:
        text = _extractive_answer(query, hits)

    top = hits[0]
    confidence = min(0.98, 0.45 + float(top.get("score", 0)) * 0.25 + min(len(hits), 5) * 0.04)
    return {
        "answer": text,
        "sources": [
            {"title": h["title"], "category": h["category"], "doc_id": h["doc_id"],
             "chunk_id": h["chunk_id"], "score": h["score"]}
            for h in hits[:3]
        ],
        "mode": mode,
        "confidence": round(confidence, 3),
        "context_chars": len(context),
        "llm_used": llm_used,
    }


__all__ = ["answer"]
