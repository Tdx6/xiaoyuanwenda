/* 校园智问前端：原生 JS + Fetch，登录鉴权 / 角色分区 / 后台管理 */
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const state = { docs: [], adminDocs: [], user: null, token: null };
let toastTimer = null;

/* ---------- 会话 ---------- */
function getSaved() {
  try { return JSON.parse(localStorage.getItem('campusQA') || '{}'); }
  catch (e) { return {}; }
}
function saveSession(token, user) {
  localStorage.setItem('campusQA', JSON.stringify({ token, user }));
  state.token = token; state.user = user;
}
function clearSession() {
  localStorage.removeItem('campusQA');
  state.token = null; state.user = null;
}
function showLogin(message = '') {
  document.body.classList.remove('authed');
  $('loginError').textContent = message;
  $('loginScreen').style.display = 'grid';
}
function showApp() {
  document.body.classList.add('authed');
  $('loginScreen').style.display = 'none';
  const isAdmin = state.user && state.user.role === 'admin';
  $('userName').textContent = state.user.display_name || state.user.username;
  $('userRole').textContent = isAdmin ? '管理员' : '普通用户';
  $('userAvatar').textContent = (state.user.display_name || state.user.username).slice(0, 1);
  $('topName').textContent = state.user.username;
  $('topRole').textContent = isAdmin ? '管理员' : '普通用户';
  $('topRole').classList.toggle('admin', !!isAdmin);
  document.body.classList.toggle('role-admin', !!isAdmin);
  document.body.classList.toggle('role-user', !isAdmin);
  document.querySelectorAll('.admin-only').forEach(el => { el.style.display = isAdmin ? '' : 'none'; });
  document.querySelectorAll('.user-only').forEach(el => { el.style.display = isAdmin ? 'none' : ''; });
}
function fillLogin(username, password) {
  $('loginUsername').value = username;
  $('loginPassword').value = password;
  $('loginError').textContent = '';
}
async function doLogin(event) {
  event.preventDefault();
  $('loginError').textContent = '';
  const username = $('loginUsername').value.trim();
  const password = $('loginPassword').value;
  try {
    const d = await api('/api/auth/login', {
      method: 'POST', body: JSON.stringify({ username, password }), public: true
    });
    saveSession(d.data.token, d.data.user);
    showApp();
    switchPage('overview');
    loadOverview();
    toast(`欢迎回来，${d.data.user.display_name}`);
  } catch (e) {
    $('loginError').textContent = e.message;
  }
}
async function doLogout() {
  try { await api('/api/auth/logout', { method: 'POST' }); } catch (e) { /* 忽略网络/过期错误 */ }
  clearSession();
  showLogin();
  toast('已安全退出登录');
}

async function api(path, options = {}) {
  const { public: isPublic, silent401, ...req } = options;
  const headers = { 'Content-Type': 'application/json', ...(req.headers || {}) };
  const token = state.token || getSaved().token;
  if (!isPublic && token) headers.Authorization = 'Bearer ' + token;
  let resp;
  try {
    resp = await fetch(path, { ...req, headers });
  } catch (e) {
    throw new Error('无法连接后端服务，请确认服务已启动');
  }
  const data = await resp.json().catch(() => ({}));
  if (resp.status === 401 && !isPublic) {
    clearSession();
    if (!silent401) showLogin('登录状态已失效，请重新登录');
    throw new Error('登录已失效');
  }
  if (!resp.ok || data.ok === false) {
    let msg = data.detail;
    if (Array.isArray(msg)) msg = msg.map(x => x.msg || JSON.stringify(x)).join('；');
    else if (typeof msg !== 'string') msg = data.message || `请求失败（${resp.status}）`;
    throw new Error(msg);
  }
  return data;
}
function toast(msg) {
  const t = $('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 2600);
}
function setStatus(text, cls = '') {
  const el = $('apiStatus');
  el.className = 'status-pill' + (cls ? ' ' + cls : '');
  el.querySelector('.status-text').textContent = text;
}
function loading(el, text = '处理中…') { el.innerHTML = `<div class="empty">${esc(text)}</div>`; }
function fillQuestion(btn) { $('qaQuestion').value = btn.textContent; $('qaQuestion').focus(); }

/* ---------- 导航 ---------- */
const TITLES = {
  overview: ['校园智能知识问答系统', '基于知识库与 RAG 的校园服务智能助手'],
  corpus: ['① 校园语料库与知识库构建', '清洗、分块、入库与索引重建，支持文档导入与查看'],
  lexical: ['② 中文分词与关键词提取', '领域词典分词 · 词性标注 · 双路关键词'],
  search: ['③ 校园文档混合检索', 'BM25 关键词检索 + LSA 语义检索'],
  qa: ['④ RAG 智能问答', '先检索证据，再生成带出处的回答'],
  history: ['问答记录', 'SQLite 持久化的历史问答'],
  'manage-docs': ['文档管理', '管理员：新增、编辑、删除与查阅知识库文档'],
  'manage-users': ['用户管理', '管理员：创建账号、调整角色与启停状态'],
  system: ['系统管理', '管理员：运行概览、索引维护与密码修改']
};
function switchPage(page) {
  document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  const btn = document.querySelector(`.nav-item[data-page="${page}"]`);
  if (btn) btn.classList.add('active');
  $('page-' + page).classList.add('active');
  $('pageTitle').textContent = (TITLES[page] || TITLES.overview)[0];
  $('pageSub').textContent = (TITLES[page] || TITLES.overview)[1];
  if (page === 'overview') loadOverview();
  if (page === 'corpus') loadDocs();
  if (page === 'history') loadHistory();
  if (page === 'manage-docs') loadAdminDocs();
  if (page === 'manage-users') loadUsers();
  if (page === 'system') loadSystem();
}
document.querySelectorAll('.nav-item').forEach(btn => {
  btn.addEventListener('click', () => switchPage(btn.dataset.page));
});

/* ---------- 概览 ---------- */
async function loadOverview() {
  try {
    const d = await api('/api/corpus/stats');
    $('statDocs').textContent = d.data.documents;
    $('statChunks').textContent = d.data.chunks;
    $('statLogs').textContent = d.data.query_logs;
    setStatus('服务运行正常', 'online');
  } catch (e) {
    setStatus('连接失败', 'error');
  }
}

/* ---------- 知识库：列表、筛选、详情 ---------- */
async function loadDocs() {
  try {
    const [s, d] = await Promise.all([api('/api/corpus/stats'), api('/api/corpus/documents?limit=500')]);
    $('corpusStats').innerHTML = `已入库 <b>${s.data.documents}</b> 篇文档 / <b>${s.data.chunks}</b> 个知识块；词表规模 <b>${s.data.vocabulary}</b>；平均块长 <b>${s.data.avg_chunk_length}</b> 字；语义维度 <b>${s.data.latent_dims}</b>。`;
    state.docs = d.items;
    const cats = [...new Set(d.items.map(x => x.category).filter(Boolean))].sort();
    const sel = $('catFilter');
    sel.innerHTML = '<option value="">全部分类</option>' + cats.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
    renderDocList();
  } catch (e) {
    $('docList').innerHTML = `<div class="empty">${esc(e.message)}</div>`;
  }
}
function renderDocList() {
  const kw = ($('docFilter').value || '').trim().toLowerCase();
  const cat = $('catFilter').value;
  const docs = state.docs.filter(x =>
    (!cat || x.category === cat) &&
    (!kw || (x.title + ' ' + x.doc_id + ' ' + x.category + ' ' + x.preview).toLowerCase().includes(kw))
  );
  $('docList').innerHTML = docs.length ? docs.map(x => `
    <button class="doc-card" onclick="openDocDetail('${esc(x.doc_id)}')" title="点击查看完整文档">
      <div class="doc-top"><span class="doc-badge ${x.doc_id.startsWith('DOC-IMP-') ? 'imp' : ''}">${esc(x.category)}</span><span class="doc-id">${esc(x.doc_id)}</span></div>
      <span class="doc-title">${esc(x.title)}</span>
      <div class="doc-preview">${esc(x.preview)}</div>
      <div class="doc-meta"><span>${x.chunk_count} 个知识块</span><span class="doc-open">查看原文 →</span></div>
    </button>`).join('') : '<div class="empty">没有符合条件的文档</div>';
}
async function openDocDetail(docId, highlightChunk = '') {
  $('drawerTitle').textContent = '文档详情';
  $('drawerBody').innerHTML = '<div class="empty">正在加载文档内容…</div>';
  $('drawerMask').classList.add('show');
  $('detailDrawer').classList.add('open');
  $('detailDrawer').setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';
  try {
    const d = await api('/api/corpus/documents/' + encodeURIComponent(docId));
    const doc = d.data;
    $('drawerTitle').textContent = doc.title;
    const chunks = doc.chunks || [];
    $('drawerBody').innerHTML = `
      <div class="detail-meta">
        <span>编号 ${esc(doc.doc_id)}</span>
        <span>分类 ${esc(doc.category)}</span>
        <span>来源 ${esc(doc.source || '系统语料')}</span>
        <span>${doc.chunk_count} 个知识块</span>
        ${doc.created_at ? `<span>入库 ${esc(String(doc.created_at).slice(0, 16))}</span>` : ''}
      </div>
      <div class="detail-section">
        <h3>完整正文</h3>
        <div class="full-text">${esc(doc.content)}</div>
      </div>
      <div class="detail-section">
        <h3>检索知识块（${chunks.length}）</h3>
        ${chunks.map(c => `
          <div class="chunk-card ${c.chunk_id === highlightChunk ? 'highlight' : ''}" id="chunk-${esc(c.chunk_id)}">
            <div class="chunk-head"><span>${esc(c.chunk_id)}</span><span>第 ${c.seq} 块 · ${c.content.length} 字</span></div>
            <p>${esc(c.content)}</p>
          </div>`).join('')}
      </div>`;
    if (highlightChunk) {
      setTimeout(() => {
        const el = $('chunk-' + highlightChunk);
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }, 120);
    }
  } catch (e) {
    $('drawerBody').innerHTML = `<div class="error-box">加载失败：${esc(e.message)}</div>`;
  }
}
function closeDrawer() {
  $('drawerMask').classList.remove('show');
  $('detailDrawer').classList.remove('open');
  $('detailDrawer').setAttribute('aria-hidden', 'true');
  document.body.style.overflow = '';
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeDrawer(); });

async function rebuildCorpus() {
  try {
    await api('/api/corpus/rebuild', { method: 'POST' });
    toast('索引重建完成，编辑与导入的文档均已保留');
    loadDocs(); loadOverview();
    if ($('admDocList')) loadAdminDocs();
    if (document.getElementById('page-system').classList.contains('active')) loadSystem();
  } catch (e) {
    toast('重建失败：' + e.message);
  }
}

/* ---------- 知识库：导入（管理员） ---------- */
function updateCharCount() {
  const n = $('impContent').value.trim().length;
  const el = $('charCount');
  el.textContent = n + ' 字';
  el.className = 'char-count ' + (n >= 10 ? 'ok' : n ? 'bad' : '');
}
function clearImport() {
  $('impTitle').value = ''; $('impContent').value = ''; $('impCategory').value = '自定义';
  $('impResult').innerHTML = ''; $('fileInput').value = '';
  updateCharCount();
}
async function handleFiles(files) {
  const file = files && files[0];
  if (!file) return;
  if (file.size > 2 * 1024 * 1024) { toast('文件超过 2 MB，请选择更小的文件'); return; }
  let text = await file.text();
  if (/\.(json)$/i.test(file.name)) {
    try {
      const j = JSON.parse(text);
      let obj = Array.isArray(j) ? j[0] : j;
      text = obj && typeof obj.content === 'string' ? obj.content : JSON.stringify(obj, null, 2);
      if (obj && obj.title && !$('impTitle').value.trim()) $('impTitle').value = obj.title;
    } catch (e) { /* 非法 JSON 则按纯文本导入 */ }
  }
  $('impContent').value = text.slice(0, 20000);
  if (!$('impTitle').value.trim()) $('impTitle').value = file.name.replace(/\.[^.]+$/, '');
  updateCharCount();
  toast(`已读取文件：${file.name}`);
}
function setupDropZone() {
  const z = $('dropZone');
  ['dragenter', 'dragover'].forEach(ev => z.addEventListener(ev, e => { e.preventDefault(); z.classList.add('dragover'); }));
  ['dragleave', 'drop'].forEach(ev => z.addEventListener(ev, e => { e.preventDefault(); z.classList.remove('dragover'); }));
  z.addEventListener('drop', e => handleFiles(e.dataTransfer.files));
}
async function importDoc() {
  const title = $('impTitle').value.trim();
  const content = $('impContent').value.trim();
  const category = $('impCategory').value.trim() || '自定义';
  if (!title) { $('impResult').innerHTML = '<div class="error-box">请先填写文档标题，或上传文件后自动生成。</div>'; return; }
  if (content.length < 10) { $('impResult').innerHTML = `<div class="error-box">正文至少需要 10 个字符，当前只有 ${content.length} 字。</div>`; return; }
  loading($('impResult'), '正在导入并重建检索索引…');
  try {
    const d = await api('/api/corpus/import', {
      method: 'POST', body: JSON.stringify({ title, content, category })
    });
    $('impResult').innerHTML = `
      <div class="success-card">
        <h4>✓ 导入成功，检索索引已同步更新</h4>
        <p>文档编号：<b>${esc(d.data.doc_id)}</b> ｜ 切分为 <b>${d.data.chunk_count}</b> 个知识块 ｜ 共 <b>${d.data.char_count}</b> 字。现在可以直接在检索和智能问答中命中这篇文档。</p>
        <button class="link-btn" onclick="openDocDetail('${esc(d.data.doc_id)}')">查看导入的文档原文 →</button>
      </div>`;
    clearImport();
    loadDocs(); loadOverview(); toast('文档导入成功');
  } catch (e) {
    $('impResult').innerHTML = `<div class="error-box">导入失败：${esc(e.message)}</div>`;
  }
}

/* ---------- 分词 / 检索 / 问答 ---------- */
async function analyzeText() {
  loading($('lexResult'), '分析中…');
  try {
    const d = await api('/api/lexical/analyze', { method: 'POST', body: JSON.stringify({
      text: $('lexText').value.trim(), top_k: 10, use_custom_dict: $('lexDict').checked
    }) });
    const x = d.data;
    $('lexResult').innerHTML = `
      <div class="inline-stats">文本长度 <b>${x.text_length}</b> 字 · 有效词 <b>${x.token_count}</b> 个 · 不同词 <b>${x.unique_words}</b> 个</div>
      <div class="item"><h4>分词与词性标注</h4><div>${x.tokens.map(t => `<span class="chip">${esc(t.word)}</span><span class="chip pos">${esc(t.pos)}</span>`).join('')}</div></div>
      <div class="item"><h4>TF-IDF 关键词</h4>${x.tfidf_keywords.map(k => `<span class="chip">${esc(k.word)} ${k.weight}</span>`).join('')}</div>
      <div class="item"><h4>TextRank 关键词</h4>${x.textrank_keywords.map(k => `<span class="chip">${esc(k.word)} ${k.weight}</span>`).join('')}</div>`;
    toast('分析完成');
  } catch (e) { $('lexResult').innerHTML = `<div class="error-box">分析失败：${esc(e.message)}</div>`; }
}
async function doSearch() {
  loading($('searchResult'), '检索中…');
  try {
    const d = await api('/api/search/query', { method: 'POST', body: JSON.stringify({
      query: $('searchQuery').value.trim(), top_k: Number($('searchTopK').value), mode: $('searchMode').value
    }) });
    $('searchResult').innerHTML = d.count
      ? `<div class="inline-stats">命中 <b>${d.count}</b> 个知识块（检索方式：${esc(d.mode)}），点击可查看原文</div>` + d.items.map((h, i) => `
        <button class="source-card" onclick="openDocDetail('${esc(h.doc_id)}', '${esc(h.chunk_id)}')">
          <span class="source-icon"><svg viewBox="0 0 24 24"><path d="M4 4h7a3 3 0 013 3v13a3 3 0 00-3-3H4zM20 4h-7a3 3 0 00-3 3v13a3 3 0 013-3h7z"/></svg></span>
          <span class="source-info"><b>#${i + 1} · ${esc(h.title)}</b><small>${esc(h.chunk_id)} · BM25 ${h.bm25} · 语义 ${h.semantic}</small><span style="font-size:12px;color:#6c7993;display:block;margin-top:3px">${esc(h.content.slice(0, 90))}…</span></span>
          <span class="score">${h.score}</span><span class="source-arrow">›</span>
        </button>`).join('')
      : '<div class="empty">未检索到相关内容，请更换关键词。</div>';
    toast('检索完成');
  } catch (e) { $('searchResult').innerHTML = `<div class="error-box">检索失败：${esc(e.message)}</div>`; }
}
async function askQuestion() {
  loading($('qaResult'), '正在检索知识库并生成回答…');
  try {
    const d = await api('/api/qa/ask', { method: 'POST', body: JSON.stringify({
      question: $('qaQuestion').value.trim(), top_k: 4, use_llm: false
    }) });
    $('qaResult').innerHTML = `
      <div class="answer">${esc(d.answer)}</div>
      <div class="inline-stats" style="margin-top:14px">生成模式：<b>${esc(d.mode)}</b> · 置信度 <b>${d.confidence}</b> · 召回 <b>${d.sources.length}</b> 条证据</div>
      ${d.sources.length ? `
        <div class="section-label">相关文件（点击查看原文与证据位置）</div>
        ${d.sources.map((s, i) => `
          <button class="source-card" onclick="openDocDetail('${esc(s.doc_id)}', '${esc(s.chunk_id)}')">
            <span class="source-icon"><svg viewBox="0 0 24 24"><path d="M4 4h7a3 3 0 013 3v13a3 3 0 00-3-3H4zM20 4h-7a3 3 0 00-3 3v13a3 3 0 013-3h7z"/></svg></span>
            <span class="source-info"><b>${i + 1}. ${esc(s.title)}</b><small>${esc(s.doc_id)} · ${esc(s.chunk_id)} · 相关度 ${s.score}</small></span>
            <span class="source-arrow">›</span>
          </button>`).join('')}` : ''}`;
    loadOverview(); toast('回答已生成');
  } catch (e) { $('qaResult').innerHTML = `<div class="error-box">问答失败：${esc(e.message)}</div>`; }
}
async function loadHistory() {
  try {
    const d = await api('/api/qa/history?limit=20');
    $('historyList').innerHTML = d.items.length ? d.items.map(x => `
      <div class="item"><div><h4>${esc(x.query)}</h4><p>${esc(x.answer)}</p>
      <span class="meta">${esc(x.created_at)} · 命中 ${x.hit_count} 条${x.username ? ' · 提问者 ' + esc(x.username) : ''}</span></div></div>`).join('')
      : '<div class="empty">暂无问答记录，先去提问吧。</div>';
  } catch (e) { $('historyList').innerHTML = `<div class="error-box">${esc(e.message)}</div>`; }
}

/* ---------- 管理员：文档增删改 ---------- */
async function loadAdminDocs() {
  try {
    const d = await api('/api/corpus/documents?limit=500');
    state.adminDocs = d.items;
    $('admDocCount').textContent = d.items.length;
    renderAdminDocs();
  } catch (e) { $('admDocList').innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}
function renderAdminDocs() {
  const kw = ($('admDocFilter').value || '').trim().toLowerCase();
  const docs = state.adminDocs.filter(x =>
    !kw || (x.title + ' ' + x.doc_id + ' ' + x.category).toLowerCase().includes(kw));
  $('admDocList').innerHTML = docs.length ? docs.map(x => `
    <div class="admin-row">
      <div class="admin-row-main">
        <b>${esc(x.title)} <span class="role-badge ${x.doc_id.startsWith('DOC-IMP-') ? 'user' : 'admin'}">${esc(x.category)}</span></b>
        <small>${esc(x.doc_id)} · ${x.chunk_count} 个知识块 · ${esc(x.preview)}</small>
      </div>
      <div class="admin-row-actions">
        <button class="btn-mini" onclick="openDocDetail('${esc(x.doc_id)}')">查看</button>
        <button class="btn-mini" onclick="editAdminDoc('${esc(x.doc_id)}')">编辑</button>
        <button class="btn-mini danger" onclick="deleteAdminDoc('${esc(x.doc_id)}')">删除</button>
      </div>
    </div>`).join('') : '<div class="empty">没有符合条件的文档</div>';
}
async function editAdminDoc(docId) {
  try {
    const d = await api('/api/admin/documents/' + encodeURIComponent(docId));
    const doc = d.data;
    $('admDocId').value = doc.doc_id;
    $('admDocTitle').value = doc.title;
    $('admDocCategory').value = doc.category;
    $('admDocContent').value = doc.content;
    $('admFormTitle').textContent = '编辑文档：' + doc.doc_id;
    $('admDocTip').textContent = `共 ${doc.content.length} 字`;
    $('admDocTitle').scrollIntoView({ behavior: 'smooth', block: 'center' });
    toast('已载入文档，修改后点击保存');
  } catch (e) { toast('加载失败：' + e.message); }
}
function resetAdminDocForm() {
  $('admDocId').value = '';
  $('admDocTitle').value = '';
  $('admDocCategory').value = '自定义';
  $('admDocContent').value = '';
  $('admFormTitle').textContent = '新建文档';
  $('admDocTip').textContent = '';
}
async function saveAdminDoc() {
  const docId = $('admDocId').value;
  const title = $('admDocTitle').value.trim();
  const content = $('admDocContent').value.trim();
  const category = $('admDocCategory').value.trim() || '自定义';
  if (!title) { $('admDocTip').textContent = '请先填写文档标题'; return; }
  if (content.length < 10) { $('admDocTip').textContent = `正文至少需要 10 个字符，当前 ${content.length} 字`; return; }
  try {
    if (docId) {
      await api('/api/admin/documents/' + encodeURIComponent(docId), {
        method: 'PUT', body: JSON.stringify({ title, content, category, source: '管理员编辑' })
      });
      toast('文档已更新，索引已同步');
    } else {
      await api('/api/admin/documents', {
        method: 'POST', body: JSON.stringify({ title, content, category, source: '管理员新建' })
      });
      toast('文档已创建，索引已同步');
    }
    resetAdminDocForm();
    loadAdminDocs(); loadDocs(); loadOverview();
  } catch (e) { $('admDocTip').textContent = '保存失败：' + e.message; }
}
async function deleteAdminDoc(docId) {
  if (!confirm('确认删除该文档？删除后检索索引会同步刷新，且重建语料时不会恢复。')) return;
  try {
    await api('/api/admin/documents/' + encodeURIComponent(docId), { method: 'DELETE' });
    toast('文档已删除');
    loadAdminDocs(); loadDocs(); loadOverview();
  } catch (e) { toast('删除失败：' + e.message); }
}

/* ---------- 管理员：用户管理 ---------- */
async function loadUsers() {
  try {
    const d = await api('/api/admin/users');
    $('userCount').textContent = d.items.length;
    $('userList').innerHTML = d.items.map(u => `
      <div class="admin-row">
        <div class="admin-row-main">
          <b>${esc(u.display_name)}（${esc(u.username)}）
            <span class="role-badge ${u.role}">${u.role === 'admin' ? '管理员' : '普通用户'}</span>
            <span class="status-badge ${u.status ? 'on' : 'off'}">${u.status ? '启用' : '停用'}</span>
          </b>
          <small>ID ${u.id} · 创建于 ${esc(String(u.created_at || '').slice(0, 16))}${u.id === state.user.id ? ' · 当前登录账号' : ''}</small>
        </div>
        <div class="admin-row-actions">
          <button class="btn-mini" onclick="toggleUser(${u.id}, ${u.status})" ${u.id === state.user.id ? 'disabled' : ''}>${u.status ? '停用' : '启用'}</button>
          <button class="btn-mini danger" onclick="deleteUser(${u.id})" ${u.id === state.user.id ? 'disabled' : ''}>删除</button>
        </div>
      </div>`).join('');
  } catch (e) { $('userList').innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}
async function createUser() {
  const payload = {
    username: $('newUsername').value.trim(),
    display_name: $('newDisplayName').value.trim() || $('newUsername').value.trim(),
    role: $('newRole').value,
    password: $('newPassword').value
  };
  try {
    const d = await api('/api/admin/users', { method: 'POST', body: JSON.stringify(payload) });
    $('userResult').innerHTML = `<div class="success-card"><h4>✓ ${esc(d.message)}</h4><p>账号：${esc(payload.username)} ｜ 角色：${payload.role === 'admin' ? '管理员' : '普通用户'}</p></div>`;
    $('newUsername').value = ''; $('newDisplayName').value = ''; $('newPassword').value = '';
    loadUsers(); toast('用户创建成功');
  } catch (e) { $('userResult').innerHTML = `<div class="error-box">创建失败：${esc(e.message)}</div>`; }
}
async function toggleUser(id, status) {
  try {
    await api('/api/admin/users/' + id, { method: 'PUT', body: JSON.stringify({ status: status ? 0 : 1 }) });
    toast(status ? '账号已停用' : '账号已启用'); loadUsers();
  } catch (e) { toast('操作失败：' + e.message); }
}
async function deleteUser(id) {
  if (!confirm('确认删除该用户？该用户的登录会话会同时失效。')) return;
  try {
    await api('/api/admin/users/' + id, { method: 'DELETE' });
    toast('用户已删除'); loadUsers();
  } catch (e) { toast('删除失败：' + e.message); }
}

/* ---------- 管理员：系统管理 ---------- */
async function loadSystem() {
  try {
    const d = await api('/api/admin/overview');
    const x = d.data;
    $('sysUsers').textContent = x.users;
    $('sysAdmins').textContent = x.admins;
    $('sysDocs').textContent = x.documents;
    $('sysChunks').textContent = x.chunks + ' 个知识块 / ' + x.query_logs + ' 次问答';
    $('sysLogs').textContent = x.query_logs;
    $('sysIndex').innerHTML = `词表规模 <b>${x.index.vocabulary}</b> · 语义维度 <b>${x.index.latent_dims}</b> · 平均块长 <b>${x.index.avg_chunk_length}</b> 字 · 知识块 <b>${x.index.chunks}</b>`;
    const max = Math.max(1, ...x.categories.map(c => c.count));
    $('sysCategories').innerHTML = x.categories.map(c => `
      <div class="bar-row"><span>${esc(c.category)}</span><div class="bar-track"><div class="bar-fill" style="width:${(c.count / max * 100).toFixed(1)}%"></div></div><b>${c.count}</b></div>`).join('');
    $('sysLogsList').innerHTML = x.recent_logs.length ? x.recent_logs.map(l => `
      <div class="item"><div><h4>${esc(l.query)}</h4><p>${esc(l.answer)}</p>
      <span class="meta">${esc(l.created_at)} · 命中 ${l.hit_count} 条${l.username ? ' · 提问者 ' + esc(l.username) : ''}</span></div></div>`).join('')
      : '<div class="empty">暂无问答记录</div>';
  } catch (e) { $('sysIndex').innerHTML = `<div class="error-box">${esc(e.message)}</div>`; }
}
async function changePassword() {
  try {
    await api('/api/auth/password', { method: 'POST', body: JSON.stringify({
      old_password: $('oldPwd').value, new_password: $('newPwd').value
    }) });
    clearSession();
    $('oldPwd').value = ''; $('newPwd').value = '';
    showLogin('密码已修改，请使用新密码重新登录');
  } catch (e) { $('pwdResult').innerHTML = `<div class="error-box">修改失败：${esc(e.message)}</div>`; }
}

/* ---------- 启动 ---------- */
setupDropZone();
(async function initApp() {
  const saved = getSaved();
  if (!saved.token) { showLogin(); return; }
  try {
    const me = await api('/api/auth/me', { silent401: true });
    saveSession(saved.token, me.data);
    showApp();
    const requested = new URLSearchParams(location.search).get('page');
    switchPage(requested && TITLES[requested] ? requested : 'overview');
  } catch (e) {
    clearSession();
    showLogin();
  }
})();
