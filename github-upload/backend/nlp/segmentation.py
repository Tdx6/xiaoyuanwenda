# -*- coding: utf-8 -*-
"""核心功能二：中文分词、词性标注与关键词提取。
关键词同时给出 TF-IDF 与 TextRank 两种结果，便于对比分析。
"""
import math
import re
from collections import defaultdict
from typing import Any, Dict, List, Tuple

import jieba
import jieba.analyse
import jieba.posseg as pseg

from .. import config

# 校园领域自定义词典：解决"校园卡""通识教育"等专有名词被切碎的问题
CAMPUS_WORDS = {
    "校园卡": 8, "智慧校园": 8, "通识教育": 8, "教务系统": 8,
    "国家奖学金": 9, "校级奖学金": 8, "实验室安全": 8,
    "图书馆": 6, "宿舍楼": 6, "晚自习": 5, "辅导员": 6,
    "双选会": 7, "就业信息网": 8, "缓考": 6, "补退选": 7,
    "实验室": 5, "体育馆": 5, "田径场": 5, "微信公众号": 6,
    "学位论文": 6, "综合素质测评": 8, "失物招领": 6, "心理测评": 6,
}


def refresh_custom_dict() -> None:
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.CUSTOM_DICT_FILE, "w", encoding="utf-8") as f:
        for word, freq in CAMPUS_WORDS.items():
            f.write(f"{word} {freq}\n")
    jieba.load_userdict(str(config.CUSTOM_DICT_FILE))


refresh_custom_dict()

STOPWORDS = {
    "的", "了", "和", "是", "在", "有", "为", "与", "及", "等", "或", "并",
    "对", "中", "上", "下", "时", "年", "月", "日", "人", "我们", "你们",
    "他们", "这", "那", "其", "将", "可", "需", "须", "以", "从", "到",
    "一个", "一次", "任何", "所有", "请", "如", "者", "按", "由", "被",
}


def tokenize(text: str, use_custom_dict: bool = True) -> List[Dict[str, str]]:
    """中文分词 + 词性标注。use_custom_dict=False 时可对比默认词典效果。"""
    if not isinstance(text, str):
        raise TypeError("text 必须是字符串")
    if not text.strip():
        raise ValueError("输入文本不能为空")
    if use_custom_dict:
        refresh_custom_dict()
    else:
        jieba.initialize()
    words = pseg.cut(text.strip())
    return [
        {"word": w.word, "pos": w.flag}
        for w in words
        if w.word.strip() and w.word not in STOPWORDS and not w.word.isspace()
    ]


def _tf(corpus_tokens: List[List[str]]) -> List[Dict[str, float]]:
    tf_list = []
    for tokens in corpus_tokens:
        counts = defaultdict(int)
        for t in tokens:
            counts[t] += 1
        total = max(len(tokens), 1)
        tf_list.append({t: c / total for t, c in counts.items()})
    return tf_list


def tfidf_keywords(text: str, top_k: int = 10) -> List[Dict[str, Any]]:
    """基于校园语料计算 IDF，返回 tf-idf 权重最高的关键词。"""
    from .corpus import clean_text
    from ..database import load_documents

    docs = [clean_text(d["content"]) for d in load_documents()]
    docs.append(clean_text(text))
    corpus_tokens = [
        [w.word for w in pseg.cut(d) if len(w.word) > 1 and w.word not in STOPWORDS]
        for d in docs
    ]
    tf_list = _tf(corpus_tokens)
    n = len(corpus_tokens)
    df = defaultdict(int)
    for tokens in corpus_tokens:
        for t in set(tokens):
            df[t] += 1
    target = tf_list[-1]
    scores = {
        t: weight * math.log((n + 1) / (df[t] + 1)) + 1e-12
        for t, weight in target.items()
    }
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    max_score = ranked[0][1] if ranked else 1.0
    return [{"word": w, "weight": round(s / max_score, 4)} for w, s in ranked]


def textrank_keywords(text: str, top_k: int = 10) -> List[Dict[str, Any]]:
    """调用 jieba.analyse 的 TextRank 实现，返回归一化权重。"""
    pairs = jieba.analyse.textrank(
        text, topK=top_k * 2, withWeight=True, allowPOS=("n", "v", "a", "nr", "ns", "nt")
    )
    pairs = [(w, s) for w, s in pairs if w not in STOPWORDS and len(w) > 1][:top_k]
    max_score = pairs[0][1] if pairs else 1.0
    return [{"word": w, "weight": round(s / max_score, 4)} for w, s in pairs]


def analyze(text: str, top_k: int = 10, use_custom_dict: bool = True) -> Dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("输入文本不能为空")
    tokens = tokenize(text, use_custom_dict=use_custom_dict)
    return {
        "text_length": len(text),
        "token_count": len(tokens),
        "unique_words": len({t["word"] for t in tokens}),
        "tokens": tokens[:200],
        "tfidf_keywords": tfidf_keywords(text, top_k),
        "textrank_keywords": textrank_keywords(text, top_k),
    }


def summarize(text: str, max_chars: int = 160) -> str:
    """抽取式摘要：按关键词覆盖度对句子打分。"""
    sentences = [s.strip() for s in re.split(r"(?<=[。！？])", text) if s.strip()]
    if not sentences:
        return ""
    keywords = {k["word"] for k in tfidf_keywords(text, 8)}
    scored = [
        (sum(1 for k in keywords if k in s) / math.sqrt(len(s) + 1), i, s)
        for i, s in enumerate(sentences)
    ]
    chosen = sorted(sorted(scored, reverse=True)[:3], key=lambda x: x[1])
    summary = "".join(s for _, _, s in chosen)
    return summary[:max_chars]


__all__ = ["analyze", "tokenize", "tfidf_keywords", "textrank_keywords",
           "summarize", "refresh_custom_dict", "CAMPUS_WORDS"]
