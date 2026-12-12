# -*- coding: utf-8 -*-
"""管理员后台：用户管理、文档增删改、系统总览与索引维护。"""
from fastapi import APIRouter, Depends, HTTPException

from .. import auth, database
from ..nlp import corpus
from ..schemas import DocumentUpdateIn, ImportIn, UserCreateIn, UserUpdateIn

router = APIRouter(
    prefix="/api/admin",
    tags=["管理员后台"],
    dependencies=[Depends(auth.require_admin)],
)


@router.get("/overview")
def overview():
    from ..nlp.retrieval import get_retriever
    data = database.get_stats()
    data.update({
        "users": len(database.list_users()),
        "admins": database.count_admins(),
        "categories": database.category_distribution(),
        "recent_logs": database.recent_logs(5),
        "index": get_retriever().stats(),
    })
    return {"ok": True, "data": data}


# ---------------- 用户管理 ----------------
@router.get("/users")
def users():
    return {"ok": True, "items": database.list_users()}


@router.post("/users")
def create_user(payload: UserCreateIn):
    if database.get_user_by_username(payload.username):
        raise HTTPException(400, "用户名已存在")
    uid = database.insert_user(
        payload.username, auth.hash_password(payload.password),
        payload.role, payload.display_name,
    )
    return {"ok": True, "message": "用户创建成功",
            "data": {"id": uid, "username": payload.username, "role": payload.role}}


@router.put("/users/{user_id}")
def update_user(user_id: int, payload: UserUpdateIn, current=Depends(auth.require_admin)):
    target = database.get_user_by_id(user_id)
    if not target:
        raise HTTPException(404, "用户不存在")
    fields = payload.model_dump(exclude_none=True)

    # 防止误操作把自己降级或停用，导致无人可管理
    if user_id == current["id"] and ("role" in fields or "status" in fields):
        raise HTTPException(400, "不能修改当前登录账号的角色或状态")
    new_role = fields.get("role", target["role"])
    new_status = fields.get("status", target["status"])
    if target["role"] == "admin" and (new_role != "admin" or new_status != 1):
        if database.count_admins() <= 1:
            raise HTTPException(400, "系统必须保留至少一名启用状态的管理员")

    database.update_user(user_id, fields)
    if "role" in fields or "status" in fields:
        database.purge_sessions(user_id)
    return {"ok": True, "message": "用户已更新", "data": database.get_user_by_id(user_id)}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, current=Depends(auth.require_admin)):
    target = database.get_user_by_id(user_id)
    if not target:
        raise HTTPException(404, "用户不存在")
    if user_id == current["id"]:
        raise HTTPException(400, "不能删除当前登录的账号")
    if target["role"] == "admin" and database.count_admins() <= 1:
        raise HTTPException(400, "系统必须保留至少一名管理员")
    database.delete_user(user_id)
    return {"ok": True, "message": f"用户 {target['username']} 已删除"}


# ---------------- 文档增删改查 ----------------
@router.get("/documents/{doc_id}")
def read_document(doc_id: str):
    doc = corpus.get_document_detail(doc_id)
    if not doc:
        raise HTTPException(404, "文档不存在或已被移除")
    return {"ok": True, "data": doc}


@router.post("/documents")
def create_document(payload: ImportIn):
    try:
        data = corpus.import_document(payload.title, payload.content,
                                      payload.category, payload.source)
        return {"ok": True, "message": "文档已创建并更新索引", "data": data}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.put("/documents/{doc_id}")
def edit_document(doc_id: str, payload: DocumentUpdateIn):
    try:
        data = corpus.update_document(doc_id, payload.title, payload.content,
                                      payload.category, payload.source)
        return {"ok": True, "message": "文档已更新并刷新索引", "data": data}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.delete("/documents/{doc_id}")
def remove_document(doc_id: str):
    try:
        data = corpus.delete_document(doc_id)
        return {"ok": True, "message": "文档已删除并刷新索引", "data": data}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/corpus/rebuild")
def rebuild():
    try:
        return {"ok": True, "message": "知识库与索引重建完成",
                "data": corpus.build_corpus(verbose=True)}
    except Exception as exc:  # pragma: no cover
        raise HTTPException(500, f"重建失败：{exc}")
