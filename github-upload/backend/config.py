# -*- coding: utf-8 -*-
"""全局配置：所有路径均基于项目根目录，便于直接克隆后运行。"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
INDEX_DIR = DATA_DIR / "indexes"
FRONTEND_DIR = BASE_DIR / "frontend"

CORPUS_FILE = RAW_DIR / "campus_docs.json"
CHUNKS_FILE = PROCESSED_DIR / "campus_chunks.json"
CUSTOM_DICT_FILE = PROCESSED_DIR / "custom_dict.txt"
DB_FILE = DATA_DIR / "campus.db"
VECTORIZER_FILE = INDEX_DIR / "tfidf_vectorizer.joblib"
SVD_FILE = INDEX_DIR / "lsa_model.joblib"
MATRIX_FILE = INDEX_DIR / "lsa_matrix.npy"

CHUNK_SIZE = 240          # 单个知识块最大字符数
CHUNK_OVERLAP = 40        # 相邻知识块重叠字符数
DEFAULT_TOP_K = 5         # 检索默认返回条数
MAX_CONTEXT_CHARS = 1200  # 送入生成模块的最大上下文长度

# 认证：默认账号仅首次初始化数据库时创建，可用环境变量覆盖初始密码
ADMIN_DEFAULT_PASSWORD = os.getenv("QA_ADMIN_PASSWORD") or "admin123"
USER_DEFAULT_PASSWORD = os.getenv("QA_USER_PASSWORD") or "user123"
SESSION_HOURS = float(os.getenv("QA_SESSION_HOURS", "12"))

# 可选：配置后 RAG 将调用 OpenAI 兼容接口；不配置则使用本地抽取式生成
LLM_API_KEY = ""
LLM_BASE_URL = "https://api.openai.com/v1"
LLM_MODEL = "gpt-4o-mini"
