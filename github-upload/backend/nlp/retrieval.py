# -*- coding: utf-8 -*-
"""核心功能三：校园文档混合检索（BM25 关键词检索 + LSA 语义检索 + RRF 融合）。"""
import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional

import joblib
import jieba
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from .. import config
from .segmentation import STOPWORDS, refresh_custom_dict


def cut(text: str) -> List[str]:
    refresh_custom_dict()
    return [w for w in jieba.lcut(text)
            if len(w.strip()) > 1 and w not in STOPWORDS and not w.isdigit()]


class Retriever:
    def __init__(self):
        self.chunks: List[Dict[str, Any]] = []
        self.docs_tokens: List[List[str]] = []
        self.df: Counter = Counter()
        self.avgdl = 0.0
        self.k1 = 1.5
        self.b = 0.75
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.svd: Optional[TruncatedSVD] = None
        self.matrix: Optional[np.ndarray] = None

    # ---------- 索引构建 ----------
    def build(self, chunks: Optional[List[Dict[str, Any]]] = None) -> int:
        self.chunks = chunks if chunks is not None else []
        if not self.chunks:
            return 0
        self.docs_tokens = [cut(c["title"] + " " + c["content"]) for c in self.chunks]
        self.df = Counter()
        for tokens in self.docs_tokens:
            for t in set(tokens):
                self.df[t] += 1
        self.avgdl = sum(len(t) for t in self.docs_tokens) / len(self.docs_tokens)

        corpus = [" ".join(t) for t in self.docs_tokens]
        self.vectorizer = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b", min_df=1)
        tfidf = self.vectorizer.fit_transform(corpus)
        n_components = min(32, max(2, tfidf.shape[1] - 1))
        self.svd = TruncatedSVD(n_components=n_components, random_state=42)
        self.matrix = self.svd.fit_transform(tfidf)
        norms = np.linalg.norm(self.matrix, axis=1, keepdims=True)
        self.matrix = self.matrix / np.maximum(norms, 1e-12)

        config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.vectorizer, config.VECTORIZER_FILE)
        joblib.dump(self.svd, config.SVD_FILE)
        np.save(config.MATRIX_FILE, self.matrix)
        return len(self.chunks)

    def load(self) -> bool:
        if not all(p.exists() for p in (config.VECTORIZER_FILE, config.SVD_FILE, config.MATRIX_FILE)):
            return False
        from ..database import load_chunks
        self.chunks = load_chunks()
        if not self.chunks:
            return False
        self.docs_tokens = [cut(c["title"] + " " + c["content"]) for c in self.chunks]
        self.df = Counter()
        for tokens in self.docs_tokens:
            for t in set(tokens):
                self.df[t] += 1
        self.avgdl = sum(len(t) for t in self.docs_tokens) / len(self.docs_tokens)
        self.vectorizer = joblib.load(config.VECTORIZER_FILE)
        self.svd = joblib.load(config.SVD_FILE)
        self.matrix = np.load(config.MATRIX_FILE)
        return True

    # ---------- 单路检索 ----------
    def bm25_scores(self, query: str) -> np.ndarray:
        q_tokens = cut(query)
        scores = np.zeros(len(self.chunks), dtype=float)
        n = max(len(self.chunks), 1)
        for term, qtf in Counter(q_tokens).items():
            df = self.df.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            for i, tokens in enumerate(self.docs_tokens):
                tf = tokens.count(term)
                if tf == 0:
                    continue
                dl = len(tokens)
                denom = tf + self.k1 * (1 - self.b + self.b * dl / max(self.avgdl, 1))
                scores[i] += qtf * idf * tf * (self.k1 + 1) / denom
        return scores

    def semantic_scores(self, query: str) -> np.ndarray:
        vec = self.vectorizer.transform([" ".join(cut(query))])
        latent = self.svd.transform(vec)
        latent = latent / max(np.linalg.norm(latent), 1e-12)
        return (self.matrix @ latent.T).ravel()

    # ---------- 融合检索 ----------
    def search(self, query: str, top_k: int = config.DEFAULT_TOP_K,
               mode: str = "hybrid") -> List[Dict[str, Any]]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("查询文本不能为空")
        if not self.chunks:
            if not self.load():
                raise RuntimeError("检索索引尚未构建，请先调用 build_corpus()")
        mode = mode if mode in {"hybrid", "bm25", "semantic"} else "hybrid"
        top_k = max(1, min(int(top_k), 20))

        bm = self.bm25_scores(query)
        sem = self.semantic_scores(query)
        if mode == "bm25":
            order = np.argsort(-bm)[:top_k]
            scores = bm
        elif mode == "semantic":
            order = np.argsort(-sem)[:top_k]
            scores = sem
        else:
            # Reciprocal Rank Fusion：按两路排名融合，避免分数尺度不一致
            rrf = np.zeros(len(self.chunks))
            for arr in (bm, sem):
                ranking = np.argsort(-arr)
                for rank, idx in enumerate(ranking, start=1):
                    rrf[idx] += 1.0 / (60 + rank)
            order = np.argsort(-rrf)[:top_k]
            scores = rrf

        results = []
        for idx in order:
            # 无命中保护：LSA 语义向量可能给无关词极小的相似度，
            # 必须至少有一个检索通道给出有效证据，避免 RAG 凭空作答。
            if bm[idx] <= 1e-9 and sem[idx] < 0.05:
                continue
            c = self.chunks[int(idx)]
            results.append({
                "chunk_id": c["chunk_id"],
                "doc_id": c["doc_id"],
                "title": c["title"],
                "category": c["category"],
                "content": c["content"],
                "score": round(float(scores[idx]), 4),
                "bm25": round(float(bm[idx]), 4),
                "semantic": round(float(sem[idx]), 4),
            })
        return results

    def stats(self) -> Dict[str, Any]:
        return {
            "chunks": len(self.chunks),
            "vocabulary": len(self.df),
            "avg_chunk_length": round(self.avgdl, 1),
            "latent_dims": int(self.matrix.shape[1]) if self.matrix is not None else 0,
        }


_retriever: Optional[Retriever] = None


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
        if not _retriever.load():
            _retriever.build()
    return _retriever


__all__ = ["Retriever", "get_retriever", "cut"]
