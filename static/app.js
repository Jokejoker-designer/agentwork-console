/* Agentwork Console v2 */
const SETTINGS_KEY = "aw-settings";
const SETTINGS_DEFAULTS = {
  version: 1,
  // appearance
  themePreset: "dark",
  themeCustom: {},
  uiDensity: "comfortable",
  startTab: "home",
  showRailTips: true,
  // connection
  pollMs: 8000,
  pollErrorMs: 20000,
  eventsLimit: 200,
  pollEnabled: true,
  softOffline: true,
  // paths
  folderProject: "D:\\AI__TRUSTLAYER",
  folderDesign: "D:\\open-design-main\\open-design-main",
  folderWorkspace: "E:\\",
  folderFlows: "E:\\agents\\workflows\\flows",
  // agents / flow
  defaultAgent: "grok",
  defaultCharacter: "lead-orchestrator",
  flowDefaultTemplate: "tpl-simple-agent",
  flowDryDefault: true,
  obsLocalDefault: true,
  // weights 0-100
  weights: {
    red: 90,
    purple: 75,
    blue: 60,
    hitl: 100,
    recon: 50,
    od: 55,
    governance: 80,
    riskThreshold: 70,
  },
  // display
  kpi: { crew: true, live: true, sess: true, events: true, tok: true, free: true },
  homeFleet: true,
  homeTimeline: true,
  // notify
  toastEnabled: true,
  toastThrottleMs: 4000,
  toastMs: 2800,
  offlineToastMs: 60000,
  // hub sync
  syncHub: false,
  loadHubOnStart: false,
};

const state = {
  overview: null,
  events: [],
  selectedEventId: null,
  selectedCharId: null,
  kindFilter: "",
  agentFilter: "",
  graphNetwork: null,
  pollMs: SETTINGS_DEFAULTS.pollMs,
  pollMsError: SETTINGS_DEFAULTS.pollErrorMs,
  timer: null,
  tab: "home",
  wsPath: SETTINGS_DEFAULTS.folderWorkspace,
  theme: "light",
  offline: false,
  failCount: 0,
  lastToastAt: 0,
  lastOfflineToastAt: 0,
  settings: { ...SETTINGS_DEFAULTS, weights: { ...SETTINGS_DEFAULTS.weights }, kpi: { ...SETTINGS_DEFAULTS.kpi } },
  settingsDirty: false,
};

const THEME_PRESETS = {
  light: {
    label: "Sáng · Biển / Lá",
    mode: "light",
    vars: null, // use CSS file defaults
  },
  dark: {
    label: "Tối · Ops",
    mode: "dark",
    vars: null,
  },
  ocean: {
    label: "Ocean Pro",
    mode: "light",
    vars: {
      "--primary": "#0369a1",
      "--primary-soft": "#38bdf8",
      "--primary-deep": "#0c4a6e",
      "--ok": "#0d9488",
      "--brand-grad-a": "#0284c7",
      "--brand-grad-b": "#0d9488",
      "--bg": "#f0f9ff",
      "--bg-panel": "#ffffff",
      "--bg-elev": "#e0f2fe",
      "--rail": "#0c4a6e",
    },
  },
  forest: {
    label: "Forest Soft",
    mode: "light",
    vars: {
      "--primary": "#047857",
      "--primary-soft": "#34d399",
      "--primary-deep": "#065f46",
      "--ok": "#059669",
      "--brand-grad-a": "#059669",
      "--brand-grad-b": "#0ea5e9",
      "--bg": "#f0fdf4",
      "--bg-panel": "#ffffff",
      "--bg-elev": "#ecfdf5",
      "--rail": "#064e3b",
      "--rail-text": "#d1fae5",
      "--rail-muted": "#6ee7b7",
    },
  },
  slate: {
    label: "Slate Clean",
    mode: "light",
    vars: {
      "--primary": "#334155",
      "--primary-soft": "#64748b",
      "--primary-deep": "#1e293b",
      "--ok": "#059669",
      "--brand-grad-a": "#475569",
      "--brand-grad-b": "#0ea5e9",
      "--bg": "#f8fafc",
      "--bg-panel": "#ffffff",
      "--bg-elev": "#f1f5f9",
      "--rail": "#1e293b",
    },
  },
  midnight: {
    label: "Midnight Blue",
    mode: "dark",
    vars: {
      "--primary": "#3b82f6",
      "--primary-soft": "#60a5fa",
      "--primary-deep": "#1d4ed8",
      "--ok": "#34d399",
      "--bg": "#0a0f1a",
      "--bg-panel": "#111827",
      "--bg-elev": "#1f2937",
      "--rail": "#020617",
      "--brand-grad-a": "#2563eb",
      "--brand-grad-b": "#059669",
    },
  },
  custom: {
    label: "Tùy chỉnh",
    mode: "light",
    vars: {},
  },
};

const CUSTOM_VAR_KEYS = [
  "--primary",
  "--primary-soft",
  "--ok",
  "--bg",
  "--bg-panel",
  "--text",
  "--rail",
];

function getTheme() {
  return document.documentElement.getAttribute("data-theme") || "light";
}

function clearCustomVars() {
  const root = document.documentElement;
  CUSTOM_VAR_KEYS.forEach((k) => root.style.removeProperty(k));
  // also clear any extra preset keys commonly set
  [
    "--primary-deep",
    "--brand-grad-a",
    "--brand-grad-b",
    "--bg-elev",
    "--rail-text",
    "--rail-muted",
    "--ok-soft",
  ].forEach((k) => root.style.removeProperty(k));
}

function applyCustomVars(vars) {
  clearCustomVars();
  if (!vars) return;
  const root = document.documentElement;
  Object.entries(vars).forEach(([k, v]) => {
    if (v) root.style.setProperty(k, v);
  });
}

function deepMerge(base, patch) {
  const out = { ...base };
  if (!patch || typeof patch !== "object") return out;
  for (const [k, v] of Object.entries(patch)) {
    if (v && typeof v === "object" && !Array.isArray(v) && typeof base[k] === "object" && base[k] && !Array.isArray(base[k])) {
      out[k] = deepMerge(base[k], v);
    } else if (v !== undefined) {
      out[k] = v;
    }
  }
  return out;
}

function migrateLegacyThemeInto(settings) {
  try {
    const preset = localStorage.getItem("aw-theme-preset");
    const mode = localStorage.getItem("aw-theme");
    const rawCustom = localStorage.getItem("aw-theme-custom");
    if (preset && !settings._migratedTheme) {
      settings.themePreset = THEME_PRESETS[preset] ? preset : settings.themePreset;
    }
    if (rawCustom) {
      const c = JSON.parse(rawCustom);
      if (c && Object.keys(c).length) settings.themeCustom = { ...settings.themeCustom, ...c };
    }
    if (mode && settings.themePreset === "custom" && !settings.themeCustom._mode) {
      settings.themeCustom = { ...settings.themeCustom, _mode: mode };
    }
    settings._migratedTheme = true;
  } catch (_) {}
  return settings;
}

function loadSettingsFromLocal() {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    let s = raw ? deepMerge(SETTINGS_DEFAULTS, JSON.parse(raw)) : { ...SETTINGS_DEFAULTS, weights: { ...SETTINGS_DEFAULTS.weights }, kpi: { ...SETTINGS_DEFAULTS.kpi } };
    s = migrateLegacyThemeInto(s);
    // keep legacy keys in sync for early HTML flash script
    try {
      localStorage.setItem("aw-theme-preset", s.themePreset || "light");
      localStorage.setItem("aw-theme", s.themePreset === "custom" ? (s.themeCustom?._mode || "light") : (THEME_PRESETS[s.themePreset]?.mode || "light"));
      if (s.themeCustom) localStorage.setItem("aw-theme-custom", JSON.stringify(s.themeCustom));
    } catch (_) {}
    return s;
  } catch (_) {
    return { ...SETTINGS_DEFAULTS, weights: { ...SETTINGS_DEFAULTS.weights }, kpi: { ...SETTINGS_DEFAULTS.kpi } };
  }
}

function saveSettingsToLocal(s) {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(s));
    localStorage.setItem("aw-theme-preset", s.themePreset || "light");
    const mode =
      s.themePreset === "custom"
        ? s.themeCustom?._mode || "light"
        : THEME_PRESETS[s.themePreset]?.mode || "light";
    localStorage.setItem("aw-theme", mode);
    if (s.themeCustom) localStorage.setItem("aw-theme-custom", JSON.stringify(s.themeCustom));
  } catch (_) {}
}

function loadCustomFromStorage() {
  return state.settings?.themeCustom || {};
}

function saveCustomToStorage(vars) {
  state.settings.themeCustom = vars || {};
  state.settings.themePreset = "custom";
  saveSettingsToLocal(state.settings);
}

function getPresetId() {
  return state.settings?.themePreset || "dark";
}

function agentStatusKind(char, lastEvent) {
  const st = (lastEvent?.status || "").toLowerCase();
  const auth = (char?.authority || "").toUpperCase();
  if (st === "error" || st === "blocked") return "error";
  if (st === "running") return "running";
  if (auth.includes("HUMAN_APPROVAL") || st === "hitl" || st === "warn") return "hitl";
  if (lastEvent) return "ready";
  return "idle";
}

function markSettingsDirty(dirty = true) {
  state.settingsDirty = dirty;
  const el = $("#settings-dirty");
  if (!el) return;
  el.textContent = dirty ? "chưa lưu" : "đã lưu";
  el.classList.toggle("dirty", dirty);
}

function readSettingsFromUi() {
  const s = deepMerge(SETTINGS_DEFAULTS, state.settings || {});
  s.themePreset = $("#theme-preset")?.value || s.themePreset;
  s.uiDensity = $("#set-ui-density")?.value || s.uiDensity;
  s.startTab = $("#set-start-tab")?.value || s.startTab;
  s.showRailTips = !!$("#set-show-rail-tips")?.checked;
  s.pollMs = Number($("#set-poll-ms")?.value || s.pollMs);
  s.pollErrorMs = Number($("#set-poll-error-ms")?.value || s.pollErrorMs);
  s.eventsLimit = Number($("#set-events-limit")?.value || s.eventsLimit);
  s.pollEnabled = !!$("#set-poll-enabled")?.checked;
  s.softOffline = !!$("#set-soft-offline")?.checked;
  s.folderProject = ($("#set-folder-project")?.value || s.folderProject).trim();
  s.folderDesign = ($("#set-folder-design")?.value || s.folderDesign).trim();
  s.folderWorkspace = ($("#set-folder-workspace")?.value || s.folderWorkspace).trim();
  s.defaultAgent = $("#set-default-agent")?.value || s.defaultAgent;
  s.defaultCharacter = ($("#set-default-character")?.value || s.defaultCharacter).trim();
  s.flowDefaultTemplate = $("#set-flow-default-template")?.value ?? s.flowDefaultTemplate;
  s.flowDryDefault = !!$("#set-flow-dry-default")?.checked;
  s.obsLocalDefault = !!$("#set-obs-local-default")?.checked;
  s.weights = {
    red: Number($("#set-w-red")?.value ?? 90),
    purple: Number($("#set-w-purple")?.value ?? 75),
    blue: Number($("#set-w-blue")?.value ?? 60),
    hitl: Number($("#set-w-hitl")?.value ?? 100),
    recon: Number($("#set-w-recon")?.value ?? 50),
    od: Number($("#set-w-od")?.value ?? 55),
    governance: Number($("#set-w-gov")?.value ?? 80),
    riskThreshold: Number($("#set-w-risk-threshold")?.value ?? 70),
  };
  s.kpi = {
    crew: !!$("#set-kpi-crew")?.checked,
    live: !!$("#set-kpi-live")?.checked,
    sess: !!$("#set-kpi-sess")?.checked,
    events: !!$("#set-kpi-events")?.checked,
    tok: !!$("#set-kpi-tok")?.checked,
    free: !!$("#set-kpi-free")?.checked,
  };
  s.homeFleet = !!$("#set-home-fleet")?.checked;
  s.homeTimeline = !!$("#set-home-timeline")?.checked;
  s.toastEnabled = !!$("#set-toast-enabled")?.checked;
  s.toastThrottleMs = Number($("#set-toast-throttle")?.value || 4000);
  s.toastMs = Number($("#set-toast-ms")?.value || 2800);
  s.offlineToastMs = Number($("#set-offline-toast-ms")?.value || 60000);
  s.syncHub = !!$("#set-sync-hub")?.checked;
  s.loadHubOnStart = !!$("#set-load-hub-on-start")?.checked;
  if (s.themePreset === "custom" || $("#theme-preset")?.value === "custom") {
    s.themeCustom = readCustomFromInputs();
  }
  return s;
}

function writeSettingsToUi(s) {
  const x = deepMerge(SETTINGS_DEFAULTS, s || {});
  if ($("#theme-preset")) $("#theme-preset").value = x.themePreset || "light";
  if ($("#set-ui-density")) $("#set-ui-density").value = x.uiDensity || "comfortable";
  if ($("#set-start-tab")) $("#set-start-tab").value = x.startTab || "home";
  if ($("#set-show-rail-tips")) $("#set-show-rail-tips").checked = x.showRailTips !== false;
  if ($("#set-poll-ms")) $("#set-poll-ms").value = x.pollMs;
  if ($("#set-poll-error-ms")) $("#set-poll-error-ms").value = x.pollErrorMs;
  if ($("#set-events-limit")) $("#set-events-limit").value = x.eventsLimit;
  if ($("#set-poll-enabled")) $("#set-poll-enabled").checked = x.pollEnabled !== false;
  if ($("#set-soft-offline")) $("#set-soft-offline").checked = x.softOffline !== false;
  if ($("#set-folder-project")) $("#set-folder-project").value = x.folderProject || "";
  if ($("#set-folder-design")) $("#set-folder-design").value = x.folderDesign || "";
  if ($("#set-folder-workspace")) $("#set-folder-workspace").value = x.folderWorkspace || "E:\\";
  if ($("#set-default-agent")) $("#set-default-agent").value = x.defaultAgent || "grok";
  if ($("#set-default-character")) $("#set-default-character").value = x.defaultCharacter || "lead-orchestrator";
  if ($("#set-flow-default-template")) $("#set-flow-default-template").value = x.flowDefaultTemplate ?? "tpl-simple-agent";
  if ($("#set-flow-dry-default")) $("#set-flow-dry-default").checked = x.flowDryDefault !== false;
  if ($("#set-obs-local-default")) $("#set-obs-local-default").checked = x.obsLocalDefault !== false;
  const w = x.weights || {};
  if ($("#set-w-red")) $("#set-w-red").value = w.red ?? 90;
  if ($("#set-w-purple")) $("#set-w-purple").value = w.purple ?? 75;
  if ($("#set-w-blue")) $("#set-w-blue").value = w.blue ?? 60;
  if ($("#set-w-hitl")) $("#set-w-hitl").value = w.hitl ?? 100;
  if ($("#set-w-recon")) $("#set-w-recon").value = w.recon ?? 50;
  if ($("#set-w-od")) $("#set-w-od").value = w.od ?? 55;
  if ($("#set-w-gov")) $("#set-w-gov").value = w.governance ?? 80;
  if ($("#set-w-risk-threshold")) $("#set-w-risk-threshold").value = w.riskThreshold ?? 70;
  const k = x.kpi || {};
  if ($("#set-kpi-crew")) $("#set-kpi-crew").checked = k.crew !== false;
  if ($("#set-kpi-live")) $("#set-kpi-live").checked = k.live !== false;
  if ($("#set-kpi-sess")) $("#set-kpi-sess").checked = k.sess !== false;
  if ($("#set-kpi-events")) $("#set-kpi-events").checked = k.events !== false;
  if ($("#set-kpi-tok")) $("#set-kpi-tok").checked = k.tok !== false;
  if ($("#set-kpi-free")) $("#set-kpi-free").checked = k.free !== false;
  if ($("#set-home-fleet")) $("#set-home-fleet").checked = x.homeFleet !== false;
  if ($("#set-home-timeline")) $("#set-home-timeline").checked = x.homeTimeline !== false;
  if ($("#set-toast-enabled")) $("#set-toast-enabled").checked = x.toastEnabled !== false;
  if ($("#set-toast-throttle")) $("#set-toast-throttle").value = x.toastThrottleMs ?? 4000;
  if ($("#set-toast-ms")) $("#set-toast-ms").value = x.toastMs ?? 2800;
  if ($("#set-offline-toast-ms")) $("#set-offline-toast-ms").value = x.offlineToastMs ?? 60000;
  if ($("#set-sync-hub")) $("#set-sync-hub").checked = !!x.syncHub;
  if ($("#set-load-hub-on-start")) $("#set-load-hub-on-start").checked = !!x.loadHubOnStart;
  if (x.themeCustom) syncCustomInputs(x.themeCustom, x.themeCustom._mode || getTheme());
  const prev = $("#settings-json-preview");
  if (prev) prev.textContent = JSON.stringify(x, null, 2);
}

function applySettings(s, opts = {}) {
  state.settings = deepMerge(SETTINGS_DEFAULTS, s || {});
  // poll
  state.pollMs = Math.max(2000, Number(state.settings.pollMs) || 8000);
  state.pollMsError = Math.max(5000, Number(state.settings.pollErrorMs) || 20000);
  state.wsPath = state.settings.folderWorkspace || "E:\\";

  // theme
  applyTheme(state.settings.themePreset || "light", { skipInputs: opts.skipThemeInputs, fromSettings: true });

  // density / rail
  document.body.classList.toggle("ui-compact", state.settings.uiDensity === "compact");
  document.body.classList.toggle("hide-rail-tips", state.settings.showRailTips === false);

  // paths into other forms
  if ($("#design-folder")) $("#design-folder").value = state.settings.folderDesign || "";
  if ($("#chat-folder")) $("#chat-folder").value = state.settings.folderProject || "";
  if ($("#proj-folder")) $("#proj-folder").value = state.settings.folderProject || "";
  if ($("#ws-path")) $("#ws-path").value = state.settings.folderWorkspace || "E:\\";
  if ($("#flow-host")) $("#flow-host").value = state.settings.defaultAgent || "grok";
  if ($("#flow-dry")) $("#flow-dry").checked = state.settings.flowDryDefault !== false;
  if ($("#chat-agent")) $("#chat-agent").value = state.settings.defaultAgent || "grok";
  if ($("#chat-character") && state.settings.defaultCharacter) {
    const sel = $("#chat-character");
    const opt = [...sel.options].find((o) => o.value === state.settings.defaultCharacter);
    if (opt) sel.value = state.settings.defaultCharacter;
  }

  // KPI visibility
  const map = {
    crew: "#kpi-crew",
    live: "#kpi-live",
    sess: "#kpi-sess",
    events: "#kpi-events",
    tok: "#kpi-tok",
    free: "#kpi-free",
  };
  const kpi = state.settings.kpi || {};
  Object.entries(map).forEach(([key, sel]) => {
    const el = document.querySelector(sel)?.closest(".kpi");
    if (el) el.classList.toggle("kpi-hidden", kpi[key] === false);
  });

  // home sections
  const fleet = $("#home-fleet")?.closest(".panel");
  const tl = $("#home-timeline")?.closest(".panel");
  if (fleet) fleet.style.display = state.settings.homeFleet === false ? "none" : "";
  if (tl) tl.style.display = state.settings.homeTimeline === false ? "none" : "";

  if (state.settings.pollEnabled !== false) schedulePoll(state.pollMs);
  else if (state.timer) {
    clearInterval(state.timer);
    state.timer = null;
  }

  if ($("#settings-json-preview")) {
    $("#settings-json-preview").textContent = JSON.stringify(state.settings, null, 2);
  }
}

function applyTheme(presetId, opts = {}) {
  const id = THEME_PRESETS[presetId] ? presetId : "light";
  const preset = THEME_PRESETS[id];
  let mode = preset.mode || "light";
  let vars = preset.vars ? { ...preset.vars } : null;

  if (id === "custom") {
    const stored = opts.customVars || loadCustomFromStorage();
    vars = { ...stored };
    mode = stored._mode === "dark" ? "dark" : "light";
    if (!opts.skipInputs) syncCustomInputs(vars, mode);
  }

  document.documentElement.setAttribute("data-theme", mode);
  state.theme = mode;
  applyCustomVars(vars);

  if (!opts.fromSettings) {
    state.settings.themePreset = id;
    if (id === "custom") state.settings.themeCustom = vars || state.settings.themeCustom;
  }
  try {
    localStorage.setItem("aw-theme", mode);
    localStorage.setItem("aw-theme-preset", id);
    if (id === "custom" && vars) localStorage.setItem("aw-theme-custom", JSON.stringify(vars));
  } catch (_) {}

  const top = $("#btn-theme-top");
  const rail = $("#btn-theme");
  if (top) top.textContent = mode === "dark" ? "☾" : "☀";
  if (rail) {
    rail.title = "Theme nhanh · Settings để tùy chỉnh đầy đủ";
    const tip = rail.querySelector(".rail-tip");
    if (tip) tip.textContent = mode === "dark" ? "Tối" : "Sáng";
  }
  const sel = $("#theme-preset");
  if (sel && sel.value !== id) sel.value = id;

  if (state.tab === "graph" && state.graphNetwork) {
    try {
      loadGraph();
    } catch (_) {}
  }
}

function weightForCategory(cat) {
  const w = state.settings?.weights || SETTINGS_DEFAULTS.weights;
  const key = (cat || "").toLowerCase();
  if (key === "red") return w.red;
  if (key === "blue") return w.blue;
  if (key === "purple") return w.purple;
  if (key === "recon") return w.recon;
  if (key === "od") return w.od;
  if (key === "control" || key === "hitl") return w.hitl;
  if (key === "governance") return w.governance;
  return 40;
}

function syncCustomInputs(vars, mode) {
  const map = {
    "c-primary": "--primary",
    "c-soft": "--primary-soft",
    "c-ok": "--ok",
    "c-bg": "--bg",
    "c-panel": "--bg-panel",
    "c-text": "--text",
    "c-rail": "--rail",
  };
  Object.entries(map).forEach(([id, key]) => {
    const el = document.getElementById(id);
    if (el && vars[key]) el.value = vars[key];
  });
  const m = $("#c-mode");
  if (m) m.value = mode || "light";
}

function readCustomFromInputs() {
  const vars = {
    "--primary": $("#c-primary")?.value || "#0284c7",
    "--primary-soft": $("#c-soft")?.value || "#0ea5e9",
    "--ok": $("#c-ok")?.value || "#059669",
    "--bg": $("#c-bg")?.value || "#f1f5f9",
    "--bg-panel": $("#c-panel")?.value || "#ffffff",
    "--text": $("#c-text")?.value || "#0f172a",
    "--rail": $("#c-rail")?.value || "#0c4a6e",
    "--brand-grad-a": $("#c-primary")?.value || "#0284c7",
    "--brand-grad-b": $("#c-ok")?.value || "#059669",
    _mode: $("#c-mode")?.value || "light",
  };
  return vars;
}

function applyCustomFromUi() {
  const vars = readCustomFromInputs();
  saveCustomToStorage(vars);
  if ($("#theme-preset")) $("#theme-preset").value = "custom";
  applyTheme("custom", { skipInputs: true, customVars: vars });
  markSettingsDirty(true);
  toast("Đã áp dụng theme tùy chỉnh — bấm Lưu tất cả để giữ", { force: true });
}

function toggleTheme() {
  const cur = getPresetId();
  if (cur === "dark" || getTheme() === "dark") {
    applyTheme("light");
    state.settings.themePreset = "light";
    toast("Sáng · xanh biển / lá", { force: true });
  } else {
    applyTheme("dark");
    state.settings.themePreset = "dark";
    toast("Tối · ops", { force: true });
  }
  saveSettingsToLocal(state.settings);
  markSettingsDirty(false);
}

function openSettings(section) {
  switchTab("settings");
  if (section) selectSettingsSection(section);
  writeSettingsToUi(state.settings);
}

function selectSettingsSection(id) {
  const map = {
    appearance: "Giao diện",
    connection: "Kết nối / Poll",
    paths: "Đường dẫn mặc định",
    agents: "Agent / Flow",
    weights: "Trọng số / ưu tiên",
    display: "Hiển thị KPI",
    notify: "Thông báo",
    data: "Lưu / Reset / Hub",
  };
  $$(".set-nav").forEach((b) => b.classList.toggle("active", b.dataset.set === id));
  $$(".set-section").forEach((s) => s.classList.toggle("active", s.id === `set-${id}`));
  if ($("#settings-section-title")) $("#settings-section-title").textContent = map[id] || "Cài đặt";
}

async function saveAllSettings(opts = {}) {
  const s = readSettingsFromUi();
  state.settings = s;
  saveSettingsToLocal(s);
  applySettings(s, { skipThemeInputs: true });
  markSettingsDirty(false);
  if (s.syncHub || opts.forceHub) {
    try {
      await api("/api/settings", { method: "POST", body: JSON.stringify(s) });
      if (!opts.silent) toast("Đã lưu Settings + đẩy hub", { force: true });
      return;
    } catch (e) {
      if (!opts.silent) toast("Lưu local OK; hub: " + e.message, { force: true, warn: true });
      return;
    }
  }
  if (!opts.silent) toast("Đã lưu Settings (trình duyệt)", { force: true });
}

async function pullSettingsFromHub() {
  try {
    const r = await api("/api/settings");
    if (r && r.settings) {
      state.settings = deepMerge(SETTINGS_DEFAULTS, r.settings);
      saveSettingsToLocal(state.settings);
      applySettings(state.settings);
      writeSettingsToUi(state.settings);
      markSettingsDirty(false);
      toast("Đã kéo settings từ hub", { force: true });
    } else {
      toast("Hub chưa có settings", { force: true, warn: true });
    }
  } catch (e) {
    toast(e.message, { force: true, warn: true });
  }
}

function resetSettingsDefaults() {
  if (!confirm("Reset toàn bộ Settings về mặc định?")) return;
  state.settings = {
    ...SETTINGS_DEFAULTS,
    weights: { ...SETTINGS_DEFAULTS.weights },
    kpi: { ...SETTINGS_DEFAULTS.kpi },
  };
  saveSettingsToLocal(state.settings);
  applySettings(state.settings);
  writeSettingsToUi(state.settings);
  markSettingsDirty(false);
  toast("Đã reset Settings", { force: true });
}

function exportSettingsJson() {
  const blob = new Blob([JSON.stringify(state.settings, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `agentwork-settings-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
}

function importSettingsFile(file) {
  const reader = new FileReader();
  reader.onload = () => {
    try {
      const data = JSON.parse(reader.result);
      state.settings = deepMerge(SETTINGS_DEFAULTS, data);
      writeSettingsToUi(state.settings);
      markSettingsDirty(true);
      toast("Đã import — bấm Lưu tất cả để áp dụng", { force: true });
    } catch (e) {
      toast("JSON không hợp lệ: " + e.message, { force: true, warn: true });
    }
  };
  reader.readAsText(file);
}

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];

function toast(msg, opts = {}) {
  const cfg = state.settings || SETTINGS_DEFAULTS;
  if (cfg.toastEnabled === false && !opts.force) return;
  const now = Date.now();
  const throttle = Number(cfg.toastThrottleMs ?? 4000);
  if (!opts.force && now - state.lastToastAt < throttle) return;
  state.lastToastAt = now;
  const el = $("#toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.toggle("warn", !!opts.warn);
  el.classList.add("show");
  clearTimeout(state._toastTimer);
  state._toastTimer = setTimeout(() => el.classList.remove("show"), opts.ms || cfg.toastMs || 2800);
}

function setConnStatus(online) {
  const el = $("#conn-status");
  if (!el) return;
  el.textContent = online ? "Online" : "Offline";
  el.classList.toggle("ok", online);
  el.classList.toggle("error", !online);
}

function escapeHtml(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function fmtTime(iso) {
  if (!iso) return "—";
  try { return new Date(iso).toLocaleString(); } catch { return iso; }
}

function statusClass(s) {
  const x = (s || "ok").toLowerCase();
  return ["ok", "running", "warn", "error", "blocked", "done"].includes(x) ? x : "ok";
}

async function api(path, opts) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json();
}

function switchTab(name) {
  state.tab = name;
  $$(".rail-btn[data-tab]").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${name}`));
  const titles = {
    home: "Trang chủ · điều phối agent desktop",
    design: "Studio thiết kế · Open Design (14 vai)",
    flow: "Flow builder · học Langflow (palette + playground)",
    agents: "Đội agent x16 + process đang chạy",
    chat: "Chat nhiều session · chia sẻ room",
    projects: "Phòng dự án theo folder",
    library: "Thư viện ảnh · docs · prompt · skill",
    timeline: "Nhật ký bước / lệnh",
    graph: "Sơ đồ quan hệ agent",
    tokens: "Token & chi phí",
    obs: "Observability (local / Langfuse)",
    workspace: "File · terminal · liên kết",
    stack: "Hướng dẫn · LobeHub · Langflow · Open Design",
    settings: "Cài đặt · theme · poll · path · trọng số · KPI",
  };
  if ($("#top-sub")) $("#top-sub").textContent = titles[name] || "AGENTWORK Workspace";
  if (name === "home") renderHome();
  if (name === "design") loadDesignCrew();
  if (name === "flow") loadFlowStudio();
  if (name === "graph") loadGraph();
  if (name === "tokens") loadTokens();
  if (name === "agents") {
    renderSessions();
    renderCrew(state.overview?.characters || []);
  }
  if (name === "workspace") loadWorkspace();
  if (name === "stack") loadStack();
  if (name === "chat") loadChatSessions();
  if (name === "obs") loadObs();
  if (name === "projects") loadProjects();
  if (name === "library") loadLibraries();
  if (name === "timeline") {
    fillFilters(state.events, state.overview?.characters || []);
    renderTimeline(state.events);
  }
  if (name === "settings") {
    writeSettingsToUi(state.settings);
    selectSettingsSection(
      document.querySelector(".set-nav.active")?.dataset.set || "appearance"
    );
  }
}

// ---------------------------------------------------------------------------
// Flow builder (Langflow-inspired) — palette + canvas + playground
// ---------------------------------------------------------------------------
state.flow = {
  id: null,
  name: "Untitled flow",
  nodes: [],
  edges: [],
  playground: { default_prompt: "", phases: [] },
  network: null,
  components: null,
  list: [],
};

const FLOW_COLORS = {
  io: "#10b981",
  red: "#ef4444",
  blue: "#3b82f6",
  purple: "#a855f7",
  recon: "#14b8a6",
  harness: "#0284c7",
  od: "#f59e0b",
  tool: "#64748b",
  control: "#eab308",
  governance: "#f97316",
  phase: "#c678dd",
};

function flowNodeColor(cat) {
  return FLOW_COLORS[cat] || FLOW_COLORS.harness;
}

async function loadFlowStudio() {
  await Promise.all([loadFlowList(), loadFlowPalette()]);
  if ($("#flow-dry")) $("#flow-dry").checked = state.settings?.flowDryDefault !== false;
  if ($("#flow-host")) $("#flow-host").value = state.settings?.defaultAgent || "grok";
  if (!state.flow.nodes.length && state.flow.list.length) {
    const want = state.settings?.flowDefaultTemplate;
    if (want === "") {
      renderFlowCanvas();
      return;
    }
    const prefer =
      state.flow.list.find((f) => f.id === want) ||
      state.flow.list.find((f) => f.id === "tpl-simple-agent") ||
      state.flow.list.find((f) => f.template) ||
      state.flow.list[0];
    if (prefer) {
      $("#flow-select").value = prefer.id;
      await openFlow(prefer.id);
    }
  } else {
    renderFlowCanvas();
  }
}

async function loadFlowList() {
  try {
    const data = await api("/api/flows");
    state.flow.list = data.flows || [];
    const sel = $("#flow-select");
    if (!sel) return;
    const cur = sel.value;
    sel.innerHTML =
      `<option value="">— chọn flow / template —</option>` +
      state.flow.list
        .map(
          (f) =>
            `<option value="${escapeHtml(f.id)}">${f.template ? "📦 " : ""}${escapeHtml(f.name)} (${f.node_count}n)</option>`
        )
        .join("");
    if (cur) sel.value = cur;
  } catch (e) {
    toast(e.message);
  }
}

async function loadFlowPalette() {
  try {
    const data = await api("/api/flows/components");
    state.flow.components = data;
    const box = $("#flow-palette-list");
    if (!box) return;
    const bundles = data.bundles || {};
    box.innerHTML = Object.entries(bundles)
      .map(([name, comps]) => {
        const items = (comps || [])
          .map(
            (c) => `
          <div class="flow-comp" data-type="${escapeHtml(c.type || "agent")}"
               data-id="${escapeHtml(c.id || "")}"
               data-label="${escapeHtml(c.label || c.id || "")}"
               data-character="${escapeHtml(c.character_id || "")}"
               data-category="${escapeHtml(c.category || "harness")}"
               data-authority="${escapeHtml(c.authority || "")}"
               title="${escapeHtml(c.bundle || "")}">
            <span class="dot ${escapeHtml(c.category || "")}"></span>
            <div class="meta">
              <b>${escapeHtml(c.label || c.id)}</b>
              <span>${escapeHtml(c.type || "agent")}${c.character_id ? " · " + escapeHtml(c.character_id) : ""}</span>
            </div>
          </div>`
          )
          .join("");
        return `<div class="flow-bundle"><h4>${escapeHtml(name)} (${(comps || []).length})</h4>${items || "<div class='empty'>Trống</div>"}</div>`;
      })
      .join("");
    box.querySelectorAll(".flow-comp").forEach((el) => {
      el.addEventListener("click", () => addFlowComponentFromEl(el));
    });
  } catch (e) {
    toast(e.message);
  }
}

function addFlowComponentFromEl(el) {
  const nid = `n-${uuidShort()}`;
  const n = {
    id: nid,
    type: el.dataset.type || "agent",
    label: el.dataset.label || el.dataset.id || nid,
    character_id: el.dataset.character || "",
    category: el.dataset.category || "harness",
    authority: el.dataset.authority || "",
    x: 120 + (state.flow.nodes.length % 5) * 140,
    y: 80 + Math.floor(state.flow.nodes.length / 5) * 100,
  };
  state.flow.nodes.push(n);
  // auto-edge from last non-output node if exists
  const prev = state.flow.nodes[state.flow.nodes.length - 2];
  if (prev && prev.type !== "output" && n.type !== "input") {
    state.flow.edges.push({ from: prev.id, to: n.id });
  }
  renderFlowCanvas();
  toast(`+ ${n.label}`);
}

function uuidShort() {
  return Math.random().toString(36).slice(2, 9);
}

async function openFlow(id) {
  if (!id) return;
  try {
    const data = await api(`/api/flows/${encodeURIComponent(id)}`);
    state.flow.id = data.id || id;
    state.flow.name = data.name || id;
    state.flow.nodes = (data.nodes || []).map((n) => ({ ...n }));
    state.flow.edges = (data.edges || []).map((e) => ({ ...e }));
    state.flow.playground = data.playground || { default_prompt: "", phases: [] };
    if ($("#flow-name")) $("#flow-name").value = state.flow.name;
    if ($("#flow-canvas-title")) $("#flow-canvas-title").textContent = state.flow.name;
    if ($("#flow-prompt") && state.flow.playground.default_prompt) {
      $("#flow-prompt").value = state.flow.playground.default_prompt;
    }
    if ($("#flow-play-status")) $("#flow-play-status").textContent = "loaded";
    renderFlowCanvas();
  } catch (e) {
    toast(e.message);
  }
}

function renderFlowCanvas() {
  const container = $("#flow-canvas");
  if (!container) return;
  if (typeof vis === "undefined") {
    container.innerHTML = `<div class="empty">vis-network không tải được. Nodes: ${state.flow.nodes.length}
      <pre style="text-align:left;font-size:11px">${escapeHtml(JSON.stringify({ nodes: state.flow.nodes, edges: state.flow.edges }, null, 2).slice(0, 2000))}</pre>
    </div>`;
    return;
  }
  const nodes = new vis.DataSet(
    state.flow.nodes.map((n) => {
      const col = flowNodeColor(n.category || n.type);
      const w = weightForCategory(n.type === "hitl" ? "hitl" : n.category);
      const shape =
        n.type === "input" || n.type === "output"
          ? "box"
          : n.type === "hitl"
            ? "diamond"
            : n.type === "tool"
              ? "ellipse"
              : "box";
      return {
        id: n.id,
        label: `${n.label || n.id}\n(${n.type || "agent"})`,
        x: n.x,
        y: n.y,
        shape,
        value: 10 + w / 5,
        color: {
          background: col,
          border: w >= (state.settings?.weights?.riskThreshold || 70) ? "#dc2626" : col,
          highlight: { background: col, border: "#fff" },
        },
        font: { color: "#0f172a", size: 12, multi: true },
        borderWidth: w >= (state.settings?.weights?.riskThreshold || 70) ? 3 : 2,
        title: [n.id, n.character_id, n.authority, n.category, `weight=${w}`].filter(Boolean).join("\n"),
      };
    })
  );
  const edges = new vis.DataSet(
    state.flow.edges.map((e, i) => ({
      id: `e-${i}`,
      from: e.from,
      to: e.to,
      arrows: "to",
      color: { color: "rgba(100,116,139,0.75)" },
      smooth: { type: "cubicBezier", forceDirection: "horizontal", roundness: 0.4 },
    }))
  );
  if (state.flow.network) {
    try {
      state.flow.network.destroy();
    } catch (_) {}
  }
  state.flow.network = new vis.Network(
    container,
    { nodes, edges },
    {
      physics: false,
      interaction: { hover: true, dragNodes: true, multiselect: true },
      nodes: { margin: 10, widthConstraint: { maximum: 160 } },
      edges: { width: 1.5 },
      layout: { improvedLayout: true },
    }
  );
  state.flow.network.on("dragEnd", (p) => {
    if (!p.nodes?.length) return;
    p.nodes.forEach((id) => {
      const pos = state.flow.network.getPositions([id])[id];
      const n = state.flow.nodes.find((x) => x.id === id);
      if (n && pos) {
        n.x = pos.x;
        n.y = pos.y;
      }
    });
  });
  state.flow.network.on("doubleClick", (p) => {
    if (!p.nodes?.length) return;
    const id = p.nodes[0];
    const n = state.flow.nodes.find((x) => x.id === id);
    if (!n) return;
    const label = prompt("Đổi nhãn node:", n.label || id);
    if (label != null && label.trim()) {
      n.label = label.trim();
      renderFlowCanvas();
    }
  });
}

async function saveFlow() {
  const name = ($("#flow-name")?.value || state.flow.name || "Untitled").trim();
  const id = state.flow.id || `flow-${uuidShort()}`;
  try {
    const r = await api("/api/flows", {
      method: "POST",
      body: JSON.stringify({
        id,
        name,
        description: state.flow.playground?.default_prompt || "",
        nodes: state.flow.nodes,
        edges: state.flow.edges,
        playground: {
          ...(state.flow.playground || {}),
          default_prompt: $("#flow-prompt")?.value || "",
        },
        template: false,
      }),
    });
    state.flow.id = r.flow?.id || id;
    state.flow.name = name;
    if ($("#flow-canvas-title")) $("#flow-canvas-title").textContent = name;
    toast("Đã lưu flow");
    await loadFlowList();
    if ($("#flow-select")) $("#flow-select").value = state.flow.id;
  } catch (e) {
    toast(e.message);
  }
}

function newFlowBlank() {
  state.flow.id = null;
  state.flow.name = "Untitled flow";
  state.flow.nodes = [];
  state.flow.edges = [];
  state.flow.playground = { default_prompt: "", phases: [] };
  if ($("#flow-name")) $("#flow-name").value = state.flow.name;
  if ($("#flow-canvas-title")) $("#flow-canvas-title").textContent = state.flow.name;
  if ($("#flow-select")) $("#flow-select").value = "";
  if ($("#flow-play-log"))
    $("#flow-play-log").innerHTML = `<div class="empty">Flow trống — thêm component từ palette.</div>`;
  renderFlowCanvas();
}

async function runFlowPlayground() {
  if (!state.flow.id && !state.flow.nodes.length) {
    return toast("Chọn template hoặc thêm node trước");
  }
  // ensure saved so playground has id
  if (!state.flow.id) {
    await saveFlow();
  } else {
    // silent re-save current canvas
    try {
      await api("/api/flows", {
        method: "POST",
        body: JSON.stringify({
          id: state.flow.id,
          name: $("#flow-name")?.value || state.flow.name,
          nodes: state.flow.nodes,
          edges: state.flow.edges,
          playground: {
            ...(state.flow.playground || {}),
            default_prompt: $("#flow-prompt")?.value || "",
          },
        }),
      });
    } catch (_) {}
  }
  const status = $("#flow-play-status");
  if (status) status.textContent = "running…";
  try {
    const r = await api(`/api/flows/${encodeURIComponent(state.flow.id)}/playground`, {
      method: "POST",
      body: JSON.stringify({
        prompt: $("#flow-prompt")?.value || "",
        agent: $("#flow-host")?.value || "grok",
        dry_run: !!$("#flow-dry")?.checked,
      }),
    });
    if (status) status.textContent = r.dry_run ? "dry-run ok" : "emitted";
    const log = $("#flow-play-log");
    if (log) {
      log.innerHTML =
        `<div class="flow-step ok"><div class="s-head"><span>${escapeHtml(r.name || r.flow_id)}</span><span>${(r.steps || []).length} steps</span></div>
          <div class="s-msg">${escapeHtml(r.hint_vi || r.inspired_by || "")}</div></div>` +
        (r.steps || [])
          .map(
            (s) => `
          <div class="flow-step ${statusClass(s.status)} ${s.status === "blocked" ? "blocked" : "ok"}">
            <div class="s-head">
              <span>#${s.step} · ${escapeHtml(s.label || s.node_id)}</span>
              <span class="pill">${escapeHtml(s.type || "")} · ${escapeHtml(s.status || "")}</span>
            </div>
            <div class="s-msg">${escapeHtml(s.message || "")}${s.character_id ? " · <code>" + escapeHtml(s.character_id) + "</code>" : ""}</div>
          </div>`
          )
          .join("");
    }
    // highlight path on canvas
    if (state.flow.network && r.order?.length) {
      try {
        state.flow.network.selectNodes(r.order.filter((id) => state.flow.nodes.some((n) => n.id === id)));
      } catch (_) {}
    }
    toast(r.dry_run ? "Playground dry-run xong" : "Playground đã ghi Timeline");
  } catch (e) {
    if (status) status.textContent = "error";
    toast(e.message);
  }
}

async function spawnFromSelectedFlowNode() {
  const net = state.flow.network;
  if (!net) return toast("Chưa có canvas");
  const sel = net.getSelectedNodes();
  if (!sel.length) return toast("Chọn một agent node trên canvas");
  const n = state.flow.nodes.find((x) => x.id === sel[0]);
  if (!n || !n.character_id) return toast("Node này không có character_id");
  const agent = $("#flow-host")?.value || "claude";
  const folder =
    prompt("Folder project (shared room):", state.settings?.folderProject || "D:\\AI__TRUSTLAYER") ||
    "";
  if (!folder) return;
  try {
    const r = await api("/api/chat/sessions", {
      method: "POST",
      body: JSON.stringify({
        title: `${agent} · ${n.character_id}`,
        agent,
        character_id: n.character_id,
        folder,
        project: n.category === "od" ? "ui-design" : "agentwork",
      }),
    });
    state.chatId = r.session?.id;
    toast("Đã spawn chat session — mở desktop CLI cùng folder");
    switchTab("chat");
    await loadChatSessions();
    if (state.chatId && typeof openChat === "function") await openChat(state.chatId);
  } catch (e) {
    toast(e.message);
  }
}

// Open Design UI crew
state.designCharId = null;
state.designCrew = null;

async function loadDesignCrew() {
  try {
    const data = await api("/api/ui-design/crew");
    state.designCrew = data;
    const list = $("#design-crew-list");
    if (!list) return;
    const chars = data.characters || [];
    list.innerHTML = chars.length
      ? chars
          .map((c) => {
            const active = state.designCharId === c.id ? "active" : "";
            return `<div class="design-card ${active}" data-id="${escapeHtml(c.id)}">
              <div class="dn">${c.slot || ""}. ${escapeHtml(c.name_vi || c.name || c.id)}</div>
              <div class="dv">${escapeHtml(c.name || c.id)} · <span class="pill">${escapeHtml(c.authority || "")}</span></div>
              <div class="dw">${escapeHtml(c.when || "")}</div>
            </div>`;
          })
          .join("")
      : `<div class="empty">Chưa có registry UI crew</div>`;
    list.querySelectorAll(".design-card").forEach((el) =>
      el.addEventListener("click", () => selectDesignChar(el.dataset.id))
    );
    if (state.designCharId) selectDesignChar(state.designCharId);
    else if (chars[0]) selectDesignChar(chars[0].id);
  } catch (e) {
    toast(e.message);
  }
}

async function selectDesignChar(id) {
  state.designCharId = id;
  $$(".design-card").forEach((c) => c.classList.toggle("active", c.dataset.id === id));
  const meta = (state.designCrew?.characters || []).find((c) => c.id === id) || {};
  $("#design-title").textContent = meta.name_vi || meta.name || id;
  $("#design-auth").textContent = meta.authority || "";
  try {
    const full = await api(`/api/ui-design/character/${encodeURIComponent(id)}`);
    const how = state.designCrew?.howto_vi || "";
    const od = state.designCrew?.open_design_source || "";
    $("#design-detail").innerHTML = `
      <div class="howto-box" style="margin-bottom:10px">
        <h4>Cách dùng với agent desktop</h4>
        <p style="margin:0 0 6px;color:var(--muted)">${escapeHtml(how)}</p>
        <p style="margin:0;font-size:12px;color:var(--muted2)">Open Design: <code>${escapeHtml(od)}</code></p>
      </div>
      <div class="detail-section"><h3>Card agent</h3><pre>${escapeHtml(full.body || "")}</pre></div>
      <div class="detail-section"><h3>Khi nào gọi</h3><pre>${escapeHtml(meta.when || "")}</pre></div>
    `;
    // sync chat character select if present
    const sel = $("#chat-character");
    if (sel) {
      let opt = [...sel.options].find((o) => o.value === id);
      if (!opt) {
        opt = document.createElement("option");
        opt.value = id;
        opt.textContent = id;
        sel.appendChild(opt);
      }
      sel.value = id;
    }
  } catch (e) {
    toast(e.message);
  }
}

function renderHome() {
  const ov = state.overview || {};
  const live = (ov.sessions || []).filter((s) => s.source === "host_process");
  const fleet = $("#home-fleet");
  if (fleet) {
    if (!live.length) {
      fleet.innerHTML = `<div class="empty-state"><div class="es-icon">◈</div><div class="es-title">No host agents</div><div class="es-desc">Start Claude / Codex / Grok desktop</div></div>`;
    } else {
      fleet.innerHTML = live
        .map(
          (s) => `<div class="fleet-card">
          <div><b>${escapeHtml(s.agent)}</b><span>${s.process_count || 0} procs · ${s.rss_mb_total || 0} MB</span></div>
          <span class="pill running">${escapeHtml(s.status || "running")}</span>
        </div>`
        )
        .join("");
    }
  }
  const ht = $("#home-timeline");
  if (ht) {
    // more items + card scroll (was clipped at 8)
    const ev = (state.events || []).slice(0, 40);
    ht.innerHTML = ev.length
      ? ev
          .map((e) => {
            const st = statusClass(e.status);
            return `<article class="event status-${st}">
            <div class="rail"></div>
            <div>
              <div class="event-kind">${escapeHtml(e.kind || "event")} · ${escapeHtml(fmtTime(e.ts))}</div>
              <div class="event-title">${escapeHtml(e.title || "")}</div>
            </div>
          </article>`;
          })
          .join("")
      : `<div class="empty-state"><div class="es-icon">▤</div><div class="es-title">No events yet</div><div class="es-desc">Seed hub or emit steps</div></div>`;
  }
}

// ---- Libraries (per-system docs/images/prompts/skills) ----
state.libSystem = null;
state.libBucket = "documents";
state.libSystemsCache = [];

function pickBestBucket(counts) {
  const c = counts || {};
  const order = ["documents", "prompts", "skills", "images"];
  for (const b of order) {
    if ((c[b] || 0) > 0) return b;
  }
  return "documents";
}

function updateBucketCounts(sys) {
  const c = (sys && sys.counts) || {};
  $$(".b-count").forEach((el) => {
    const key = el.dataset.c;
    el.textContent = String(c[key] || 0);
  });
  $$(".bucket-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.bucket === state.libBucket);
  });
}

function libSystemTotal(s) {
  const c = (s && s.counts) || {};
  return (c.images || 0) + (c.documents || 0) + (c.prompts || 0) + (c.skills || 0);
}

function renderLibSystems(systems) {
  const box = $("#lib-systems");
  if (!box) return;
  if (!systems.length) {
    box.innerHTML = `<div class="empty-state soft">
      <div class="es-icon">⧉</div>
      <div class="es-title">Chưa có hệ thống</div>
      <div class="es-desc">Registry thư viện trống trên hub</div>
    </div>`;
    return;
  }
  // richest first so list never looks empty at the top
  const sorted = [...systems].sort((a, b) => libSystemTotal(b) - libSystemTotal(a));
  box.innerHTML = sorted
    .map((s) => {
      const c = s.counts || {};
      const total = libSystemTotal(s);
      const active = state.libSystem === s.id ? "active" : "";
      return `<div class="sys-card ${active}" data-id="${escapeHtml(s.id)}" role="button" tabindex="0">
        <div class="t">${escapeHtml(s.title || s.id)}</div>
        <div class="m">${total} mục · ${escapeHtml(s.kind || "system")}</div>
        <div class="counts">
          <span class="chip">📄 ${c.documents || 0}</span>
          <span class="chip">🖼 ${c.images || 0}</span>
          <span class="chip">✎ ${c.prompts || 0}</span>
          <span class="chip">⚙ ${c.skills || 0}</span>
        </div>
      </div>`;
    })
    .join("");
  box.querySelectorAll(".sys-card").forEach((el) => {
    const pick = () => {
      state.libSystem = el.dataset.id;
      const sys = state.libSystemsCache.find((x) => x.id === state.libSystem);
      state.libBucket = pickBestBucket(sys?.counts);
      updateBucketCounts(sys);
      box.querySelectorAll(".sys-card").forEach((c) => c.classList.toggle("active", c.dataset.id === state.libSystem));
      loadLibAssets();
    };
    el.addEventListener("click", pick);
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        pick();
      }
    });
  });
}

async function loadLibraries() {
  const box = $("#lib-systems");
  if (box && !box.querySelector(".sys-card")) {
    box.innerHTML = `<div class="empty-state soft">
      <div class="es-icon">⧉</div>
      <div class="es-title">Đang tải…</div>
      <div class="es-desc">Danh sách system library</div>
    </div>`;
  }
  try {
    const data = await api("/api/libraries");
    const systems = data.systems || [];
    state.libSystemsCache = systems;
    if (!state.libSystem && systems.length) {
      const best = [...systems].sort((a, b) => libSystemTotal(b) - libSystemTotal(a))[0];
      state.libSystem = best.id;
      state.libBucket = pickBestBucket(best.counts);
    } else if (state.libSystem && !systems.find((x) => x.id === state.libSystem) && systems[0]) {
      state.libSystem = systems[0].id;
      state.libBucket = pickBestBucket(systems[0].counts);
    }
    renderLibSystems(systems);
    const cur = systems.find((x) => x.id === state.libSystem) || systems[0];
    updateBucketCounts(cur);
    if (state.libSystem) loadLibAssets();
    else {
      const grid = $("#lib-grid");
      if (grid) {
        grid.innerHTML = `<div class="empty-state soft" style="grid-column:1/-1">
          <div class="es-icon">📂</div>
          <div class="es-title">Chưa có hệ thống</div>
          <div class="es-desc">Không có library nào trên hub</div>
        </div>`;
      }
    }
  } catch (e) {
    if (box) {
      box.innerHTML = `<div class="empty-state soft">
        <div class="es-icon">⚠</div>
        <div class="es-title">Không tải được</div>
        <div class="es-desc">${escapeHtml(e.message)}</div>
      </div>`;
    }
    toast(e.message, { force: true, warn: true });
  }
}

async function loadLibAssets() {
  if (!state.libSystem) return;
  const labels = { documents: "Documents", images: "Images", prompts: "Prompts", skills: "Skills" };
  if ($("#lib-head")) {
    $("#lib-head").textContent = `${state.libSystem} · ${labels[state.libBucket] || state.libBucket}`;
  }
  try {
    const data = await api(
      `/api/libraries/${encodeURIComponent(state.libSystem)}/assets?bucket=${encodeURIComponent(
        state.libBucket
      )}&limit=200`
    );
    if ($("#lib-count")) $("#lib-count").textContent = `${data.count || 0} mục`;
    const assets = data.assets || [];
    const grid = $("#lib-grid");
    const prev = $("#lib-preview");
    if (prev) {
      prev.innerHTML = `<div class="empty-state soft">
        <div class="es-icon">⧉</div>
        <div class="es-title">Chưa chọn mục</div>
        <div class="es-desc">Bấm một thẻ ở giữa để xem trước — không phải lỗi</div>
      </div>`;
    }
    if (!assets.length) {
      grid.innerHTML = `<div class="empty-state soft" style="grid-column:1/-1">
        <div class="es-icon">📂</div>
        <div class="es-title">Chưa có nội dung</div>
        <div class="es-desc">Bucket này trống — thử Documents / Skills, hoặc Upload / Index</div>
        <button type="button" class="btn primary sm" id="btn-lib-empty-upload">+ Upload file</button>
      </div>`;
      $("#btn-lib-empty-upload")?.addEventListener("click", () => $("#btn-lib-pick-files")?.click());
      return;
    }
    grid.innerHTML = assets
      .map((a) => {
        const thumb = a.thumb_url
          ? `<img src="${escapeHtml(a.thumb_url)}" alt="" loading="lazy" />`
          : a.is_image
          ? `<img src="${escapeHtml(a.file_url)}" alt="" loading="lazy" />`
          : `<div class="icon">${iconFor(a.bucket || state.libBucket, a.ext)}</div>`;
        return `<div class="lib-card" data-url="${escapeHtml(a.file_url || "")}" data-name="${escapeHtml(
          a.name
        )}" data-image="${a.is_image ? "1" : "0"}" data-rel="${escapeHtml(a.rel || "")}">
          <div class="thumb">${thumb}</div>
          <div class="cap">
            <div class="name" title="${escapeHtml(a.name)}">${escapeHtml(a.name)}</div>
            <div class="sub">${escapeHtml(a.ext || a.rel || "")} · ${a.size || 0} B</div>
          </div>
        </div>`;
      })
      .join("");
    grid.querySelectorAll(".lib-card").forEach((card) => {
      card.addEventListener("click", () => {
        const url = card.dataset.url;
        const name = card.dataset.name;
        const isImg = card.dataset.image === "1";
        const prevEl = $("#lib-preview");
        if (!prevEl) return;
        if (isImg) {
          prevEl.innerHTML = `<img src="${escapeHtml(url)}" alt="${escapeHtml(name)}" />
            <div class="crew-meta" style="padding:8px 0">${escapeHtml(name)} ·
            <a href="${escapeHtml(url)}" target="_blank" rel="noopener">Mở full</a></div>`;
        } else {
          prevEl.innerHTML = `<div class="empty-state soft"><div class="es-desc">Đang tải ${escapeHtml(name)}…</div></div>`;
          fetch(url)
            .then((r) => r.text())
            .then((t) => {
              const cut = t.length > 20000 ? t.slice(0, 20000) + "\n...(cắt bớt)" : t;
              prevEl.innerHTML = `<div class="detail-section"><h3>${escapeHtml(
                name
              )}</h3><pre>${escapeHtml(cut)}</pre></div>`;
            })
            .catch(() => {
              prevEl.innerHTML = `<div class="empty-state soft">
                <div class="es-title">${escapeHtml(name)}</div>
                <a class="btn primary sm" href="${escapeHtml(url)}" target="_blank" rel="noopener">Mở / tải</a>
              </div>`;
            });
        }
      });
    });
  } catch (e) {
    toast(e.message, { force: true, warn: true });
  }
}

function iconFor(bucket, ext) {
  if (bucket === "skills") return "⚙";
  if (bucket === "prompts") return "✎";
  if (bucket === "documents") return "📄";
  if (ext === ".pdf") return "PDF";
  return "📎";
}

// ---- Project rooms ----
state.projectId = null;

async function loadProjects() {
  try {
    const data = await api("/api/projects");
    const list = data.projects || [];
    const box = $("#proj-list");
    box.innerHTML = list.length
      ? list
          .map(
            (p) => `<div class="proj-card ${state.projectId === p.id ? "active" : ""}" data-id="${p.id}">
          <h4>${escapeHtml(p.title || p.id)}</h4>
          <div class="m">${escapeHtml(p.folder || "")}</div>
          <div class="m">${escapeHtml(p.id)}</div>
        </div>`
          )
          .join("")
      : `<div class="empty">Chưa có room — tạo với folder path</div>`;
    box.querySelectorAll(".proj-card").forEach((el) =>
      el.addEventListener("click", () => openProject(el.dataset.id))
    );
    if (state.projectId) openProject(state.projectId);
  } catch (e) {
    toast(e.message);
  }
}

async function openProject(pid) {
  state.projectId = pid;
  try {
    const data = await api(`/api/projects/${encodeURIComponent(pid)}`);
    const p = data.project || {};
    const m = p.meta || {};
    const c = p.counts || {};
    $("#proj-title-bar").textContent = `${m.title || pid} · ${m.folder || ""}`;
    const sessions = p.sessions || [];
    const roles = (p.roles && p.roles.assignments) || [];
    const errors = p.errors || [];
    const tasks = (p.tasks && p.tasks.tasks) || [];
    const journal = p.journal || [];
    $("#proj-detail").innerHTML = `
      <div class="kpi-row" style="padding:8px">
        <div class="kpi"><div class="label">Sessions</div><div class="value">${c.sessions || 0}</div></div>
        <div class="kpi"><div class="label">Roles</div><div class="value">${c.roles || 0}</div></div>
        <div class="kpi"><div class="label">Errors</div><div class="value">${c.errors || 0}</div></div>
        <div class="kpi"><div class="label">Tasks</div><div class="value">${c.tasks || 0}</div></div>
        <div class="kpi"><div class="label">Journal</div><div class="value">${c.journal || 0}</div></div>
      </div>
      <div class="proj-grid">
        <div class="detail-section"><h3>Bound sessions</h3><pre>${escapeHtml(
          sessions.map((s) => `${s.session_id} | ${s.agent} | ${s.character_id || "-"} | ${s.title || ""}`).join("\n") || "(none)"
        )}</pre></div>
        <div class="detail-section"><h3>Roles (x16)</h3><pre>${escapeHtml(
          roles.map((r) => `${r.session_id} -> ${r.character_id} (${r.agent})`).join("\n") || "(none)"
        )}</pre></div>
        <div class="detail-section"><h3>Open errors (shared)</h3><pre>${escapeHtml(
          errors
            .slice(0, 12)
            .map((e) => `[${e.severity}] ${e.ts} ${e.agent}: ${e.message}`)
            .join("\n") || "(none)"
        )}</pre></div>
        <div class="detail-section"><h3>Tasks</h3><pre>${escapeHtml(
          tasks.map((t) => `[${t.status}] ${t.title} @${t.assignee_character || "-"}`).join("\n") || "(none)"
        )}</pre></div>
        <div class="detail-section" style="grid-column:1/-1"><h3>Shared knowledge</h3><pre>${escapeHtml(
          (p.knowledge_md || "").slice(-6000)
        )}</pre></div>
        <div class="detail-section" style="grid-column:1/-1"><h3>Work log</h3><pre>${escapeHtml(
          (p.worklog_md || "").slice(-4000)
        )}</pre></div>
        <div class="detail-section" style="grid-column:1/-1"><h3>Recent journal</h3><pre>${escapeHtml(
          journal
            .slice(0, 8)
            .map((j) => `${j.ts} [${j.agent}] ${j.lesson}`)
            .join("\n") || "(none)"
        )}</pre></div>
        <div class="detail-section" style="grid-column:1/-1"><h3>Paths</h3><pre>${escapeHtml(
          `room: ${p.path}\nshared: ${p.shared_path}\nfolder: ${m.folder}`
        )}</pre></div>
      </div>`;
    $$(".proj-card").forEach((el) => el.classList.toggle("active", el.dataset.id === pid));
  } catch (e) {
    toast(e.message);
  }
}

async function ensureProjectFromFolder(folder) {
  const data = await api("/api/projects", {
    method: "POST",
    body: JSON.stringify({ folder, title: folder.split(/[/\\]/).filter(Boolean).pop() }),
  });
  return data.project.meta.id;
}

// ---- Multi-session chat ----
state.chatId = null;

async function loadChatSessions(opts = {}) {
  try {
    if (opts.sync) {
      try {
        const syn = await api("/api/chat/sync-desktop", { method: "POST" });
        const n =
          (syn.created || []).length + (syn.updated || []).length + (syn.linked || []).length;
        if (n) {
          toast(
            `CLI → Dashboard: +${(syn.created || []).length} mới · ${(syn.updated || []).length} cập nhật · ${(syn.linked || []).length} gắn`,
            { force: true, ms: 2800 }
          );
        }
      } catch (e) {
        toast("Sync CLI: " + e.message, { warn: true, force: true });
      }
    }
    const data = await api("/api/chat/sessions");
    const box = $("#chat-session-list");
    const sessions = data.sessions || [];
    const orphans = data.desktop_orphans || [];
    const need = !!data.need_sync;
    let html = "";
    if (need) {
      html += `<div class="chat-sync-banner">
        <span>${orphans.length} session Grok CLI chưa trên dashboard</span>
        <button type="button" class="btn sm primary" id="btn-chat-sync-inline">Đồng bộ</button>
      </div>`;
    }
    if (!sessions.length) {
      html += `<div class="empty">Chưa có chat — Sync CLI hoặc + New</div>`;
    } else {
      html += sessions
        .map((s) => {
          const cli = s.source === "desktop_cli" || !!s.desktop_session_id;
          const live = !!s.desktop_live || s.status === "running";
          const badge = cli
            ? `<span class="sess-badge ${live ? "live" : ""}">${live ? "CLI live" : "CLI"}</span>`
            : "";
          const roleF = friendlyRole(s.character_id || s.agent);
          const titleF = s.title && !String(s.title).startsWith("chat-") ? s.title : `Phiên · ${roleF}`;
          return `<div class="chat-sess ${state.chatId === s.id ? "active" : ""}" data-id="${escapeHtml(s.id)}">
          <div class="t"><span class="status-dot ${live ? "running" : "idle"}"></span>${escapeHtml(titleF)} ${badge}</div>
          <div class="m">${escapeHtml(roleF)} · ${s.message_count || 0} tin · ${fmtRelative(s.updated) || fmtTime(s.updated)}${
            s.folder ? "<br>" + escapeHtml(s.folder) : ""
          }</div>
        </div>`;
        })
        .join("");
    }
    box.innerHTML = html;
    box.querySelectorAll(".chat-sess").forEach((el) =>
      el.addEventListener("click", () => openChat(el.dataset.id))
    );
    $("#btn-chat-sync-inline")?.addEventListener("click", () => loadChatSessions({ sync: true }));
    if (state.chatId) openChat(state.chatId);
    if (need && !state._didDesktopSync) {
      state._didDesktopSync = true;
      await loadChatSessions({ sync: true });
    }
  } catch (e) {
    toast(e.message);
  }
}

// ---- Blueprint 05: Human-friendly chat (InfoCard, terminology) ----
const ROLE_LABELS = {
  "lead-orchestrator": "Điều phối viên chính",
  cartographer: "Người lập bản đồ",
  "code-reader": "Đọc mã nguồn",
  inspector: "Kiểm tra",
  "memory-curator": "Quản lý ký ức",
  "red-team-source-auditor": "Red · Kiểm tra mã",
  "red-team-authz-idor-auditor": "Red · AuthZ / IDOR",
  "red-team-file-upload-auditor": "Red · Upload",
  "red-team-web-dast-auditor": "Red · Web DAST",
  "blue-team-p0-remediator": "Blue · Sửa P0",
  "blue-team-auth-session-hardener": "Blue · Auth/Session",
  "blue-team-test-writer": "Blue · Viết test",
  "purple-team-finding-triage": "Purple · Phân loại",
  "purple-team-release-gate": "Purple · Cổng phát hành",
  "devil-advocate": "Phản biện",
  "risk-officer": "Rủi ro",
  "ui-orchestrator": "UI · Điều phối",
  "ui-brief-writer": "UI · Brief",
  "ui-web-prototype": "UI · Prototype",
  "ui-app-dashboard": "UI · Dashboard",
  "ui-visual-critic": "UI · Phê bình visual",
  "ui-a11y-auditor": "UI · A11y",
  "ui-frontend-handoff": "UI · Bàn giao FE",
  hub: "Hệ thống",
  system: "Hệ thống",
  grok: "Grok",
  claude: "Claude",
  codex: "Codex",
  human: "Bạn",
  user: "Bạn",
  assistant: "Agent",
};

function friendlyRole(id) {
  if (!id) return "Agent";
  return ROLE_LABELS[id] || id.replace(/-/g, " ");
}

function friendlyAuth(auth) {
  if (!auth) return "";
  const a = String(auth).toUpperCase();
  if (a.includes("HUMAN_APPROVAL")) return "Cần bạn phê duyệt";
  if (a.includes("READ_ONLY")) return "Chỉ đọc / tìm lỗi";
  if (a.includes("PATCH")) return "Được sửa code (sau duyệt)";
  if (a.includes("VERIFY")) return "Chỉ xác minh";
  if (a.includes("REPORT")) return "Chỉ báo cáo";
  return auth;
}

function fmtRelative(iso) {
  if (!iso) return "";
  try {
    const t = new Date(iso).getTime();
    const d = Date.now() - t;
    if (d < 60000) return "vừa xong";
    if (d < 3600000) return `${Math.floor(d / 60000)} phút trước`;
    if (d < 86400000) return `${Math.floor(d / 3600000)} giờ trước`;
    return fmtTime(iso);
  } catch {
    return fmtTime(iso);
  }
}

function getAgentAvatarInfo(role, agent, charId) {
  const c = String(charId || agent || role || "").toLowerCase();
  if (role === "user") return { label: "YOU", name: "Bạn", color: "#10b981", bg: "rgba(16, 185, 129, 0.2)" };
  if (role === "system") return { label: "SYS", name: "Hệ thống", color: "#64748b", bg: "rgba(100, 116, 139, 0.2)" };
  if (c.includes("grok")) return { label: "GK", name: "Grok (Lead)", color: "#a855f7", bg: "rgba(168, 85, 247, 0.2)" };
  if (c.includes("claude")) return { label: "CL", name: "Claude (Design)", color: "#f97316", bg: "rgba(249, 115, 22, 0.2)" };
  if (c.includes("codex")) return { label: "CX", name: "Codex (Dev)", color: "#06b6d4", bg: "rgba(6, 182, 212, 0.2)" };
  if (c.includes("red")) return { label: "RED", name: friendlyRole(c), color: "#ef4444", bg: "rgba(239, 68, 68, 0.2)" };
  if (c.includes("blue")) return { label: "BLU", name: friendlyRole(c), color: "#3b82f6", bg: "rgba(59, 130, 246, 0.2)" };
  if (c.includes("purple")) return { label: "PRP", name: friendlyRole(c), color: "#c084fc", bg: "rgba(192, 132, 252, 0.2)" };
  return { label: "AG", name: friendlyRole(c), color: "#6366f1", bg: "rgba(99, 102, 241, 0.2)" };
}

function lightMarkdown(text) {
  if (!text) return "";
  let raw = String(text).trim();

  // If entire text is raw JSON (starts with { or [), extract readable content only
  let parsedJson = null;
  if ((raw.startsWith("{") && raw.endsWith("}")) || (raw.startsWith("[") && raw.endsWith("]"))) {
    try {
      parsedJson = JSON.parse(raw);
    } catch (_) {}
  }

  if (parsedJson) {
    if (Array.isArray(parsedJson)) {
      const isRoleList = parsedJson.some(x => x && (x.character_id || x.role || x.agent));
      if (isRoleList) {
        const rolesList = parsedJson.map(x => `• **${friendlyRole(x.character_id || x.agent || x.id)}**: ${x.note || "Đã sẵn sàng"}`).join("\n");
        return `<div class="md-alert md-alert-note"><div class="md-alert-title">📋 Đã kết nối đội ngũ Agent</div><div class="md-alert-body">${lightMarkdown(rolesList)}</div></div>`;
      }
    } else if (typeof parsedJson === "object") {
      const readableText = parsedJson.content || parsedJson.text || parsedJson.message || parsedJson.summary || parsedJson.answer || parsedJson.lesson;
      if (readableText && typeof readableText === "string") {
        return lightMarkdown(readableText);
      } else {
        return `<div class="md-alert md-alert-note"><div class="md-alert-title">📌 Hệ thống</div><div class="md-alert-body">Đã đồng bộ thông tin phiên làm việc.</div></div>`;
      }
    }
  }

  let s = escapeHtml(raw);

  // Fenced Code Blocks ```lang ... ```
  s = s.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, (match, lang, code) => {
    const rawCode = code.replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>');
    return `<div class="code-block-wrap">
      <div class="code-block-header">
        <span class="code-lang">${lang || "code"}</span>
        <button type="button" class="code-copy-btn" onclick="navigator.clipboard?.writeText(this.getAttribute('data-code')).then(()=>toast('Đã sao chép mã!',{force:true,ms:1200}))" data-code="${escapeHtml(rawCode)}">Sao chép</button>
      </div>
      <pre class="md-code"><code>${code}</code></pre>
    </div>`;
  });

  // Inline code `code`
  s = s.replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>');

  // Bold & Italic
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/\*([^*]+)\*/g, '<em>$1</em>');

  // Headers
  s = s.replace(/^### (.+)$/gm, '<h3 class="md-h3" style="margin:8px 0 4px;font-size:14px;">$1</h3>');
  s = s.replace(/^## (.+)$/gm, '<h2 class="md-h2" style="margin:10px 0 6px;font-size:15px;color:var(--primary);">$1</h2>');
  s = s.replace(/^# (.+)$/gm, '<h1 class="md-h1" style="margin:12px 0 8px;font-size:16px;">$1</h1>');

  // GitHub Alerts
  s = s.replace(/^&gt;\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*(.+)$/gm, (m, type, text) => {
    const t = type.toLowerCase();
    return `<div class="md-alert md-alert-${t}"><div class="md-alert-title">${type}</div><div class="md-alert-body">${text}</div></div>`;
  });
  s = s.replace(/^&gt;\s*(.+)$/gm, '<blockquote class="md-quote" style="border-left:3px solid var(--border);padding-left:8px;margin:4px 0;color:var(--muted);">$1</blockquote>');

  // Lists
  s = s.replace(/^\s*[-*+]\s+(.+)$/gm, '<li class="md-li" style="margin-left:16px;">$1</li>');

  // Newlines
  s = s.replace(/\n/g, '<br>');

  return s;
}

function tryParseJsonBlock(content) {
  const t = (content || "").trim();
  if (t.startsWith("{") && t.endsWith("}")) {
    try {
      return JSON.parse(t);
    } catch (_) {}
  }
  const idx = t.lastIndexOf("\n{");
  if (idx >= 0) {
    try {
      return JSON.parse(t.slice(idx + 1));
    } catch (_) {}
  }
  if (t.includes("SHARED PROJECT ROOM") || t.includes("project_id=") || t.includes('"roles"')) {
    const j = t.indexOf("{");
    if (j >= 0) {
      try {
        return JSON.parse(t.slice(j));
      } catch (_) {}
    }
  }
  return null;
}

function renderInfoCard(title, rows) {
  const rowsHtml = rows
    .map(
      (r) =>
        `<div class="info-row"><span class="info-label">${escapeHtml(r.label)}</span><span class="info-val">${escapeHtml(
          r.value
        )}</span></div>`
    )
    .join("");
  return `<div class="info-card" style="padding:10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-elev);">
    <div class="info-title" style="font-weight:700;margin-bottom:6px;color:var(--primary);">${escapeHtml(title)}</div>
    ${rowsHtml}
  </div>`;
}

function renderChatMessage(m, sess) {
  const role = m.role || "assistant";
  const meta = m.meta || {};
  const content = m.content || "";
  const agent = m.agent || "";
  const charId = m.character_id || sess?.character_id || agent;
  const av = getAgentAvatarInfo(role, agent, charId);

  // 1) Slash / hub tool call
  if (meta.slash || meta.command || content.startsWith("**Hub command**")) {
    const cmd = meta.command || (content.match(/`(\/[^`]+)`/) || [])[1] || "/cmd";
    const ok = meta.grok_error ? false : true;
    return `<div class="bubble system">
      <div class="tool-call-card static">
        <div class="tc-head">
          <span class="status-dot ${ok ? "running" : "error"}"></span>
          <span>Đã thực thi lệnh <code>${escapeHtml(cmd)}</code></span>
          <span class="tc-status ${ok ? "tc-ok" : "st-error"}">${ok ? "Hoàn thành" : "Cảnh báo"}</span>
          <span class="tc-time">${fmtRelative(m.ts)}</span>
        </div>
        <details style="margin-top:6px;">
          <summary style="cursor:pointer;font-size:11px;color:var(--muted2);">Xem chi tiết kết quả</summary>
          <div class="tc-body" style="margin-top:6px;">${lightMarkdown(content)}</div>
        </details>
      </div>
    </div>`;
  }

  // 2) System / project bind → Clean info card
  const jsonObj = tryParseJsonBlock(content);
  if (
    role === "system" ||
    meta.type === "project_sync_bundle" ||
    meta.type === "full_system_activate" ||
    content.includes("SHARED PROJECT ROOM") ||
    content.includes("FULL HUB MODE")
  ) {
    const rows = [];
    if (sess?.character_id || charId)
      rows.push({
        label: "Vai trò hiện tại",
        value: `${friendlyRole(sess?.character_id || charId)}${sess?.agent ? ` (${sess.agent})` : ""}`,
      });
    if (sess?.folder || jsonObj?.paths?.folder)
      rows.push({ label: "Thư mục làm việc", value: sess?.folder || jsonObj?.paths?.folder || "—" });
    if (sess?.project_id || jsonObj?.project_id)
      rows.push({ label: "Phòng dự án", value: sess?.project_id || jsonObj?.project_id });
    if (sess?.mode === "full_system" || content.includes("FULL HUB"))
      rows.push({ label: "Chế độ", value: "Đã kết nối toàn bộ hệ thống Multi-Agent" });
    else rows.push({ label: "Trạng thái", value: "Phiên làm việc sẵn sàng" });
    
    const title = content.includes("FULL HUB")
      ? "🚀 Đã kích hoạt Chế Độ Toàn Hệ Thống"
      : "📌 Đã kết nối Không Gian Làm Việc";
    
    return `<div class="bubble system" style="width:100%;">
      ${renderInfoCard(title, rows, jsonObj || (content.includes("{") ? content : null))}
    </div>`;
  }

  // 3) Normal user / assistant chat message with full formatting & avatar
  const body = lightMarkdown(content);
  return `<div class="bubble ${escapeHtml(role)}">
    <div class="who">
      <span class="who-avatar" style="background:${av.bg};color:${av.color};border:1px solid ${av.color};">${escapeHtml(av.label)}</span>
      <span class="who-name" style="color:${av.color};">${escapeHtml(av.name)}</span>
      <span class="who-time">${fmtRelative(m.ts) || fmtTime(m.ts)}</span>
    </div>
    <div class="bubble-body">${body}</div>
  </div>`;
}

function renderMaRoster(sess) {
  const box = $("#ma-roster");
  if (!box) return;
  const chars = (state.overview?.characters || []).slice(0, 16);
  const cur = sess?.character_id || $("#chat-character")?.value || "lead-orchestrator";
  if (!chars.length) {
    box.innerHTML = `<span class="ma-hint">Đang tải đội agent…</span>`;
    return;
  }
  box.innerHTML = chars
    .map((c) => {
      const sk = agentStatusKind(c, c.last_event);
      const active = c.id === cur ? "active" : "";
      return `<button type="button" class="ma-chip ${active}" data-id="${escapeHtml(c.id)}" title="${escapeHtml(c.authority || "")}">
        <span class="status-dot ${sk}"></span>${escapeHtml(friendlyRole(c.id))}
      </button>`;
    })
    .join("");
  box.querySelectorAll(".ma-chip").forEach((el) => {
    el.addEventListener("click", () => {
      const id = el.dataset.id;
      if ($("#chat-character")) $("#chat-character").value = id;
      state.selectedCharId = id;
      box.querySelectorAll(".ma-chip").forEach((x) => x.classList.toggle("active", x.dataset.id === id));
      toast(`Đang nói với: ${friendlyRole(id)}`, { force: true, ms: 1500 });
    });
  });
}

async function openChat(sid) {
  state.chatId = sid;
  try {
    const data = await api(`/api/chat/sessions/${encodeURIComponent(sid)}`);
    const s = data.session || {};
    const roleLabel = friendlyRole(s.character_id || s.agent);
    $("#chat-title").textContent = s.title
      ? s.title
      : `Đang trò chuyện với ${roleLabel}`;
    const mode = s.mode === "full_system" ? " · Toàn hệ thống" : "";
    $("#chat-meta").textContent = `${roleLabel}${s.agent ? " · " + s.agent : ""}${
      s.folder ? " · " + s.folder : ""
    }${mode}`;
    if (s.project_id) state.projectId = s.project_id;
    if (s.folder && $("#chat-folder")) $("#chat-folder").value = s.folder;
    if (s.character_id && $("#chat-character")) $("#chat-character").value = s.character_id;
    const fullBtn = $("#btn-chat-fullhub");
    if (fullBtn) {
      fullBtn.textContent = s.mode === "full_system" ? "✓ Toàn hệ thống" : "Mở toàn bộ hệ thống";
      fullBtn.classList.toggle("primary", s.mode !== "full_system");
    }
    renderMaRoster(s);
    const box = $("#chat-messages");
    const msgs = data.messages || [];
    box.innerHTML = msgs.length
      ? msgs.map((m) => renderChatMessage(m, s)).join("")
      : `<div class="empty-state">
          <div class="es-icon">💬</div>
          <div class="es-title">Chưa có hoạt động nào</div>
          <div class="es-desc">Hãy bắt đầu bằng cách hỏi agent hoặc gõ /help</div>
          <button type="button" class="btn primary sm" id="btn-empty-fullhub">Mở toàn bộ hệ thống</button>
        </div>`;
    $("#btn-empty-fullhub")?.addEventListener("click", () => $("#btn-chat-fullhub")?.click());
    // copy buttons in info cards
    box.querySelectorAll(".info-copy").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ta = document.getElementById(btn.dataset.copy);
        if (ta) {
          navigator.clipboard?.writeText(ta.value).then(
            () => toast("Đã copy", { force: true, ms: 1200 }),
            () => toast("Không copy được", { warn: true })
          );
        }
      });
    });
    box.scrollTop = box.scrollHeight;
    $$(".chat-sess").forEach((el) => el.classList.toggle("active", el.dataset.id === sid));
  } catch (e) {
    toast(e.message);
  }
}

async function sendChat() {
  if (!state.chatId) {
    toast("Create a session first");
    return;
  }
  const content = $("#chat-input").value.trim();
  if (!content) return;
  const role = $("#chat-role")?.value || "user";
  const agent = $("#chat-agent")?.value || "grok";
  const autoReply = role === "user" && ($("#chat-auto-reply")?.checked !== false);
  const btn = $("#btn-chat-send");
  const input = $("#chat-input");
  try {
    if (btn) {
      btn.disabled = true;
      btn.textContent = autoReply ? "Đang hỏi agent…" : "Gửi…";
    }
    if (input) input.disabled = true;
    // optimistic: show typing placeholder in log area
    const box = $("#chat-messages");
    if (box && autoReply) {
      const tip = document.createElement("div");
      tip.id = "chat-typing";
      tip.className = "bubble assistant typing";
      tip.innerHTML = `<div class="who"><span class="who-name">Agent đang soạn trả lời…</span></div><div class="bubble-body">Vui lòng chờ (có thể 30–180 giây)</div>`;
      box.appendChild(tip);
      box.scrollTop = box.scrollHeight;
    }
    const r = await api(`/api/chat/sessions/${encodeURIComponent(state.chatId)}/messages`, {
      method: "POST",
      body: JSON.stringify({
        role,
        content,
        agent,
        log_obs: role === "assistant" || autoReply,
        model: "",
        auto_reply: autoReply,
        reply_timeout_sec: 180,
      }),
    });
    $("#chat-input").value = "";
    // force role back to user for next human turn
    if ($("#chat-role") && role === "user") $("#chat-role").value = "user";
    await openChat(state.chatId);
    await loadChatSessions();
    if (autoReply) {
      if (r.reply) toast("Agent đã trả lời", { force: true, ms: 2000 });
      else if (r.reply_meta?.grok_error) toast("Grok lỗi: " + r.reply_meta.grok_error, { force: true, warn: true });
    }
  } catch (e) {
    toast(e.message, { force: true, warn: true });
    $("#chat-typing")?.remove();
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Send";
    }
    if (input) input.disabled = false;
  }
}

// ---- Observability ----
async function loadObs() {
  try {
    const st = await api("/api/observability/status");
    $("#obs-status").innerHTML = `
      <div class="kpi-row" style="padding:8px">
        <div class="kpi"><div class="label">Mode</div><div class="value">${escapeHtml(st.mode)}</div></div>
        <div class="kpi"><div class="label">Local events</div><div class="value">${st.local_events}</div></div>
        <div class="kpi"><div class="label">Remote</div><div class="value">${st.remote_reachable === true ? "UP" : st.remote_reachable === false ? "DOWN" : "n/a"}</div></div>
        <div class="kpi"><div class="label">Keys</div><div class="value">${st.public_key_set && st.secret_key_set ? "set" : "missing"}</div></div>
      </div>
      <div class="detail-section"><h3>Config</h3><pre>${escapeHtml(JSON.stringify(st, null, 2))}</pre></div>
      <p class="crew-meta" style="padding:8px">Docker Langfuse UI: <a class="bookmark" style="display:inline" href="http://127.0.0.1:3000/" target="_blank">http://127.0.0.1:3000/</a>
      · Start: <code>E:\\scripts\\start-langfuse.ps1</code> (needs Docker Desktop)</p>`;
    const tr = await api("/api/observability/traces?limit=80");
    const rows = tr.traces || [];
    $("#obs-traces").innerHTML = rows.length
      ? `<table class="data"><thead><tr><th>Time</th><th>Type</th><th>Agent</th><th>Model</th><th>In/Out</th><th>Sink</th></tr></thead>
        <tbody>${rows
          .map(
            (r) => `<tr>
          <td>${escapeHtml(fmtTime(r.ts))}</td>
          <td>${escapeHtml(r.type || r.name || "")}</td>
          <td>${escapeHtml(r.agent || "")}</td>
          <td>${escapeHtml(r.model || "—")}</td>
          <td class="num">${r.tokens_in || 0}/${r.tokens_out || 0}</td>
          <td>${escapeHtml(r.sink || "")}</td>
        </tr>`
          )
          .join("")}</tbody></table>`
      : `<div class="empty">No local traces yet — use Record or Tokens tab</div>`;
  } catch (e) {
    toast(e.message);
  }
}

function renderKpis(ov, health) {
  $("#kpi-crew").textContent = ov.crew_size ?? "—";
  $("#kpi-events").textContent = ov.event_count ?? "—";
  $("#kpi-sess").textContent = (ov.sessions || []).length;
  const tok = ov.tokens || {};
  $("#kpi-tok").textContent = tok.total_tokens != null ? tok.total_tokens.toLocaleString() : "—";
  if ($("#kpi-cost")) $("#kpi-cost").textContent = tok.total_cost_usd != null ? tok.total_cost_usd.toFixed(4) : "—";
  $("#kpi-free").textContent = health.free_gb != null ? `${health.free_gb} GB` : "—";
  const free = Number(health.free_gb);
  const fill = $("#kpi-disk-fill");
  if (fill && !Number.isNaN(free)) {
    // assume ~55GB volume — show free proportion inverted as used bar width
    const usedPct = Math.min(95, Math.max(5, 100 - (free / 55) * 100));
    fill.style.width = `${usedPct}%`;
    fill.style.background = free < 5 ? "var(--state-error)" : free < 15 ? "var(--state-hitl)" : "var(--primary)";
  }
  const live = (ov.sessions || []).filter((s) => s.source === "host_process" || s.status === "running");
  const runN = live.length || (ov.processes || []).filter((p) => /claude|grok|codex/i.test(p.kind || p.name || "")).length;
  if ($("#kpi-live")) $("#kpi-live").textContent = String(runN);
  // rail badges
  const ba = $("#badge-agents");
  if (ba) {
    ba.hidden = runN === 0;
    ba.textContent = String(runN);
  }
  const errN = (state.events || []).filter((e) => ["error", "blocked"].includes((e.status || "").toLowerCase())).length;
  const bc = $("#badge-chat");
  if (bc) {
    const mc = (ov.sessions || []).filter((s) => s.source !== "host_process").length;
    bc.hidden = mc === 0;
    bc.textContent = String(mc);
    bc.classList.toggle("err", errN > 0);
  }
  $("#sum-line").innerHTML = `
    <span><strong>Workspace</strong> :8080</span>
    <span><strong>Hub</strong> E:\\</span>
    <span class="pill ${ov.compliance_present ? "ok" : "error"}">${ov.compliance_present ? "COMPLIANT" : "NO COMPLIANCE"}</span>
    <span class="pill running">live ${runN}</span>
    <span>DESIGN 1.1 · Ops Density + Calm Clarity</span>
  `;
  if (state.tab === "home") renderHome();
}

function renderCrew(chars) {
  const box = $("#crew-list");
  if (!box) return;
  if (!chars?.length) {
    box.innerHTML = `<div class="empty-state"><div class="es-icon">◈</div><div class="es-title">No crew</div><div class="es-desc">Registry x16 missing</div></div>`;
    return;
  }
  const q = (state.agentSearch || "").toLowerCase();
  const filt = state.agentFilterKind || "all";
  let list = chars.slice().sort((a, b) => (a.slot || 0) - (b.slot || 0));
  list = list.filter((c) => {
    const sk = agentStatusKind(c, c.last_event);
    if (filt === "running" && sk !== "running") return false;
    if (filt === "hitl" && sk !== "hitl") return false;
    if (filt === "error" && sk !== "error") return false;
    if (filt === "idle" && sk !== "idle" && sk !== "ready") return false;
    if (q) {
      const blob = `${c.id} ${c.name || ""} ${c.authority || ""} ${c.team || ""}`.toLowerCase();
      if (!blob.includes(q)) return false;
    }
    return true;
  });
  if (!list.length) {
    box.innerHTML = `<div class="empty-state"><div class="es-icon">⌕</div><div class="es-title">No match</div><div class="es-desc">Đổi filter hoặc search</div></div>`;
    return;
  }
  box.innerHTML = list
    .map((c) => {
      const active = state.selectedCharId === c.id ? "active" : "";
      const last = c.last_event;
      const sk = agentStatusKind(c, last);
      return `<div class="crew-row ${active}" data-id="${escapeHtml(c.id)}" data-status="${sk}">
        <span class="status-dot ${sk}" title="${sk}"></span>
        <div style="flex:1;min-width:0">
          <div class="cn">${String(c.slot || "").padStart(2, "0")} · ${escapeHtml(c.name || c.id)}</div>
          <div class="cm">${last ? `${escapeHtml(last.kind || "")} · ${fmtTime(last.ts)}` : "no activity"}</div>
        </div>
        <span class="cauth" title="${escapeHtml(c.authority || "")}">${escapeHtml((c.authority || "").replace(/_REQUIRED|_ONLY/g, "").slice(0, 12))}</span>
      </div>`;
    })
    .join("");
  box.querySelectorAll(".crew-row").forEach((el) =>
    el.addEventListener("click", () => selectCharacter(el.dataset.id))
  );
}

function renderTimeline(events) {
  const box = $("#timeline");
  let list = events || [];
  if (state.kindFilter) list = list.filter((e) => e.kind === state.kindFilter);
  if (state.agentFilter)
    list = list.filter((e) => e.agent === state.agentFilter || e.character_id === state.agentFilter);
  if (!list.length) {
    box.innerHTML = `<div class="empty-state">
      <div class="es-icon">▤</div>
      <div class="es-title">No events</div>
      <div class="es-desc">Seed hub or emit steps to populate timeline</div>
      <button type="button" class="btn primary sm" id="btn-empty-seed">Seed hub</button>
    </div>`;
    $("#btn-empty-seed")?.addEventListener("click", () => $("#btn-seed")?.click());
    return;
  }
  box.innerHTML = list
    .map((e) => {
      const st = statusClass(e.status);
      const active = state.selectedEventId === e.id ? "active" : "";
      const who = e.character_id || e.agent || "—";
      const body = (e.body || "").slice(0, 260);
      return `<article class="event status-${st} ${active}" data-id="${e.id}">
        <div class="rail"></div>
        <div>
          <div class="event-top">
            <span class="event-kind">${escapeHtml(e.kind || "event")}</span>
            <span class="pill ${st}">${escapeHtml(st)}</span>
            <span class="event-sub">${escapeHtml(fmtTime(e.ts))}</span>
          </div>
          <div class="event-title">${escapeHtml(e.title || "(no title)")}</div>
          <div class="event-sub">${escapeHtml(who)}${e.authority ? " · " + escapeHtml(e.authority) : ""}</div>
          ${body ? `<div class="event-body">${escapeHtml(body)}</div>` : ""}
        </div>
      </article>`;
    })
    .join("");
  box.querySelectorAll(".event").forEach((el) =>
    el.addEventListener("click", () => selectEvent(el.dataset.id))
  );
}

function fillFilters(events, chars) {
  const kinds = [...new Set(events.map((e) => e.kind).filter(Boolean))].sort();
  const agents = [
    ...new Set([
      ...events.map((e) => e.agent),
      ...events.map((e) => e.character_id),
      ...(chars || []).map((c) => c.id),
    ].filter(Boolean)),
  ].sort();
  const kindSel = $("#filter-kind");
  const agentSel = $("#filter-agent");
  const kCur = kindSel.value, aCur = agentSel.value;
  kindSel.innerHTML = `<option value="">All kinds</option>` + kinds.map((k) => `<option value="${escapeHtml(k)}">${escapeHtml(k)}</option>`).join("");
  agentSel.innerHTML = `<option value="">All agents</option>` + agents.map((a) => `<option value="${escapeHtml(a)}">${escapeHtml(a)}</option>`).join("");
  kindSel.value = kCur; agentSel.value = aCur;
}

async function selectCharacter(id) {
  state.selectedCharId = id;
  state.agentFilter = id;
  $("#filter-agent").value = id;
  renderCrew(state.overview?.characters || []);
  renderTimeline(state.events);
  try {
    const data = await api(`/api/character/${encodeURIComponent(id)}`);
    showDetail(data.meta?.name || id, [
      { h: "Meta", pre: JSON.stringify(data.meta, null, 2) },
      { h: "Character card", pre: data.body || "" },
    ]);
  } catch (e) { toast(e.message); }
}

function selectEvent(id) {
  state.selectedEventId = id;
  renderTimeline(state.events);
  const e = state.events.find((x) => x.id === id);
  if (e) showDetail(e.title, [{ h: "Event", pre: JSON.stringify(e, null, 2) }]);
}

function showDetail(title, sections) {
  const el = $("#detail");
  if (!el) return;
  el.innerHTML = `
    <div class="detail-section"><h3 style="margin:0 0 8px;font-size:14px">${escapeHtml(title)}</h3></div>
    ${sections
      .map(
        (s) => `
      <div class="detail-section"><h3>${escapeHtml(s.h)}</h3><pre style="font-size:11px;max-height:40vh;overflow:auto">${escapeHtml(s.pre)}</pre></div>
    `
      )
      .join("")}`;
}

function renderSessions() {
  const ov = state.overview || {};
  const tbody = $("#tbl-procs tbody");
  if (!tbody) return;
  const procs = ov.processes || [];
  if ($("#proc-count")) $("#proc-count").textContent = String(procs.length);
  tbody.innerHTML = procs.length
    ? procs.map((p) => {
        const st = (p.status || "running").toLowerCase();
        const sk = st.includes("error") ? "error" : st.includes("run") ? "running" : "ready";
        return `<tr>
        <td><span class="status-dot ${sk}"></span></td>
        <td><span class="pill">${escapeHtml(p.kind)}</span></td>
        <td class="num">${p.pid}</td>
        <td>${escapeHtml(p.name)}</td>
        <td class="num">${p.rss_mb ?? "—"}</td>
        <td><span class="status-cell st-${sk}"><span class="status-dot ${sk}"></span>${escapeHtml(p.status || "run")}</span></td>
      </tr>`;
      }).join("")
    : `<tr><td colspan="6"><div class="empty-state"><div class="es-title">No host processes</div><div class="es-desc">Start Claude / Codex / Grok desktop</div></div></td></tr>`;

  const box = $("#sess-list");
  if (!box) return;
  const sess = ov.sessions || [];
  box.innerHTML = sess.length
    ? sess.map((s) => `<div class="sess-card">
        <h4>${escapeHtml(s.title || s.id)} <span class="pill ${statusClass(s.status)}">${escapeHtml(s.status || "")}</span></h4>
        <div class="meta">${escapeHtml(s.agent || "")} · ${escapeHtml(s.source || "registered")} · RSS ${s.rss_mb_total ?? "—"} MB</div>
        <div class="meta">${escapeHtml(s.id)} · pids: ${(s.pids || []).slice(0, 8).join(", ")}</div>
      </div>`).join("")
    : `<div class="empty-state"><div class="es-icon">◎</div><div class="es-title">No sessions</div><div class="es-desc">Register or Sync CLI</div></div>`;
}

async function loadTokens() {
  try {
    const data = await api("/api/tokens?limit=100");
    const s = data.summary || {};
    const by = s.by_agent || {};
    $("#tok-summary").innerHTML = `
      <div class="kpi-row" style="padding:8px">
        <div class="kpi"><div class="label">Total in</div><div class="value">${(s.total_tokens_in || 0).toLocaleString()}</div></div>
        <div class="kpi"><div class="label">Total out</div><div class="value">${(s.total_tokens_out || 0).toLocaleString()}</div></div>
        <div class="kpi"><div class="label">Cost</div><div class="value">$${(s.total_cost_usd || 0).toFixed(4)}</div></div>
        <div class="kpi"><div class="label">Entries</div><div class="value">${s.entries || 0}</div></div>
      </div>
      <table class="data"><thead><tr><th>Agent</th><th>Calls</th><th>In</th><th>Out</th><th>$</th></tr></thead>
      <tbody>${Object.entries(by).map(([a, v]) => `<tr>
        <td>${escapeHtml(a)}</td><td class="num">${v.calls}</td>
        <td class="num">${Math.round(v.tokens_in).toLocaleString()}</td>
        <td class="num">${Math.round(v.tokens_out).toLocaleString()}</td>
        <td class="num">${Number(v.cost_usd).toFixed(4)}</td>
      </tr>`).join("") || `<tr><td colspan="5" class="empty">No token rows yet — add below or POST /api/tokens</td></tr>`}
      </tbody></table>`;
    const tb = $("#tbl-tokens tbody");
    tb.innerHTML = (data.recent || []).map((r) => `<tr>
      <td>${escapeHtml(fmtTime(r.ts))}</td>
      <td>${escapeHtml(r.agent)}</td>
      <td>${escapeHtml(r.model || "—")}</td>
      <td class="num">${r.tokens_in}</td>
      <td class="num">${r.tokens_out}</td>
      <td class="num">${Number(r.cost_usd || 0).toFixed(4)}</td>
    </tr>`).join("") || `<tr><td colspan="6" class="empty">Empty ledger</td></tr>`;
  } catch (e) { toast(e.message); }
}

async function loadGraph() {
  try {
    const data = await api("/api/graph");
    const container = $("#graph-network");
    if (typeof vis === "undefined") {
      container.innerHTML = `<div class="empty">vis-network CDN blocked offline. Timeline/Sessions still work. Nodes: ${data.nodes.length}</div>`;
      return;
    }
    const groupColors = {
      hub: "#3d8bfd",
      team: "#e5c07b",
      recon: "#56b6c2",
      red: "#f07178",
      blue: "#61afef",
      purple: "#c678dd",
      governance: "#f0b429",
      harness: "#3d8bfd",
      agent: "#61afef",
      session: "#3dd68c",
      event: "#abb2bf",
      phase: "#c678dd",
    };
    const nodes = new vis.DataSet(
      data.nodes.map((n) => ({
        id: n.id,
        label: n.label,
        value: n.size || 10,
        group: n.group,
        color: groupColors[n.group] || "#7aa2f7",
        font: { color: "#e6ebf2", size: 11 },
        title: `${n.id}\n${n.group || ""}\n${n.authority || n.status || n.kind || ""}`,
      }))
    );
    const edges = new vis.DataSet(
      data.edges.map((e, i) => ({
        id: i,
        from: e.from,
        to: e.to,
        label: e.label || "",
        font: { color: "#8b97a8", size: 9, align: "middle" },
        color: { color: "#3a4660" },
        arrows: "to",
      }))
    );
    if (state.graphNetwork) state.graphNetwork.destroy();
    state.graphNetwork = new vis.Network(
      container,
      { nodes, edges },
      {
        physics: { stabilization: true, barnesHut: { gravitationalConstant: -8000, springLength: 120 } },
        interaction: { hover: true, tooltipDelay: 80 },
        edges: { smooth: { type: "continuous" } },
      }
    );
    state.graphNetwork.on("selectNode", (p) => {
      const id = p.nodes[0];
      if (id && (state.overview?.characters || []).some((c) => c.id === id)) selectCharacter(id);
    });
  } catch (e) { toast(e.message); }
}

async function loadWorkspace() {
  $("#ws-path").value = state.wsPath;
  try {
    const data = await api(`/api/workspace/files?path=${encodeURIComponent(state.wsPath)}`);
    const box = $("#ws-files");
    if (data.type === "dir") {
      box.innerHTML = (data.entries || [])
        .map((e) => {
          const broken = e.broken ? "broken" : "";
          const icon = e.broken ? "⚠ " : e.is_dir ? "📁 " : "📄 ";
          const hint = e.broken ? " (liên kết hỏng)" : "";
          return `<div class="file-row ${broken}" data-path="${escapeHtml(e.path)}" data-dir="${e.is_dir}" data-broken="${!!e.broken}" title="${escapeHtml(e.error || e.path)}">
          <span class="${e.is_dir ? "dir" : ""}">${icon}${escapeHtml(e.name)}${hint}</span>
          <span class="crew-meta">${e.is_dir ? "" : e.size != null ? e.size : ""}</span>
        </div>`;
        })
        .join("") || `<div class="empty-state"><div class="es-title">Thư mục trống</div></div>`;
      box.querySelectorAll(".file-row").forEach((row) => {
        row.addEventListener("click", async () => {
          if (row.dataset.broken === "true") {
            toast("Liên kết/junction hỏng — không mở được (có thể xóa tay trong Explorer)", {
              force: true,
              warn: true,
            });
            return;
          }
          if (row.dataset.dir === "true") {
            state.wsPath = row.dataset.path;
            loadWorkspace();
          } else {
            previewFile(row.dataset.path);
          }
        });
      });
    }
  } catch (e) {
    $("#ws-files").innerHTML = `<div class="empty-state">
      <div class="es-icon">📁</div>
      <div class="es-title">Không đọc được thư mục</div>
      <div class="es-desc">${escapeHtml(e.message)}</div>
    </div>`;
  }

  try {
    const b = await api("/api/browser/bookmarks");
    $("#ws-browser").innerHTML = (b.bookmarks || [])
      .map((x) => `<a class="bookmark" href="${escapeHtml(x.url)}" target="_blank" rel="noopener">${escapeHtml(x.title)}</a>`)
      .join("");
    const iframe = $("#ws-iframe");
    const ph = $("#ws-embed-ph");
    const showPlaceholder = () => {
      if (iframe) {
        iframe.classList.add("is-empty");
        iframe.removeAttribute("src");
      }
      if (ph) ph.style.display = "";
    };
    if (!iframe?.src || iframe.src === "about:blank" || iframe.classList.contains("is-empty")) {
      showPlaceholder();
    }
    $("#ws-browser").querySelectorAll("a").forEach((a) => {
      a.addEventListener("click", (ev) => {
        // Local console links embed in preview pane
        if (a.href.includes("127.0.0.1") || a.href.includes("localhost")) {
          ev.preventDefault();
          if (iframe) {
            iframe.classList.remove("is-empty");
            iframe.src = a.href;
          }
          if (ph) ph.style.display = "none";
        }
      });
    });
  } catch (_) {}

  try {
    const log = await api("/api/terminal/log?limit=30");
    const lines = (log.lines || [])
      .map((l) => l.command
        ? `$ ${l.command}\n${l.stdout || ""}${l.stderr || ""}\n[exit ${l.exit_code}]`
        : JSON.stringify(l))
      .join("\n---\n");
    if (lines) $("#term-out").textContent = lines;
  } catch (_) {}
}

async function previewFile(path) {
  try {
    const data = await api(`/api/file?path=${encodeURIComponent(path)}`);
    const box = $("#ws-preview");
    if (data.media) {
      const s = (data.suffix || "").toLowerCase();
      if ([".mp4", ".webm"].includes(s)) {
        box.innerHTML = `<video controls src="${data.media_url}" style="max-width:100%"></video><div class="crew-meta">${escapeHtml(path)}</div>`;
      } else {
        box.innerHTML = `<img src="${data.media_url}" alt="" style="max-width:100%" /><div class="crew-meta">${escapeHtml(path)}</div>`;
      }
    } else {
      box.innerHTML = `<div class="detail-section"><h3>${escapeHtml(path)}</h3><pre>${escapeHtml(data.content || "")}</pre></div>`;
    }
  } catch (e) { toast(e.message); }
}

async function loadStack() {
  try {
    const data = await api("/api/stack");
    const cur = data.current || {};
    const lobe = `
      <div class="stack-layer"><h3>Langflow (học flow model) + LobeHub + Open Design</h3>
        <ul>
          <li><a href="https://github.com/langflow-ai/langflow" target="_blank" rel="noopener">langflow-ai/langflow</a> — visual flow, component palette, Playground → tab <b>Flow</b> (local, không cài full Langflow)</li>
          <li>DESIGN Langflow: <code>E:\\agents\\ui-design\\design-systems\\langflow-DESIGN.md</code></li>
          <li>Flow JSON: <code>E:\\agents\\workflows\\flows\\</code></li>
          <li><a href="https://github.com/lobehub/lobehub" target="_blank" rel="noopener">lobehub/lobehub</a> — CAO, agent = đơn vị công việc (local shell)</li>
          <li><a href="https://github.com/nexu-io/open-design" target="_blank" rel="noopener">nexu-io/open-design</a> — 14 agent UI tại tab <b>Design</b></li>
          <li>DESIGN Lobe: <code>E:\\agents\\ui-design\\design-systems\\lobehub-DESIGN.md</code></li>
          <li>Desktop: Claude + Codex + Grok — không marketplace / cloud</li>
        </ul>
      </div>`;
    $("#stack-body").innerHTML =
      lobe +
      `
      <div class="stack-layer"><h3>Running on this machine</h3>
        <ul>
          <li><strong>Console</strong> — ${escapeHtml(cur.console || "E:\\\\agents\\\\console")}</li>
          <li><strong>MAF</strong> — ${escapeHtml(cur.maf || "")}</li>
          <li><strong>Crew</strong> — ${escapeHtml(cur.crew || "")}</li>
        </ul>
      </div>
      <div class="stack-layer"><h3>Integration order</h3>
        <ol>${(data.integration_order || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ol>
      </div>
      ${(data.layers || [])
        .map(
          (layer) => `
        <div class="stack-layer">
          <h3>${escapeHtml(layer.layer)}</h3>
          <ul>${(layer.repos || [])
            .map(
              (r) => `
            <li><a href="${escapeHtml(r.url)}" target="_blank" rel="noopener">${escapeHtml(r.name)}</a>
              <div class="use">${escapeHtml(r.use || "")}</div></li>`
            )
            .join("")}
          </ul>
        </div>`
        )
        .join("")}
    `;
  } catch (e) {
    toast(e.message);
  }
}

function schedulePoll(ms) {
  if (state.timer) clearInterval(state.timer);
  state.timer = setInterval(() => refresh({ silent: true }), ms);
}

async function refresh(opts = {}) {
  const silent = opts.silent !== false && opts.manual !== true;
  // manual = user clicked refresh button
  const isManual = !!opts.manual;
  try {
    const limit = Math.min(500, Math.max(50, Number(state.settings?.eventsLimit) || 200));
    const [health, ov, ev] = await Promise.all([
      api("/api/health"),
      api("/api/overview"),
      api(`/api/events?limit=${limit}`),
    ]);
    const wasOffline = state.offline;
    state.offline = false;
    state.failCount = 0;
    setConnStatus(true);
    state.overview = ov;
    state.events = ev.events || [];
    renderKpis(ov, health);
    renderCrew(ov.characters || []);
    fillFilters(state.events, ov.characters || []);
    renderTimeline(state.events);
    if (state.tab === "home") renderHome();
    if (state.tab === "agents" || state.tab === "sessions") renderSessions();
    if (state.tab === "tokens") loadTokens();
    // restore normal poll after recovery
    if (state.settings?.pollEnabled !== false) schedulePoll(state.pollMs);
    if (wasOffline) toast("Đã kết nối lại Console", { force: true });
    else if (isManual) toast("Đã làm mới", { force: true, ms: 1500 });
  } catch (e) {
    state.failCount = (state.failCount || 0) + 1;
    state.offline = true;
    setConnStatus(false);
    // slower poll while offline
    if (state.settings?.pollEnabled !== false) schedulePoll(state.pollMsError);
    const soft = state.settings?.softOffline !== false;
    const offlineEvery = Number(state.settings?.offlineToastMs || 60000);
    const now = Date.now();
    if (isManual) {
      toast(
        "Không kết nối được server. Chạy: powershell -File E:\\scripts\\boot-agentwork-console.ps1",
        { force: true, warn: true, ms: 5000 }
      );
    } else if (soft && (state.failCount === 1 || now - state.lastOfflineToastAt > offlineEvery)) {
      state.lastOfflineToastAt = now;
      toast("Console offline — đang thử lại…", { warn: true, ms: 3500 });
    }
    // silent: no spam "Refresh failed: Failed to fetch"
  }
}

// ---- Command Palette (Ctrl+K) DESIGN 1.1 ----
const CMDK_ITEMS = [
  { id: "home", label: "Go Home", run: () => switchTab("home") },
  { id: "agents", label: "Go Agents", run: () => switchTab("agents") },
  { id: "chat", label: "Go Chat", run: () => switchTab("chat") },
  { id: "flow", label: "Go Flow", run: () => switchTab("flow") },
  { id: "lib", label: "Go Libraries", run: () => switchTab("library") },
  { id: "projects", label: "Go Projects", run: () => switchTab("projects") },
  { id: "timeline", label: "Go Timeline", run: () => switchTab("timeline") },
  { id: "settings", label: "Go Settings", run: () => switchTab("settings") },
  { id: "fullhub", label: "Activate Full Hub (current chat)", run: () => $("#btn-chat-fullhub")?.click() },
  { id: "sync", label: "Sync CLI sessions", run: () => loadChatSessions({ sync: true }) },
  { id: "seed", label: "Seed hub events", run: () => $("#btn-seed")?.click() },
  { id: "theme", label: "Toggle theme", run: () => toggleTheme() },
  { id: "refresh", label: "Refresh", run: () => refresh({ manual: true }) },
];

function openCmdk() {
  const el = $("#cmdk");
  if (!el) return;
  el.hidden = false;
  state.cmdkIndex = 0;
  renderCmdk("");
  setTimeout(() => $("#cmdk-input")?.focus(), 10);
}
function closeCmdk() {
  const el = $("#cmdk");
  if (el) el.hidden = true;
}
function renderCmdk(q) {
  const list = $("#cmdk-list");
  if (!list) return;
  const qq = (q || "").toLowerCase();
  const items = CMDK_ITEMS.filter((i) => !qq || i.label.toLowerCase().includes(qq) || i.id.includes(qq));
  state.cmdkItems = items;
  if (state.cmdkIndex >= items.length) state.cmdkIndex = 0;
  list.innerHTML = items.length
    ? items
        .map(
          (i, idx) =>
            `<div class="cmdk-item ${idx === state.cmdkIndex ? "active" : ""}" data-idx="${idx}">
              ${escapeHtml(i.label)}
            </div>`
        )
        .join("")
    : `<div class="empty-state"><div class="es-title">No commands</div></div>`;
  list.querySelectorAll(".cmdk-item").forEach((el) => {
    el.addEventListener("click", () => {
      const i = state.cmdkItems[Number(el.dataset.idx)];
      if (i) {
        closeCmdk();
        i.run();
      }
    });
  });
}

function bind() {
  $$(".rail-btn[data-tab]").forEach((t) => t.addEventListener("click", () => switchTab(t.dataset.tab)));
  $$(".quick[data-go]").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.go)));
  $("#btn-refresh")?.addEventListener("click", () => refresh({ manual: true }));
  $("#btn-cmdk")?.addEventListener("click", openCmdk);
  $("#cmdk-backdrop")?.addEventListener("click", closeCmdk);
  $("#cmdk-input")?.addEventListener("input", (e) => renderCmdk(e.target.value));
  $("#cmdk-input")?.addEventListener("keydown", (e) => {
    const items = state.cmdkItems || [];
    if (e.key === "Escape") {
      closeCmdk();
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      state.cmdkIndex = Math.min(items.length - 1, (state.cmdkIndex || 0) + 1);
      renderCmdk($("#cmdk-input")?.value || "");
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      state.cmdkIndex = Math.max(0, (state.cmdkIndex || 0) - 1);
      renderCmdk($("#cmdk-input")?.value || "");
    }
    if (e.key === "Enter") {
      e.preventDefault();
      const i = items[state.cmdkIndex || 0];
      if (i) {
        closeCmdk();
        i.run();
      }
    }
  });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      const el = $("#cmdk");
      if (el && !el.hidden) closeCmdk();
      else openCmdk();
    }
    if (e.key === "Escape" && $("#cmdk") && !$("#cmdk").hidden) closeCmdk();
  });
  // Agents filters
  $("#agent-search")?.addEventListener("input", (e) => {
    state.agentSearch = e.target.value;
    renderCrew(state.overview?.characters || []);
  });
  $$("#agent-filters .chip").forEach((chip) =>
    chip.addEventListener("click", () => {
      state.agentFilterKind = chip.dataset.filter || "all";
      $$("#agent-filters .chip").forEach((c) => c.classList.toggle("active", c === chip));
      renderCrew(state.overview?.characters || []);
    })
  );
  $("#btn-theme")?.addEventListener("click", (e) => {
    if (e.shiftKey || e.altKey) openSettings("appearance");
    else toggleTheme();
  });
  $("#btn-theme-top")?.addEventListener("click", (e) => {
    if (e.shiftKey || e.altKey) openSettings("appearance");
    else toggleTheme();
  });
  $("#btn-open-settings")?.addEventListener("click", () => openSettings("appearance"));
  $("#theme-preset")?.addEventListener("change", (e) => {
    const id = e.target.value;
    state.settings.themePreset = id;
    markSettingsDirty(true);
    if (id === "custom") {
      applyTheme("custom");
      selectSettingsSection("appearance");
    } else {
      applyTheme(id);
      toast(THEME_PRESETS[id]?.label || id, { force: true });
    }
  });
  $("#btn-theme-apply")?.addEventListener("click", applyCustomFromUi);
  ["c-primary", "c-soft", "c-ok", "c-bg", "c-panel", "c-text", "c-rail", "c-mode"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", () => {
      if (getPresetId() === "custom" || $("#theme-preset")?.value === "custom") {
        const vars = readCustomFromInputs();
        document.documentElement.setAttribute("data-theme", vars._mode || "light");
        applyCustomVars(vars);
        markSettingsDirty(true);
      }
    });
  });

  // Settings nav + save
  $$(".set-nav").forEach((b) =>
    b.addEventListener("click", () => selectSettingsSection(b.dataset.set))
  );
  $("#btn-settings-save")?.addEventListener("click", () => saveAllSettings());
  $("#btn-settings-export")?.addEventListener("click", exportSettingsJson);
  $("#btn-settings-import")?.addEventListener("click", () => $("#settings-import-file")?.click());
  $("#settings-import-file")?.addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    if (f) importSettingsFile(f);
    e.target.value = "";
  });
  $("#btn-settings-reset")?.addEventListener("click", resetSettingsDefaults);
  $("#btn-settings-push-hub")?.addEventListener("click", () => saveAllSettings({ forceHub: true }));
  $("#btn-settings-pull-hub")?.addEventListener("click", pullSettingsFromHub);
  // mark dirty on any settings control change
  document.querySelector("#view-settings")?.addEventListener("change", (e) => {
    if (e.target?.closest?.(".settings-body, .settings-nav")) markSettingsDirty(true);
  });
  document.querySelector("#view-settings")?.addEventListener("input", (e) => {
    if (e.target?.matches?.("input, select, textarea")) markSettingsDirty(true);
  });
  $("#btn-seed").addEventListener("click", async () => {
    try {
      const r = await api("/api/seed-from-hub", { method: "POST" });
      toast(`Seeded ${r.created}`);
      await refresh();
    } catch (e) { toast(e.message); }
  });
  $("#btn-demo").addEventListener("click", async () => {
    try {
      await api("/api/events", {
        method: "POST",
        body: JSON.stringify({
          agent: "grok",
          kind: "step",
          title: "Demo step",
          body: "From Console v2",
          character_id: "lead-orchestrator",
          authority: "HUMAN_APPROVAL_REQUIRED",
          status: "running",
        }),
      });
      toast("Demo event");
      await refresh();
    } catch (e) { toast(e.message); }
  });
  $("#filter-kind").addEventListener("change", (e) => {
    state.kindFilter = e.target.value;
    renderTimeline(state.events);
  });
  $("#filter-agent").addEventListener("change", (e) => {
    state.agentFilter = e.target.value;
    state.selectedCharId = e.target.value || null;
    renderCrew(state.overview?.characters || []);
    renderTimeline(state.events);
  });
  $("#btn-graph-reload")?.addEventListener("click", loadGraph);

  // Flow builder (Langflow-inspired)
  $("#btn-flow-reload-palette")?.addEventListener("click", () => {
    loadFlowPalette();
    loadFlowList();
  });
  $("#btn-flow-load")?.addEventListener("click", () => {
    const id = $("#flow-select")?.value;
    if (!id) return toast("Chọn flow trong danh sách");
    openFlow(id);
  });
  $("#flow-select")?.addEventListener("change", (e) => {
    if (e.target.value) openFlow(e.target.value);
  });
  $("#btn-flow-save")?.addEventListener("click", saveFlow);
  $("#btn-flow-new")?.addEventListener("click", newFlowBlank);
  $("#btn-flow-clear")?.addEventListener("click", () => {
    if (!confirm("Xóa hết node trên canvas?")) return;
    state.flow.nodes = [];
    state.flow.edges = [];
    renderFlowCanvas();
  });
  $("#btn-flow-fit")?.addEventListener("click", () => {
    try {
      state.flow.network?.fit({ animation: true });
    } catch (_) {}
  });
  $("#btn-flow-playground-open")?.addEventListener("click", () => {
    $("#flow-prompt")?.focus();
  });
  $("#btn-flow-run")?.addEventListener("click", runFlowPlayground);
  $("#btn-flow-spawn")?.addEventListener("click", spawnFromSelectedFlowNode);
  $("#btn-tok-add")?.addEventListener("click", async () => {
    try {
      await api("/api/tokens", {
        method: "POST",
        body: JSON.stringify({
          agent: $("#tok-agent").value || "unknown",
          model: $("#tok-model").value || "",
          tokens_in: Number($("#tok-in").value || 0),
          tokens_out: Number($("#tok-out").value || 0),
          cost_usd: Number($("#tok-cost").value || 0),
          note: $("#tok-note").value || "",
        }),
      });
      toast("Token logged");
      await refresh();
      loadTokens();
    } catch (e) { toast(e.message); }
  });
  $("#btn-sess-new")?.addEventListener("click", async () => {
    const agent = prompt("Agent (claude|codex|grok):", "claude");
    if (!agent) return;
    const title = prompt("Title:", `${agent} session`) || `${agent} session`;
    try {
      await api("/api/sessions", {
        method: "POST",
        body: JSON.stringify({ agent, title, status: "running", project: "agentwork" }),
      });
      toast("Session registered");
      await refresh();
      renderSessions();
    } catch (e) { toast(e.message); }
  });
  $("#btn-ws-go")?.addEventListener("click", () => {
    state.wsPath = $("#ws-path").value;
    loadWorkspace();
  });
  $("#btn-ws-up")?.addEventListener("click", () => {
    const p = state.wsPath.replace(/[\\/]+$/, "");
    const i = Math.max(p.lastIndexOf("\\"), p.lastIndexOf("/"));
    state.wsPath = i > 2 ? p.slice(0, i + 1) : "E:\\";
    loadWorkspace();
  });
  $("#btn-term-run")?.addEventListener("click", async () => {
    const command = $("#term-cmd").value.trim();
    if (!command) return;
    try {
      const r = await api("/api/terminal/run", {
        method: "POST",
        body: JSON.stringify({ command, cwd: "E:\\" }),
      });
      const res = r.result || {};
      $("#term-out").textContent =
        `$ ${res.command}\n${res.stdout || ""}${res.stderr || ""}\n[exit ${res.exit_code}]`;
    } catch (e) { toast(e.message); }
  });

  // Open Design spawn session
  $("#btn-design-spawn")?.addEventListener("click", async () => {
    if (!state.designCharId) return toast("Chọn một vai Open Design");
    const folder = ($("#design-folder")?.value || "").trim();
    if (!folder) return toast("Nhập folder project UI");
    const agent = prompt("Agent desktop (claude | codex | grok):", "claude") || "claude";
    const title = prompt("Tên session:", `${agent} · ${state.designCharId}`) || state.designCharId;
    try {
      const r = await api("/api/chat/sessions", {
        method: "POST",
        body: JSON.stringify({
          title,
          agent,
          character_id: state.designCharId,
          folder,
          project: "ui-design",
        }),
      });
      state.chatId = r.session.id;
      if (r.session.project_id) state.projectId = r.session.project_id;
      toast("Đã tạo session — mở Claude/Codex/Grok cùng folder");
      switchTab("chat");
      await loadChatSessions();
      await openChat(state.chatId);
    } catch (e) {
      toast(e.message);
    }
  });

  // libraries
  $("#btn-lib-refresh")?.addEventListener("click", loadLibraries);
  $$(".bucket-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.libBucket = btn.dataset.bucket;
      $$(".bucket-btn").forEach((b) => b.classList.toggle("active", b === btn));
      loadLibAssets();
    })
  );
  async function uploadLibFiles(fileList, { folderMode = false } = {}) {
    if (!state.libSystem) return toast("Chọn system library trước");
    const files = [...(fileList || [])];
    if (!files.length) return toast(folderMode ? "Chọn folder" : "Chọn file");
    const title = $("#lib-title")?.value || "";
    const tags = $("#lib-tags")?.value || "";
    const note = $("#lib-note")?.value || "";
    const status = $("#lib-upload-status");
    if (status) status.textContent = `Đang upload ${files.length} mục…`;
    const fd = new FormData();
    fd.append("bucket", state.libBucket || "documents");
    fd.append("title", title);
    fd.append("tags", tags);
    fd.append("note", note);
    for (const f of files) {
      // webkitRelativePath keeps full folder tree for directory upload
      const rel = folderMode && f.webkitRelativePath ? f.webkitRelativePath : f.name;
      fd.append("files", f, rel);
    }
    try {
      const res = await fetch(
        `/api/libraries/${encodeURIComponent(state.libSystem)}/upload-batch`,
        { method: "POST", body: fd }
      );
      const text = await res.text();
      if (!res.ok) throw new Error(text);
      const data = JSON.parse(text);
      const n = data.count || 0;
      const errN = (data.errors || []).length;
      if (status) {
        status.textContent = `Xong: ${n} file` + (errN ? ` · ${errN} lỗi` : "");
      }
      toast(`Upload ${n} file` + (errN ? ` (${errN} lỗi)` : ""), { force: true });
      if (data.errors?.length) console.warn("upload errors", data.errors);
      await loadLibraries();
      await loadLibAssets();
    } catch (e) {
      if (status) status.textContent = "Lỗi: " + e.message;
      toast(String(e.message || e), { force: true, warn: true });
    }
  }

  $("#btn-lib-pick-files")?.addEventListener("click", () => $("#lib-file")?.click());
  $("#btn-lib-pick-folder")?.addEventListener("click", () => $("#lib-folder")?.click());
  $("#btn-lib-upload")?.addEventListener("click", async () => {
    const input = $("#lib-file");
    await uploadLibFiles(input?.files, { folderMode: false });
    if (input) input.value = "";
  });
  $("#btn-lib-upload-folder")?.addEventListener("click", async () => {
    const input = $("#lib-folder");
    await uploadLibFiles(input?.files, { folderMode: true });
    if (input) input.value = "";
  });
  $("#lib-file")?.addEventListener("change", async () => {
    const n = $("#lib-file")?.files?.length || 0;
    const h = $("#lib-upload-hint");
    if (h) h.textContent = n ? `${n} file — đang upload…` : "Chọn file hoặc folder";
    if (n) {
      await uploadLibFiles($("#lib-file").files, { folderMode: false });
      $("#lib-file").value = "";
    }
  });
  $("#lib-folder")?.addEventListener("change", async () => {
    const n = $("#lib-folder")?.files?.length || 0;
    const h = $("#lib-upload-hint");
    if (h) h.textContent = n ? `Folder ${n} file — đang upload…` : "Chọn file hoặc folder";
    if (n) {
      await uploadLibFiles($("#lib-folder").files, { folderMode: true });
      $("#lib-folder").value = "";
    }
  });

  async function uploadWorkspaceFiles(fileList, { folderMode = false } = {}) {
    const dest = ($("#ws-path")?.value || state.wsPath || "E:\\").trim();
    const files = [...(fileList || [])];
    if (!files.length) return toast("Chưa chọn file/folder");
    const status = $("#ws-upload-status");
    if (status) status.textContent = `Upload ${files.length} → ${dest}…`;
    const fd = new FormData();
    for (const f of files) {
      const rel = folderMode && f.webkitRelativePath ? f.webkitRelativePath : f.name;
      fd.append("files", f, rel);
    }
    try {
      const q = new URLSearchParams({ dest_dir: dest });
      const res = await fetch(`/api/workspace/upload?${q}`, { method: "POST", body: fd });
      const text = await res.text();
      if (!res.ok) throw new Error(text);
      const data = JSON.parse(text);
      if (status) {
        status.textContent = `Đã ghi ${data.count || 0} file` +
          ((data.errors || []).length ? ` · ${(data.errors || []).length} lỗi` : "");
      }
      toast(`Workspace: ${data.count || 0} file`, { force: true });
      await loadWorkspace();
    } catch (e) {
      if (status) status.textContent = "Lỗi: " + e.message;
      toast(String(e.message || e), { force: true, warn: true });
    }
  }
  $("#btn-ws-upload-files")?.addEventListener("click", () => $("#ws-file-input")?.click());
  $("#btn-ws-upload-folder")?.addEventListener("click", () => $("#ws-folder-input")?.click());
  $("#ws-file-input")?.addEventListener("change", async (e) => {
    await uploadWorkspaceFiles(e.target.files, { folderMode: false });
    e.target.value = "";
  });
  $("#ws-folder-input")?.addEventListener("change", async (e) => {
    await uploadWorkspaceFiles(e.target.files, { folderMode: true });
    e.target.value = "";
  });
  $("#btn-lib-index-skills")?.addEventListener("click", async () => {
    if (!state.libSystem) return;
    try {
      const r = await api(`/api/libraries/${encodeURIComponent(state.libSystem)}/index-skills`, {
        method: "POST",
      });
      toast(`Indexed ${r.indexed} skills`);
      state.libBucket = "skills";
      $$(".bucket-btn").forEach((b) => b.classList.toggle("active", b.dataset.bucket === "skills"));
      await loadLibraries();
      await loadLibAssets();
    } catch (e) {
      toast(e.message);
    }
  });
  $("#btn-lib-index-prompts")?.addEventListener("click", async () => {
    if (!state.libSystem) return;
    try {
      const r = await api(`/api/libraries/${encodeURIComponent(state.libSystem)}/index-prompts`, {
        method: "POST",
      });
      toast(`Imported ${r.imported} prompts`);
      state.libBucket = "prompts";
      $$(".bucket-btn").forEach((b) => b.classList.toggle("active", b.dataset.bucket === "prompts"));
      await loadLibraries();
      await loadLibAssets();
    } catch (e) {
      toast(e.message);
    }
  });

  // project rooms
  $("#btn-proj-new")?.addEventListener("click", async () => {
    const folder = $("#proj-folder").value.trim();
    if (!folder) return toast("Folder required");
    try {
      const r = await api("/api/projects", {
        method: "POST",
        body: JSON.stringify({
          folder,
          title: $("#proj-title").value.trim() || undefined,
        }),
      });
      state.projectId = r.project.meta.id;
      toast("Project room ready");
      await loadProjects();
      await openProject(state.projectId);
    } catch (e) {
      toast(e.message);
    }
  });
  $("#btn-proj-sync")?.addEventListener("click", async () => {
    if (!state.projectId) return;
    await openProject(state.projectId);
    toast("Synced");
  });
  $("#btn-proj-spawn")?.addEventListener("click", async () => {
    if (!state.projectId) return toast("Open a project first");
    try {
      const detail = await api(`/api/projects/${encodeURIComponent(state.projectId)}`);
      const folder = detail.project?.meta?.folder;
      const agent = prompt("Agent (claude|codex|grok):", "claude") || "claude";
      const character_id =
        prompt("Role character id:", "red-team-source-auditor") || "cartographer";
      const title = prompt("Session title:", `${agent} @ ${character_id}`) || "collab";
      const r = await api("/api/chat/sessions", {
        method: "POST",
        body: JSON.stringify({
          title,
          agent,
          character_id,
          folder,
          project_id: state.projectId,
          project: "collab",
        }),
      });
      state.chatId = r.session.id;
      toast("Session bound to room");
      switchTab("chat");
      await loadChatSessions();
      await openChat(state.chatId);
      await openProject(state.projectId);
    } catch (e) {
      toast(e.message);
    }
  });

  // chat
  $("#btn-chat-sync")?.addEventListener("click", () => loadChatSessions({ sync: true }));
  $("#btn-chat-new")?.addEventListener("click", async () => {
    const agent = $("#chat-agent")?.value || "grok";
    const character_id = $("#chat-character")?.value || "lead-orchestrator";
    const folder = ($("#chat-folder")?.value || "").trim() || null;
    const title = prompt("Session title:", folder ? `Work ${folder.split(/[/\\]/).pop()}` : "New chat") || "New chat";
    try {
      const r = await api("/api/chat/sessions", {
        method: "POST",
        body: JSON.stringify({
          title,
          agent,
          character_id,
          project: "collab",
          folder,
        }),
      });
      state.chatId = r.session.id;
      if (r.session.project_id) state.projectId = r.session.project_id;
      await loadChatSessions();
      await openChat(state.chatId);
      toast(folder ? "Session + project room bound" : "Session created");
    } catch (e) {
      toast(e.message);
    }
  });
  $("#btn-chat-send")?.addEventListener("click", sendChat);
  $("#chat-input")?.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey) {
      ev.preventDefault();
      sendChat();
    }
  });
  $("#btn-chat-fullhub")?.addEventListener("click", async () => {
    if (!state.chatId) return toast("Chọn hoặc tạo session trước", { force: true });
    try {
      const r = await api(
        `/api/chat/sessions/${encodeURIComponent(state.chatId)}/activate?profile=claude_supergrok_heavy`,
        { method: "POST" }
      );
      toast(
        r.preflight?.ok
          ? "Đã mở toàn bộ hệ thống — sẵn sàng"
          : "Đã bật hệ thống (có cảnh báo kiểm tra)",
        { force: true, warn: !r.preflight?.ok }
      );
      await openChat(state.chatId);
    } catch (e) {
      toast(e.message, { force: true, warn: true });
    }
  });
  $("#btn-chat-canvas")?.addEventListener("click", () => {
    const el = $("#ma-canvas");
    if (!el) return;
    el.classList.toggle("collapsed");
    toast(el.classList.contains("collapsed") ? "Ẩn Multi-Agent Canvas" : "Hiện Multi-Agent Canvas", {
      force: true,
      ms: 1200,
    });
  });
  $$(".cmd-chip").forEach((chip) => {
    chip.addEventListener("click", async () => {
      if (!state.chatId) return toast("Chọn session trước", { force: true });
      const cmd = chip.dataset.cmd;
      if (!cmd) return;
      if ($("#chat-role")) $("#chat-role").value = "user";
      if ($("#chat-auto-reply")) $("#chat-auto-reply").checked = true;
      if ($("#chat-input")) $("#chat-input").value = cmd;
      await sendChat();
    });
  });

  async function currentChatProjectId() {
    if (!state.chatId) return state.projectId;
    try {
      const data = await api(`/api/chat/sessions/${encodeURIComponent(state.chatId)}`);
      return data.session?.project_id || state.projectId;
    } catch {
      return state.projectId;
    }
  }

  $("#btn-share-error")?.addEventListener("click", async () => {
    const pid = await currentChatProjectId();
    if (!pid) return toast("Session chưa bind folder/project room");
    const message = prompt("Error message to share with peer sessions:");
    if (!message) return;
    try {
      await api(`/api/projects/${encodeURIComponent(pid)}/errors`, {
        method: "POST",
        body: JSON.stringify({
          message,
          agent: $("#chat-agent").value,
          session_id: state.chatId,
          character_id: $("#chat-character")?.value,
          severity: "error",
        }),
      });
      toast("Error shared to project room");
    } catch (e) {
      toast(e.message);
    }
  });
  $("#btn-share-lesson")?.addEventListener("click", async () => {
    const pid = await currentChatProjectId();
    if (!pid) return toast("Session chưa bind folder/project room");
    const lesson = prompt("Lesson learned:");
    if (!lesson) return;
    const question = prompt("Context / question:", "milestone") || "milestone";
    try {
      await api(`/api/projects/${encodeURIComponent(pid)}/journal`, {
        method: "POST",
        body: JSON.stringify({
          question,
          answer: "see session",
          lesson,
          agent: $("#chat-agent").value,
          session_id: state.chatId,
          character_id: $("#chat-character")?.value,
        }),
      });
      toast("Lesson shared");
    } catch (e) {
      toast(e.message);
    }
  });
  $("#btn-share-knowledge")?.addEventListener("click", async () => {
    const pid = await currentChatProjectId();
    if (!pid) return toast("Session chưa bind folder/project room");
    const text = prompt("Knowledge to append for all sessions:");
    if (!text) return;
    try {
      await api(`/api/projects/${encodeURIComponent(pid)}/knowledge`, {
        method: "POST",
        body: JSON.stringify({
          section: "Facts",
          text,
          agent: $("#chat-agent").value,
          session_id: state.chatId,
        }),
      });
      toast("Knowledge shared");
    } catch (e) {
      toast(e.message);
    }
  });

  // obs
  $("#btn-obs-refresh")?.addEventListener("click", loadObs);
  $("#btn-obs-local")?.addEventListener("click", async () => {
    try {
      await api("/api/observability/mode", { method: "POST", body: JSON.stringify({ mode: "local" }) });
      toast("mode=local");
      loadObs();
    } catch (e) {
      toast(e.message);
    }
  });
  $("#btn-obs-remote")?.addEventListener("click", async () => {
    try {
      await api("/api/observability/mode", { method: "POST", body: JSON.stringify({ mode: "langfuse" }) });
      toast("mode=langfuse (needs server on :3000)");
      loadObs();
    } catch (e) {
      toast(e.message);
    }
  });
  $("#btn-obs-log")?.addEventListener("click", async () => {
    try {
      await api("/api/observability/generation", {
        method: "POST",
        body: JSON.stringify({
          agent: $("#obs-agent").value || "grok",
          model: $("#obs-model").value || "",
          name: $("#obs-name").value || "generation",
          input_text: $("#obs-input").value || "",
          output_text: $("#obs-output").value || "",
          tokens_in: Number($("#obs-in").value || 0),
          tokens_out: Number($("#obs-out").value || 0),
          cost_usd: Number($("#obs-cost").value || 0),
          session_id: state.chatId || null,
        }),
      });
      toast("Recorded");
      loadObs();
      refresh();
    } catch (e) {
      toast(e.message);
    }
  });
}

async function init() {
  bind();
  state.settings = loadSettingsFromLocal();
  // DESIGN 1.1: dark default when no preset stored
  if (!localStorage.getItem("aw-theme-preset") && !localStorage.getItem("aw-settings")) {
    state.settings.themePreset = "dark";
  }
  // optional hub settings first
  if (state.settings.loadHubOnStart) {
    try {
      const r = await api("/api/settings");
      if (r?.settings) {
        state.settings = deepMerge(SETTINGS_DEFAULTS, r.settings);
        saveSettingsToLocal(state.settings);
      }
    } catch (_) {}
  }
  applySettings(state.settings);
  writeSettingsToUi(state.settings);
  markSettingsDirty(false);
  await refresh({ silent: true });
  if (state.settings.pollEnabled !== false) schedulePoll(state.pollMs);

  // Deep-link: ?tab=chat&session=chat-xxx  or #chat/chat-xxx
  let tabFromUrl = null;
  let sessionFromUrl = null;
  try {
    const q = new URLSearchParams(window.location.search || "");
    tabFromUrl = q.get("tab") || q.get("view");
    sessionFromUrl = q.get("session") || q.get("chat");
    const hash = (window.location.hash || "").replace(/^#/, "");
    if (hash.startsWith("chat/")) {
      tabFromUrl = tabFromUrl || "chat";
      sessionFromUrl = sessionFromUrl || hash.slice(5);
    } else if (hash && document.getElementById(`view-${hash}`)) {
      tabFromUrl = tabFromUrl || hash;
    }
  } catch (_) {}

  const start = tabFromUrl || state.settings.startTab;
  if (start && start !== "home" && document.getElementById(`view-${start}`)) {
    switchTab(start);
  }
  if (sessionFromUrl && (start === "chat" || tabFromUrl === "chat")) {
    try {
      state.chatId = sessionFromUrl;
      await loadChatSessions();
      await openChat(sessionFromUrl);
    } catch (_) {}
  }
}

init();
