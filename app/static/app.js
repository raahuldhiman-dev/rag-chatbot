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
    if (!res.ok) throw new Error("Upload failed");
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
    if (!res.ok) throw new Error("Chat request failed");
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

const docList = document.getElementById("docList");
const messages = document.getElementById("messages");
const fileInput = document.getElementById("fileInput");
const uploadBtn = document.querySelector(".upload-btn");
const composer = document.getElementById("composer");
const question = document.getElementById("question");
const sendBtn = document.getElementById("sendBtn");
const statusText = document.getElementById("statusText");
const statusEl = document.querySelector(".status");

let history = [];
let typing = false;

function setStatus(text, state) {
  statusText.textContent = text;
  statusEl.className = `status ${state || ""}`;
}

function scrollBottom() {
  messages.scrollTop = messages.scrollHeight;
}

function addBubble(html, who) {
  const el = document.createElement("div");
  el.className = `message ${who}`;
  el.innerHTML = `<div class="bubble">${html}</div>`;
  messages.appendChild(el);
  scrollBottom();
  return el;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function escapeAttr(text) {
  return escapeHtml(text).replace(/"/g, "&quot;");
}

function renderSources(sources) {
  if (!sources.length) return "";
  const items = sources
    .map((s) => {
      const page = s.page ? ` · p.${s.page}` : "";
      const label = s.filename ? escapeHtml(s.filename) : "document";
      const snippet = s.snippet ? escapeHtml(s.snippet) : "";
      return `<div class="source"><strong>${label}${page}</strong><br />${snippet}</div>`;
    })
    .join("");
  return `<div class="sources">${items}</div>`;
}

async function loadDocs() {
  try {
    const docs = await api.documents();
    if (!docs.length) {
      docList.innerHTML = '<li class="empty">No documents yet.</li>';
      return;
    }
    docList.innerHTML = "";
    for (const d of docs) {
      const li = document.createElement("li");
      li.className = "doc-item";
      li.innerHTML = `
        <div class="doc-meta">
          <div class="doc-name" title="${escapeHtml(d.filename)}">${escapeHtml(d.filename)}</div>
          <div class="doc-chunks">${d.chunk_count} chunk${d.chunk_count === 1 ? "" : "s"}</div>
        </div>
        <button class="doc-del" data-id="${d.doc_id}" title="Delete">×</button>`;
      docList.appendChild(li);
    }
  } catch (err) {
    docList.innerHTML = `<li class="empty">${escapeHtml(err.message)}</li>`;
  }
}

async function handleUpload(files) {
  for (const file of files) {
    uploadBtn.disabled = true;
    try {
      const result = await api.upload(file);
      addBubble(
        `Uploaded <strong>${escapeHtml(result.filename)}</strong> (${result.chunk_count} chunks).`,
        "bot"
      );
    } catch (err) {
      addBubble(`Could not upload <strong>${escapeHtml(file.name)}</strong>: ${escapeHtml(err.message)}`, "bot");
    } finally {
      uploadBtn.disabled = false;
      fileInput.value = "";
      loadDocs();
    }
  }
}

async function handleChat(text) {
  typing = true;
  sendBtn.disabled = true;
  addBubble(escapeHtml(text), "user");
  const thinking = addBubble("Thinking…", "bot");
  try {
    const result = await api.chat(text, history);
    thinking.querySelector(".bubble").innerHTML =
      escapeHtml(result.answer) + renderSources(result.sources);
    history.push({ role: "user", content: text });
    history.push({ role: "assistant", content: result.answer });
  } catch (err) {
    thinking.querySelector(".bubble").textContent = "Something went wrong. Please try again.";
  } finally {
    typing = false;
    sendBtn.disabled = false;
    question.focus();
  }
}

fileInput.addEventListener("change", (e) => handleUpload(e.target.files));

docList.addEventListener("click", async (e) => {
  const btn = e.target.closest(".doc-del");
  if (!btn) return;
  try {
    await api.remove(btn.dataset.id);
  } catch (err) {
    addBubble(`Could not delete: ${escapeHtml(err.message)}`, "bot");
  }
  loadDocs();
});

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
  question.style.height = question.scrollHeight + "px";
});

async function init() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    setStatus(
      data.llm_configured
        ? `ready · ${data.provider}`
        : "running · add API key to chat",
      data.llm_configured ? "ok" : ""
    );
  } catch {
    setStatus("offline", "err");
  }
  loadDocs();
}

const PROVIDER_META = {
  openai: { label: "OpenAI", hasKey: true },
  gemini: { label: "Google Gemini", hasKey: true },
  anthropic: { label: "Anthropic Claude", hasKey: true },
  grok: { label: "xAI Grok", hasKey: true },
  groq: { label: "Groq (Llama)", hasKey: true },
  ollama: { label: "Ollama (local)", hasKey: false },
};

const docsPanel = document.getElementById("docsPanel");
const settingsPanel = document.getElementById("settingsPanel");
const providerSelect = document.getElementById("providerSelect");
const providerCards = document.getElementById("providerCards");
const saveBtn = document.getElementById("saveSettings");
const settingsMsg = document.getElementById("settingsMsg");

let settingsState = null;

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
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
    const tag = configured
      ? '<span class="provider-tag ok">configured</span>'
      : '<span class="provider-tag missing">no key</span>';
    const card = document.createElement("div");
    card.className = "provider-card" + (key === settingsState.llm_provider ? " active" : "");
    card.innerHTML = `
      <div class="provider-card-head">
        <span class="provider-card-name">${meta.label}</span>
        ${tag}
      </div>
      <label class="field-label">Model</label>
      <input class="field" data-model="${key}" value="${escapeAttr(model)}" placeholder="${meta.label} model" />
      ${meta.hasKey ? `
      <label class="field-label">API key${configured ? " (stored)" : ""}</label>
      <input class="field" type="password" data-key="${key}"
        placeholder="${configured ? "leave blank to keep" : "sk-..."}" autocomplete="off" />` : ""}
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
    settingsMsg.textContent = `Saved. Active provider: ${PROVIDER_META[settingsState.llm_provider].label}`;
    setStatus(`ready · ${settingsState.llm_provider}`, "ok");
  } catch (err) {
    settingsMsg.className = "settings-msg err";
    settingsMsg.textContent = err.message;
  } finally {
    saveBtn.disabled = false;
  }
}

init();
