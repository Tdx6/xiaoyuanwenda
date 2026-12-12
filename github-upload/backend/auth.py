# -*- coding: utf-8 -*-
"""认证与角色权限：PBKDF2 密码哈希 + token 会话 + FastAPI 依赖。"""
import hashlib
import hmac
import secrets
import time
from typing import Any, Dict

from fastapi import Depends, HTTPException, Request

from . import config, database

_PBKDF2_ROUNDS = 120_000


def hash_password(password: str) -> str:
    """生成带随机盐的 PBKDF2 哈希，格式为 算法$轮数$盐$摘要。"""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), _PBKDF2_ROUNDS
    )
    return f"pbkdf2_sha256${_PBKDF2_ROUNDS}${salt}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt, digest = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        calculated = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(rounds)
        )
        return hmac.compare_digest(calculated.hex(), digest)
    except (ValueError, TypeError):
        return False


def public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    """去掉敏感字段，返回给前端的用户信息。"""
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "display_name": user.get("display_name") or user["username"],
    }


def init_accounts() -> None:
    """首次启动时初始化默认管理员与普通用户（密码可用环境变量覆盖）。"""
    if database.count_users() > 0:
        return
    database.insert_user("admin", hash_password(config.ADMIN_DEFAULT_PASSWORD),
                         "admin", "系统管理员")
    database.insert_user("user", hash_password(config.USER_DEFAULT_PASSWORD),
                         "user", "校园用户")


def login(username: str, password: str) -> Dict[str, Any]:
    user = database.get_user_by_username(username.strip())
    if not user or not verify_password(password, user["password_hash"]):
        raise HTTPException(401, "用户名或密码错误")
    if user["status"] != 1:
        raise HTTPException(403, "该账号已被停用，请联系管理员")
    token = secrets.token_urlsafe(32)
    expires_at = time.time() + config.SESSION_HOURS * 3600
    database.create_session(user["id"], token, expires_at)
    return {"token": token, "user": public_user(user),
            "expires_in_hours": config.SESSION_HOURS}


def logout(token: str) -> None:
    database.delete_session(token)


def get_current_user(request: Request) -> Dict[str, Any]:
    """所有业务接口共用：从 Authorization: Bearer <token> 解析当前用户。"""
    header = request.headers.get("Authorization", "")
    if not header.lower().startswith("bearer "):
        raise HTTPException(401, "请先登录后再访问")
    token = header[7:].strip()
    user = database.get_session(token)
    if not user:
        raise HTTPException(401, "登录状态已失效，请重新登录")
    return user


def require_admin(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(403, "该操作需要管理员权限")
    return user
