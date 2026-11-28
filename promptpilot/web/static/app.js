const byId = (id) => document.getElementById(id);
const configuredApi = document.querySelector('meta[name="promptpilot-api"]')?.content.trim() || "";
const API_BASE = configuredApi && !configuredApi.startsWith("__") ? configuredApi.replace(/\/$/, "") : "";
const apiUrl = (path) => `${API_BASE}${path}`;
const state = {
  types: [],
  selected: "general",
  fieldValues: {},
  details: [],
  currentPayload: null,
  currentResult: null,
  loading: false,
};
let toastTimer;

function showToast(message, error = false) {
  const toast = byId("toast");
  toast.textContent = message;
  toast.classList.toggle("error", error);
  toast.classList.add("visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("visible"), 3200);
}

async function api(url, options = {}) {
  const response = await fetch(apiUrl(url), options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed with status ${response.status}.`);
  return data;
}

function renderTypes() {
  const grid = byId("typeGrid");
  grid.replaceChildren();
  for (const item of state.types) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "type-button";
    button.textContent = item.label;
    button.dataset.type = item.id;
    button.setAttribute("role", "radio");
    button.setAttribute("aria-checked", String(item.id === state.selected));
    button.addEventListener("click", () => selectType(item.id));
    grid.append(button);
  }
}

function selectedPreset() {
  return state.types.find((item) => item.id === state.selected);
}

function renderFields() {
  const preset = selectedPreset();
  const container = byId("dynamicFields");
  container.replaceChildren();
  byId("typeDescription").textContent = preset ? preset.description : "";
  if (!preset) return;

  for (const question of preset.questions) {
    const label = document.createElement("label");
    const title = document.createElement("span");
    title.textContent = question.label;
    const input = document.createElement("input");
    input.type = "text";
    input.dataset.key = question.key;
    input.value = state.fieldValues[question.key] ?? question.fallback;
    input.placeholder = question.hint || question.fallback;
    input.addEventListener("input", () => {
      state.fieldValues[question.key] = input.value;
    });
    label.append(title, input);
    container.append(label);
  }
}

function selectType(type) {
  if (!state.types.some((item) => item.id === type)) return;
  state.selected = type;
  for (const button of byId("typeGrid").querySelectorAll("button")) {
    button.setAttribute("aria-checked", String(button.dataset.type === type));
  }
  renderFields();
}

function renderDetails() {
  const container = byId("detailChips");
  container.replaceChildren();
  state.details.forEach((detail, index) => {
    const chip = document.createElement("span");
    chip.className = "detail-chip";
    const text = document.createElement("span");
    text.textContent = detail;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Remove ${detail}`);
    remove.addEventListener("click", () => {
      state.details.splice(index, 1);
      renderDetails();
    });
    chip.append(text, remove);
    container.append(chip);
  });
}

function addDetail() {
  const input = byId("detailInput");
  const raw = input.value.trim();
  const key = raw.slice(0, raw.indexOf("=")).trim();
  if (!raw.includes("=") || !key || !raw.slice(raw.indexOf("=") + 1).trim()) {
    showToast("Use the format key=value, for example camera=slow tracking shot.", true);
    input.focus();
    return;
  }
  state.details = state.details.filter((item) => item.slice(0, item.indexOf("=")).trim() !== key);
  state.details.push(raw);
  input.value = "";
  renderDetails();
}

function getOptions() {
  const options = {};
  for (const input of byId("dynamicFields").querySelectorAll("input[data-key]")) {
    if (input.value.trim()) options[input.dataset.key] = input.value.trim();
  }
  for (const key of ["context", "constraints", "output", "avoid", "language"]) {
    const value = byId(key).value.trim();
    if (value) options[key] = value;
  }
  if (state.details.length) options.details = [...state.details];
  return options;
}

function setLoading(loading) {
  state.loading = loading;
  byId("generateButton").disabled = loading;
  byId("generateButton").classList.toggle("loading", loading);
  byId("generateLabel").textContent = loading ? "Building your prompt..." : "Improve my prompt";
}

function renderResult(data) {
  state.currentResult = data;
  byId("scoreLabel").textContent = `${data.score.before} → ${data.score.after}`;
  byId("scoreBar").style.width = `${data.score.after}%`;
  const list = byId("improvementList");
  list.replaceChildren();
  for (const improvement of data.improvements) {
    const item = document.createElement("li");
    item.textContent = improvement;
    list.append(item);
  }
  byId("promptOutput").value = data.prompt;
  byId("emptyState").hidden = true;
  byId("resultState").hidden = false;
  byId("saveButton").textContent = data.historyId ? "Saved" : "Save";
  byId("saveButton").disabled = Boolean(data.historyId);
  if (window.innerWidth <= 1050) {
    byId("resultState").scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

async function generatePrompt(saveOverride) {
  if (state.loading) return;
  const idea = byId("idea").value.trim();
  if (!idea) {
    showToast("Add your idea first.", true);
    byId("idea").focus();
    return;
  }
  const payload = {
    type: state.selected,
    idea,
    options: getOptions(),
    save: saveOverride ?? byId("saveToggle").checked,
  };
  setLoading(true);
  try {
    const data = await api("/api/improve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.currentPayload = { ...payload, save: false };
    renderResult(data);
    if (data.historyId) {
      showToast("Prompt improved and saved.");
      loadHistory();
    }
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setLoading(false);
  }
}

async function copyPrompt() {
  const text = byId("promptOutput").value;
  if (!text) return;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const helper = document.createElement("textarea");
      helper.value = text;
      helper.setAttribute("readonly", "");
      helper.style.position = "fixed";
      helper.style.opacity = "0";
      document.body.append(helper);
      helper.select();
      const copied = document.execCommand("copy");
      helper.remove();
      if (!copied) throw new Error("Copy is not available in this browser.");
    }
    showToast("Prompt copied to clipboard.");
  } catch {
    byId("promptOutput").focus();
    byId("promptOutput").select();
    showToast("Automatic copy is unavailable. The prompt is selected—long-press it or press Ctrl+C to copy.", true);
  }
}

function downloadPrompt() {
  const text = byId("promptOutput").value;
  if (!text) return;
  const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `promptpilot-${state.currentResult?.type || state.selected}.txt`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  showToast("Prompt downloaded.");
}

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

function renderHistory(items) {
  const container = byId("historyList");
  container.replaceChildren();
  byId("historyCount").textContent = String(items.length);
  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "history-empty";
    empty.textContent = "No saved prompts yet. Generate one with the history option enabled.";
    container.append(empty);
    return;
  }

  for (const record of items) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "history-item";
    const top = document.createElement("div");
    top.className = "history-item-top";
    const type = document.createElement("span");
    type.className = "history-type";
    type.textContent = record.type || "prompt";
    const date = document.createElement("span");
    date.className = "history-date";
    date.textContent = formatDate(record.savedAt);
    const original = document.createElement("div");
    original.className = "history-original";
    original.textContent = record.original || "Saved prompt";
    top.append(type, date);
    button.append(top, original);
    button.addEventListener("click", () => loadHistoryItem(record));
    container.append(button);
  }
}

async function loadHistory() {
  try {
    const data = await api("/api/history?limit=30");
    renderHistory(data.items);
  } catch (error) {
    showToast(error.message, true);
  }
}

function loadHistoryItem(record) {
  const options = record.options && typeof record.options === "object" ? record.options : {};
  const type = state.types.some((item) => item.id === record.type) ? record.type : "general";
  state.fieldValues = {};
  for (const [key, value] of Object.entries(options)) {
    if (key !== "details" && key !== "type") state.fieldValues[key] = String(value ?? "");
  }
  const rawDetails = options.details || [];
  state.details = Array.isArray(rawDetails)
    ? rawDetails.map(String)
    : Object.entries(rawDetails).map(([key, value]) => `${key}=${value}`);
  selectType(type);
  byId("idea").value = record.original || "";
  byId("idea").dispatchEvent(new Event("input"));
  for (const key of ["context", "constraints", "output", "avoid", "language"]) {
    byId(key).value = state.fieldValues[key] || "";
  }
  byId("saveToggle").checked = false;
  renderDetails();
  byId("historyDialog").close();
  generatePrompt(false);
}

byId("idea").addEventListener("input", () => {
  byId("characterCount").textContent = `${byId("idea").value.length.toLocaleString()} / 20,000`;
});
byId("generateButton").addEventListener("click", () => generatePrompt());
byId("copyButton").addEventListener("click", copyPrompt);
byId("downloadButton").addEventListener("click", downloadPrompt);
byId("saveButton").addEventListener("click", () => {
  if (state.currentResult?.historyId) {
    showToast("This prompt is already saved.");
    return;
  }
  generatePrompt(true);
});
byId("addDetail").addEventListener("click", addDetail);
byId("detailInput").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    addDetail();
  }
});
byId("historyToggle").addEventListener("click", () => {
  byId("historyDialog").showModal();
  loadHistory();
});
byId("closeHistory").addEventListener("click", () => byId("historyDialog").close());
byId("historyDialog").addEventListener("click", (event) => {
  if (event.target === byId("historyDialog")) byId("historyDialog").close();
});
document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    event.preventDefault();
    generatePrompt();
  }
});

async function init() {
  try {
    const data = await api("/api/types");
    state.types = data.types;
    renderTypes();
    selectType("general");
    await loadHistory();
  } catch (error) {
    showToast(error.message, true);
  }
}

init();
