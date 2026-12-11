/**
 * SMARTSTEP CARE - Accessible Frontend Controller (Vanilla JS)
 * Connects directly to the Python backend (/api/*) and browser Web Speech API.
 */

const SECTION_TITLES = {
  dashboard: "Dashboard",
  voice: "AI Voice Assistant",
  routine: "Daily Routine",
  memory: "Personal Memory",
  footwear: "Smart Footwear",
  safety: "Safety Status",
  activity: "Agent Activity",
};

const appState = {
  activeSection: "dashboard",
  taskFilter: "all",
  memorySearch: "",
  tasks: [],
  taskSummary: { total: 0, pending: 0, completed: 0 },
  notes: [],
  taskHistory: [],
  footwear: null,
  scenarios: [],
  agentLogs: [],
  chatHistory: [],
  lastResponseText: "",
  recognition: null,
  isListening: false,
};

// -----------------------------------------------------------------------------
// Helpers & Accessibility Announcements
// -----------------------------------------------------------------------------

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function announce(message) {
  const el = document.getElementById("sr-announcer");
  if (el) {
    el.textContent = message;
  }
}

function speakText(text) {
  if (!text || !("speechSynthesis" in window)) {
    return;
  }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 0.96;
  utterance.pitch = 1.0;
  window.speechSynthesis.speak(utterance);
}

async function apiRequest(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok || data.success === false) {
    const errMsg = data.error || `Request failed (${res.status})`;
    const err = new Error(errMsg);
    err.payload = data;
    throw err;
  }
  return data;
}

function applyServerState(stateObj) {
  if (!stateObj) return;
  appState.tasks = stateObj.tasks || [];
  appState.taskSummary = stateObj.task_summary || { total: 0, pending: 0, completed: 0 };
  appState.notes = stateObj.notes || [];
  appState.taskHistory = stateObj.task_history || [];
  appState.footwear = stateObj.footwear || null;
  appState.scenarios = stateObj.scenarios || [];
  appState.agentLogs = stateObj.agent_logs || [];
  renderAll();
}

// -----------------------------------------------------------------------------
// Navigation
// -----------------------------------------------------------------------------

function switchSection(sectionId) {
  if (!SECTION_TITLES[sectionId]) return;
  appState.activeSection = sectionId;

  document.querySelectorAll(".view-section").forEach((sec) => {
    const match = sec.id === `section-${sectionId}`;
    sec.hidden = !match;
    sec.classList.toggle("is-visible", match);
  });

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    const active = btn.dataset.section === sectionId;
    btn.classList.toggle("is-active", active);
    if (active) {
      btn.setAttribute("aria-current", "page");
    } else {
      btn.removeAttribute("aria-current");
    }
  });

  const titleEl = document.getElementById("topbar-section-title");
  if (titleEl) {
    titleEl.textContent = SECTION_TITLES[sectionId];
  }

  closeMobileSidebar();
  announce(`Opened ${SECTION_TITLES[sectionId]} section.`);
}

function openMobileSidebar() {
  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  const toggle = document.getElementById("menu-toggle");
  sidebar.classList.add("is-open");
  backdrop.hidden = false;
  toggle.setAttribute("aria-expanded", "true");
}

function closeMobileSidebar() {
  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  const toggle = document.getElementById("menu-toggle");
  sidebar.classList.remove("is-open");
  backdrop.hidden = true;
  toggle.setAttribute("aria-expanded", "false");
}

// -----------------------------------------------------------------------------
// Renderers
// -----------------------------------------------------------------------------

function renderAll() {
  renderDashboard();
  renderRoutine();
  renderMemory();
  renderFootwear();
  renderSafety();
  renderActivity();
  renderChat();
}

function renderDashboard() {
  document.getElementById("kpi-pending").textContent = appState.taskSummary.pending;
  document.getElementById("kpi-completed").textContent = appState.taskSummary.completed;
  document.getElementById("kpi-notes").textContent = appState.notes.length;

  if (appState.footwear) {
    document.getElementById("kpi-safety").textContent = appState.footwear.safety_status;
    document.getElementById("kpi-battery").textContent =
      `Simulated Demo · ${appState.footwear.battery_percent}% Battery`;
  }

  const pendingList = document.getElementById("dashboard-pending-list");
  const pending = appState.tasks.filter((t) => t.status === "pending").slice(0, 5);
  if (pending.length === 0) {
    pendingList.innerHTML = `<li class="empty-state">All scheduled tasks are completed.</li>`;
  } else {
    pendingList.innerHTML = pending
      .map(
        (t) => `
        <li>
          <div>
            <div class="item-title">${escapeHtml(t.title)}</div>
            <div class="item-meta">${escapeHtml(t.scheduled_time)} · Pending</div>
          </div>
          <button type="button" class="btn btn-sm btn-teal" data-complete-id="${t.id}">
            Complete
          </button>
        </li>
      `
      )
      .join("");
  }

  const notesList = document.getElementById("dashboard-notes-list");
  const recentNotes = appState.notes.slice(0, 4);
  if (recentNotes.length === 0) {
    notesList.innerHTML = `<li class="empty-state">No personal memory notes saved yet.</li>`;
  } else {
    notesList.innerHTML = recentNotes
      .map(
        (n) => `
        <li>
          <div>
            <div class="item-title">${escapeHtml(n.title)}</div>
            <div class="item-meta">${escapeHtml(n.content)}</div>
          </div>
        </li>
      `
      )
      .join("");
  }
}

function renderRoutine() {
  const listEl = document.getElementById("routine-task-list");
  const filtered = appState.tasks.filter((t) =>
    appState.taskFilter === "all" ? true : t.status === appState.taskFilter
  );

  if (filtered.length === 0) {
    listEl.innerHTML = `<div class="empty-state">No tasks match the selected filter.</div>`;
  } else {
    listEl.innerHTML = filtered
      .map((t) => {
        const isDone = t.status === "completed";
        const statusText = isDone ? "Completed" : "Pending";
        const noteSuffix = t.notes ? ` · ${escapeHtml(t.notes)}` : "";
        return `
          <div class="task-row ${isDone ? "is-completed" : ""}">
            <div class="task-info">
              <div class="task-title-line">${escapeHtml(t.title)}</div>
              <div class="item-meta">${escapeHtml(t.scheduled_time)} · ${statusText}${noteSuffix}</div>
            </div>
            <div class="task-actions">
              ${
                isDone
                  ? `<button type="button" class="btn btn-sm btn-outline" data-reopen-id="${t.id}">Mark Pending</button>`
                  : `<button type="button" class="btn btn-sm btn-teal" data-complete-id="${t.id}">Mark Completed</button>`
              }
              <button type="button" class="btn btn-sm btn-danger" data-delete-task-id="${t.id}">
                Delete
              </button>
            </div>
          </div>
        `;
      })
      .join("");
  }

  const historyEl = document.getElementById("task-history-list");
  if (appState.taskHistory.length === 0) {
    historyEl.innerHTML = `<li class="empty-state">No task history recorded yet.</li>`;
  } else {
    historyEl.innerHTML = appState.taskHistory
      .slice(0, 12)
      .map(
        (h) => `
        <li>
          <div>
            <div class="item-title">${escapeHtml(h.task_title)} · ${escapeHtml(h.action)}</div>
            <div class="item-meta">${escapeHtml(h.details)}</div>
          </div>
          <span class="activity-time">${escapeHtml(h.timestamp)}</span>
        </li>
      `
      )
      .join("");
  }
}

function renderMemory() {
  const container = document.getElementById("memory-notes-list");
  const q = appState.memorySearch.trim().toLowerCase();
  const filtered = appState.notes.filter((n) => {
    if (!q) return true;
    return `${n.title} ${n.content} ${n.category}`.toLowerCase().includes(q);
  });

  if (filtered.length === 0) {
    container.innerHTML = `<div class="empty-state">No saved memories match your search.</div>`;
    return;
  }

  container.innerHTML = filtered
    .map(
      (n) => `
      <article class="memory-card">
        <div>
          <div class="item-title">${escapeHtml(n.title)}</div>
          <div class="item-meta">${escapeHtml(n.category)} · Saved ${escapeHtml(n.created_at)}</div>
        </div>
        <p class="memory-content">${escapeHtml(n.content)}</p>
        <div class="memory-actions">
          <button type="button" class="btn btn-sm btn-outline" data-speak-note="${escapeHtml(n.content)}">
            Read Aloud
          </button>
          <button type="button" class="btn btn-sm btn-danger" data-delete-note-id="${n.id}">
            Delete
          </button>
        </div>
      </article>
    `
    )
    .join("");
}

function renderFootwear() {
  const s = appState.footwear;
  if (!s) return;

  const scenarioBar = document.getElementById("scenario-buttons");
  scenarioBar.innerHTML = appState.scenarios
    .map(
      (sc) => `
      <button
        type="button"
        class="scenario-btn ${sc.id === s.scenario_id ? "is-active" : ""}"
        data-scenario-id="${escapeHtml(sc.id)}"
      >
        ${escapeHtml(sc.label)}
      </button>
    `
    )
    .join("");

  document.getElementById("val-front").textContent = `${s.front_distance_cm} cm`;
  document.getElementById("val-left").textContent = `${s.left_distance_cm} cm`;
  document.getElementById("val-right").textContent = `${s.right_distance_cm} cm`;
  document.getElementById("val-pressure").textContent = s.pressure_status;
  document.getElementById("val-motion").textContent = s.motion_status;
  document.getElementById("val-battery").textContent = `${s.battery_percent}%`;
  document.getElementById("val-safety").textContent = s.safety_status;
  document.getElementById("val-guidance").textContent = s.guidance;

  // Update interactive SVG sensor arcs and text
  document.getElementById("svg-txt-front").textContent = `Front: ${s.front_distance_cm} cm`;
  document.getElementById("svg-txt-left").textContent = `Left: ${s.left_distance_cm} cm`;
  document.getElementById("svg-txt-right").textContent = `Right: ${s.right_distance_cm} cm`;
  document.getElementById("svg-txt-battery").textContent = `${s.battery_percent}% BAT`;

  document
    .getElementById("svg-arc-front")
    .setAttribute("stroke", s.front_distance_cm < 60 ? "#B91C1C" : "#0F766E");
  document
    .getElementById("svg-arc-left")
    .setAttribute("stroke", s.left_distance_cm < 50 ? "#B91C1C" : "#0F766E");
  document
    .getElementById("svg-arc-right")
    .setAttribute("stroke", s.right_distance_cm < 50 ? "#B91C1C" : "#0F766E");
}

function renderSafety() {
  const s = appState.footwear;
  if (!s) return;

  const box = document.getElementById("safety-summary-box");
  box.classList.remove("level-safe", "level-warning", "level-critical");
  box.classList.add(`level-${s.alert_level || "safe"}`);

  document.getElementById("safety-status-label").textContent = s.safety_status;
  document.getElementById("safety-scenario-meta").textContent =
    `Scenario: ${s.scenario_label} · ${s.source_notice}`;
  document.getElementById("safety-guidance-text").textContent = s.guidance;
}

function renderActivity() {
  const feed = document.getElementById("agent-activity-feed");
  if (!appState.agentLogs || appState.agentLogs.length === 0) {
    feed.innerHTML =
      `<div class="empty-state">No agent activity recorded yet. Send a message to the AI Voice Assistant to see real Python agent execution steps.</div>`;
    return;
  }

  // Group logs by request_id while preserving newest-first request order
  const groups = [];
  const groupMap = new Map();
  for (const log of appState.agentLogs) {
    if (!groupMap.has(log.request_id)) {
      const grp = { request_id: log.request_id, timestamp: log.timestamp, steps: [] };
      groupMap.set(log.request_id, grp);
      groups.push(grp);
    }
    groupMap.get(log.request_id).steps.push(log);
  }

  feed.innerHTML = groups
    .map((grp) => {
      const ordered = [...grp.steps].sort((a, b) => a.step_order - b.step_order);
      return `
        <div class="activity-group">
          <div class="activity-group-head">
            <span>Request <span class="mono">${escapeHtml(grp.request_id)}</span></span>
            <span>${escapeHtml(grp.timestamp)}</span>
          </div>
          <ul class="activity-steps">
            ${ordered
              .map(
                (st) => `
                <li class="activity-step">
                  <span class="activity-agent">${escapeHtml(st.agent)}</span>
                  <span class="activity-desc">${escapeHtml(st.description)}</span>
                  <span class="activity-time">${escapeHtml(st.timestamp)}</span>
                </li>
              `
              )
              .join("")}
          </ul>
        </div>
      `;
    })
    .join("");
}

function renderChat() {
  const stream = document.getElementById("chat-messages");
  if (appState.chatHistory.length === 0) {
    stream.innerHTML =
      `<div class="empty-state">No messages yet. Click "Start Listening" or choose one of the example buttons above to talk with SMARTSTEP CARE.</div>`;
    return;
  }

  stream.innerHTML = appState.chatHistory
    .map((entry) => {
      const isUser = entry.role === "user";
      const meta = isUser
        ? "You"
        : `Supervisor Agent · Handled by ${escapeHtml(entry.agent || "Assistant")}`;
      const traceSummary =
        !isUser && entry.functions && entry.functions.length > 0
          ? `<div class="chat-trace-note">Real Python functions executed: ${escapeHtml(entry.functions.join(", "))}</div>`
          : "";

      return `
        <div class="chat-entry ${isUser ? "is-user" : ""}">
          <div class="chat-meta">${meta}</div>
          <div class="chat-body">${escapeHtml(entry.text)}</div>
          ${traceSummary}
        </div>
      `;
    })
    .join("");
}

// -----------------------------------------------------------------------------
// Multi-Agent Chat & Voice Interaction
// -----------------------------------------------------------------------------

async function sendToSupervisor(messageText, options = { navigateToVoice: false }) {
  const clean = (messageText || "").trim();
  if (!clean) return;

  if (options.navigateToVoice) {
    switchSection("voice");
  }

  const sendBtn = document.getElementById("btn-send-chat");
  const statusBar = document.getElementById("voice-status-bar");
  sendBtn.disabled = true;
  statusBar.textContent = "Supervisor Agent is routing your request...";

  appState.chatHistory.push({ role: "user", text: clean });
  renderChat();

  try {
    const historyPayload = appState.chatHistory.slice(-8, -1).map((m) => ({
      role: m.role,
      text: m.text,
    }));
    const data = await apiRequest("/api/chat", {
      method: "POST",
      body: JSON.stringify({ message: clean, history: historyPayload }),
    });

    const executedFns = (data.trace || [])
      .filter((step) => step.action_type === "function_call")
      .map((step) => step.description.replace("Executed Python function ", ""));

    appState.lastResponseText = data.response || "";
    appState.chatHistory.push({
      role: "assistant",
      agent: data.agent,
      text: data.response,
      functions: executedFns,
    });

    if (data.state) {
      applyServerState(data.state);
    } else {
      renderChat();
    }

    statusBar.textContent = `Handled by ${data.agent}. Ready for your next request.`;
    announce(data.response);

    const autoSpeak = document.getElementById("auto-speak-toggle").checked;
    if (autoSpeak && data.response) {
      speakText(data.response);
    }
  } catch (err) {
    const errorMsg = err.message || "Unable to reach the assistant right now.";
    appState.chatHistory.push({
      role: "assistant",
      agent: "System Notice",
      text: errorMsg,
      functions: [],
    });
    if (err.payload && err.payload.state) {
      applyServerState(err.payload.state);
    } else {
      renderChat();
    }
    statusBar.textContent = errorMsg;
    announce(errorMsg);
  } finally {
    sendBtn.disabled = false;
  }
}

function setupSpeechRecognition() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  const startBtn = document.getElementById("btn-start-listening");
  const stopBtn = document.getElementById("btn-stop-listening");
  const statusBar = document.getElementById("voice-status-bar");

  if (!SpeechRec) {
    startBtn.disabled = true;
    stopBtn.disabled = true;
    statusBar.textContent =
      "Voice recognition is not supported in this browser. Please type your request below.";
    return;
  }

  const recognition = new SpeechRec();
  recognition.lang = "en-US";
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;
  appState.recognition = recognition;

  recognition.onstart = () => {
    appState.isListening = true;
    startBtn.disabled = true;
    stopBtn.disabled = false;
    statusBar.classList.add("is-listening");
    statusBar.textContent = "Listening... Speak clearly now.";
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    document.getElementById("assistant-input").value = transcript;
    statusBar.textContent = `Heard: "${transcript}"`;
    sendToSupervisor(transcript);
  };

  recognition.onerror = (event) => {
    statusBar.classList.remove("is-listening");
    statusBar.textContent = `Voice input stopped (${event.error}). You can type below anytime.`;
    appState.isListening = false;
    startBtn.disabled = false;
    stopBtn.disabled = true;
  };

  recognition.onend = () => {
    appState.isListening = false;
    startBtn.disabled = false;
    stopBtn.disabled = true;
    statusBar.classList.remove("is-listening");
  };

  startBtn.addEventListener("click", () => {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    try {
      recognition.start();
    } catch {
      // Ignore if already started
    }
  });

  stopBtn.addEventListener("click", () => {
    try {
      recognition.stop();
    } catch {
      // Ignore if already stopped
    }
  });
}

// -----------------------------------------------------------------------------
// Event Wiring
// -----------------------------------------------------------------------------

function wireEvents() {
  // Navigation
  document.addEventListener("click", (ev) => {
    const navTrigger = ev.target.closest("[data-section]");
    if (navTrigger) {
      switchSection(navTrigger.dataset.section);
      return;
    }

    const completeBtn = ev.target.closest("[data-complete-id]");
    if (completeBtn) {
      const id = completeBtn.dataset.completeId;
      apiRequest(`/api/tasks/${id}/complete`, { method: "POST" })
        .then((res) => {
          applyServerState(res.state);
          announce(res.message || "Task completed.");
        })
        .catch((err) => announce(err.message));
      return;
    }

    const reopenBtn = ev.target.closest("[data-reopen-id]");
    if (reopenBtn) {
      const id = reopenBtn.dataset.reopenId;
      apiRequest(`/api/tasks/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "pending" }),
      })
        .then((res) => {
          applyServerState(res.state);
          announce("Task marked pending.");
        })
        .catch((err) => announce(err.message));
      return;
    }

    const delTaskBtn = ev.target.closest("[data-delete-task-id]");
    if (delTaskBtn) {
      const id = delTaskBtn.dataset.deleteTaskId;
      apiRequest(`/api/tasks/${id}`, { method: "DELETE" })
        .then((res) => {
          applyServerState(res.state);
          announce(res.message || "Task deleted.");
        })
        .catch((err) => announce(err.message));
      return;
    }

    const delNoteBtn = ev.target.closest("[data-delete-note-id]");
    if (delNoteBtn) {
      const id = delNoteBtn.dataset.deleteNoteId;
      apiRequest(`/api/notes/${id}`, { method: "DELETE" })
        .then((res) => {
          applyServerState(res.state);
          announce(res.message || "Memory note deleted.");
        })
        .catch((err) => announce(err.message));
      return;
    }

    const speakNoteBtn = ev.target.closest("[data-speak-note]");
    if (speakNoteBtn) {
      speakText(speakNoteBtn.dataset.speakNote);
      return;
    }

    const scenarioBtn = ev.target.closest("[data-scenario-id]");
    if (scenarioBtn) {
      const scenarioId = scenarioBtn.dataset.scenarioId;
      apiRequest("/api/footwear/scenario", {
        method: "POST",
        body: JSON.stringify({ scenario_id: scenarioId }),
      })
        .then((res) => {
          applyServerState(res.state);
          const s = res.state.footwear;
          announce(`Simulated scenario changed to ${s.scenario_label}. ${s.safety_status}.`);
        })
        .catch((err) => announce(err.message));
      return;
    }

    const filterBtn = ev.target.closest("[data-task-filter]");
    if (filterBtn) {
      appState.taskFilter = filterBtn.dataset.taskFilter;
      document.querySelectorAll("[data-task-filter]").forEach((btn) => {
        const active = btn.dataset.taskFilter === appState.taskFilter;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-selected", active ? "true" : "false");
      });
      renderRoutine();
      return;
    }

    const exampleBtn = ev.target.closest("[data-prompt]");
    if (exampleBtn) {
      const prompt = exampleBtn.dataset.prompt;
      document.getElementById("assistant-input").value = prompt;
      sendToSupervisor(prompt);
    }
  });

  // Mobile sidebar
  document.getElementById("menu-toggle").addEventListener("click", openMobileSidebar);
  document.getElementById("sidebar-backdrop").addEventListener("click", closeMobileSidebar);

  // Topbar primary button
  document.getElementById("topbar-voice-btn").addEventListener("click", () => {
    switchSection("voice");
    document.getElementById("assistant-input").focus();
  });

  // Dashboard quick ask & speak summary
  document.getElementById("dashboard-quick-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const input = document.getElementById("dashboard-quick-input");
    const msg = input.value.trim();
    if (!msg) return;
    input.value = "";
    sendToSupervisor(msg, { navigateToVoice: true });
  });

  document.getElementById("dashboard-speak-summary").addEventListener("click", () => {
    const s = appState.footwear;
    const summary = `You have ${appState.taskSummary.pending} pending tasks and ${appState.notes.length} saved memory notes. Simulated footwear safety status is ${s ? s.safety_status : "normal"}.`;
    speakText(summary);
    announce(summary);
  });

  // Assistant chat form & voice speak buttons
  document.getElementById("assistant-chat-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const input = document.getElementById("assistant-input");
    const msg = input.value.trim();
    if (!msg) return;
    input.value = "";
    sendToSupervisor(msg);
  });

  document.getElementById("btn-speak-response").addEventListener("click", () => {
    if (appState.lastResponseText) {
      speakText(appState.lastResponseText);
    } else {
      speakText("There is no assistant response yet. Please ask a question first.");
    }
  });

  document.getElementById("btn-repeat-response").addEventListener("click", () => {
    if (appState.lastResponseText) {
      speakText(appState.lastResponseText);
    } else {
      speakText("Nothing to repeat yet.");
    }
  });

  document.getElementById("btn-clear-chat").addEventListener("click", () => {
    appState.chatHistory = [];
    appState.lastResponseText = "";
    renderChat();
  });

  // Add Task form
  document.getElementById("add-task-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const title = document.getElementById("task-title-input").value.trim();
    const scheduled_time = document.getElementById("task-time-input").value.trim() || "Anytime";
    const notes = document.getElementById("task-notes-input").value.trim();
    if (!title) return;

    try {
      const res = await apiRequest("/api/tasks", {
        method: "POST",
        body: JSON.stringify({ title, scheduled_time, notes }),
      });
      ev.target.reset();
      applyServerState(res.state);
      announce(res.message || "Task added.");
    } catch (err) {
      announce(err.message);
    }
  });

  // Add Memory Note form & Search
  document.getElementById("add-note-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const title = document.getElementById("note-title-input").value.trim();
    const category = document.getElementById("note-category-input").value;
    const content = document.getElementById("note-content-input").value.trim();
    if (!title || !content) return;

    try {
      const res = await apiRequest("/api/notes", {
        method: "POST",
        body: JSON.stringify({ title, category, content }),
      });
      ev.target.reset();
      applyServerState(res.state);
      announce(res.message || "Memory saved.");
    } catch (err) {
      announce(err.message);
    }
  });

  document.getElementById("memory-search-input").addEventListener("input", (ev) => {
    appState.memorySearch = ev.target.value;
    renderMemory();
  });

  // Ask Safety Agent button
  document.getElementById("btn-ask-safety-agent").addEventListener("click", async () => {
    const btn = document.getElementById("btn-ask-safety-agent");
    const outBox = document.getElementById("safety-agent-output");
    btn.disabled = true;
    outBox.hidden = false;
    outBox.textContent = "SmartStep Safety Agent is analyzing simulated sensor readings...";

    try {
      const data = await apiRequest("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          message: "Analyze my current SmartStep footwear obstacle and battery status.",
          history: [],
        }),
      });
      outBox.textContent = data.response || "Safety check complete.";
      appState.lastResponseText = data.response || "";
      if (data.state) applyServerState(data.state);
      if (document.getElementById("auto-speak-toggle").checked && data.response) {
        speakText(data.response);
      }
    } catch (err) {
      outBox.textContent = err.message;
    } finally {
      btn.disabled = false;
    }
  });

  // Agent Activity refresh & clear
  document.getElementById("btn-refresh-activity").addEventListener("click", async () => {
    try {
      const data = await apiRequest("/api/state");
      applyServerState(data.state);
      announce("Agent activity refreshed.");
    } catch (err) {
      announce(err.message);
    }
  });

  document.getElementById("btn-clear-activity").addEventListener("click", async () => {
    try {
      const data = await apiRequest("/api/activity", { method: "DELETE" });
      applyServerState(data.state);
      announce("Agent activity log cleared.");
    } catch (err) {
      announce(err.message);
    }
  });
}

// -----------------------------------------------------------------------------
// Initialization
// -----------------------------------------------------------------------------

async function initApp() {
  wireEvents();
  setupSpeechRecognition();
  try {
    const data = await apiRequest("/api/state");
    applyServerState(data.state);
  } catch (err) {
    announce(`Could not load initial application state: ${err.message}`);
  }
}

document.addEventListener("DOMContentLoaded", initApp);
