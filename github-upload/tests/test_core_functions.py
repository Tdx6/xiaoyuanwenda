# -*- coding: utf-8 -*-
"""四个核心功能的正常输入与异常/边界输入测试。运行：pytest -q"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import database  # noqa: E402
from backend.nlp import corpus as corpus_mod  # noqa: E402
from backend.nlp import rag, retrieval, segmentation  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup():
    corpus_mod.build_corpus()


def test_corpus_chunk_and_clean():
    assert corpus_mod.clean_text("  学生  凭卡\n\n入馆  ") == "学生 凭卡\n入馆"
    chunks = corpus_mod.chunk_text("第一句。第二句！第三句？", "T", "DOC-T", size=10, overlap=2)
    assert chunks and all(c["content"] for c in chunks)
    assert chunks[0]["chunk_id"] == "DOC-T-C01"


def test_corpus_import_boundary():
    with pytest.raises(ValueError):
        corpus_mod.import_document("短文本", "太短")


def test_segmentation_normal_and_boundary():
    result = segmentation.analyze("学生凭校园卡进入图书馆借阅图书。")
    assert result["token_count"] > 0
    assert any(t["word"] == "校园卡" for t in result["tokens"])
    assert result["tfidf_keywords"] and result["textrank_keywords"]
    with pytest.raises(ValueError):
        segmentation.tokenize("   ")


def test_retrieval_normal_and_boundary():
    r = retrieval.get_retriever()
    hits = r.search("图书馆借书逾期怎么办", top_k=3, mode="hybrid")
    assert 0 < len(hits) <= 3
    assert hits[0]["score"] > 0
    assert any("图书馆" in h["title"] for h in hits)
    with pytest.raises(ValueError):
        r.search("")


def test_rag_answer_normal_and_no_hit():
    r = retrieval.get_retriever()
    hits = r.search("奖学金评定标准", top_k=3)
    res = rag.answer("奖学金评定标准是什么？", hits)
    assert len(res["answer"]) > 30
    assert res["sources"]
    no_hit = rag.answer("这个问题和校园毫无关联xyz123", [])
    assert no_hit["mode"] == "no-hit" and no_hit["confidence"] == 0.0
    with pytest.raises(ValueError):
        rag.answer("", hits)


def test_import_updates_live_index_and_document_detail():
    """导入文档后，检索单例必须同步更新，且文档详情可查看、证据可溯源。"""
    before = retrieval.get_retriever().stats()["chunks"]
    content = "校园共享单车必须停放在指定区域，禁止进入教学楼内，违反者将予以通报批评。"
    data = corpus_mod.import_document("测试-共享单车停放", content, "学生管理")
    doc_id = data["doc_id"]
    try:
        assert retrieval.get_retriever().stats()["chunks"] > before
        hits = retrieval.get_retriever().search("共享单车停放", top_k=5)
        assert any(h["doc_id"] == doc_id for h in hits)
        detail = corpus_mod.get_document_detail(doc_id)
        assert detail and detail["chunks"] and detail["content"] == content
        result = rag.answer("共享单车停在哪里", retrieval.get_retriever().search("共享单车停放", 3))
        assert any(s["doc_id"] == doc_id for s in result["sources"])
    finally:
        with database.get_conn() as conn:
            conn.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE doc_id=?", (doc_id,))
        corpus_mod.build_corpus()


def test_preview_contains_doc_id_for_clickable_list():
    items = corpus_mod.corpus_preview(3)
    assert all("doc_id" in x and "preview" in x for x in items)


# ---------------- 登录与角色权限 ----------------
def test_password_hash_and_verify():
    from backend import auth
    hashed = auth.hash_password("Test@12345")
    assert hashed != "Test@12345" and hashed.startswith("pbkdf2_sha256$")
    assert auth.verify_password("Test@12345", hashed)
    assert not auth.verify_password("wrong", hashed)


def test_login_roles_and_permission_boundary():
    """未登录 401；普通用户可问答但不可管理；管理员可访问后台。"""
    from fastapi.testclient import TestClient
    from backend import config
    from backend.app import app

    with TestClient(app) as client:
        assert client.get("/api/corpus/stats").status_code == 401

        admin = client.post("/api/auth/login", json={
            "username": "admin", "password": config.ADMIN_DEFAULT_PASSWORD})
        assert admin.status_code == 200 and admin.json()["data"]["user"]["role"] == "admin"
        admin_h = {"Authorization": "Bearer " + admin.json()["data"]["token"]}
        assert client.get("/api/admin/overview", headers=admin_h).status_code == 200

        normal = client.post("/api/auth/login", json={
            "username": "user", "password": config.USER_DEFAULT_PASSWORD})
        assert normal.status_code == 200
        user_h = {"Authorization": "Bearer " + normal.json()["data"]["token"]}
        assert client.post("/api/qa/ask", json={"question": "校园卡丢了怎么办"},
                           headers=user_h).status_code == 200
        assert client.get("/api/admin/overview", headers=user_h).status_code == 403
        assert client.post("/api/corpus/import", json={
            "title": "越权导入", "content": "普通用户不应具有导入权限测试文本内容"},
            headers=user_h).status_code == 403

        assert client.post("/api/auth/logout", headers=user_h).status_code == 200
        assert client.get("/api/auth/me", headers=user_h).status_code == 401


def test_admin_document_crud_and_rebuild():
    """管理员新建/编辑/删除文档，索引同步且重建后不复活。"""
    from fastapi.testclient import TestClient
    from backend import config, database
    from backend.app import app

    with TestClient(app) as client:
        token = client.post("/api/auth/login", json={
            "username": "admin", "password": config.ADMIN_DEFAULT_PASSWORD
        }).json()["data"]["token"]
        h = {"Authorization": "Bearer " + token}

        created = client.post("/api/admin/documents", headers=h, json={
            "title": "测试-实验室安全规定",
            "content": "进入实验室必须佩戴护目镜，结束后关闭电源并登记设备使用情况。",
            "category": "后勤服务"})
        assert created.status_code == 200
        doc_id = created.json()["data"]["doc_id"]

        try:
            updated = client.put("/api/admin/documents/" + doc_id, headers=h, json={
                "title": "测试-实验室安全规定（修订）",
                "content": "进入实验室必须佩戴护目镜与防护手套，结束后关闭电源并登记设备使用情况。",
                "category": "后勤服务"})
            assert updated.status_code == 200
            detail = client.get("/api/admin/documents/" + doc_id, headers=h).json()["data"]
            assert "防护手套" in detail["content"]
            assert any(doc_id == hit["doc_id"] for hit in
                       client.post("/api/search/query", headers=h,
                                   json={"query": "实验室 护目镜"}).json()["items"])

            assert client.delete("/api/admin/documents/" + doc_id, headers=h).status_code == 200
            client.post("/api/corpus/rebuild", headers=h)
            ids = [x["doc_id"] for x in
                   client.get("/api/corpus/documents?limit=500", headers=h).json()["items"]]
            assert doc_id not in ids
        finally:
            with database.get_conn() as conn:
                conn.execute("DELETE FROM deleted_docs WHERE doc_id=?", (doc_id,))
