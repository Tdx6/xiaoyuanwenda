# -*- coding: utf-8 -*-
"""FastAPI 应用入口：启动自动初始化知识库并挂载前端静态资源。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import auth, config, database
from .api import admin, auth as auth_api, corpus as corpus_api
from .api import lexical, qa, search
from .nlp import corpus as corpus_nlp


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    auth.init_accounts()
    stats = database.get_stats()
    if stats["chunks"] == 0 or not config.MATRIX_FILE.exists():
        corpus_nlp.build_corpus(verbose=True)
    else:
        from .nlp.retrieval import get_retriever
        get_retriever()
    yield


app = FastAPI(
    title="校园智能知识问答系统 API",
    description="自然语言处理课程项目：知识库构建 / 分词关键词 / 混合检索 / RAG问答 / 登录与角色权限",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_api.router)
app.include_router(admin.router)
app.include_router(corpus_api.router)
app.include_router(lexical.router)
app.include_router(search.router)
app.include_router(qa.router)


@app.get("/api/health")
def health():
    return {"ok": True, "status": "running", "stats": database.get_stats()}


# 前端静态资源挂载必须放在所有 API 路由之后
app.mount("/", StaticFiles(directory=str(config.FRONTEND_DIR), html=True), name="frontend")
