# -*- coding: utf-8 -*-
"""API 请求/响应数据模型。"""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TextIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000, description="待处理文本")
    top_k: int = Field(10, ge=1, le=30)
    use_custom_dict: bool = True


class SearchIn(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(5, ge=1, le=20)
    mode: str = Field("hybrid", description="hybrid / bm25 / semantic")


class QaIn(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(4, ge=1, le=10)
    use_llm: bool = False


class ImportIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    content: str = Field(..., min_length=10, max_length=20000)
    category: str = "自定义"
    source: str = "用户导入"


class Ok(BaseModel):
    ok: bool = True
    message: str = ""
    data: Optional[Dict[str, Any]] = None
    items: Optional[List[Dict[str, Any]]] = None


# ---------------- 认证与后台管理 ----------------
class LoginIn(BaseModel):
    username: str = Field(..., min_length=1, max_length=50, description="用户名")
    password: str = Field(..., min_length=1, max_length=100, description="密码")


class UserCreateIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=30,
                          pattern=r"^[A-Za-z0-9_]+$", description="字母数字下划线")
    password: str = Field(..., min_length=6, max_length=100)
    role: str = Field("user", pattern=r"^(admin|user)$")
    display_name: str = ""


class UserUpdateIn(BaseModel):
    role: Optional[str] = Field(None, pattern=r"^(admin|user)$")
    status: Optional[int] = Field(None, ge=0, le=1)
    display_name: Optional[str] = Field(None, max_length=50)


class PasswordIn(BaseModel):
    old_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6, max_length=100)


class DocumentUpdateIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    content: str = Field(..., min_length=10, max_length=20000)
    category: str = Field("自定义", max_length=50)
    source: str = Field("管理员编辑", max_length=100)
