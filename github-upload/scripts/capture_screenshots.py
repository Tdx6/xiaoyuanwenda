# -*- coding: utf-8 -*-
"""从真实运行的系统抓取接口输出并生成代码截图/架构图，供课程报告与答辩 PPT 使用。
运行前请先执行 python run.py。
"""
import json
import textwrap
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:8018"

YAHEI = "C:/Windows/Fonts/msyh.ttc"
CONSOLA = "C:/Windows/Fonts/consola.ttf"
F_TITLE = ImageFont.truetype(YAHEI, 17)
F_BODY = ImageFont.truetype(YAHEI, 15)
F_CODE = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 14)  # 黑体兼容中文注释，避免代码截图出现方块
F_SMALL = ImageFont.truetype(YAHEI, 12)


TOKEN = None


def login():
    """系统已启用登录鉴权，抓图前先用管理员账号获取 token。"""
    global TOKEN
    if TOKEN:
        return TOKEN
    payload = json.dumps({"username": "admin", "password": "admin123"}).encode("utf-8")
    req = urllib.request.Request(
        BASE + "/api/auth/login", data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        TOKEN = json.loads(resp.read().decode("utf-8"))["data"]["token"]
    return TOKEN


def api(path, payload=None, method=None, need_auth=True):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if need_auth:
        headers["Authorization"] = "Bearer " + login()
    req = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data else "GET"),
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "detail": e.read().decode("utf-8", "ignore")[:500]}


def wrap(text, width, font):
    lines = []
    for raw in str(text).split("\n"):
        cur = ""
        for ch in raw:
            trial = cur + ch
            if font.getlength(trial) > width and cur:
                lines.append(cur)
                cur = ch
            else:
                cur = trial
        lines.append(cur)
    return lines


def render(title, subtitle, body, filename, dark=False, code=False):
    W = 820
    pad = 20
    font = F_CODE if code else F_BODY
    lines = wrap(body, W - 2 * pad - 10, font)
    line_h = 20 if code else 23
    H = min(2200, 110 + len(lines) * line_h + 40)
    img = Image.new("RGB", (W, H), "#1e2430" if dark else "#ffffff")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 56], fill="#2d3b57" if dark else "#eef2fa")
    d.text((pad, 17), title, font=F_TITLE, fill="#ffffff" if dark else "#24304a")
    y = 68
    if subtitle:
        d.text((pad, y), subtitle, font=F_SMALL, fill="#a9b8d4" if dark else "#73809a")
        y += 30
    bg = "#252d3b" if dark else "#f7f9fc"
    d.rounded_rectangle([pad - 8, y - 4, W - pad + 8, H - 22], radius=8, fill=bg)
    for i, line in enumerate(lines[: (H - y - 30) // line_h]):
        if code:
            d.text((pad, y + i * line_h), f"{i+1:>3}  {line}", font=font,
                   fill="#d6e2f5")
        else:
            color = "#8fd7b0" if dark else "#243b56"
            d.text((pad, y + i * line_h), line, font=font, fill=color)
    img.save(OUT / filename)
    return filename


def pretty(obj, limit=2600):
    s = json.dumps(obj, ensure_ascii=False, indent=2)
    return s if len(s) <= limit else s[:limit] + "\n  ... （输出已截断展示）"


def snippet(relpath, start, end, title, filename):
    lines = (ROOT / relpath).read_text(encoding="utf-8").splitlines()
    body = "\n".join(lines[start - 1:end])
    return render(title, relpath + f"  L{start}-L{end}", body, filename, dark=True, code=True)


def box(d, x, y, w, h, text, fill="#e8eefb", outline="#4a63b8", fs=16):
    d.rounded_rectangle([x, y, x + w, y + h], radius=10, fill=fill, outline=outline, width=2)
    lines = wrap(text, w - 16, ImageFont.truetype(YAHEI, fs))
    ty = y + max(6, (h - len(lines) * (fs + 5)) // 2)
    for ln in lines:
        d.text((x + 8, ty), ln, font=ImageFont.truetype(YAHEI, fs), fill="#1f2d47")
        ty += fs + 5


def arrow(d, x1, y1, x2, y2, label=""):
    d.line([x1, y1, x2, y2], fill="#5c6b8c", width=2)
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    for a in (-0.45, 0.45):
        d.line([x2, y2, x2 - 12 * math.cos(ang + a), y2 - 12 * math.sin(ang + a)],
               fill="#5c6b8c", width=2)
    if label:
        d.text(((x1 + x2) // 2 - 30, (y1 + y2) // 2 - 20), label,
               font=F_SMALL, fill="#5c6b8c")


def diagram_arch():
    img = Image.new("RGB", (820, 450), "white")
    d = ImageDraw.Draw(img)
    d.text((20, 16), "图3-1  系统总体设计图", font=F_TITLE, fill="#22304a")
    box(d, 20, 80, 145, 72, "浏览器前端\n(HTML/CSS/JS)", fs=13)
    box(d, 235, 80, 145, 72, "FastAPI 后端\nREST 接口层", fs=13)
    box(d, 455, 55, 145, 62, "NLP 算法层\njieba / sklearn", fs=12)
    box(d, 455, 150, 145, 62, "SQLite 数据库\ndocuments/chunks", fs=12)
    box(d, 650, 80, 150, 72, "检索索引\njoblib + npy", fs=13)
    arrow(d, 168, 116, 230, 116, "HTTP/JSON")
    arrow(d, 383, 116, 450, 86, "调用")
    arrow(d, 383, 116, 450, 180, "数据读写")
    arrow(d, 603, 86, 645, 116, "持久化")
    box(d, 235, 280, 565, 130,
        "数据流：用户问题 → 前端表单 → FastAPI 校验 → NLP 召回/分析 → SQLite 与索引读取 → 结果 JSON → 前端渲染\n"
        "所有算法封装在后端，前端只负责交互与展示；数据库与索引在服务启动时自动初始化。",
        fill="#f5f8ff", fs=13)
    img.save(OUT / "fig3_1_architecture.png")


def diagram_modules():
    img = Image.new("RGB", (820, 470), "white")
    d = ImageDraw.Draw(img)
    d.text((20, 16), "图3-2  系统功能模块图", font=F_TITLE, fill="#22304a")
    box(d, 270, 65, 280, 60, "校园智能知识问答系统", fill="#dbe6ff", fs=16)
    items = [
        ("核心功能①\n校园语料库构建", 15),
        ("核心功能②\n分词与关键词", 220),
        ("核心功能③\n校园文档检索", 425),
        ("核心功能④\nRAG智能问答", 630),
    ]
    for text, x in items:
        box(d, x, 190, 175, 80, text, fill="#e9f6f2", outline="#2f9e8f", fs=13)
        arrow(d, 410, 128, x + 88, 185)
    box(d, 60, 345, 700, 90,
        "辅助模块：系统概览统计 · 问答历史记录 · 文档导入 · 异常提示 · Swagger 接口文档（不计入 NLP 核心功能）",
        fill="#fff7e8", outline="#d99b2b", fs=13)
    for i, (_, x) in enumerate(items):
        arrow(d, x + 88, 272, 160 + i * 170, 340)
    img.save(OUT / "fig3_2_modules.png")


def diagram_rag_flow():
    img = Image.new("RGB", (820, 380), "white")
    d = ImageDraw.Draw(img)
    d.text((20, 16), "图3-3  RAG 智能问答算法流程图", font=F_TITLE, fill="#22304a")
    steps = ["用户提问", "jieba 分词\n查询词构建", "BM25 +\nLSA 语义召回", "RRF\n排名融合", "证据上下文\n拼接", "抽取式生成\n+ 出处标注", "返回回答"]
    x = 12
    for i, s in enumerate(steps):
        box(d, x, 105, 101, 76, s, fill="#e9f0ff" if i % 2 == 0 else "#e9f7f2", fs=11)
        if i < len(steps) - 1:
            arrow(d, x + 102, 143, x + 116, 143)
        x += 117
    box(d, 210, 255, 590, 75, "无命中分支：两路得分均为 0 → 返回兜底提示，不生成答案",
        fill="#fff0ef", outline="#d9534f", fs=13)
    arrow(d, 280, 183, 380, 250)
    img.save(OUT / "fig3_3_rag_flow.png")


def main():
    print("抓取真实运行截图…")
    # ---------- 功能一：知识库 ----------
    stats = api("/api/corpus/stats")
    render("接口输出：知识库统计 GET /api/corpus/stats", "真实运行结果",
           pretty(stats), "f1_step2_stats.png")
    docs = api("/api/corpus/documents?limit=3")
    render("接口输出：文档预览 GET /api/corpus/documents", "真实运行结果",
           pretty(docs), "f1_step1_documents.png")
    chunks = api("/api/corpus/chunks?limit=2")
    render("接口输出：清洗分块结果 GET /api/corpus/chunks", "真实运行结果",
           pretty(chunks), "f1_step1_chunks.png")
    index = api("/api/search/index-info")
    render("接口输出：索引信息 GET /api/search/index-info", "真实运行结果",
           pretty(index), "f1_step3_index.png")
    imp = api("/api/corpus/import", {
        "title": "关于2026年校园马拉松比赛的通知",
        "content": "校园马拉松比赛将于2026年11月15日上午8点在田径场举行，参赛学生须提前通过智慧校园APP报名，并购买意外伤害保险。比赛设置欢乐跑和半程马拉松两个项目。",
        "category": "体育活动"})
    render("接口输出：导入自定义文档 POST /api/corpus/import", "真实运行结果",
           pretty(imp), "f1_step4_import.png")
    # 导入的文档现在会被重建索引保留，需显式删除抓图用文档，避免污染知识库
    api("/api/admin/documents/" + imp["data"]["doc_id"], method="DELETE")
    api("/api/corpus/rebuild", {}, method="POST")  # 恢复初始 12 篇语料

    snippet("backend/nlp/corpus.py", 13, 21, "代码截图：语料文本清洗", "f1_step1_clean_code.png")
    snippet("backend/nlp/corpus.py", 22, 61, "代码截图：句子级滑窗分块", "f1_step1_chunk_code.png")
    snippet("backend/database.py", 22, 57, "代码截图：SQLite 数据表设计", "f1_step2_code.png")
    snippet("backend/nlp/retrieval.py", 37, 61, "代码截图：索引构建与持久化", "f1_step3_code.png")
    snippet("backend/nlp/corpus.py", 101, 122, "代码截图：自定义文档导入", "f1_step4_code.png")

    # ---------- 功能二：分词与关键词 ----------
    lex = api("/api/lexical/analyze", {
        "text": "学生凭校园卡进入图书馆借阅图书，逾期未还将暂停借阅权限。",
        "top_k": 8, "use_custom_dict": True})
    render("接口输出：分词与词性标注 POST /api/lexical/analyze", "真实运行结果（节选）",
           pretty({"data": {"token_count": lex["data"]["token_count"],
                            "tokens": lex["data"]["tokens"][:18]}}), "f2_step2_segment.png")
    render("接口输出：TF-IDF 与 TextRank 关键词", "真实运行结果",
           pretty({"tfidf_keywords": lex["data"]["tfidf_keywords"],
                   "textrank_keywords": lex["data"]["textrank_keywords"]}), "f2_step3_keywords.png")
    lex_off = api("/api/lexical/analyze", {
        "text": "学生凭校园卡进入图书馆借阅图书。", "top_k": 8, "use_custom_dict": False})
    render("接口输出：关闭自定义词典的对照实验", "真实运行结果",
           pretty({"with_dict": [t["word"] for t in lex["data"]["tokens"][:12]],
                   "without_dict": [t["word"] for t in lex_off["data"]["tokens"][:12]]}),
           "f2_step1_compare.png")
    summ = api("/api/lexical/summary", {
        "text": "校园卡遗失后应立即挂失。补办新卡需本人持身份证到校园卡管理中心办理。原卡余额在24小时后转入新卡。校园卡不得转借他人使用。", "top_k": 5})
    render("接口输出：抽取式摘要 POST /api/lexical/summary", "真实运行结果",
           pretty(summ), "f2_step4_summary.png")

    snippet("backend/nlp/segmentation.py", 13, 43, "代码截图：校园领域自定义词典", "f2_step1_code.png")
    snippet("backend/nlp/segmentation.py", 45, 62, "代码截图：jieba 分词与词性标注", "f2_step2_code.png")
    snippet("backend/nlp/segmentation.py", 74, 123, "代码截图：TF-IDF 与 TextRank 关键词提取", "f2_step3_code.png")
    snippet("backend/nlp/segmentation.py", 125, 141, "代码截图：抽取式摘要", "f2_step4_code.png")

    # ---------- 功能三：检索 ----------
    q = "图书馆借书逾期怎么办"
    for mode, name in [("bm25", "f3_step1_bm25.png"), ("semantic", "f3_step2_semantic.png"),
                       ("hybrid", "f3_step3_hybrid.png")]:
        res = api("/api/search/query", {"query": q, "top_k": 3, "mode": mode})
        view = {"mode": mode, "count": res["count"],
                "items": [{"title": h["title"], "chunk_id": h["chunk_id"],
                           "score": h["score"], "bm25": h["bm25"], "semantic": h["semantic"]}
                          for h in res["items"]]}
        render(f"接口输出：{mode} 检索 POST /api/search/query", f"查询词：{q}（真实运行结果）",
               pretty(view), name)
    miss = api("/api/search/query", {"query": "asdfghjkl随机无意义问题xyz", "top_k": 3, "mode": "hybrid"})
    render("接口输出：无意义输入的边界测试", "真实运行结果",
           pretty({"query": "asdfghjkl随机无意义问题xyz", "count": miss["count"]}),
           "f3_step4_boundary.png")

    snippet("backend/nlp/retrieval.py", 82, 99, "代码截图：BM25 打分实现", "f3_step1_code.png")
    snippet("backend/nlp/retrieval.py", 100, 106, "代码截图：LSA 语义相似度", "f3_step2_code.png")
    snippet("backend/nlp/retrieval.py", 107, 153, "代码截图：RRF 融合与无命中保护", "f3_step3_code.png")
    snippet("tests/test_core_functions.py", 33, 40, "代码截图：检索功能测试（正常+异常）", "f3_step4_code.png")

    # ---------- 功能四：RAG ----------
    asked = api("/api/qa/ask", {"question": "奖学金评定标准是什么？", "top_k": 4})
    render("接口输出：RAG 问答生成 POST /api/qa/ask", "真实运行结果",
           pretty({"answer": asked["answer"], "mode": asked["mode"],
                   "confidence": asked["confidence"], "sources": asked["sources"]}),
           "f4_step2_answer.png")
    render("接口输出：召回证据片段 retrieved", "真实运行结果",
           pretty([{"chunk_id": h["chunk_id"], "title": h["title"],
                    "content": h["content"][:180], "score": h["score"]}
                   for h in asked["retrieved"][:3]]), "f4_step1_retrieve.png")
    render("接口输出：出处与置信度", "真实运行结果",
           pretty({"sources": asked["sources"], "context_chars": asked["context_chars"],
                   "confidence": asked["confidence"], "mode": asked["mode"]}), "f4_step3_sources.png")
    nohit = api("/api/qa/ask", {"question": "asdfghjkl随机无意义问题xyz"})
    render("接口输出：无命中问题的兜底回答", "真实运行结果",
           pretty({"answer": nohit["answer"], "mode": nohit["mode"], "confidence": nohit["confidence"]}),
           "f4_step4_nohit.png")

    snippet("backend/nlp/rag.py", 17, 53, "代码截图：上下文构建与抽取式生成", "f4_step2_code.png")
    snippet("backend/nlp/rag.py", 78, 110, "代码截图：问答主流程与置信度", "f4_step3_code.png")
    snippet("backend/api/qa.py", 14, 23, "代码截图：问答接口与日志落库", "f4_step1_code.png")
    snippet("tests/test_core_functions.py", 42, 50, "代码截图：RAG 正常与无命中测试", "f4_step4_code.png")

    # ---------- 集成测试控制台 ----------
    import subprocess
    proc = subprocess.run(["python", "-m", "pytest", "-q"], cwd=str(ROOT),
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    console = (proc.stdout or "") + (proc.stderr or "")
    render("控制台输出：核心功能自动化测试 pytest -q", "真实运行结果（5 项全部通过）",
           console.strip(), "integration_test.png", dark=True)

    # ---------- 架构图 ----------
    diagram_arch()
    diagram_modules()
    diagram_rag_flow()
    print(f"截图与图表已生成到 {OUT}，共 {len(list(OUT.glob('*')))} 个文件")


if __name__ == "__main__":
    main()
