/* ---------- API ---------- */
async function tfetch(url, opts = {}, timeoutMs = 60000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...opts, signal: controller.signal });
  } catch (err) {
    if (err.name === "AbortError") {
      const abortErr = new Error("The server is taking too long. Please try again.");
      abortErr.status = 0;
      throw abortErr;
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

const api = {
  _err(res, msg) {
    const err = new Error(msg);
    err.status = res.status;
    return err;
  },
  async me() {
    const res = await tfetch("/auth/me");
    if (res.status === 401) return null;
    if (!res.ok) throw this._err(res, "Could not load session");
    return res.json();
  },
  async authProviders() {
    const res = await tfetch("/auth/providers");
    if (!res.ok) return [];
    return (await res.json()).providers || [];
  },
  async logout() {
    await tfetch("/auth/logout", { method: "POST" });
  },
  async documents() {
    const res = await tfetch("/documents");
    if (!res.ok) throw this._err(res, "Could not load documents");
    return res.json();
  },
  async upload(file) {
    const form = new FormData();
    form.append("file", file);
    const res = await tfetch("/documents", { method: "POST", body: form }, 120000);
    if (!res.ok) {
      const detail = (await res.json().catch(() => ({}))).detail;
      throw this._err(res, detail || "Upload failed");
    }
    return res.json();
  },
  async remove(docId) {
    const res = await tfetch(`/documents/${docId}`, { method: "DELETE" });
    if (!res.ok) throw this._err(res, "Delete failed");
  },
  async chat(question, sessionId) {
    const res = await tfetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, session_id: sessionId }),
    });
    if (!res.ok) {
      const detail = (await res.json().catch(() => ({}))).detail;
      throw this._err(res, detail || "Chat request failed");
    }
    return res.json();
  },
  async sessions() {
    const res = await tfetch("/chat/sessions");
    if (!res.ok) throw this._err(res, "Could not load conversations");
    return res.json();
  },
  async sessionMessages(id) {
    const res = await tfetch(`/chat/sessions/${id}/messages`);
    if (!res.ok) throw this._err(res, "Could not load messages");
    return res.json();
  },
  async removeSession(id) {
    const res = await tfetch(`/chat/sessions/${id}`, { method: "DELETE" });
    if (!res.ok) throw this._err(res, "Delete failed");
  },
  async memories() {
    const res = await tfetch("/memory");
    if (!res.ok) throw this._err(res, "Could not load memories");
    return res.json();
  },
  async addMemory(text) {
    const res = await tfetch("/memory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ memory: text }),
    });
    if (!res.ok) {
      const detail = (await res.json().catch(() => ({}))).detail;
      throw this._err(res, detail || "Could not add memory");
    }
    return res.json();
  },
  async removeMemory(id) {
    const res = await tfetch(`/memory/${id}`, { method: "DELETE" });
    if (!res.ok) throw this._err(res, "Delete failed");
  },
  async clearMemories() {
    const res = await tfetch("/memory", { method: "DELETE" });
    if (!res.ok) throw this._err(res, "Could not clear memories");
  },
  async settings() {
    const res = await tfetch("/settings");
    if (!res.ok) throw this._err(res, "Could not load settings");
    return res.json();
  },
  async updateSettings(payload) {
    const res = await tfetch("/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const detail = (await res.json().catch(() => ({}))).detail;
      throw this._err(res, detail || "Save failed");
    }
    return res.json();
  },
};

/* ---------- Element refs ---------- */
const login = document.getElementById("login");
const app = document.getElementById("app");
const authButtons = document.getElementById("authButtons");
const authError = document.getElementById("authError");

const docList = document.getElementById("docList");
const docCount = document.getElementById("docCount");
const messages = document.getElementById("messages");
const welcome = document.getElementById("welcome");
const suggestions = document.getElementById("suggestions");
const fileInput = document.getElementById("fileInput");
const dropzone = document.getElementById("dropzone");
const dropOverlay = document.getElementById("dropOverlay");
const composer = document.getElementById("composer");
const question = document.getElementById("question");
const sendBtn = document.getElementById("sendBtn");
const statusText = document.getElementById("statusText");
const statusEl = document.getElementById("status");
const themeToggle = document.getElementById("themeToggle");
const userAvatar = document.getElementById("userAvatar");
const userAvatarLetter = document.getElementById("userAvatarLetter");
const userName = document.getElementById("userName");
const logoutBtn = document.getElementById("logoutBtn");
const chatTitle = document.getElementById("chatTitle");
const newChatBtn = document.getElementById("newChatBtn");

const docsPanel = document.getElementById("docsPanel");
const historyPanel = document.getElementById("historyPanel");
const memoryPanel = document.getElementById("memoryPanel");
const settingsPanel = document.getElementById("settingsPanel");
const sessionList = document.getElementById("sessionList");
const sessionCount = document.getElementById("sessionCount");
const memoryList = document.getElementById("memoryList");
const memoryCount = document.getElementById("memoryCount");
const memoryAddForm = document.getElementById("memoryAddForm");
const memoryInput = document.getElementById("memoryInput");
const clearMemoriesBtn = document.getElementById("clearMemoriesBtn");
const providerSelect = document.getElementById("providerSelect");
const providerCards = document.getElementById("providerCards");
const temperatureInput = document.getElementById("temperatureInput");
const saveBtn = document.getElementById("saveSettings");
const settingsMsg = document.getElementById("settingsMsg");

/* ---------- State ---------- */
let currentUser = null;
let currentSessionId = null;
let currentSessionTitle = "New chat";
let typing = false;
let settingsState = null;

/* ---------- Theme ---------- */
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("rag-theme", theme);
}

(function initTheme() {
  const saved = localStorage.getItem("rag-theme");
  if (saved) applyTheme(saved);
  else if (window.matchMedia("(prefers-color-scheme: light)").matches) applyTheme("light");
})();

themeToggle.addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(next);
});

/* ---------- Helpers ---------- */
function setStatus(text, state) {
  statusText.textContent = text;
  statusEl.className = `status ${state || ""}`;
}

function scrollBottom() {
  messages.scrollTop = messages.scrollHeight;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function escapeAttr(text) {
  return escapeHtml(text).replace(/"/g, "&quot;");
}

function toast(msg, type = "") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  document.body.appendChild(el);
  requestAnimationFrame(() => el.classList.add("show"));
  setTimeout(() => {
    el.classList.remove("show");
    setTimeout(() => el.remove(), 300);
  }, 3200);
}

function timeNow() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function formatDate(iso) {
  const d = new Date(iso);
  return d.toLocaleDateString([], { month: "short", day: "numeric" }) + " · " +
    d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function fileMeta(name) {
  const ext = (name.split(".").pop() || "").toLowerCase();
  if (ext === "pdf") return { cls: "pdf", label: "PDF" };
  if (ext === "md") return { cls: "md", label: "MD" };
  return { cls: "txt", label: "TXT" };
}

/* ---------- Auth ---------- */
const PROVIDER_ICONS = {
  google:
    '<svg viewBox="0 0 24 24" width="18" height="18"><path fill="#4285F4" d="M23.5 12.3c0-.9-.1-1.5-.3-2.2H12v4.1h6.5c-.1 1.1-.8 2.7-2.3 3.8l3.5 2.7c2.2-2 3.8-4.9 3.8-8.4z"/><path fill="#34A853" d="M12 24c3.2 0 5.9-1.1 7.9-2.9l-3.6-2.7c-1 .7-2.3 1.2-4.3 1.2-3.3 0-6.1-2.2-7.1-5.2L1.2 17C3.2 21.1 7.3 24 12 24z"/><path fill="#FBBC05" d="M4.9 14.4a7.6 7.6 0 0 1 0-4.8L1.2 6.9a12 12 0 0 0 0 10.2l3.7-2.7z"/><path fill="#EA4335" d="M12 4.7c2.3 0 3.9 1 4.8 1.8l3.3-3.2C17.9 1.5 15.2.4 12 .4 7.3.4 3.2 3.3 1.2 6.9l3.7 2.8C5.9 6.9 8.7 4.7 12 4.7z"/></svg>',
  github:
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M12 .5A11.5 11.5 0 0 0 .5 12c0 5.1 3.3 9.4 7.9 10.9.6.1.8-.2.8-.6v-2c-3.2.7-3.9-1.5-3.9-1.5-.5-1.3-1.3-1.7-1.3-1.7-1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.7 1.3 3.4 1 .1-.8.4-1.3.7-1.6-2.6-.3-5.3-1.3-5.3-5.7 0-1.3.4-2.3 1.2-3.1-.1-.3-.5-1.5.1-3.1 0 0 1-.3 3.2 1.2a11 11 0 0 1 5.8 0c2.2-1.5 3.2-1.2 3.2-1.2.6 1.6.2 2.8.1 3.1.7.8 1.2 1.8 1.2 3.1 0 4.4-2.7 5.4-5.3 5.7.4.4.8 1.1.8 2.2v3.2c0 .4.2.7.8.6A11.5 11.5 0 0 0 23.5 12 11.5 11.5 0 0 0 12 .5z"/></svg>',
};

function renderAuthButtons(providers) {
  authButtons.innerHTML = "";
  if (!providers.length) {
    authError.hidden = false;
    authError.textContent = "No login providers are configured. Ask the server admin to set up Google or GitHub OAuth.";
    return;
  }
  for (const provider of providers) {
    const label = provider === "google" ? "Continue with Google" : "Continue with GitHub";
    const btn = document.createElement("a");
    btn.className = `auth-btn auth-${provider}`;
    btn.href = `/auth/login/${provider}`;
    btn.innerHTML = `${PROVIDER_ICONS[provider] || ""}<span>${label}</span>`;
    authButtons.appendChild(btn);
  }
}

async function handleLogout() {
  await api.logout();
  location.reload();
}

logoutBtn.addEventListener("click", handleLogout);

async function showLogin() {
  currentUser = null;
  currentSessionId = null;
  app.hidden = true;
  login.hidden = false;
  try {
    renderAuthButtons(await api.authProviders());
  } catch {
    authError.hidden = false;
    authError.textContent = "Could not reach the server.";
  }
}

function handleAuthError(err) {
  if (err && err.status === 401) {
    showLogin();
    return true;
  }
  return false;
}

function showApp(user) {
  login.hidden = true;
  app.hidden = false;
  currentUser = user;
  userName.textContent = user.name || user.email;
  userName.title = user.email;
  const letter = (user.name || user.email)[0].toUpperCase();
  if (user.avatar_url) {
    userAvatar.hidden = false;
    userAvatar.src = user.avatar_url;
    userAvatar.alt = letter;
    userAvatarLetter.hidden = true;
  } else {
    userAvatar.hidden = true;
    userAvatar.removeAttribute("src");
    userAvatarLetter.textContent = letter;
    userAvatarLetter.hidden = false;
  }
  initApp();
}

async function boot() {
  let user = null;
  try {
    user = await api.me();
  } catch (err) {
    toast("Could not reach the server", "err");
  }
  if (user) showApp(user);
  else {
    showLogin();
    const params = new URLSearchParams(location.search);
    const authErrorMsg = params.get("auth_error");
    if (authErrorMsg) {
      authError.hidden = false;
      authError.textContent = authErrorMsg;
      history.replaceState(null, "", location.pathname);
    }
  }
}

/* ---------- Messages ---------- */
const BOT_ICON =
  '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2l1.9 5.1L19 9l-5.1 1.9L12 16l-1.9-5.1L5 9l5.1-1.9L12 2z"/></svg>';

function hideWelcome() {
  if (welcome) welcome.remove();
}

function addMessage(who, html) {
  const el = document.createElement("div");
  el.className = `message ${who}`;
  const time = timeNow();
  if (who === "bot") {
    el.innerHTML = `
      <div class="avatar bot-avatar" aria-hidden="true">${BOT_ICON}</div>
      <div class="msg-body">
        <div class="bubble">${html}</div>
        <div class="msg-meta">
          <span class="msg-time">${time}</span>
          <button class="copy-btn" type="button">Copy</button>
        </div>
      </div>`;
  } else {
    el.innerHTML = `
      <div class="msg-body">
        <div class="bubble">${html}</div>
        <div class="msg-meta"><span class="msg-time">${time}</span></div>
      </div>
      <div class="avatar user-avatar" aria-hidden="true">you</div>`;
  }
  messages.appendChild(el);
  scrollBottom();
  return el;
}

function renderSources(sources) {
  if (!sources.length) return "";
  const cards = sources
    .map((s) => {
      const meta = s.filename ? fileMeta(s.filename) : { cls: "txt", label: "DOC" };
      const page = s.page ? ` · p.${s.page}` : "";
      const name = s.filename ? escapeHtml(s.filename) : "document";
      const snippet = s.snippet ? escapeHtml(s.snippet) : "";
      return `
        <div class="source">
          <span class="src-chip">${meta.label}</span>
          <div class="src-info">
            <div class="src-name">${name}${page}</div>
            ${snippet ? `<div class="src-snippet">${snippet}</div>` : ""}
          </div>
        </div>`;
    })
    .join("");
  return `<div class="sources">
    <div class="sources-head">Sources</div>
    <div class="sources-grid">${cards}</div>
  </div>`;
}

/* ---------- Answer formatting ---------- */
function formatInline(text) {
  return text
    .replace(/`([^`\n]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/__([^_]+)__/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])\*([^*\n]+)\*(?=[\s).,:;]|$)/g, "$1<em>$2</em>")
    .replace(/(^|[\s(])_([^_\n]+)_(?=[\s).,:;]|$)/g, "$1<em>$2</em>");
}

function citeBadge(inner) {
  const parts = inner.split("|").map((s) => s.trim()).filter(Boolean);
  const name = parts[0] || "source";
  const page = parts.slice(1).join(" | ").replace(/^p\./, "");
  const pageHtml = page ? `<span class="cite-page">p.${escapeHtml(page)}</span>` : "";
  return `<span class="cite" title="Source: ${escapeAttr(name)}"><span class="cite-name">${escapeHtml(name)}</span>${pageHtml}</span>`;
}

function renderAnswer(src) {
  if (!src) return "";
  const blocks = [];
  let text = src.replace(/```(\w*)\s*\n?([\s\S]*?)```/g, (m, lang, code) => {
    blocks.push(`<pre><code>${escapeHtml(code.replace(/\n$/, ""))}</code></pre>`);
    return `\u0000CB${blocks.length - 1}\u0000`;
  });

  text = escapeHtml(text);

  // Fenced blocks were protected above; guard inline-code spans from the
  // citation pass by swapping backticks for placeholders.
  const codes = [];
  text = text.replace(/`[^`\n]+`/g, (m) => {
    codes.push(`<code>${m.slice(1, -1)}</code>`);
    return `\u0000IC${codes.length - 1}\u0000`;
  });

  // Citation badges: [filename | p.3] or [filename]
  text = text.replace(/\[([^\]]+)\]/g, (m, inner) => citeBadge(inner));

  // Blockquotes and headings before splitting into lines.
  text = text.replace(/^&gt;\s?(.*)$/gm, "<blockquote>$1</blockquote>");
  text = text.replace(/^###\s+(.*)$/gm, "<h4>$1</h4>");
  text = text.replace(/^##\s+(.*)$/gm, "<h3>$1</h3>");
  text = text.replace(/^#\s+(.*)$/gm, "<h2>$1</h2>");

  const lines = text.split("\n");
  const out = [];
  let listTag = null;
  let inList = false;
  const closeList = () => {
    if (inList) {
      out.push(`</${listTag}>`);
      inList = false;
      listTag = null;
    }
  };
  for (const line of lines) {
    if (line === "") {
      closeList();
      continue;
    }
    const bullet = line.match(/^([-*+])\s+(.*)$/);
    const numbered = line.match(/^(\d+)[.)]\s+(.*)$/);
    if (bullet || numbered) {
      const tag = bullet ? "ul" : "ol";
      if (tag !== listTag) {
        closeList();
        listTag = tag;
        inList = true;
        out.push(`<${tag}>`);
      }
      out.push(`<li>${formatInline((bullet || numbered)[2].trim())}</li>`);
      continue;
    }
    closeList();
    if (line.startsWith("\u0000CB") || /^<h\d|<blockquote/.test(line)) {
      out.push(line);
      continue;
    }
    out.push(`<p>${formatInline(line.trim())}</p>`);
  }
  closeList();
  text = out.join("");

  // Restore protected spans and blocks.
  text = text.replace(/\u0000IC(\d+)\u0000/g, (m, i) => codes[Number(i)]);
  text = text.replace(/\u0000CB(\d+)\u0000/g, (m, i) => blocks[Number(i)]);
  return text;
}

messages.addEventListener("click", async (e) => {
  const btn = e.target.closest(".copy-btn");
  if (!btn) return;
  const bubble = btn.closest(".msg-body").querySelector(".bubble");
  try {
    await navigator.clipboard.writeText(bubble.innerText);
    btn.textContent = "Copied ✓";
    btn.classList.add("copied");
    setTimeout(() => {
      btn.textContent = "Copy";
      btn.classList.remove("copied");
    }, 1500);
  } catch {
    toast("Could not copy to clipboard", "err");
  }
});

/* ---------- Documents ---------- */
async function loadDocs() {
  try {
    const docs = await api.documents();
    docCount.hidden = docs.length === 0;
    docCount.textContent = docs.length;
    updateWelcomeSuggestions(docs);
    if (!docs.length) {
      docList.innerHTML = '<li class="empty">No documents yet. Drop files above to get started.</li>';
      return;
    }
    docList.innerHTML = "";
    for (const d of docs) {
      const meta = fileMeta(d.filename);
      const li = document.createElement("li");
      li.className = "doc-item";
      li.innerHTML = `
        <span class="file-chip ${meta.cls}">${meta.label}</span>
        <div class="doc-meta">
          <div class="doc-name" title="${escapeAttr(d.filename)}">${escapeHtml(d.filename)}</div>
          <div class="doc-chunks">${d.chunk_count} chunk${d.chunk_count === 1 ? "" : "s"} indexed</div>
        </div>
        <button class="doc-del" data-id="${escapeAttr(d.doc_id)}" title="Delete" aria-label="Delete ${escapeAttr(d.filename)}">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M3 6h18" /><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2" /><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" /><path d="M10 11v6M14 11v6" />
          </svg>
        </button>`;
      docList.appendChild(li);
    }
  } catch (err) {
    if (handleAuthError(err)) return;
    docList.innerHTML = `<li class="empty">${escapeHtml(err.message)}</li>`;
  }
}

function makeDocFallbackChips(doc) {
  const name = doc.filename || "this document";
  const short = name.length > 40 ? name.slice(0, 40) + "…" : name;
  return `
    <button class="chip" data-prompt="Summarize ${escapeAttr(name)}.">Summarize ${escapeHtml(short)}</button>
    <button class="chip" data-prompt="What are the key points of ${escapeAttr(name)}?">Key points of ${escapeHtml(short)}</button>
    <button class="chip" data-prompt="Tell me everything about ${escapeAttr(name)}.">Tell me everything</button>`;
}

function updateWelcomeSuggestions(docs) {
  if (!suggestions) return;
  suggestions.innerHTML = "";
  if (!docs.length) {
    suggestions.innerHTML = `
      <button class="chip" data-prompt="Summarize the key points of my documents.">Summarize key points</button>
      <button class="chip" data-prompt="List the documents I uploaded and what each one covers.">What's in my files?</button>
      <button class="chip" data-prompt="Find details, numbers, and policies across my documents.">Find details</button>`;
    return;
  }
  // Prefer LLM-analyzed questions from the newest doc that has them.
  const doc = docs.find((d) => (d.suggested_questions || []).length) || docs[0];
  const qs = (doc.suggested_questions || []).slice(0, 4);
  if (qs.length) {
    for (const q of qs) {
      const btn = document.createElement("button");
      btn.className = "chip";
      btn.dataset.prompt = q;
      btn.textContent = q;
      suggestions.appendChild(btn);
    }
    return;
  }
  suggestions.innerHTML = makeDocFallbackChips(doc);
}

async function handleUpload(files) {
  for (const file of files) {
    try {
      const result = await api.upload(file);
      toast(`Indexed ${result.filename} (${result.chunk_count} chunks)`, "ok");
    } catch (err) {
      if (handleAuthError(err)) return;
      toast(`Could not upload ${file.name}: ${err.message}`, "err");
    }
  }
  loadDocs();
}

dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});
fileInput.addEventListener("change", () => {
  if (fileInput.files.length) handleUpload([...fileInput.files]);
  fileInput.value = "";
});

let dragDepth = 0;
window.addEventListener("dragenter", (e) => {
  e.preventDefault();
  dragDepth++;
  dropOverlay.hidden = false;
});
window.addEventListener("dragover", (e) => {
  e.preventDefault();
});
window.addEventListener("dragleave", () => {
  dragDepth = Math.max(0, dragDepth - 1);
  if (!dragDepth) dropOverlay.hidden = true;
});
window.addEventListener("drop", (e) => {
  e.preventDefault();
  dragDepth = 0;
  dropOverlay.hidden = true;
  const files = [...(e.dataTransfer?.files || [])].filter((f) => /\.(pdf|txt|md)$/i.test(f.name));
  if (files.length) handleUpload(files);
  else if ((e.dataTransfer?.files?.length || 0) > 0) toast("Only PDF, TXT, and MD files are supported", "err");
});

docList.addEventListener("click", async (e) => {
  const btn = e.target.closest(".doc-del");
  if (!btn) return;
  try {
    await api.remove(btn.dataset.id);
    toast("Document deleted", "ok");
  } catch (err) {
    if (handleAuthError(err)) return;
    toast(`Could not delete: ${err.message}`, "err");
  }
  loadDocs();
});

/* ---------- Chat ---------- */
function friendlyChatError(err) {
  if (!err || !err.message) return "Something went wrong.";
  const low = (err.status ? err.status + " " : "") + err.message.toLowerCase();
  if (err.status === 429 || /quota|rate.?limit|resource_exhausted|429/.test(low)) {
    return (
      "The AI provider is rate-limited or out of quota. " +
      "Wait a bit and try again, or open Settings and switch provider / model."
    );
  }
  if (/api key is not configured|missing api key/i.test(low)) {
    return "No AI provider is configured for chat. Add your API key in Settings first.";
  }
  return "Something went wrong: " + err.message;
}

function answerBy(result) {
  if (!result || !result.provider) return "";
  const model = result.model ? ` · ${escapeHtml(result.model)}` : "";
  return `<div class="answer-by">answered by ${escapeHtml(result.provider)}${model}</div>`;
}

async function handleChat(text) {
  typing = true;
  sendBtn.disabled = true;
  hideWelcome();
  addMessage("user", escapeHtml(text));
  const thinking = addMessage(
    "bot",
    '<div class="typing" aria-label="Thinking"><span></span><span></span><span></span></div>'
  );
  try {
    const result = await api.chat(text, currentSessionId);
    currentSessionId = result.session_id;
    chatTitle.textContent = result.title || "New chat";
    currentSessionTitle = chatTitle.textContent;
    thinking.querySelector(".bubble").innerHTML =
      renderAnswer(result.answer) + renderSources(result.sources) + answerBy(result);
    if (!historyPanel.hidden) loadSessions();
    if (result.saved_memory) loadMemory();
  } catch (err) {
    if (handleAuthError(err)) return;
    thinking.querySelector(".bubble").textContent = friendlyChatError(err);
  } finally {
    typing = false;
    sendBtn.disabled = false;
    question.focus();
  }
}

composer.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = question.value.trim();
  if (!text || typing) return;
  question.value = "";
  question.style.height = "auto";
  handleChat(text);
});

question.addEventListener("input", () => {
  question.style.height = "auto";
  question.style.height = Math.min(question.scrollHeight, 160) + "px";
});

question.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    composer.requestSubmit();
  }
});

welcome.addEventListener("click", (e) => {
  const chip = e.target.closest(".chip");
  if (!chip) return;
  question.value = chip.dataset.prompt;
  composer.requestSubmit();
});

/* ---------- Sessions / History ---------- */
function resetChatView(title) {
  currentSessionId = null;
  currentSessionTitle = title || "New chat";
  chatTitle.textContent = currentSessionTitle;
  messages.innerHTML = "";
  messages.appendChild(welcome);
  question.focus();
}

newChatBtn.addEventListener("click", () => {
  resetChatView("New chat");
  if (!historyPanel.hidden) loadSessions();
});

async function loadSessions() {
  try {
    const sessions = await api.sessions();
    sessionCount.hidden = sessions.length === 0;
    sessionCount.textContent = sessions.length;
    if (!sessions.length) {
      sessionList.innerHTML = '<li class="empty">No conversations yet.</li>';
      return;
    }
    sessionList.innerHTML = "";
    for (const s of sessions) {
      const li = document.createElement("li");
      li.className = "session-item";
      li.dataset.id = s.id;
      if (s.id === currentSessionId) li.classList.add("active");
      li.innerHTML = `
        <div class="session-meta">
          <div class="session-title" title="${escapeAttr(s.title)}">${escapeHtml(s.title)}</div>
          <div class="session-sub">${formatDate(s.created_at)} · ${s.message_count} messages</div>
        </div>
        <button class="doc-del session-del" data-id="${escapeAttr(s.id)}" title="Delete" aria-label="Delete conversation">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M3 6h18" /><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2" /><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
          </svg>
        </button>`;
      sessionList.appendChild(li);
    }
  } catch (err) {
    if (handleAuthError(err)) return;
    sessionList.innerHTML = `<li class="empty">${escapeHtml(err.message)}</li>`;
  }
}

async function openSession(id) {
  try {
    const msgs = await api.sessionMessages(id);
    currentSessionId = id;
    messages.innerHTML = "";
    for (const m of msgs) {
      addMessage(
        m.role === "user" ? "user" : "bot",
        m.role === "user" ? escapeHtml(m.content) : renderAnswer(m.content)
      );
    }
    const meta = document.querySelector(`.session-item[data-id="${id}"]`);
    chatTitle.textContent = meta ? meta.querySelector(".session-title").textContent : "Conversation";
    currentSessionTitle = chatTitle.textContent;
    document.querySelectorAll(".session-item").forEach((el) =>
      el.classList.toggle("active", el.dataset.id === id)
    );
    if (msgs.length === 0) messages.appendChild(welcome);
  } catch (err) {
    if (handleAuthError(err)) return;
    toast(err.message, "err");
  }
}

sessionList.addEventListener("click", async (e) => {
  const del = e.target.closest(".session-del");
  if (del) {
    try {
      await api.removeSession(del.dataset.id);
      if (del.dataset.id === currentSessionId) resetChatView("New chat");
      loadSessions();
    } catch (err) {
      if (handleAuthError(err)) return;
      toast(err.message, "err");
    }
    return;
  }
  const item = e.target.closest(".session-item");
  if (item) openSession(item.dataset.id);
});

/* ---------- Tabs ---------- */
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => {
      t.classList.remove("active");
      t.setAttribute("aria-selected", "false");
    });
    tab.classList.add("active");
    tab.setAttribute("aria-selected", "true");
    docsPanel.hidden = tab.dataset.tab !== "docs";
    historyPanel.hidden = tab.dataset.tab !== "history";
    memoryPanel.hidden = tab.dataset.tab !== "memory";
    settingsPanel.hidden = tab.dataset.tab !== "settings";
    if (tab.dataset.tab === "settings") loadSettings();
    if (tab.dataset.tab === "history") loadSessions();
    if (tab.dataset.tab === "memory") loadMemory();
  });
});

/* ---------- Settings ---------- */
const PROVIDER_META = {
  openai: { label: "OpenAI", hasKey: true },
  gemini: { label: "Google Gemini", hasKey: true },
  anthropic: { label: "Anthropic Claude", hasKey: true },
  grok: { label: "xAI Grok", hasKey: true },
  groq: { label: "Groq (Llama)", hasKey: true },
  ollama: { label: "Ollama (local)", hasKey: false },
};

providerSelect.addEventListener("change", () => {
  document.querySelectorAll(".provider-card").forEach((card) => {
    const input = card.querySelector("[data-model]");
    card.classList.toggle("active", input && input.dataset.model === providerSelect.value);
  });
});

saveBtn.addEventListener("click", saveSettings);

async function loadSettings() {
  try {
    settingsState = await api.settings();
    renderSettings();
  } catch (err) {
    if (handleAuthError(err)) return;
    settingsMsg.className = "settings-msg err";
    settingsMsg.textContent = "Could not load settings.";
  }
}

function renderSettings() {
  providerSelect.innerHTML = "";
  for (const [key, meta] of Object.entries(PROVIDER_META)) {
    const opt = document.createElement("option");
    opt.value = key;
    opt.textContent = meta.label;
    providerSelect.appendChild(opt);
  }
  providerSelect.value = settingsState.llm_provider;

  providerCards.innerHTML = "";
  for (const [key, meta] of Object.entries(PROVIDER_META)) {
    const configured = settingsState.providers[key];
    const model = settingsState.models[key] || "";
    const active = key === settingsState.llm_provider;
    const tag = configured
      ? '<span class="provider-tag ok">configured</span>'
      : '<span class="provider-tag missing">no key</span>';
    const card = document.createElement("div");
    card.className = "provider-card" + (active ? " active" : "");
    card.innerHTML = `
      <div class="provider-card-head">
        <span class="provider-card-name"><span class="provider-dot"></span>${meta.label}</span>
        ${tag}
      </div>
      <label class="field-label">Model</label>
      <input class="field" data-model="${key}" value="${escapeAttr(model)}" placeholder="${meta.label} model" spellcheck="false" />
      ${meta.hasKey ? `
      <label class="field-label">API key${configured ? " (stored)" : ""}</label>
      <input class="field" type="password" data-key="${key}"
        placeholder="${configured ? "leave blank to keep" : "enter key…"}" autocomplete="new-password" spellcheck="false" />` : ""}
    `;
    providerCards.appendChild(card);
  }
  temperatureInput.value = settingsState.temperature ?? 0.2;
  settingsMsg.className = "settings-msg";
  settingsMsg.textContent = "";
}

async function saveSettings() {
  saveBtn.disabled = true;
  settingsMsg.className = "settings-msg";
  settingsMsg.textContent = "Saving…";
  const models = {};
  const apiKeys = {};
  document.querySelectorAll("[data-model]").forEach((input) => {
    models[input.dataset.model] = input.value.trim();
  });
  document.querySelectorAll("[data-key]").forEach((input) => {
    const val = input.value.trim();
    if (val) apiKeys[input.dataset.key] = val;
  });
  try {
    settingsState = await api.updateSettings({
      llm_provider: providerSelect.value,
      models,
      api_keys: apiKeys,
      temperature: Number(temperatureInput.value),
    });
    renderSettings();
    settingsMsg.className = "settings-msg ok";
    settingsMsg.textContent = `Saved — active provider: ${PROVIDER_META[settingsState.llm_provider].label}`;
    toast("Settings saved", "ok");
  } catch (err) {
    if (handleAuthError(err)) return;
    settingsMsg.className = "settings-msg err";
    settingsMsg.textContent = err.message;
    toast("Could not save settings", "err");
  } finally {
    saveBtn.disabled = false;
  }
}

/* ---------- Memory ---------- */
let memoriesState = [];

async function loadMemory() {
  try {
    memoriesState = await api.memories();
    renderMemory();
  } catch (err) {
    if (handleAuthError(err)) return;
    memoryList.innerHTML = '<li class="empty">Could not load memories.</li>';
  }
}

function renderMemory() {
  memoryCount.hidden = memoriesState.length === 0;
  memoryCount.textContent = memoriesState.length;
  clearMemoriesBtn.hidden = memoriesState.length === 0;
  memoryList.innerHTML = "";
  if (!memoriesState.length) {
    memoryList.innerHTML =
      '<li class="empty">No memories yet. Say “remember that …” in chat to add one.</li>';
    return;
  }
  for (const m of memoriesState) {
    const li = document.createElement("li");
    li.className = "memory-item";
    const span = document.createElement("span");
    span.className = "memory-text";
    span.textContent = m.memory;
    span.title = m.memory;
    const btn = document.createElement("button");
    btn.className = "icon-btn memory-del";
    btn.type = "button";
    btn.title = "Delete memory";
    btn.setAttribute("aria-label", "Delete memory");
    btn.innerHTML =
      '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>';
    btn.addEventListener("click", async () => {
      try {
        await api.removeMemory(m.id);
        await loadMemory();
      } catch (err) {
        if (handleAuthError(err)) return;
        toast("Could not delete memory", "err");
      }
    });
    li.append(span, btn);
    memoryList.appendChild(li);
  }
}

memoryAddForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = memoryInput.value.trim();
  if (!text) return;
  const btn = memoryAddForm.querySelector("button[type=submit]");
  btn.disabled = true;
  try {
    await api.addMemory(text);
    memoryInput.value = "";
    await loadMemory();
    toast("Memory saved", "ok");
  } catch (err) {
    if (handleAuthError(err)) return;
    toast(err.message, "err");
  } finally {
    btn.disabled = false;
    memoryInput.focus();
  }
});

clearMemoriesBtn.addEventListener("click", async () => {
  if (!confirm("Clear all memories?")) return;
  try {
    await api.clearMemories();
    await loadMemory();
    toast("All memories cleared", "ok");
  } catch (err) {
    if (handleAuthError(err)) return;
    toast("Could not clear memories", "err");
  }
});

/* ---------- Init ---------- */
async function initApp() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    setStatus(data.status === "ok" ? "ready" : "degraded", "ok");
  } catch {
    setStatus("offline", "err");
  }
  loadDocs();
  loadSessions();
}

boot();


/* ---------- Mobile sidebar drawer ---------- */
(function () {
  const layout = document.getElementById("layout");
  const toggle = document.getElementById("sidebarToggle");
  const backdrop = document.getElementById("sidebarBackdrop");
  if (!layout || !toggle) return;
  const setOpen = (open) => {
    layout.classList.toggle("sidebar-open", open);
    toggle.setAttribute("aria-expanded", String(open));
  };
  toggle.addEventListener("click", () => setOpen(!layout.classList.contains("sidebar-open")));
  if (backdrop) backdrop.addEventListener("click", () => setOpen(false));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") setOpen(false);
  });
  window.matchMedia("(min-width: 901px)").addEventListener("change", () => setOpen(false));
})();
