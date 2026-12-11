/* VeloraCart Multilingual E-Commerce AI Voice Concierge Frontend */

const LANG_META = {
  en: { label: "English (en-IN)", locale: "en-IN" },
  ta: { label: "Tamil — தமிழ் (ta-IN)", locale: "ta-IN" },
  hi: { label: "Hindi — हिन्दी (hi-IN)", locale: "hi-IN" },
};

let activeCall = null;
let recognition = null;
let isListening = false;
let isSpeaking = false;
let silenceSeconds = 0;
let silenceInterval = null;
let mediaRecorder = null;
let recordedChunks = [];
let isStaticMode = window.location.hostname.endsWith("github.io") || window.location.protocol === "file:";

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  if (tabName === "dashboard") loadDashboard();
  if (tabName === "scenarios") loadScenarios();
  if (tabName === "rules") loadRulesEditor();
}

async function api(url, opts = {}) {
  if (isStaticMode && window.StaticVoiceEngine) {
    return window.StaticVoiceEngine.request(url, opts);
  }
  try {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Request failed");
    return data;
  } catch (err) {
    if (window.StaticVoiceEngine && (err instanceof TypeError || url === "/api/health")) {
      isStaticMode = true;
      return window.StaticVoiceEngine.request(url, opts);
    }
    throw err;
  }
}

window.addEventListener("DOMContentLoaded", async () => {
  initWaveform();
  try {
    const health = await api("/api/health");
    if (health?.mode === "github-pages-static" || isStaticMode) {
      document.getElementById("server-health-pill").textContent = "● Live Browser Mode";
    }
  } catch {
    document.getElementById("server-health-pill").textContent = "● Browser Demo Mode";
    isStaticMode = true;
  }
  const pathMatch = window.location.pathname.match(/\/(?:call|report)\/(CALL-[A-Za-z0-9]+)$/);
  const queryCall = new URLSearchParams(window.location.search).get("call");
  const targetCallId = pathMatch?.[1] || queryCall;
  if (targetCallId) {
    switchTab("dashboard");
    await inspectCall(targetCallId);
  }
  loadScenarios();
});

function initWaveform() {
  const strip = document.getElementById("voice-waveform");
  if (!strip) return;
  strip.innerHTML = "";
  for (let i = 0; i < 24; i += 1) {
    const bar = document.createElement("span");
    bar.className = "wave-bar";
    bar.style.animationDelay = `${(i % 7) * 0.08}s`;
    strip.appendChild(bar);
  }
}

function setWaveformState(mode) {
  const strip = document.getElementById("voice-waveform");
  if (!strip) return;
  strip.classList.remove("speaking", "listening");
  if (mode === "speaking" || mode === "listening") strip.classList.add(mode);
}

const btnStart = document.getElementById("btn-start-call");
const btnEnd = document.getElementById("btn-end-call");
const btnCopyLink = document.getElementById("btn-copy-link");
const btnMic = document.getElementById("btn-mic-toggle");
const btnInterrupt = document.getElementById("btn-interrupt");
const btnSilence = document.getElementById("btn-silence");
const btnAutoDemo = document.getElementById("btn-auto-demo");
const turnInput = document.getElementById("turn-input");
const btnSendTurn = document.getElementById("btn-send-turn");

btnStart.addEventListener("click", startCall);
btnEnd.addEventListener("click", () => endCurrentCall("completed"));
btnSilence.addEventListener("click", triggerSilenceEvent);
btnInterrupt.addEventListener("click", handleBargeInButton);
btnMic.addEventListener("click", toggleMic);
btnAutoDemo.addEventListener("click", runAutoDemoWalkthrough);
btnCopyLink.addEventListener("click", () => {
  if (!activeCall) return;
  const base = window.location.href.split("?")[0];
  const link = isStaticMode ? `${base}?call=${activeCall.id}` : `${window.location.origin}/call/${activeCall.id}`;
  navigator.clipboard?.writeText(link);
  alert(`Shareable call link copied:\n${link}`);
});

document.getElementById("turn-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const txt = turnInput.value.trim();
  if (!txt || !activeCall) return;
  turnInput.value = "";
  const interrupted = isSpeaking;
  if (interrupted) stopTTS();
  await sendCustomerTurn(txt, interrupted);
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", async () => {
    if (!activeCall || activeCall.status !== "active") {
      alert("Click 'Start Voice Call' first.");
      return;
    }
    const interrupted = isSpeaking;
    if (interrupted) stopTTS();
    await sendCustomerTurn(chip.dataset.text, interrupted);
  });
});

async function startCall() {
  const direction = document.getElementById("sim-direction").value;
  const language = document.getElementById("sim-language").value;
  const customer_phone = document.getElementById("sim-phone").value.trim() || "+91-9840556677";
  const recording_permitted = document.getElementById("sim-consent").checked;

  activeCall = await api("/api/calls/start", {
    method: "POST",
    body: JSON.stringify({ direction, customer_phone, language, recording_permitted }),
  });

  setCallControlsEnabled(true);
  renderActiveCall();
  resetSilenceTimer();
  startSilenceWatcher();
  if (recording_permitted && !isStaticMode) startOptionalAudioRecording();

  const lastTurn = activeCall.turns[activeCall.turns.length - 1];
  if (lastTurn && lastTurn.speaker === "agent") speakText(lastTurn.text, lastTurn.language);
}

async function sendCustomerTurn(text, interrupted = false) {
  if (!activeCall || activeCall.status !== "active") return;
  resetSilenceTimer();
  activeCall = await api(`/api/calls/${activeCall.id}/turn`, {
    method: "POST",
    body: JSON.stringify({ text, interrupted }),
  });
  renderActiveCall();
  const lastTurn = activeCall.turns[activeCall.turns.length - 1];
  if (lastTurn && lastTurn.speaker === "agent") speakText(lastTurn.text, lastTurn.language);
  if (activeCall.status !== "active") finalizeLocalCallUI();
}

async function triggerSilenceEvent() {
  if (!activeCall || activeCall.status !== "active") return;
  resetSilenceTimer();
  activeCall = await api(`/api/calls/${activeCall.id}/silence`, {
    method: "POST",
    body: JSON.stringify({ silence_seconds: 8 }),
  });
  renderActiveCall();
  const lastTurn = activeCall.turns[activeCall.turns.length - 1];
  if (lastTurn && lastTurn.speaker === "agent") speakText(lastTurn.text, lastTurn.language);
  if (activeCall.status !== "active") finalizeLocalCallUI();
}

async function endCurrentCall(status = "completed") {
  if (!activeCall) return;
  stopTTS();
  stopMic();
  stopSilenceWatcher();
  if (activeCall.status === "active") {
    activeCall = await api(`/api/calls/${activeCall.id}/end`, {
      method: "POST",
      body: JSON.stringify({ status }),
    });
  }
  await stopAndUploadAudio(activeCall.id);
  renderActiveCall();
  finalizeLocalCallUI();
}

function finalizeLocalCallUI() {
  stopSilenceWatcher();
  stopMic();
  setCallControlsEnabled(false);
  btnCopyLink.disabled = false;
}

function setCallControlsEnabled(enabled) {
  btnEnd.disabled = !enabled;
  btnMic.disabled = !enabled;
  btnInterrupt.disabled = !enabled;
  btnSilence.disabled = !enabled;
  turnInput.disabled = !enabled;
  btnSendTurn.disabled = !enabled;
  btnCopyLink.disabled = !activeCall;
}

function renderActiveCall() {
  if (!activeCall) return;
  document.getElementById("active-call-id").textContent = `${activeCall.id} (${activeCall.direction.toUpperCase()})`;
  const badge = document.getElementById("call-status-badge");
  badge.textContent = activeCall.status.toUpperCase();
  badge.className = `badge ${activeCall.status === "failed" ? "badge-fail" : activeCall.status === "completed" ? "badge-hot" : "badge-info"}`;
  document.getElementById("active-lang-label").textContent = (LANG_META[activeCall.active_language] || LANG_META.en).label;

  const log = document.getElementById("live-transcript");
  log.innerHTML = "";
  activeCall.turns.forEach((t) => {
    const div = document.createElement("div");
    div.className = `msg msg-${t.speaker}`;
    const flags = [t.speaker.toUpperCase(), `[${t.language.toUpperCase()}]`];
    if (t.event_type && t.event_type !== "normal") flags.push(t.event_type);
    if (t.interrupted) flags.push("BARGE-IN");
    div.innerHTML = `<div class="msg-meta"><span>${flags.join(" • ")}</span></div><div>${escapeHtml(t.text)}</div>`;
    log.appendChild(div);
  });
  log.scrollTop = log.scrollHeight;

  const lead = activeCall.lead || {};
  document.getElementById("slot-name").textContent = lead.customer_name || "—";
  document.getElementById("slot-req").textContent = lead.requirement_label || "—";
  document.getElementById("slot-budget").textContent = lead.budget_raw || "—";
  document.getElementById("slot-interest").textContent = lead.interest_level || "—";
  document.getElementById("slot-callback").textContent = lead.preferred_callback_time || "—";
  const moodMap = { receptive: "Warm & Ready", curious: "Comparing Deals", hesitant: "Price-Sensitive / Clarifying", declining: "Declining", neutral: "Neutral" };
  document.getElementById("slot-sentiment").textContent = moodMap[activeCall.sentiment] || "Warm & Ready";
  document.getElementById("slot-langs").textContent = (activeCall.languages_used || []).join(" → ");
  document.getElementById("slot-interruptions").textContent = String(activeCall.interruption_count || 0);
  document.getElementById("slot-next-action").textContent = activeCall.next_action || "—";

  const offerCard = document.getElementById("ecommerce-offer-card");
  const offer = activeCall.ecommerce_offer;
  if (offer) {
    offerCard.classList.remove("hidden");
    document.getElementById("offer-item").textContent = offer.recommended_item;
    document.getElementById("offer-tier").textContent = offer.tier;
    document.getElementById("offer-promo").textContent = offer.promo_code;
    document.getElementById("offer-final-price").textContent = offer.final_price_formatted;
    document.getElementById("offer-savings").textContent = `Save ${offer.savings_formatted} (${offer.discount_pct}%)`;
    document.getElementById("offer-coins").textContent = `+${offer.loyalty_coins} VeloraCoins`;
    document.getElementById("offer-eta").textContent = offer.delivery_eta;
  } else {
    offerCard.classList.add("hidden");
  }

  const score = activeCall.qualification_score || 0;
  document.getElementById("live-score-val").textContent = `${score} / 100`;
  document.getElementById("live-score-bar").style.width = `${score}%`;

  const qBadge = document.getElementById("live-qual-badge");
  qBadge.textContent = activeCall.qualification_status || "Pending";
  qBadge.className = "badge " + (score >= 75 ? "badge-hot" : score >= 45 ? "badge-warm" : activeCall.status === "failed" ? "badge-fail" : "badge-info");

  const revList = document.getElementById("live-revisions");
  const revs = lead.revisions || [];
  revList.innerHTML = revs.length
    ? revs.map((r) => `<li><strong>${escapeHtml(r.field)}</strong>: ${escapeHtml(String(r.old || "none"))} → ${escapeHtml(String(r.new))} (${escapeHtml(r.reason)})</li>`).join("")
    : `<li class="muted">No mid-call revisions yet.</li>`;
}

function speakText(text, lang) {
  if (!document.getElementById("auto-tts").checked || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = (LANG_META[lang] || LANG_META.en).locale;
  utter.rate = 0.96;
  const voices = window.speechSynthesis.getVoices();
  const match = voices.find((v) => v.lang.toLowerCase().startsWith(lang)) || voices.find((v) => v.lang.includes("IN"));
  if (match) utter.voice = match;
  utter.onstart = () => { isSpeaking = true; setWaveformState("speaking"); };
  utter.onend = () => { isSpeaking = false; setWaveformState("idle"); resetSilenceTimer(); };
  utter.onerror = () => { isSpeaking = false; setWaveformState("idle"); };
  window.speechSynthesis.speak(utter);
}

function stopTTS() {
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  isSpeaking = false;
  setWaveformState("idle");
}

function handleBargeInButton() {
  stopTTS();
  if (!isListening) toggleMic(true);
}

function toggleMic(forceInterrupt = false) {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    alert("Browser Web Speech Recognition is unavailable here. Use Chrome/Edge or type in the input box.");
    return;
  }
  if (isListening) { stopMic(); return; }
  const interrupted = isSpeaking || forceInterrupt === true;
  if (isSpeaking) stopTTS();

  recognition = new SpeechRec();
  recognition.lang = (LANG_META[activeCall?.active_language || "en"] || LANG_META.en).locale;
  recognition.interimResults = false;
  isListening = true;
  setWaveformState("listening");
  btnMic.textContent = "🛑 Listening... Click to Stop";
  recognition.onresult = async (event) => {
    const transcript = event.results[0][0].transcript;
    isListening = false; setWaveformState("idle"); btnMic.textContent = "🎙️ Hold / Click to Speak";
    if (transcript) await sendCustomerTurn(transcript, interrupted);
  };
  recognition.onerror = () => { isListening = false; setWaveformState("idle"); btnMic.textContent = "🎙️ Hold / Click to Speak"; };
  recognition.onend = () => { isListening = false; setWaveformState("idle"); btnMic.textContent = "🎙️ Hold / Click to Speak"; };
  recognition.start();
}

function stopMic() {
  if (recognition) { try { recognition.stop(); } catch {} }
  isListening = false;
  setWaveformState("idle");
  btnMic.textContent = "🎙️ Hold / Click to Speak";
}

async function runAutoDemoWalkthrough() {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  btnAutoDemo.disabled = true;
  btnAutoDemo.textContent = "🎬 Demo Running...";
  try {
    switchTab("simulator");
    document.getElementById("sim-direction").value = "outbound";
    document.getElementById("sim-language").value = "en";
    document.getElementById("sim-phone").value = "+91-9840991122";
    await startCall();
    await sleep(1600);
    await sendCustomerTurn("Hello, my name is Karthik. I was looking at jackets around 6000.", false);
    await sleep(1800);
    await sendCustomerTurn("தமிழில் பேசலாம். Actually I changed my mind, எனக்கு 55 ஆயிரம் லேப்டாப் வேண்டும்.", true);
    await sleep(1800);
    await sendCustomerTurn("நிச்சயமாக வாங்க விரும்புகிறேன். நாளை காலை 11 மணிக்கு அழைக்கவும்.", false);
    await sleep(1500);
    await endCurrentCall("completed");
    await sleep(1400);

    document.getElementById("sim-direction").value = "inbound";
    document.getElementById("sim-language").value = "hi";
    document.getElementById("sim-phone").value = "+91-9811002233";
    await startCall();
    await sleep(1300);
    await triggerSilenceEvent();
    await sleep(1300);
    await triggerSilenceEvent();
    await sleep(1300);
    await triggerSilenceEvent();
    await sleep(1400);

    switchTab("dashboard");
    await loadDashboard();
    if (activeCall?.id) await inspectCall(activeCall.id);
  } finally {
    btnAutoDemo.disabled = false;
    btnAutoDemo.textContent = "🎬 Auto-Play Demo";
  }
}

function startSilenceWatcher() {
  stopSilenceWatcher();
  silenceInterval = setInterval(() => {
    if (!activeCall || activeCall.status !== "active") return;
    if (!document.getElementById("auto-silence").checked || isSpeaking || isListening) return;
    silenceSeconds += 1;
    document.getElementById("silence-timer-label").textContent = `${silenceSeconds}s / 8s`;
    if (silenceSeconds >= 8) { silenceSeconds = 0; triggerSilenceEvent(); }
  }, 1000);
}

function resetSilenceTimer() {
  silenceSeconds = 0;
  document.getElementById("silence-timer-label").textContent = "0s / 8s";
}

function stopSilenceWatcher() {
  if (silenceInterval) clearInterval(silenceInterval);
  silenceInterval = null;
}

async function startOptionalAudioRecording() {
  if (!navigator.mediaDevices?.getUserMedia) return;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    recordedChunks = [];
    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (e) => { if (e.data.size > 0) recordedChunks.push(e.data); };
    mediaRecorder.start();
  } catch { mediaRecorder = null; }
}

async function stopAndUploadAudio(callId) {
  if (!mediaRecorder) return;
  await new Promise((resolve) => { mediaRecorder.onstop = resolve; mediaRecorder.stop(); });
  mediaRecorder.stream.getTracks().forEach((t) => t.stop());
  if (recordedChunks.length > 0 && !isStaticMode) {
    const blob = new Blob(recordedChunks, { type: "audio/webm" });
    await fetch(`/api/calls/${callId}/audio`, { method: "POST", body: blob });
  }
  mediaRecorder = null;
  recordedChunks = [];
}

document.getElementById("btn-refresh-dash").addEventListener("click", loadDashboard);
document.getElementById("btn-export-csv").addEventListener("click", () => {
  if (!isStaticMode) { window.location.href = "/api/calls/export.csv"; return; }
  downloadTextFile("veloracart_call_analytics.csv", window.StaticVoiceEngine.exportCsv(), "text/csv");
});
document.getElementById("btn-export-json").addEventListener("click", () => {
  if (!isStaticMode) { window.location.href = "/api/calls/export.json"; return; }
  downloadTextFile("veloracart_call_analytics.json", window.StaticVoiceEngine.exportJson(), "application/json");
});
function downloadTextFile(filename, content, mime) {
  const blob = new Blob([content], { type: mime });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}
document.getElementById("filter-search").addEventListener("input", loadCallsTable);
document.getElementById("filter-status").addEventListener("change", loadCallsTable);
document.getElementById("filter-direction").addEventListener("change", loadCallsTable);
document.getElementById("btn-close-inspector").addEventListener("click", () => {
  document.getElementById("call-inspector").classList.add("hidden");
});

async function loadDashboard() {
  const analytics = await api("/api/analytics");
  const kpis = [
    ["Total Calls", analytics.total_calls],
    ["Inbound / Outbound", `${analytics.inbound_calls} / ${analytics.outbound_calls}`],
    ["Conversion Qualification", `${analytics.qualification_rate_pct}%`],
    ["Avg Duration", `${analytics.avg_duration_sec}s`],
    ["Failed Calls", analytics.failed_calls],
    ["Interruptions Handled", analytics.total_interruptions],
  ];
  document.getElementById("kpi-grid").innerHTML = kpis
    .map(([label, val]) => `<div class="kpi-card"><div class="kpi-label">${label}</div><div class="kpi-value">${val}</div></div>`)
    .join("");

  renderBarChart("chart-qual", analytics.qualification_breakdown, "#10b981");
  renderBarChart("chart-fail", analytics.failure_reasons, "#ef4444");
  renderBarChart("chart-lang", analytics.language_breakdown, "#7c3aed");
  renderBarChart("chart-prod", analytics.product_breakdown, "#ec4899");
  await loadCallsTable();
}

function renderBarChart(containerId, dataMap, color) {
  const el = document.getElementById(containerId);
  const entries = Object.entries(dataMap || {});
  if (!entries.length) { el.innerHTML = `<div class="muted">No records yet.</div>`; return; }
  const maxVal = Math.max(1, ...entries.map(([, v]) => v));
  el.innerHTML = entries
    .map(([k, v]) => `<div class="bar-row"><div class="bar-head"><span>${escapeHtml(k)}</span><strong>${v}</strong></div><div class="bar-bg"><div class="bar-fill" style="width:${Math.round((v / maxVal) * 100)}%;background:${color}"></div></div></div>`)
    .join("");
}

async function loadCallsTable() {
  const params = new URLSearchParams();
  const search = document.getElementById("filter-search").value.trim();
  const status = document.getElementById("filter-status").value;
  const direction = document.getElementById("filter-direction").value;
  if (search) params.set("search", search);
  if (status) params.set("status", status);
  if (direction) params.set("direction", direction);

  const { calls } = await api(`/api/calls?${params.toString()}`);
  const tbody = document.getElementById("calls-tbody");
  if (!calls.length) {
    tbody.innerHTML = `<tr><td colspan="10" class="muted">No calls recorded yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = calls
    .map((c) => {
      const lead = c.lead || {};
      const statusBadge = c.status === "failed" ? "badge-fail" : c.status === "completed" ? "badge-hot" : "badge-info";
      return `<tr>
        <td><strong>${escapeHtml(c.id)}</strong></td>
        <td>${escapeHtml(c.direction)}</td>
        <td>${escapeHtml(lead.customer_name || "Shopper")}<br><span class="muted">${escapeHtml(c.customer_phone)}</span></td>
        <td>${escapeHtml(lead.requirement_label || "—")}<br><span class="muted">${escapeHtml(lead.budget_raw || "—")}</span></td>
        <td>${escapeHtml((c.languages_used || []).join(" → "))}</td>
        <td>${c.duration_sec}s</td>
        <td><span class="badge ${statusBadge}">${escapeHtml(c.status)}</span></td>
        <td>${escapeHtml(c.qualification_status)} (${c.qualification_score})</td>
        <td>${escapeHtml(c.failure_reason || c.next_action)}</td>
        <td><button class="btn btn-ghost" onclick="inspectCall('${c.id}')">View</button></td>
      </tr>`;
    })
    .join("");
}

async function inspectCall(callId) {
  const call = await api(`/api/calls/${callId}`);
  const box = document.getElementById("call-inspector");
  box.classList.remove("hidden");
  document.getElementById("inspector-title").textContent = `${call.id} — ${call.qualification_status}`;
  document.getElementById("btn-inspector-share").onclick = () => {
    const base = window.location.href.split("?")[0];
    const url = isStaticMode ? `${base}?call=${call.id}` : `${window.location.origin}/call/${call.id}`;
    navigator.clipboard?.writeText(url);
    alert(`Direct link copied:\n${url}`);
  };
  const audioHtml = call.audio_filename && !isStaticMode
    ? `<p><strong>Permitted Audio Recording:</strong><br><audio controls src="/api/calls/${call.id}/audio"></audio></p>`
    : `<p class="muted">Audio recording: ${call.recording_permitted ? "Permitted (text simulation)" : "Not permitted"}</p>`;
  const turnsHtml = (call.turns || [])
    .map((t) => `<div class="msg msg-${t.speaker}"><div class="msg-meta"><span>${t.speaker.toUpperCase()} • ${t.language.toUpperCase()} • ${t.event_type}${t.interrupted ? " • BARGE-IN" : ""}</span></div><div>${escapeHtml(t.text)}</div></div>`)
    .join("");
  document.getElementById("inspector-body").innerHTML = `
    <p><strong>Summary:</strong> ${escapeHtml(call.summary || "")}</p>
    ${audioHtml}
    <div class="transcript-log" style="max-height:360px">${turnsHtml}</div>
  `;
  box.scrollIntoView({ behavior: "smooth" });
}
window.inspectCall = inspectCall;

document.getElementById("btn-run-all-scenarios").addEventListener("click", async () => {
  const banner = document.getElementById("scenario-summary-banner");
  banner.classList.remove("hidden");
  banner.textContent = "Running all 18 e-commerce conversation scenarios...";
  const res = await api("/api/scenarios/run", { method: "POST", body: JSON.stringify({}) });
  banner.textContent = `Executed ${res.total} scenarios: ${res.passed} PASSED, ${res.failed} FAILED.`;
  renderScenarios(res.results);
});

async function loadScenarios() {
  const { scenarios } = await api("/api/scenarios");
  renderScenarios(scenarios.map((s) => ({ ...s, status: "pending" })));
}

function renderScenarios(items) {
  document.getElementById("scenarios-grid").innerHTML = items
    .map((s) => {
      const badgeCls = s.passed === true ? "badge-pass" : s.passed === false ? "badge-fail" : "badge-info";
      const badgeTxt = s.passed === true ? "PASS" : s.passed === false ? "FAIL" : "READY";
      const inspectBtn = s.call_id ? `<button class="btn btn-ghost" onclick="switchTab('dashboard'); inspectCall('${s.call_id}')">Inspect Call</button>` : "";
      return `<div class="scenario-card">
        <div class="card-header"><strong>${escapeHtml(s.id)}: ${escapeHtml(s.title)}</strong><span class="badge ${badgeCls}">${badgeTxt}</span></div>
        <div class="muted">${escapeHtml(s.description)}</div>
        <div class="btn-row"><button class="btn btn-primary" onclick="runSingleScenario('${s.id}')">▶ Run</button>${inspectBtn}</div>
        ${s.details ? `<div class="muted">${escapeHtml(s.details)}</div>` : ""}
      </div>`;
    })
    .join("");
}

async function runSingleScenario(id) {
  const res = await api("/api/scenarios/run", { method: "POST", body: JSON.stringify({ scenario_id: id }) });
  const banner = document.getElementById("scenario-summary-banner");
  banner.classList.remove("hidden");
  banner.textContent = `${res.id} (${res.title}): ${res.passed ? "PASSED" : "FAILED"} — ${res.details}`;
  if (res.call_id) { switchTab("dashboard"); await inspectCall(res.call_id); }
}
window.runSingleScenario = runSingleScenario;
window.switchTab = switchTab;

async function loadRulesEditor() {
  const rules = await api("/api/rules");
  document.getElementById("rules-editor").value = JSON.stringify(rules, null, 2);
}

document.getElementById("btn-save-rules").addEventListener("click", async () => {
  const msg = document.getElementById("rules-save-msg");
  try {
    const parsed = JSON.parse(document.getElementById("rules-editor").value);
    await api("/api/rules", { method: "PUT", body: JSON.stringify(parsed) });
    msg.textContent = "Rules saved and existing shopper leads re-scored successfully.";
  } catch (e) { msg.textContent = `Invalid JSON: ${e.message}`; }
});

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
}
