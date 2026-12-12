# -*- coding: utf-8 -*-
"""登录、登出、当前用户与个人密码修改接口。"""
from fastapi import APIRouter, Depends, HTTPException, Request

from .. import auth, database
from ..schemas import LoginIn, PasswordIn

router = APIRouter(prefix="/api/auth", tags=["认证与权限"])


@router.post("/login")
def login(payload: LoginIn):
    data = auth.login(payload.username, payload.password)
    return {"ok": True, "message": "登录成功", "data": data}


@router.post("/logout")
def logout(request: Request, user=Depends(auth.get_current_user)):
    auth.logout(user["token"])
    return {"ok": True, "message": "已退出登录"}


@router.get("/me")
def me(user=Depends(auth.get_current_user)):
    return {"ok": True, "data": auth.public_user(user)}


@router.post("/password")
def change_password(payload: PasswordIn, user=Depends(auth.get_current_user)):
    account = database.get_user_by_id(user["id"])
    if not account or not auth.verify_password(payload.old_password, account["password_hash"]):
        raise HTTPException(400, "原密码不正确")
    database.update_user(user["id"], {"password_hash": auth.hash_password(payload.new_password)})
    database.purge_sessions(user["id"])
    return {"ok": True, "message": "密码已修改，请重新登录"}
