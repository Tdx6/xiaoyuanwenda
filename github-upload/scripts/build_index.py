# -*- coding: utf-8 -*-
"""单独重建知识库与检索索引（也可由服务启动时自动完成）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.nlp.corpus import build_corpus  # noqa: E402

if __name__ == "__main__":
    stats = build_corpus(verbose=True)
    print("索引构建完成：", stats)
