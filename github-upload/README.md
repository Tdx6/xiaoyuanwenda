# 校园智能知识问答系统

> **上传须知**：本文件夹内容应上传到仓库**根目录**（与仓库已有的 README.md 同级）。
> 上传时仓库原有的 README.md 会被本项目的 README.md 覆盖——这是正常的，新 README 含完整运行说明。
> 请勿上传 `data/campus.db`、`data/indexes/*.joblib`、`data/indexes/*.npy`（首次启动会自动重建）。


> 《自然语言处理》课程期末项目 · 4 人小组综合实践
> 前后端分离 | 4 个可操作 NLP 核心功能 | 登录与管理员/用户角色权限 | SQLite 持久化 | 完全离线可运行

## 一、项目简介

本系统面向在校学生，把分散在教务处、图书馆、学生工作处等部门通知中的校园信息整合为可检索、可问答的知识库。学生可以用自然语言询问"校园卡丢了怎么办""奖学金评定标准是什么"等问题，系统先从知识库召回证据片段，再生成带出处的回答，避免凭空编造。

**四个核心功能（与 4 人分工一一对应）：**

| 编号 | 核心功能 | 技术要点 | 负责成员 |
|---|---|---|---|
| ① | 校园语料库与知识库构建 | 语料清洗、句子级滑窗分块、SQLite 入库、索引重建、自定义文档导入 | 张伟（组长） |
| ② | 中文分词与关键词提取 | jieba 领域自定义词典、词性标注、TF-IDF 与 TextRank 双路关键词 | 李静 |
| ③ | 校园文档混合检索 | BM25 关键词检索 + TF-IDF/LSA 语义检索 + RRF 排名融合 | 王磊 |
| ④ | RAG 智能问答（文本生成，必选） | 证据召回、抽取式生成、出处标注、无命中兜底、可选大模型 API | 陈晨 |

> 姓名与学号为示例占位，请按本组实际情况替换后再提交。

## 二、技术架构

```
浏览器（原生 HTML/CSS/JS，无 CDN 依赖）
        │  HTTP / JSON (Fetch)
        ▼
FastAPI 后端  ──  /api/auth  /api/corpus  /api/lexical  /api/search  /api/qa  /api/admin
        │
        ├── 认证层：登录 / token 会话 / PBKDF2 密码哈希 / admin-user 角色权限
        ├── NLP 层：jieba 分词 / TF-IDF / TextRank / BM25 / LSA / RAG
        ├── 数据层：SQLite（documents / chunks / query_logs / users / sessions）
        └── 索引层：joblib + npy 持久化向量索引（首次启动自动生成）
```

前端不依赖任何外部 CDN，答辩现场断网也能完整运行；RAG 默认使用本地抽取式生成，不调用任何外部 API。

## 三、快速开始

```bash
# 1. 克隆或解压后进入项目目录
cd campus-qa-system

# 2. 创建虚拟环境（推荐）
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 一键启动（首次启动自动清洗语料、建库、构建索引，约需十几秒）
python run.py
```

浏览器打开 **http://127.0.0.1:8018**，会先进入登录页。

| 角色 | 用户名 | 初始密码 | 权限 |
|---|---|---|---|
| 管理员 | `admin` | `admin123` | 文档增删改查、索引重建、用户管理、系统管理、智能问答与查询 |
| 普通用户 | `user` | `user123` | 智能问答、混合检索、分词关键词、文档只读查看 |

登录页提供一键填充按钮。初始密码可用环境变量 `QA_ADMIN_PASSWORD` / `QA_USER_PASSWORD` 覆盖（仅在数据库首次初始化时生效）。
管理员可在「系统管理 → 修改我的密码」中改密，改密后会话立即失效。

也可单独重建索引：`python scripts/build_index.py`
接口文档（Swagger UI）：http://127.0.0.1:8018/docs

**Windows 用户提示**：直接双击 `start.bat` 即可，它会自动选择 Python 3.9+（优先 3.13/3.12/3.11/3.10/3.9），
若检测到旧的 `.venv`（如 Anaconda Python 3.7）会自动重建。
本项目**不支持 Python 3.7/3.8**，因为 FastAPI 0.110+、scikit-learn 1.3+ 等依赖要求 3.9+。
如果命令行中出现 `No matching distribution found for fastapi>=0.110.0`，说明 pip 在旧版 Python 下运行，
解决方法是安装 Python 3.12（安装时勾选 "Add Python to PATH"）后重新双击 `start.bat`。

## 四、目录结构

```
campus-qa-system/
├── README.md                  # 本文件（运行说明）
├── requirements.txt           # 依赖清单
├── .gitignore                 # Git 忽略规则
├── run.py                     # 一键启动
├── backend/
│   ├── app.py                 # FastAPI 入口与静态资源挂载
│   ├── config.py              # 全局路径与参数配置
│   ├── database.py            # SQLite 建表与增删改查（含用户/会话表）
│   ├── auth.py                # 密码哈希、token 会话与角色权限依赖
│   ├── schemas.py             # Pydantic 请求模型
│   ├── api/                   # auth / admin 路由 + 4 组核心功能路由
│   └── nlp/                   # corpus / segmentation / retrieval / rag 四个算法模块
├── frontend/                  # 原生前端页面
├── data/
│   ├── raw/campus_docs.json   # 12 篇校园语料（示例数据）
│   ├── processed/             # 分块结果与领域词典
│   └── indexes/               # 检索索引（自动生成）
├── tests/test_core_functions.py  # 核心功能测试
├── docs/                      # 项目说明书（Word）与答辩 PPT
└── scripts/build_index.py     # 索引重建脚本
```

## 五、API 一览

> 除 `/api/health` 与 `/api/auth/login` 外，所有接口都需要在请求头携带 `Authorization: Bearer <token>`；
> 标注「管理员」的接口普通用户调用会返回 403。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查与统计（公开） |
| POST | `/api/auth/login` | 登录，返回 token 与用户信息（公开） |
| POST | `/api/auth/logout` | 退出登录，注销当前会话 |
| GET | `/api/auth/me` | 获取当前登录用户 |
| POST | `/api/auth/password` | 修改自己的密码（修改后需重新登录） |
| GET | `/api/corpus/stats` | 知识库统计 |
| GET | `/api/corpus/documents` | 文档预览（列表项可点击查看原文） |
| GET | `/api/corpus/documents/{doc_id}` | 单篇文档全文与知识块详情 |
| GET | `/api/corpus/chunks` | 知识块预览 |
| POST | `/api/corpus/rebuild` | 重建知识库与索引（管理员） |
| POST | `/api/corpus/import` | 导入新文档（管理员；TXT/MD/JSON 或粘贴正文，索引即时生效） |
| GET | `/api/admin/overview` | 系统总览：统计、分类分布、最近问答（管理员） |
| GET | `/api/admin/users` | 用户列表（管理员） |
| POST | `/api/admin/users` | 新建用户（管理员） |
| PUT | `/api/admin/users/{id}` | 修改角色/状态/显示名（管理员） |
| DELETE | `/api/admin/users/{id}` | 删除用户（管理员） |
| GET | `/api/admin/documents/{doc_id}` | 文档全文，供编辑使用（管理员） |
| POST | `/api/admin/documents` | 新建文档（管理员） |
| PUT | `/api/admin/documents/{doc_id}` | 编辑文档并刷新索引（管理员） |
| DELETE | `/api/admin/documents/{doc_id}` | 删除文档并刷新索引（管理员） |
| POST | `/api/admin/corpus/rebuild` | 重建索引（管理员） |
| POST | `/api/lexical/analyze` | 分词+词性+双路关键词 |
| POST | `/api/lexical/segment` | 仅分词与词性 |
| POST | `/api/lexical/summary` | 抽取式摘要 |
| POST | `/api/search/query` | 混合检索（mode=hybrid/bm25/semantic） |
| POST | `/api/qa/ask` | RAG 问答 |
| GET | `/api/qa/history` | 问答历史 |

请求示例：

```bash
# 1) 登录获取 token
TOKEN=$(curl -s -X POST http://127.0.0.1:8018/api/auth/login \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"user\",\"password\":\"user123\"}" | python -c "import sys,json;print(json.load(sys.stdin)['data']['token'])")

# 2) 携带 token 调用业务接口
curl -X POST http://127.0.0.1:8018/api/qa/ask \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" \
  -d "{\"question\":\"校园卡丢了怎么办？\",\"top_k\":4}"
```

### 前端交互说明

- **登录与角色**：未登录时只能看到登录页；登录后按角色显示菜单。普通用户侧栏只有工作空间（问答、检索、分词、知识库只读）；管理员额外出现「系统管理」分组（文档管理、用户管理、系统管理），知识库页的导入与重建入口也仅管理员可见。
- **文档管理（管理员）**：表格列出全部文档，支持搜索、查看原文、编辑正文/标题/分类、删除；保存后自动重新分块并刷新检索索引。删除的文档在重建语料时不会“复活”。
- **用户管理（管理员）**：创建账号并指定角色，启用/停用或删除用户；停用后该用户所有会话立即失效。系统强制保留至少一名启用状态的管理员，禁止停用或删除当前登录账号。
- **系统管理（管理员）**：账号/文档/知识块/问答次数统计、分类分布条形图、最近问答（含提问者）、索引重建与个人密码修改。
- **知识库 → 已收录文档**：点击任意文档卡片，右侧滑出详情抽屉，可查看文档全文与全部知识块，支持标题/编号搜索和分类筛选。
- **知识库 → 导入文档**：支持粘贴正文或直接选择/拖拽 `.txt` / `.md` / `.json` 文件（最大 2 MB）；导入后检索索引立即更新，无需重启服务；重建索引时会保留已导入文档。
- **智能问答 → 相关文件**：回答下方的来源卡片可点击，自动打开对应文档并将命中的知识块高亮定位。
- **检索结果**：每条命中同样可点击查看原文。

## 六、测试

```bash
pytest -q
```

覆盖了每个核心功能的**正常输入**与**异常/边界输入**（空文本、过短文档、无命中问题等）。

## 七、可选：接入大模型 API

默认本地生成即可满足演示。如需切换在线生成，复制 `.env.example` 为 `.env` 并填写密钥，同时在 `backend/config.py` 中读取环境变量（或直接填入配置）。**请勿把密钥、密码或未授权个人数据提交到仓库。**

## 八、交付材料

- `docs/项目说明书_校园智能知识问答系统.docx`：按课程要求编写的完整实验报告（封面、目录、5 章、每个核心功能 4 个步骤及真实截图）。
- `docs/答辩PPT_校园智能知识问答系统/答辩PPT_校园智能知识问答系统.pptx`：14 页答辩演示文稿；同目录保留 `.slide` 源文件、设计说明与配图资源。
- `docs/screenshots/`：报告与 PPT 使用的真实接口输出、代码截图和架构图（由 `scripts/capture_screenshots.py` 生成）。
- 姓名、学号与班级为示例占位，提交前请按本组实际情况替换。

## 九、上传到 GitHub

```bash
git init
git add .
git commit -m "Initial commit: campus intelligent QA system"
git branch -M main
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

`.gitignore` 已排除数据库与索引等运行时文件，克隆后首次启动会自动重建。
