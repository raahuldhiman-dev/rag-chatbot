/* ---------- API ---------- */
const api = {
  async documents() {
    const res = await fetch("/documents");
    if (!res.ok) throw new Error("Could not load documents");
    return res.json();
  },
  async upload(file) {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch("/documents", { method: "POST", body: form });
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "Upload failed");
    return res.json();
  },
  async remove(docId) {
    const res = await fetch(`/documents/${docId}`, { method: "DELETE" });
    if (!res.ok) throw new Error("Delete failed");
  },
  async chat(question, history) {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, history }),
    });
    if (!res.ok) {
      const detail = await res.json().catch(() => ({}));
      throw new Error(detail.detail || "Chat request failed");
    }
    return res.json();
  },
  async settings() {
    const res = await fetch("/settings");
    if (!res.ok) throw new Error("Could not load settings");
    return res.json();
  },
  async updateSettings(payload) {
    const res = await fetch("/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error((await res.json()).detail || "Save failed");
    return res.json();
  },
};

/* ---------- Element refs ---------- */
const docList = document.getElementById("docList");
const docCount = document.getElementById("docCount");
const messages = document.getElementById("messages");
const welcome = document.getElementById("welcome");
const fileInput = document.getElementById("fileInput");
const dropzone = document.getElementById("dropzone");
const dropOverlay = document.getElementById("dropOverlay");
const composer = document.getElementById("composer");
const question = document.getElementById("question");
const sendBtn = document.getElementById("sendBtn");
const statusText = document.getElementById("statusText");
const statusEl = document.getElementById("status");
const themeToggle = document.getElementById("themeToggle");
const clearChat = document.getElementById("clearChat");

const docsPanel = document.getElementById("docsPanel");
const settingsPanel = document.getElementById("settingsPanel");
const providerSelect = document.getElementById("providerSelect");
const providerCards = document.getElementById("providerCards");
const saveBtn = document.getElementById("saveSettings");
const settingsMsg = document.getElementById("settingsMsg");

/* ---------- State ---------- */
let history = [];
let typing = false;
let settingsState = null;
let providerBadge = "";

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
  statusText.textContent = text + providerBadge;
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

function fileMeta(name) {
  const ext = (name.split(".").pop() || "").toLowerCase();
  if (ext === "pdf") return { cls: "pdf", label: "PDF" };
  if (ext === "md") return { cls: "md", label: "MD" };
  return { cls: "txt", label: "TXT" };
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

/* Copy-to-clipboard (delegated) */
messages.addEventListener("click", async (e) => {
  const btn = e.target.closest(".copy-btn");
  if (!btn) return;
  const bubble = btn.closest(".msg-body").querySelector(".bubble");
  const text = bubble.innerText;
  try {
    await navigator.clipboard.writeText(text);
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
    docList.innerHTML = `<li class="empty">${escapeHtml(err.message)}</li>`;
  }
}

async function handleUpload(files) {
  for (const file of files) {
    try {
      const result = await api.upload(file);
      toast(`Indexed ${result.filename} (${result.chunk_count} chunks)`, "ok");
    } catch (err) {
      toast(`Could not upload ${file.name}: ${err.message}`, "err");
    }
  }
  loadDocs();
}

/* Drag & drop */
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
window.addEventListener("dragover", (e) => {
  e.preventDefault();
  if (!dragDepth) {
    dropOverlay.hidden = false;
    dropzone.classList.add("dragging");
  }
  dragDepth++;
});
window.addEventListener("dragleave", (e) => {
  dragDepth = Math.max(0, dragDepth - 1);
  if (!dragDepth) {
    dropOverlay.hidden = true;
    dropzone.classList.remove("dragging");
  }
});
window.addEventListener("drop", (e) => {
  e.preventDefault();
  dragDepth = 0;
  dropOverlay.hidden = true;
  dropzone.classList.remove("dragging");
  const files = [...(e.dataTransfer?.files || [])].filter((f) =>
    /\.(pdf|txt|md)$/i.test(f.name)
  );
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
    toast(`Could not delete: ${err.message}`, "err");
  }
  loadDocs();
});

/* ---------- Chat ---------- */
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
    const result = await api.chat(text, history);
    thinking.querySelector(".bubble").innerHTML =
      escapeHtml(result.answer) + renderSources(result.sources);
    history.push({ role: "user", content: text });
    history.push({ role: "assistant", content: result.answer });
  } catch (err) {
    thinking.querySelector(".bubble").textContent =
      "Something went wrong: " + err.message;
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

welcome.addEventListener("click", (e) => {
  const chip = e.target.closest(".chip");
  if (!chip) return;
  question.value = chip.dataset.prompt;
  composer.requestSubmit();
});

clearChat.addEventListener("click", () => {
  history = [];
  messages.innerHTML = "";
  messages.appendChild(welcome);
  question.focus();
  toast("Chat cleared", "ok");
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

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => {
      t.classList.remove("active");
      t.setAttribute("aria-selected", "false");
    });
    tab.classList.add("active");
    tab.setAttribute("aria-selected", "true");
    const showDocs = tab.dataset.tab === "docs";
    docsPanel.hidden = !showDocs;
    settingsPanel.hidden = showDocs;
    if (!showDocs) loadSettings();
  });
});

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
  } catch {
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
    });
    renderSettings();
    settingsMsg.className = "settings-msg ok";
    settingsMsg.textContent = `Saved — active provider: ${PROVIDER_META[settingsState.llm_provider].label}`;
    providerBadge = ` · ${settingsState.llm_provider}`;
    setStatus("ready", "ok");
    toast("Settings saved", "ok");
  } catch (err) {
    settingsMsg.className = "settings-msg err";
    settingsMsg.textContent = err.message;
    toast("Could not save settings", "err");
  } finally {
    saveBtn.disabled = false;
  }
}

/* ---------- Boot ---------- */
async function init() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    providerBadge = ` · ${data.provider}`;
    setStatus(
      data.llm_configured ? "ready" : "running · add API key in Settings",
      data.llm_configured ? "ok" : ""
    );
  } catch {
    setStatus("offline", "err");
  }
  loadDocs();
}

init();
