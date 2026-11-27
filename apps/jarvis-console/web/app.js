const tabs = document.querySelectorAll(".tab-button");
const panels = document.querySelectorAll(".tab-panel");
const commandInput = document.getElementById("commandInput");
const suggestButton = document.getElementById("suggestButton");
const suggestionBox = document.getElementById("suggestionBox");
const statusText = document.getElementById("statusText");
const nextActionText = document.getElementById("nextActionText");
const skillGrid = document.getElementById("skillGrid");
const skillDetail = document.getElementById("skillDetail");
const tasksDetails = document.getElementById("tasksDetails");
const refreshOverviewButton = document.getElementById("refreshOverviewButton");
const historyDetails = document.getElementById("historyDetails");
const refreshHistoryButton = document.getElementById("refreshHistoryButton");
const voiceTranscriptInput = document.getElementById("voiceTranscriptInput");
const prepareVoiceButton = document.getElementById("prepareVoiceButton");
const pasteVoiceButton = document.getElementById("pasteVoiceButton");
const clearVoiceButton = document.getElementById("clearVoiceButton");
const voiceResultBox = document.getElementById("voiceResultBox");

let registrySkills = [];
let selectedSkillId = "";
let recommendedSkillId = "";
let registryLoadPromise = null;
let lastVoiceCandidateData = null;
let createLocalTaskToken = "";
let createLocalTaskConfirmation = "";
let createLocalTaskBusy = false;
let createLocalTaskLastReceipt = null;
let taskTransitionToken = "";
let taskTransitionConfirmation = "";
let taskTransitionTaskId = "";
let taskTransitionBusy = false;
let taskTransitionLastReceipt = null;
let completionEvidenceToken = "";
let completionEvidenceConfirmation = "";
let completionEvidenceTaskId = "";
let completionEvidenceBusy = false;
let completionEvidenceLastReceipt = null;
const COMPLETION_EVIDENCE_EMPTY_MESSAGE = (
  "Enter completion evidence before Record Evidence. Nothing was sent or recorded."
);
let overviewRequestGeneration = 0;
let overviewSettledGeneration = 0;
let overviewHasRendered = false;
const HTTP_STATUS_OK = 200;
const LOCAL_URL_PREFIX = "http:" + "//127.0.0.1";
const LOCAL_URL_PROTOCOL = "http:";
const LOCAL_URL_HOSTNAME = "127.0.0.1";

function activateTab(tabId) {
  tabs.forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === tabId);
  });
  panels.forEach((panel) => {
    panel.classList.toggle("hidden", panel.id !== `tab-${tabId}`);
  });
  if (tabId === "skills" && recommendedSkillId) {
    loadSkillDetail(recommendedSkillId);
  }
  if (tabId === "tasks") {
    return loadOverview();
  }
  if (tabId === "history") {
    loadHistory();
  }
  if (tabId === "progress" && !progressSource) {
    startProgressStream();
  }
}

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function truncateText(value, maxChars) {
  const text = String(value || "").trim();
  if (text.length <= maxChars) {
    return text;
  }
  return `${text.slice(0, Math.max(0, maxChars - 1)).trim()}...`;
}

function listMarkup(items, emptyText) {
  if (!items || !items.length) {
    return `<p class="muted">${escapeHtml(emptyText)}</p>`;
  }
  return `<ul class="metadata-list">${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
}

function copyCommandLabel(label) {
  const labels = {
    "Git Bash": "Copy Git Bash",
    PowerShell: "Copy PowerShell",
  };
  return labels[label] || `Copy ${label}`;
}

function localOnlyUrl(value) {
  const url = String(value || "").trim();
  try {
    const parsed = new URL(url);
    if (parsed.protocol === LOCAL_URL_PROTOCOL && parsed.hostname === LOCAL_URL_HOSTNAME) {
      return url.startsWith(LOCAL_URL_PREFIX) ? url : "";
    }
  } catch (_error) {
    return "";
  }
  return "";
}

function skillById(skillId) {
  return registrySkills.find((item) => item.skill_id === skillId);
}

function commandRow(label, command, copyable) {
  if (!command) {
    return "";
  }
  const copyLabel = copyCommandLabel(label);
  const copyButton = copyable
    ? `<button class="copy-command" type="button" data-command="${escapeHtml(command)}" aria-label="${escapeHtml(copyLabel)}">${escapeHtml(copyLabel)}</button>`
    : "";
  return `
    <div class="command-row">
      <div class="command-row-header">
        <span class="command-label">${escapeHtml(label)}</span>
        ${copyButton}
      </div>
      <code>${escapeHtml(command)}</code>
    </div>
  `;
}

function commandMarkup(commands, options = {}) {
  if (!commands) {
    return "<p class=\"muted\">No command. Choose manually or refine the request.</p>";
  }

  const gitBash = commands.git_bash || "";
  const powershell = commands.powershell || "";
  if (!gitBash && !powershell) {
    return "<p class=\"muted\">No command yet. This skill is a proposal or placeholder.</p>";
  }

  return [
    commandRow("Git Bash", gitBash, Boolean(options.copyable)),
    commandRow("PowerShell", powershell, Boolean(options.copyable)),
  ].join("");
}

function handoffStepsForSkill(skill, localUrl) {
  const registeredSteps = Array.isArray(skill?.handoff_steps)
    ? skill.handoff_steps.filter((step) => String(step || "").trim())
    : [];
  if (registeredSteps.length) {
    return registeredSteps;
  }
  return [
    "Copy Git Bash or PowerShell command.",
    "Run it in your terminal.",
    localUrl ? "Open the local URL after the server starts." : "Follow the copied command output.",
  ];
}

function copyNextActionForHandoff(handoffSteps, localUrl) {
  if (localUrl) {
    return "Run it in your terminal, then open the local URL.";
  }
  const thirdStep = handoffSteps[2] || "follow the copied command output.";
  return `Run it in your terminal, then ${thirdStep.charAt(0).toLowerCase()}${thirdStep.slice(1)}`;
}

function actionGuideMarkup(items) {
  if (!items || !items.length) {
    return "<p class=\"muted\">No action guide registered.</p>";
  }
  return `<ol class="action-guide">${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ol>`;
}

function suggestedActionPanel(data, skill) {
  const commands = data.commands || skill?.commands || {};
  const localUrl = localOnlyUrl(skill?.local_url);
  const gitBash = commands.git_bash || "";
  const powershell = commands.powershell || "";
  const handoffSteps = handoffStepsForSkill(skill, localUrl);
  const copyNextAction = copyNextActionForHandoff(handoffSteps, localUrl);
  const registeredSafetyNotes = Array.isArray(skill?.safety_notes)
    ? skill.safety_notes.filter((note) => String(note || "").trim())
    : [];
  const localUrlButton = localUrl
    ? `<button class="secondary-action open-local-url" type="button" data-local-url="${escapeHtml(localUrl)}">Open Local URL</button>`
    : "";
  const localUrlMarkup = localUrl
    ? `
      <div class="suggestion-url">
        <span>Local URL</span>
        <code>${escapeHtml(localUrl)}</code>
        <p class="muted">This only opens the URL. It does not start the server. Run the command first if the page does not load.</p>
      </div>
    `
    : "";

  return `
    <section class="suggestion-action-panel" aria-label="Suggested skill action panel">
      <h4>Suggested Skill Action Panel</h4>
      <p><strong>Recommended skill:</strong> ${escapeHtml(data.display_name || data.recommended_skill)}</p>
      <p><strong>Why this skill was recommended:</strong> ${escapeHtml(data.reason)}</p>
      <p><strong>Next action:</strong> ${escapeHtml(data.suggested_next_action)}</p>
      <div class="handoff-hint" aria-label="Next handoff">
        <strong>Next handoff</strong>
        <ol>
          ${handoffSteps.map((step) => `<li>${escapeHtml(step)}</li>`).join("")}
        </ol>
      </div>
      <div class="command-list">${commandMarkup(commands)}</div>
      ${localUrlMarkup}
      <div class="suggestion-actions">
        ${gitBash ? `<button class="copy-command" type="button" data-command="${escapeHtml(gitBash)}" data-copy-next-action="${escapeHtml(copyNextAction)}" aria-label="Copy Git Bash">Copy Git Bash</button>` : ""}
        ${powershell ? `<button class="copy-command" type="button" data-command="${escapeHtml(powershell)}" data-copy-next-action="${escapeHtml(copyNextAction)}" aria-label="Copy PowerShell">Copy PowerShell</button>` : ""}
        ${localUrlButton}
        <button class="secondary-action open-skill-details" type="button" data-skill-id="${escapeHtml(data.recommended_skill)}">Open Skill Details</button>
      </div>
      <ul class="safety-list">
        <li>Jarvis Console does not run this skill.</li>
        <li>Commands are copy-only.</li>
        <li>Opening a URL does not start the server.</li>
        ${registeredSafetyNotes.map((note) => `<li>${escapeHtml(note)}</li>`).join("")}
      </ul>
    </section>
  `;
}

function renderSuggestion(data) {
  const skillId = data.recommended_skill || "";
  const hasRecommendedSkill = skillId && skillId !== "unknown";
  recommendedSkillId = hasRecommendedSkill ? skillId : "";
  const skill = hasRecommendedSkill ? skillById(skillId) : null;
  const actionPanel = hasRecommendedSkill
    ? suggestedActionPanel(data, skill)
    : "<p class=\"muted\">Choose a skill manually from the sidebar.</p>";
  suggestionBox.innerHTML = `
    <div class="suggestion-header">
      <span class="status available">${escapeHtml(skillId)}</span>
      <h3>${escapeHtml(data.display_name || skillId)}</h3>
    </div>
    <p><strong>Why:</strong> ${escapeHtml(data.reason)}</p>
    <p><strong>Suggested next action:</strong> ${escapeHtml(data.suggested_next_action)}</p>
    ${actionPanel}
    <p class="safety-note">This is only a recommendation. Jarvis Console does not run this skill.</p>
  `;
  statusText.textContent = `Recommended skill: ${data.display_name || skillId}`;
  nextActionText.textContent = data.suggested_next_action || "Choose manually.";
}

function voiceSkillActions(data, skill) {
  const candidate = data.task_candidate || {};
  const skillId = candidate.suggested_skill || "unknown";
  const knownSkill = skillId && skillId !== "unknown" && skill;
  if (!knownSkill) {
    return "<p class=\"muted\">Choose a skill manually from the sidebar.</p>";
  }

  const commands = data.commands || skill.commands || {};
  const gitBash = commands.git_bash || "";
  const powershell = commands.powershell || "";
  const localUrl = localOnlyUrl(skill.local_url);
  const localUrlButton = localUrl
    ? `<button class="secondary-action open-local-url" type="button" data-local-url="${escapeHtml(localUrl)}">Open Local URL</button>`
    : "";
  const copyNextAction = "Review the task candidate, then use the copied command manually.";

  return `
    <div class="voice-handoff-card">
      <h4>Handoff options</h4>
      <div class="command-list">${commandMarkup(commands)}</div>
      ${localUrl ? `<p class="muted">Open Local URL only opens <code>${escapeHtml(localUrl)}</code>. It does not start the server.</p>` : ""}
      <div class="suggestion-actions">
        ${gitBash ? `<button class="copy-command" type="button" data-command="${escapeHtml(gitBash)}" data-copy-next-action="${escapeHtml(copyNextAction)}" aria-label="Copy Git Bash">Copy Git Bash</button>` : ""}
        ${powershell ? `<button class="copy-command" type="button" data-command="${escapeHtml(powershell)}" data-copy-next-action="${escapeHtml(copyNextAction)}" aria-label="Copy PowerShell">Copy PowerShell</button>` : ""}
        ${localUrlButton}
        <button class="secondary-action open-skill-details" type="button" data-skill-id="${escapeHtml(skillId)}">Open Skill Details</button>
      </div>
    </div>
  `;
}

function jarvisCommandFromCleaned(cleanedTranscript) {
  const cleaned = String(cleanedTranscript || "").trim();
  if (/^(jarvis|자비스)(,|\s)/i.test(cleaned)) {
    return cleaned;
  }
  return `Jarvis, ${cleaned}`;
}

function voiceUnknownGuidance(skillId) {
  if (skillId !== "unknown") {
    return "";
  }
  return `
    <div class="voice-unknown-guidance">
      <strong>No matching skill yet.</strong>
      <ul>
        <li>Idea validation -> Research Council</li>
        <li>Codex/repo work -> Hermes Manager</li>
        <li>AI tech scouting -> Daily AI Radar</li>
      </ul>
    </div>
  `;
}

function createLocalTaskPanel() {
  return `
    <section class="create-local-task-card" aria-label="Create Local Task">
      <div class="overview-section-heading">
        <div>
          <p class="eyebrow">Create Local Task</p>
          <h4>Create one local TODO Task</h4>
        </div>
        <span class="overview-badge approval-needed">Explicit Confirm required</span>
      </div>
      <p>Preview the exact normalized Title, Summary, status, and local destination before creating anything.</p>
      <p class="muted">The raw transcript is not saved. Create Local Task writes only after you click Confirm.</p>
      <div class="suggestion-actions">
        <button class="primary-button preview-create-local-task" type="button">Preview Create Local Task</button>
      </div>
      <div class="create-local-task-result">
        <p class="muted">No Create Local Task preview yet.</p>
      </div>
    </section>
  `;
}

function renderVoiceCandidate(data) {
  if (!voiceResultBox) {
    return;
  }
  const candidate = data.task_candidate || {};
  const skillId = candidate.suggested_skill || "unknown";
  const skill = skillId !== "unknown" ? skillById(skillId) : null;
  const rawPreview = truncateText(data.raw_transcript || "", 360);
  const cleaned = data.cleaned_transcript || "";
  const jarvisCommand = jarvisCommandFromCleaned(cleaned);
  const matchedKeywords = candidate.matched_keywords || [];
  lastVoiceCandidateData = data;
  createLocalTaskToken = "";
  createLocalTaskConfirmation = "";
  createLocalTaskBusy = false;
  createLocalTaskLastReceipt = null;
  voiceResultBox.innerHTML = `
    <section class="voice-candidate-card" aria-label="Voice Inbox task candidate">
      <div class="overview-section-heading">
        <div>
          <p class="eyebrow">Task Candidate</p>
          <h3>${escapeHtml(candidate.title || "Untitled candidate")}</h3>
        </div>
        <span class="overview-badge read-only">Needs confirmation: ${candidate.needs_confirmation ? "Yes" : "No"}</span>
      </div>
      <div class="voice-preview-grid">
        <div>
          <strong>Raw transcript preview</strong>
          <p>${escapeHtml(rawPreview)}</p>
        </div>
        <div>
          <strong>Cleaned transcript</strong>
          <p>${escapeHtml(cleaned)}</p>
        </div>
      </div>
      <dl class="voice-candidate-facts">
        <div><dt>Suggested skill</dt><dd>${escapeHtml(skill?.display_name || data.display_name || skillId)}</dd></div>
        <div><dt>Confidence</dt><dd>${escapeHtml(candidate.confidence || "low")}</dd></div>
        <div><dt>Matched keywords</dt><dd>${escapeHtml(matchedKeywords.length ? matchedKeywords.join(", ") : "none")}</dd></div>
      </dl>
      <p><strong>Summary:</strong> ${escapeHtml(candidate.summary || "")}</p>
      <p><strong>Reason:</strong> ${escapeHtml(candidate.reason || "")}</p>
      <p><strong>Next action:</strong> ${escapeHtml(candidate.next_action || "")}</p>
      ${voiceUnknownGuidance(skillId)}
      <div class="suggestion-actions">
        <button class="copy-text" type="button" data-copy-text="${escapeHtml(cleaned)}" aria-label="Copy Cleaned Task">Copy Cleaned Task</button>
        <button class="copy-text" type="button" data-copy-text="${escapeHtml(jarvisCommand)}" aria-label="Copy As Jarvis Command">Copy As Jarvis Command</button>
      </div>
      ${createLocalTaskPanel()}
      ${voiceSkillActions(data, skill)}
      <ul class="safety-list">
        ${(data.safety_notes || []).map((note) => `<li>${escapeHtml(note)}</li>`).join("")}
        <li>Transcript text is not saved by default.</li>
        <li>No microphone, recording, STT, TTS, Codex, ChatGPT, Hermes, git, or external tool is called.</li>
      </ul>
    </section>
  `;
  statusText.textContent = `Voice Inbox candidate prepared: ${skill?.display_name || data.display_name || skillId}`;
  nextActionText.textContent = candidate.next_action || "Review the task candidate.";
}

function createLocalTaskResultElement() {
  return voiceResultBox?.querySelector(".create-local-task-result") || null;
}

function renderCreateLocalTaskPreview(data) {
  const target = createLocalTaskResultElement();
  if (!target) {
    return;
  }
  createLocalTaskLastReceipt = null;
  const preview = data.preview || {};
  createLocalTaskToken = data.token || "";
  createLocalTaskConfirmation = data.confirmation_literal || "";
  target.innerHTML = `
    <article class="create-local-task-preview">
      <div class="overview-section-heading">
        <h4>Create Local Task Preview</h4>
        <span class="overview-badge approval-needed">Not created</span>
      </div>
      <dl class="create-local-task-facts">
        <div><dt>Title</dt><dd>${escapeHtml(preview.title || "")}</dd></div>
        <div><dt>Summary</dt><dd>${escapeHtml(preview.summary || "")}</dd></div>
        <div><dt>Status</dt><dd>${escapeHtml(preview.status || "")}</dd></div>
        <div><dt>Local destination</dt><dd><code>${escapeHtml(preview.local_destination || "")}</code></dd></div>
      </dl>
      <p class="muted">${escapeHtml(data.destination_note || "")}</p>
      <p class="safety-note">Raw transcript saved: ${data.raw_transcript_saved ? "Yes" : "No"}</p>
      <div class="suggestion-actions">
        <button class="primary-button confirm-create-local-task" type="button">Confirm Create Local Task</button>
      </div>
    </article>
  `;
}

function createLocalTaskReceiptIsAuthoritative(data) {
  const receipt = data?.receipt || {};
  return data?.ok === true
    && data?.product_name === "Create Local Task"
    && ["created", "already_created"].includes(data?.result_type)
    && /^task-\d{4}-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(receipt.task_id || "")
    && receipt.status === "TODO";
}

function renderCreateLocalTaskReceipt(data) {
  const target = createLocalTaskResultElement();
  if (!target) {
    return;
  }
  const receipt = data.receipt || {};
  const receiptState = data.result_type === "already_created" ? "Already created" : "Created";
  const authoritative = createLocalTaskReceiptIsAuthoritative(data);
  createLocalTaskLastReceipt = authoritative
    ? JSON.parse(JSON.stringify(data))
    : null;
  target.innerHTML = `
    <article class="create-local-task-receipt">
      <div class="overview-section-heading">
        <h4>Create Local Task Receipt</h4>
        <span class="overview-badge read-only">${escapeHtml(receiptState)}</span>
      </div>
      <dl class="create-local-task-facts">
        <div><dt>Task ID</dt><dd><code>${escapeHtml(receipt.task_id || "")}</code></dd></div>
        <div><dt>Title</dt><dd>${escapeHtml(receipt.title || "")}</dd></div>
        <div><dt>Status</dt><dd>${escapeHtml(receipt.status || "")}</dd></div>
        <div><dt>Storage location</dt><dd><code>${escapeHtml(receipt.storage_location || "")}</code></dd></div>
        <div><dt>Created at</dt><dd>${escapeHtml(receipt.created_at || "")}</dd></div>
        <div><dt>Next recommended action</dt><dd>${escapeHtml(receipt.next_recommended_action || "")}</dd></div>
      </dl>
      ${
        authoritative
          ? `
            <div class="suggestion-actions">
              <button class="primary-button open-created-task" type="button">Open Created Task</button>
            </div>
            <p class="muted">Uses one read-only Project Control Overview refresh. It does not repeat Create or start the Task.</p>
          `
          : ""
      }
    </article>
  `;
  statusText.textContent = `${receiptState}: ${receipt.task_id || "local TODO task"}.`;
  nextActionText.textContent = receipt.next_recommended_action || "Review the new TODO task.";
}

function clearCreatedTaskFocus() {
  if (!tasksDetails) {
    return;
  }
  tasksDetails.querySelectorAll("[data-task-card-id]").forEach((card) => {
    card.classList.remove("created-task-focus");
    card.removeAttribute("aria-current");
    card.style.outline = "";
    card.style.outlineOffset = "";
    card.style.boxShadow = "";
  });
}

function focusCreatedTaskCard(taskId) {
  if (!tasksDetails || !taskId) {
    return false;
  }
  const taskCards = Array.from(
    tasksDetails.querySelectorAll("[data-task-card-id]"),
  );
  clearCreatedTaskFocus();
  const exactCard = taskCards.find(
    (card) => card.dataset.taskCardId === taskId,
  );
  if (!exactCard) {
    return false;
  }
  exactCard.classList.add("created-task-focus");
  exactCard.setAttribute("aria-current", "true");
  exactCard.style.outline = "3px solid var(--accent)";
  exactCard.style.outlineOffset = "4px";
  exactCard.style.boxShadow = "0 0 0 6px rgba(71, 118, 230, 0.18)";
  exactCard.scrollIntoView({ block: "center", behavior: "smooth" });
  exactCard.focus({ preventScroll: true });
  return true;
}

async function openCreatedTask() {
  const taskId = createLocalTaskLastReceipt?.receipt?.task_id || "";
  if (!taskId) {
    statusText.textContent = "Open Created Task requires an authoritative Voice Create Receipt.";
    return { result: "unavailable" };
  }

  clearCreatedTaskFocus();
  const overviewOutcome = await activateTab("tasks");
  if (!overviewOutcome || overviewOutcome.result === "stale") {
    return overviewOutcome || { result: "failed", error: "overview_unavailable" };
  }
  if (overviewOutcome.result !== "rendered") {
    statusText.textContent = (
      `Created Task was not opened because Overview refresh failed: `
      + `${overviewOutcome.error || "Overview unavailable"}. `
      + "The Create Receipt remains authoritative. No write was retried."
    );
    nextActionText.textContent = "Retry Open Created Task or refresh Project Control; both actions perform GET only.";
    return overviewOutcome;
  }
  if (!focusCreatedTaskCard(taskId)) {
    statusText.textContent = (
      `Created Task ${taskId} was not found in the current Overview projection. `
      + "The Create Receipt remains authoritative. No other Task was selected."
    );
    nextActionText.textContent = "Refresh Project Control or return to the Voice Receipt and retry Open Created Task.";
    return {
      result: "missing",
      generation: overviewOutcome.generation,
      taskId,
    };
  }

  statusText.textContent = `Opened created Task ${taskId} in Project Control. No Task action was run.`;
  nextActionText.textContent = "Review the exact TODO card, then choose Start Task when ready.";
  return {
    result: "focused",
    generation: overviewOutcome.generation,
    taskId,
  };
}

async function previewCreateLocalTask() {
  if (createLocalTaskBusy) {
    return;
  }
  const preparedTranscript = String(lastVoiceCandidateData?.raw_transcript || "").trim();
  const currentTranscript = voiceTranscriptInput?.value.trim() || "";
  if (!preparedTranscript || currentTranscript !== preparedTranscript) {
    statusText.textContent = "Prepare the current Voice Inbox text again before Create Local Task.";
    return;
  }

  createLocalTaskBusy = true;
  createLocalTaskLastReceipt = null;
  const target = createLocalTaskResultElement();
  if (target) {
    target.innerHTML = "<p class=\"muted\">Preparing Create Local Task preview...</p>";
  }
  try {
    const response = await fetch("/api/create-local-task/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript: preparedTranscript }),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderCreateLocalTaskPreview(data);
    statusText.textContent = "Create Local Task preview ready. Nothing has been created.";
    nextActionText.textContent = "Review every persisted field, then Confirm Create Local Task.";
  } catch (error) {
    createLocalTaskToken = "";
    createLocalTaskConfirmation = "";
    if (target) {
      target.innerHTML = `<p class="safety-note">Create Local Task preview failed: ${escapeHtml(error.message)}</p>`;
    }
    statusText.textContent = `Create Local Task preview failed: ${error.message}`;
  } finally {
    createLocalTaskBusy = false;
  }
}

async function confirmCreateLocalTask() {
  if (createLocalTaskBusy || !createLocalTaskToken || !createLocalTaskConfirmation) {
    return;
  }
  createLocalTaskBusy = true;
  const button = voiceResultBox?.querySelector(".confirm-create-local-task");
  if (button) {
    button.disabled = true;
    button.textContent = "Creating local TODO Task...";
  }
  try {
    const response = await fetch("/api/create-local-task/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: createLocalTaskToken,
        confirmation: createLocalTaskConfirmation,
      }),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderCreateLocalTaskReceipt(data);
  } catch (error) {
    const target = createLocalTaskResultElement();
    if (target) {
      target.innerHTML = `
        <p class="safety-note">Create Local Task failed: ${escapeHtml(error.message)}</p>
        <button class="secondary-action preview-create-local-task" type="button">Preview Create Local Task again</button>
      `;
    }
    createLocalTaskToken = "";
    createLocalTaskConfirmation = "";
    createLocalTaskLastReceipt = null;
    statusText.textContent = `Create Local Task failed: ${error.message}`;
  } finally {
    createLocalTaskBusy = false;
  }
}

function renderSkillCards(skills) {
  skillGrid.innerHTML = skills
    .map((skill) => {
      const selected = skill.skill_id === selectedSkillId;
      return `
      <button class="skill-card ${selected ? "selected-skill" : ""}" type="button" data-skill-id="${escapeHtml(skill.skill_id)}" aria-pressed="${selected ? "true" : "false"}">
        <span class="status ${escapeHtml(skill.status)}">${escapeHtml(skill.status)}</span>
        ${selected ? "<span class=\"selected-label\">Selected</span>" : ""}
        <span class="skill-card-title">${escapeHtml(skill.display_name)}</span>
        <span class="skill-card-description">${escapeHtml(skill.short_description || skill.purpose)}</span>
        <strong>View read-only details</strong>
      </button>
    `;
    })
    .join("");
}

function renderSkillDetail(skill) {
  if (!skillDetail || !skill) {
    return;
  }

  selectedSkillId = skill.skill_id;
  renderSkillCards(registrySkills);

  const isPlanned = skill.status === "planned";
  const localUrl = skill.local_url
    ? `<p class="local-url"><strong>Local URL:</strong> <a href="${escapeHtml(skill.local_url)}" rel="noreferrer">${escapeHtml(skill.local_url)}</a></p>`
    : "";
  const commandIntro = isPlanned
    ? "No command yet. This planned skill is not runnable from Jarvis Console."
    : "Copy only; Jarvis does not run this command.";
  const docsTitle = isPlanned ? "Reference docs" : "Docs / Guides";
  const limitationTitle = isPlanned ? "Current limitation" : "Non-goals";
  const evidenceMarkup = isPlanned
    ? ""
    : `
      <div class="guide-subsection">
        <h5>Smoke tests</h5>
        ${listMarkup(skill.tests, "No tests registered.")}
      </div>
      <div class="guide-subsection">
        <h5>Examples / Artifacts</h5>
        ${listMarkup(skill.examples, "No examples registered.")}
      </div>
    `;
  skillDetail.innerHTML = `
    <div class="detail-heading">
      <div>
        <p class="eyebrow">${isPlanned ? "Planned Skill" : "Skill Detail"}</p>
        <h3>${escapeHtml(skill.display_name)}</h3>
        ${localUrl}
      </div>
      <span class="status ${escapeHtml(skill.status)}">${escapeHtml(skill.status)}</span>
    </div>
    <section class="usage-card">
      <h4>What it does</h4>
      <p>${escapeHtml(skill.purpose)}</p>
    </section>
    <section class="usage-card">
      <h4>When to use</h4>
      <p>${escapeHtml(skill.when_to_use)}</p>
    </section>
    <section class="usage-card primary-action-card">
      <h4>Next action</h4>
      <strong>${escapeHtml(skill.primary_next_action_label)}</strong>
      <p>${escapeHtml(skill.primary_next_action_description)}</p>
      ${actionGuideMarkup(skill.action_guide)}
    </section>
    <section class="usage-card">
      <h4>Commands</h4>
      <p class="muted">${escapeHtml(commandIntro)}</p>
      <div class="command-list">${commandMarkup(skill.commands, { copyable: true })}</div>
    </section>
    <section class="usage-card"><h4>${docsTitle}</h4>${listMarkup(skill.docs, "No docs registered.")}${evidenceMarkup}</section>
    <section class="usage-card safety-card"><h4>Safety notes</h4>${listMarkup(skill.safety_notes, "No safety notes registered.")}</section>
    <section class="usage-card"><h4>${limitationTitle}</h4>${listMarkup(skill.non_goals, "No non-goals registered.")}</section>
  `;
}

async function loadSkillDetail(skillId) {
  try {
    const response = await fetch(`/api/skill?skill_id=${encodeURIComponent(skillId)}`);
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderSkillDetail(data.skill);
    statusText.textContent = `Showing read-only detail: ${data.skill.display_name}`;
  } catch (error) {
    if (skillDetail) {
      skillDetail.innerHTML = `<p class="safety-note">Skill detail failed: ${escapeHtml(error.message)}</p>`;
    }
    statusText.textContent = `Skill detail failed: ${error.message}`;
  }
}

function renderSkillDetails(skillId, prefix) {
  const skill = registrySkills.find((item) => item.skill_id === skillId);
  if (!skill) return;

  const title = document.getElementById(`${prefix}Title`);
  const description = document.getElementById(`${prefix}Description`);
  const details = document.getElementById(`${prefix}Details`);
  if (title) title.textContent = skill.display_name;
  if (description) description.textContent = skill.purpose;
  if (details) {
    const urlMarkup = skill.local_url
      ? `<div class="command-card"><span>Local URL after running it separately</span><a href="${escapeHtml(skill.local_url)}" rel="noreferrer">${escapeHtml(skill.local_url)}</a></div>`
      : "";
    details.innerHTML = `
      <div class="command-card">
        ${commandMarkup(skill.commands)}
      </div>
      ${urlMarkup}
      <div class="detail-section"><h4>Docs / Guides</h4>${listMarkup(skill.docs, "No docs registered.")}</div>
      <div class="detail-section"><h4>Smoke Tests</h4>${listMarkup(skill.tests, "No tests registered.")}</div>
      <div class="detail-section"><h4>Safety Notes</h4>${listMarkup(skill.safety_notes, "No safety notes registered.")}</div>
    `;
  }
}

function formatBytes(value) {
  const bytes = Number(value || 0);
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${Math.round(bytes / 1024)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatModified(value) {
  const date = new Date(Number(value || 0) * 1000);
  if (Number.isNaN(date.getTime())) {
    return "unknown time";
  }
  return date.toLocaleString();
}

function sourceAreaLabel(item) {
  if (item?.source_area_label) {
    return item.source_area_label;
  }
  const labels = {
    docs: "Docs",
    research_council: "Research Council",
    daily_ai_radar: "Daily AI Radar",
    hermes_manager: "Hermes Manager",
    jarvis_console: "Jarvis Console",
    tasks: "Tasks",
    reports: "Reports",
    checkpoints: "Checkpoints",
    unknown: "Unknown",
  };
  return labels[item?.source_area] || item?.directory_label || "Local file";
}

function itemTypeLabel(item) {
  const value = String(item?.item_type || "doc").replaceAll("_", " ");
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function normalizedOverviewItemsMarkup(items, emptyText) {
  if (!items || !items.length) {
    return `<p class="placeholder">${escapeHtml(emptyText)}</p>`;
  }
  return `
    <div class="overview-list">
      ${items
        .map(
          (item) => `
        <article class="overview-item normalized-overview-item">
          <div class="overview-item-heading">
            <strong>${escapeHtml(item.title || item.name)}</strong>
            <div class="overview-badges">
              <span class="overview-badge type-${escapeHtml(item.item_type || "doc")}">${escapeHtml(itemTypeLabel(item))}</span>
              <span class="overview-badge source-area">${escapeHtml(sourceAreaLabel(item))}</span>
              <span class="overview-badge read-only">Read-only</span>
            </div>
          </div>
          ${item.summary ? `<p>${escapeHtml(item.summary)}</p>` : ""}
          <code>${escapeHtml(item.path)}</code>
          <span>${escapeHtml(formatModified(item.modified_time || item.modified))} | ${escapeHtml(formatBytes(item.size_bytes))}</span>
        </article>
      `,
        )
        .join("")}
    </div>
  `;
}

// task-0205: the full answer of a read-only report Task, read from the report
// file outside the repository. Read-only and escaped; collapsed by default.
const workerReportStateText = {
  missing: "Report file not found",
  unreadable: "Report file could not be read",
  unavailable: "Report folder unavailable",
  mismatch: "No report file matches the recorded run",
  ambiguous: "Several report files match the recorded run",
};

function workerReportMarkup(report) {
  if (report.state !== "available") {
    return `<dt>Read-only report</dt><dd>${escapeHtml(workerReportStateText[report.state] || "Report unavailable")}</dd>`;
  }
  return `
    <dt>Read-only report</dt>
    <dd>
      <details class="worker-report">
        <summary>${escapeHtml(report.label || "")}: ${escapeHtml(report.file_name || "")}</summary>
        ${report.truncated ? "<p>Only the first part of the file is shown.</p>" : ""}
        <pre>${escapeHtml(report.text || "")}</pre>
      </details>
    </dd>
  `;
}

// task-0207: the server explains a FAILED Task's recorded reason and lists the
// existing ways out. Text only; no button here runs or retries anything.
function failureGuidanceMarkup(guidance) {
  const options = Array.isArray(guidance.options) ? guidance.options : [];
  return `
    <dt>실패 의미</dt><dd>${escapeHtml(guidance.meaning || "")}</dd>
    <dt>가능한 조치</dt>
    <dd><ul>${options.map((option) => `<li>${escapeHtml(option)}</li>`).join("")}</ul></dd>
  `;
}

function actionableTaskItemMarkup(item) {
  const view = item?.task_view || {};
  const valid = view.parse_state === "valid";
  const status = valid ? view.status : "METADATA_REVIEW";
  const title = valid ? view.title : "Metadata unavailable";
  const taskId = valid ? view.id : "Metadata unavailable";
  const updatedAt = valid ? view.updated_at : "Metadata unavailable";
  const summary = valid
    ? view.summary
    : `Reason code: ${view.reason_code || "invalid_text"}${view.reason_field ? ` (${view.reason_field})` : ""}`;
  // task-0173: Hold takes TODO and NEEDS_APPROVAL, never DOING; Resume takes
  // ON_HOLD. The server enforces the same sets; this only decides the buttons.
  const actionsByStatus = {
    TODO: [["start", "Start Task"], ["hold", "Hold Task"]],
    DOING: [["complete", "Complete Task"]],
    NEEDS_APPROVAL: [["hold", "Hold Task"]],
    ON_HOLD: [["resume", "Resume Task"]],
  };
  const actions = valid ? actionsByStatus[view.status] || [] : [];
  const recordEligible = valid
    && view.status === "DOING"
    && !view.has_completion_evidence;
  // task-0180: Close takes a manual DOING Task; a DOING Worker-path Task (made by
  // /task) is closed out by /go <task-id> recover. The server enforces the same rule.
  // task-0206: a FAILED Task closes whatever its source_command.
  // task-0218: so does an ON_HOLD Task.
  const closeEligible = valid
    && ((view.status === "DOING" && view.source_command !== "/task")
      || view.status === "FAILED"
      || view.status === "ON_HOLD");
  const writable = actions.length || recordEligible || closeEligible;
  const accessLabel = writable ? "Preview + Confirm required" : "Read-only";
  const accessClass = writable ? "approval-needed" : "read-only";
  const receiptMarkup = taskTransitionLastReceipt?.receipt?.task_id === view.id
    ? taskTransitionReceiptMarkup(taskTransitionLastReceipt)
    : "";
  const evidenceReceiptMarkup = completionEvidenceLastReceipt?.receipt?.task_id === view.id
    ? completionEvidenceReceiptMarkup(completionEvidenceLastReceipt)
    : "";
  return `
    <article class="overview-item normalized-overview-item" data-task-card-id="${escapeHtml(valid ? view.id : "")}" tabindex="-1">
      <div class="overview-item-heading">
        <strong>${escapeHtml(title)}</strong>
        <div class="overview-badges">
          <span class="overview-badge">${escapeHtml(status)}</span>
          <span class="overview-badge ${escapeHtml(accessClass)}">${escapeHtml(accessLabel)}</span>
        </div>
      </div>
      <dl class="overview-facts compact-facts">
        <dt>Status</dt><dd>${escapeHtml(status)}</dd>
        <dt>Title</dt><dd>${escapeHtml(title)}</dd>
        <dt>Task ID</dt><dd>${escapeHtml(taskId)}</dd>
        <dt>Updated</dt><dd>${escapeHtml(updatedAt)}</dd>
        <dt>Summary</dt><dd>${escapeHtml(summary)}</dd>
        ${
          valid && view.execution
            ? `
              <dt>Execution result</dt><dd>${escapeHtml(view.execution.status || "")}</dd>
              ${view.execution.wait_label ? `<dt>Waiting for</dt><dd>${escapeHtml(view.execution.wait_label)}</dd>` : ""}
              <dt>Execution summary</dt><dd>${escapeHtml(view.execution.summary || "Not recorded")}</dd>
            `
            : ""
        }
        ${valid && item.worker_report ? workerReportMarkup(item.worker_report) : ""}
        ${valid && item.failure_guidance ? failureGuidanceMarkup(item.failure_guidance) : ""}
        <dt>Completion evidence</dt><dd>${escapeHtml(view.completion_evidence || "Not recorded")}</dd>
        ${valid && view.hold_from ? `<dt>Held from</dt><dd>${escapeHtml(view.hold_from)}</dd>` : ""}
        ${valid && view.closed_reason ? `<dt>Closed reason</dt><dd>${escapeHtml(view.closed_reason)}</dd>` : ""}
        <dt>Next action</dt><dd>${escapeHtml(view.next_action || "")}</dd>
        <dt>Path</dt><dd><code>${escapeHtml(item.path || "")}</code></dd>
        ${item.git_state ? `<dt>Git 상태</dt><dd>${escapeHtml(item.git_state.label || "")}</dd>` : ""}
      </dl>
      ${
        actions.length
          ? `
            <div class="suggestion-actions">
              ${actions
                .map(
                  ([action, actionLabel]) => `<button class="primary-button preview-task-transition" type="button" data-task-id="${escapeHtml(view.id)}" data-task-action="${escapeHtml(action)}">${escapeHtml(actionLabel)}</button>`,
                )
                .join("")}
            </div>
          `
          : ""
      }
      ${
        recordEligible
          ? `
            <div class="suggestion-actions">
              <input class="completion-evidence-input" type="text" maxlength="500" aria-label="Completion evidence for ${escapeHtml(view.id)}" placeholder="Artifact, test result, review, or report reference">
              <button class="primary-button preview-completion-evidence" type="button" data-task-id="${escapeHtml(view.id)}">Record Evidence</button>
            </div>
          `
          : ""
      }
      ${
        closeEligible
          ? `
            <div class="suggestion-actions">
              <input class="closed-reason-input" type="text" maxlength="500" aria-label="Close reason for ${escapeHtml(view.id)}" placeholder="Owner's reason for closing without completion">
              <button class="primary-button preview-task-transition" type="button" data-task-id="${escapeHtml(view.id)}" data-task-action="close">Close Task</button>
            </div>
          `
          : ""
      }
      <div class="task-transition-result" data-task-transition-result="${escapeHtml(view.id || "")}">
        ${receiptMarkup}
      </div>
      <div class="completion-evidence-result" data-completion-evidence-result="${escapeHtml(view.id || "")}">
        ${evidenceReceiptMarkup}
      </div>
    </article>
  `;
}

function taskTransitionReceiptMarkup(data) {
  const receipt = data?.receipt || {};
  const receiptState = data?.result_type === "already_updated" ? "Already updated" : "Updated";
  return `
    <article class="create-local-task-receipt">
      <div class="overview-section-heading">
        <h4>Task Transition Receipt</h4>
        <span class="overview-badge read-only">${escapeHtml(receiptState)}</span>
      </div>
      <dl class="create-local-task-facts">
        <div><dt>Task ID</dt><dd><code>${escapeHtml(receipt.task_id || "")}</code></dd></div>
        <div><dt>Title</dt><dd>${escapeHtml(receipt.title || "")}</dd></div>
        <div><dt>Previous State</dt><dd>${escapeHtml(receipt.previous_state || "")}</dd></div>
        <div><dt>Transition</dt><dd>${escapeHtml(receipt.transition || "")}</dd></div>
        <div><dt>Current State</dt><dd>${escapeHtml(receipt.current_state || "")}</dd></div>
        ${
          "closed_reason" in receipt
            ? `<div><dt>Closed reason</dt><dd>${escapeHtml(receipt.closed_reason || "")}</dd></div>`
            : ""
        }
        <div><dt>Updated at</dt><dd>${escapeHtml(receipt.updated_at || "")}</dd></div>
        <div><dt>Storage location</dt><dd><code>${escapeHtml(receipt.storage_location || "")}</code></dd></div>
        <div><dt>Execution</dt><dd>${receipt.no_execution ? "No execution" : "Unavailable"}</dd></div>
      </dl>
    </article>
  `;
}

function taskTransitionResultElement(taskId) {
  return [...document.querySelectorAll("[data-task-transition-result]")]
    .find((element) => element.dataset.taskTransitionResult === taskId) || null;
}

function completionEvidenceReceiptMarkup(data) {
  const receipt = data?.receipt || {};
  const receiptState = data?.result_type === "already_recorded"
    ? "Already recorded"
    : "Recorded";
  return `
    <article class="create-local-task-receipt">
      <div class="overview-section-heading">
        <h4>Completion Evidence Receipt</h4>
        <span class="overview-badge read-only">${escapeHtml(receiptState)}</span>
      </div>
      <dl class="create-local-task-facts">
        <div><dt>Task ID</dt><dd><code>${escapeHtml(receipt.task_id || "")}</code></dd></div>
        <div><dt>Title</dt><dd>${escapeHtml(receipt.title || "")}</dd></div>
        <div><dt>Current status</dt><dd>${escapeHtml(receipt.current_status || "")}</dd></div>
        <div><dt>Completion evidence</dt><dd>${escapeHtml(receipt.completion_evidence || "")}</dd></div>
        <div><dt>Updated at</dt><dd>${escapeHtml(receipt.updated_at || "")}</dd></div>
        <div><dt>Storage location</dt><dd><code>${escapeHtml(receipt.storage_location || "")}</code></dd></div>
        <div><dt>Evidence validated</dt><dd>${receipt.evidence_validated ? "Yes" : "No"}</dd></div>
        <div><dt>Status changed</dt><dd>${receipt.status_changed ? "Yes" : "No"}</dd></div>
        <div><dt>Execution</dt><dd>${receipt.no_execution ? "No execution" : "Unavailable"}</dd></div>
      </dl>
      <p class="muted">${escapeHtml(receipt.recommendation || "")}</p>
    </article>
  `;
}

function completionEvidenceResultElement(taskId) {
  return [...document.querySelectorAll("[data-completion-evidence-result]")]
    .find((element) => element.dataset.completionEvidenceResult === taskId) || null;
}

function renderCompletionEvidencePreview(data) {
  const preview = data?.preview || {};
  const target = completionEvidenceResultElement(preview.task_id || "");
  if (!target) {
    return;
  }
  completionEvidenceToken = data.token || "";
  completionEvidenceConfirmation = data.confirmation_literal || "";
  completionEvidenceTaskId = preview.task_id || "";
  target.innerHTML = `
    <article class="create-local-task-preview">
      <div class="overview-section-heading">
        <h4>Record Completion Evidence Preview</h4>
        <span class="overview-badge approval-needed">Not recorded</span>
      </div>
      <dl class="create-local-task-facts">
        <div><dt>Task ID</dt><dd><code>${escapeHtml(preview.task_id || "")}</code></dd></div>
        <div><dt>Title</dt><dd>${escapeHtml(preview.title || "")}</dd></div>
        <div><dt>Current status</dt><dd>${escapeHtml(preview.current_status || "")}</dd></div>
        <div><dt>Existing evidence</dt><dd>${escapeHtml(preview.existing_evidence || "None")}</dd></div>
        <div><dt>Proposed evidence</dt><dd>${escapeHtml(preview.proposed_evidence || "")}</dd></div>
        <div><dt>Observed updated_at</dt><dd>${escapeHtml(preview.observed_updated_at || "")}</dd></div>
        <div><dt>Planned updated_at</dt><dd>${escapeHtml(preview.planned_updated_at || "")}</dd></div>
        <div><dt>Storage location</dt><dd><code>${escapeHtml(preview.storage_location || "")}</code></dd></div>
        <div><dt>Evidence validated</dt><dd>${preview.evidence_validated ? "Yes" : "No"}</dd></div>
        <div><dt>Status changed</dt><dd>${preview.status_changed ? "Yes" : "No"}</dd></div>
        <div><dt>Execution</dt><dd>${preview.no_execution ? "No execution" : "Unavailable"}</dd></div>
      </dl>
      <p class="muted">${escapeHtml(preview.notice || "")}</p>
      <div class="suggestion-actions">
        <button class="primary-button confirm-completion-evidence" type="button">Confirm Record Evidence</button>
      </div>
    </article>
  `;
}

async function previewCompletionEvidence(button) {
  if (completionEvidenceBusy) {
    return;
  }
  const taskId = button.dataset.taskId || "";
  const input = button.closest(".suggestion-actions")?.querySelector(".completion-evidence-input");
  const completionEvidence = input?.value || "";
  const target = completionEvidenceResultElement(taskId);
  // task-0131: an empty value would only return the server's invalid-value
  // code, shown under this card where it read as a Complete Preview failure.
  // Say so locally and send nothing; the server still validates everything
  // else. Clearing the held preview keeps an earlier one from staying
  // confirmable after its input was emptied.
  if (!completionEvidence.trim()) {
    completionEvidenceToken = "";
    completionEvidenceConfirmation = "";
    completionEvidenceTaskId = "";
    if (target) {
      target.innerHTML = `<p class="safety-note"><strong>Record Evidence:</strong> ${escapeHtml(COMPLETION_EVIDENCE_EMPTY_MESSAGE)}</p>`;
    }
    statusText.textContent = COMPLETION_EVIDENCE_EMPTY_MESSAGE;
    return;
  }
  completionEvidenceBusy = true;
  completionEvidenceLastReceipt = null;
  if (target) {
    target.innerHTML = "<p class=\"muted\">Preparing completion evidence preview...</p>";
  }
  try {
    const response = await fetch("/api/completion-evidence/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        task_id: taskId,
        completion_evidence: completionEvidence,
      }),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderCompletionEvidencePreview(data);
    statusText.textContent = "Completion evidence preview ready. Nothing has been recorded.";
  } catch (error) {
    completionEvidenceToken = "";
    completionEvidenceConfirmation = "";
    completionEvidenceTaskId = "";
    if (target) {
      target.innerHTML = `<p class="safety-note">Completion evidence preview failed: ${escapeHtml(error.message)}</p>`;
    }
    statusText.textContent = `Completion evidence preview failed: ${error.message}`;
  } finally {
    completionEvidenceBusy = false;
  }
}

async function confirmCompletionEvidence() {
  if (
    completionEvidenceBusy
    || !completionEvidenceToken
    || !completionEvidenceConfirmation
    || !completionEvidenceTaskId
  ) {
    return;
  }
  completionEvidenceBusy = true;
  const target = completionEvidenceResultElement(completionEvidenceTaskId);
  const button = target?.querySelector(".confirm-completion-evidence");
  if (button) {
    button.disabled = true;
    button.textContent = "Recording evidence...";
  }
  try {
    const response = await fetch("/api/completion-evidence/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: completionEvidenceToken,
        confirmation: completionEvidenceConfirmation,
      }),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    completionEvidenceLastReceipt = data;
    completionEvidenceToken = "";
    completionEvidenceConfirmation = "";
    completionEvidenceTaskId = "";
    const liveTarget = completionEvidenceResultElement(
      data.receipt?.task_id || "",
    );
    if (liveTarget) {
      liveTarget.innerHTML = completionEvidenceReceiptMarkup(data);
    }
    const overviewResult = await loadOverview({ announce: false });
    if (overviewResult.result === "rendered") {
      statusText.textContent = (
        "Completion evidence write succeeded; Overview refresh succeeded. "
        + "Task status remains DOING."
      );
      nextActionText.textContent = (
        data.receipt?.recommendation || "Review the recorded evidence."
      );
    } else if (overviewResult.result === "failed") {
      statusText.textContent = (
        "Completion evidence write succeeded; Overview refresh failed. "
        + "The receipt remains authoritative."
      );
      nextActionText.textContent = (
        "Use Refresh Overview to retry the read-only GET. "
        + "The evidence write will not be repeated."
      );
    } else if (overviewSettledGeneration < overviewRequestGeneration) {
      statusText.textContent = (
        "Completion evidence write succeeded; its Overview refresh was "
        + "superseded by a newer request. The receipt remains authoritative."
      );
      nextActionText.textContent = (
        "Review the latest Overview request result. "
        + "The evidence write will not be repeated."
      );
    }
  } catch (error) {
    if (target) {
      target.innerHTML = `<p class="safety-note">Completion evidence recording failed: ${escapeHtml(error.message)}</p>`;
    }
    completionEvidenceToken = "";
    completionEvidenceConfirmation = "";
    completionEvidenceTaskId = "";
    statusText.textContent = `Completion evidence recording failed: ${error.message}`;
  } finally {
    completionEvidenceBusy = false;
  }
}

function renderTaskTransitionPreview(data) {
  const preview = data?.preview || {};
  const target = taskTransitionResultElement(preview.task_id || "");
  if (!target) {
    return;
  }
  taskTransitionToken = data.token || "";
  taskTransitionConfirmation = data.confirmation_literal || "";
  taskTransitionTaskId = preview.task_id || "";
  const confirmLabel = {
    "START TASK": "Confirm Start",
    "COMPLETE TASK": "Confirm Complete",
    "HOLD TASK": "Confirm Hold",
    "RESUME TASK": "Confirm Resume",
    "CLOSE TASK": "Confirm Close",
  }[taskTransitionConfirmation] || "Confirm";
  target.innerHTML = `
    <article class="create-local-task-preview">
      <div class="overview-section-heading">
        <h4>Task Transition Preview</h4>
        <span class="overview-badge approval-needed">Not updated</span>
      </div>
      <dl class="create-local-task-facts">
        <div><dt>Task ID</dt><dd><code>${escapeHtml(preview.task_id || "")}</code></dd></div>
        <div><dt>Title</dt><dd>${escapeHtml(preview.title || "")}</dd></div>
        <div><dt>Current State</dt><dd>${escapeHtml(preview.current_state || "")}</dd></div>
        <div><dt>Transition</dt><dd>${escapeHtml(preview.transition || "")}</dd></div>
        <div><dt>Proposed State</dt><dd>${escapeHtml(preview.proposed_state || "")}</dd></div>
        <div><dt>Updated at</dt><dd>${escapeHtml(preview.updated_at || "")}</dd></div>
        <div><dt>Storage location</dt><dd><code>${escapeHtml(preview.storage_location || "")}</code></dd></div>
        ${
          "completion_evidence" in preview
            ? `<div><dt>Completion evidence</dt><dd>${escapeHtml(preview.completion_evidence || "Not recorded")}</dd></div>`
            : ""
        }
        ${
          "summary" in preview
            ? `<div><dt>Summary (hold reason)</dt><dd>${escapeHtml(preview.summary || "")}</dd></div>`
            : ""
        }
        ${
          "hold_from" in preview
            ? `<div><dt>Held from</dt><dd>${escapeHtml(preview.hold_from || "")}</dd></div>`
            : ""
        }
        ${
          "closed_reason" in preview
            ? `<div><dt>Closed reason</dt><dd>${escapeHtml(preview.closed_reason || "")}</dd></div>
               <div><dt>Reopen</dt><dd>${preview.reversible === false ? "Not possible" : "Unavailable"}</dd></div>`
            : ""
        }
        <div><dt>Execution</dt><dd>${preview.no_execution ? "No execution" : "Unavailable"}</dd></div>
      </dl>
      <p class="muted">${escapeHtml(preview.notice || "")}</p>
      ${preview.warning ? `<p class="safety-note">${escapeHtml(preview.warning)}</p>` : ""}
      ${preview.approval_notice ? `<p class="safety-note">${escapeHtml(preview.approval_notice)}</p>` : ""}
      <div class="suggestion-actions">
        <button class="primary-button confirm-task-transition" type="button">${escapeHtml(confirmLabel)}</button>
      </div>
    </article>
  `;
}

async function previewTaskTransition(button) {
  if (taskTransitionBusy) {
    return;
  }
  const taskId = button.dataset.taskId || "";
  const action = button.dataset.taskAction || "";
  const target = taskTransitionResultElement(taskId);
  const request = { task_id: taskId, action };
  if (action === "close") {
    // task-0180: Close carries the Owner's reason; the server normalizes and checks it.
    const input = button.closest(".suggestion-actions")?.querySelector(".closed-reason-input");
    request.closed_reason = input?.value || "";
  }
  taskTransitionBusy = true;
  taskTransitionLastReceipt = null;
  if (target) {
    target.innerHTML = "<p class=\"muted\">Preparing task transition preview...</p>";
  }
  try {
    const response = await fetch("/api/task-transition/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderTaskTransitionPreview(data);
    statusText.textContent = "Task transition preview ready. Nothing has been updated.";
  } catch (error) {
    taskTransitionToken = "";
    taskTransitionConfirmation = "";
    taskTransitionTaskId = "";
    if (target) {
      target.innerHTML = `<p class="safety-note">Task transition preview failed: ${escapeHtml(error.message)}</p>`;
    }
    statusText.textContent = `Task transition preview failed: ${error.message}`;
  } finally {
    taskTransitionBusy = false;
  }
}

async function confirmTaskTransition() {
  if (
    taskTransitionBusy
    || !taskTransitionToken
    || !taskTransitionConfirmation
    || !taskTransitionTaskId
  ) {
    return;
  }
  taskTransitionBusy = true;
  const target = taskTransitionResultElement(taskTransitionTaskId);
  const button = target?.querySelector(".confirm-task-transition");
  if (button) {
    button.disabled = true;
    button.textContent = "Updating local Task...";
  }
  try {
    const response = await fetch("/api/task-transition/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: taskTransitionToken,
        confirmation: taskTransitionConfirmation,
      }),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    taskTransitionLastReceipt = data;
    taskTransitionToken = "";
    taskTransitionConfirmation = "";
    taskTransitionTaskId = "";
    const liveTarget = taskTransitionResultElement(
      data.receipt?.task_id || "",
    );
    if (liveTarget) {
      liveTarget.innerHTML = taskTransitionReceiptMarkup(data);
    }
    const overviewResult = await loadOverview({ announce: false });
    if (overviewResult.result === "rendered") {
      statusText.textContent = (
        `Task write succeeded: ${data.receipt?.transition || ""}; `
        + "Overview refresh succeeded."
      );
      nextActionText.textContent = "Review the refreshed Actionable Task View.";
    } else if (overviewResult.result === "failed") {
      statusText.textContent = (
        `Task write succeeded: ${data.receipt?.transition || ""}; `
        + "Overview refresh failed. The receipt remains authoritative."
      );
      nextActionText.textContent = (
        "Use Refresh Overview to retry the read-only GET. "
        + "The Task write will not be repeated."
      );
    } else if (overviewSettledGeneration < overviewRequestGeneration) {
      statusText.textContent = (
        `Task write succeeded: ${data.receipt?.transition || ""}; `
        + "its Overview refresh was superseded by a newer request. "
        + "The receipt remains authoritative."
      );
      nextActionText.textContent = (
        "Review the latest Overview request result. "
        + "The Task write will not be repeated."
      );
    }
  } catch (error) {
    if (target) {
      target.innerHTML = `<p class="safety-note">Task transition failed: ${escapeHtml(error.message)}</p>`;
    }
    taskTransitionToken = "";
    taskTransitionConfirmation = "";
    taskTransitionTaskId = "";
    statusText.textContent = `Task transition failed: ${error.message}`;
  } finally {
    taskTransitionBusy = false;
  }
}

function taskViewHiddenCountsMarkup(counts) {
  // task-0162: read-only count of the Tasks the capped view leaves out.
  if (!counts || typeof counts.hidden !== "number") {
    return "";
  }
  if (counts.hidden === 0) {
    return '<p class="muted">Not shown: none. Every Task is displayed.</p>';
  }
  const parts = Object.entries(counts.hidden_by_status || {}).map(
    ([status, count]) => `${escapeHtml(status)} ${escapeHtml(String(count))}`,
  );
  return `<p class="muted"><strong>Not shown:</strong> ${escapeHtml(String(counts.hidden))} of ${escapeHtml(String(counts.total))} Tasks (${parts.join(", ")}). Read-only count; these Tasks cannot be changed here until they are displayed.</p>`;
}

function taskViewNameRuleExcludedMarkup(counts) {
  // task-0214: read-only count of task records the secrets-like name rule skips.
  const excluded = counts?.name_rule_excluded;
  if (typeof excluded !== "number" || excluded <= 0) {
    return "";
  }
  const sentence =
    excluded === 1
      ? "task record is not listed because its file name contains a word such as secret or token. Discovery skips such names, so it is not in the counts above and cannot be changed here."
      : "task records are not listed because their file names contain a word such as secret or token. Discovery skips such names, so they are not in the counts above and cannot be changed here.";
  return `<p class="muted"><strong>Name rule:</strong> ${escapeHtml(String(excluded))} ${sentence}</p>`;
}

function renderActionableTaskView(items, counts) {
  const groups = [
    ["metadata_review", "Needs metadata review"],
    ["needs_attention", "Needs attention"],
    ["in_progress", "In progress"],
    ["ready", "Ready"],
    ["on_hold", "On hold"],
    ["completed", "Completed"],
    ["closed", "Closed"],
  ];
  const displayedItems = (items || []).filter((item) => item?.task_view);
  return `
    <section class="overview-card">
      <div class="overview-section-heading">
        <h3>Actionable Task View</h3>
        <div class="overview-badges">
          <span class="overview-badge read-only">Read-only discovery</span>
          <span class="overview-badge approval-needed">Confirmed bounded Task updates only</span>
          <span class="overview-badge">Displayed total: ${escapeHtml(String(displayedItems.length))}</span>
        </div>
      </div>
      <p class="muted">Discovery and basic details are read-only. Start / Complete changes only status and updated_at; Hold / Resume also writes and removes hold_from; Close also writes closed_reason and cannot be undone. Record Completion Evidence appends one evidence value and updates only updated_at for an eligible DOING Task. Each write requires Preview + Confirm and never executes or automatically completes the Task.</p>
      <p class="muted">Shows up to 10 Tasks, attention first then most recently updated; this is not the full backlog.</p>
      <p class="muted"><strong>Display order:</strong> metadata review, NEEDS_APPROVAL, BLOCKED, FAILED, DOING, TODO, ON_HOLD, DONE, CLOSED; then updated time newest first and path.</p>
      ${taskViewHiddenCountsMarkup(counts)}
      ${taskViewNameRuleExcludedMarkup(counts)}
      <div class="overview-skill-grid">
        ${groups
          .map(([groupId, title]) => {
            const groupItems = displayedItems.filter(
              (item) => item.task_view.group_id === groupId,
            );
            return `
              <section class="overview-skill-card">
                <div class="overview-section-heading">
                  <h4>${escapeHtml(title)}</h4>
                  <span class="overview-badge read-only">Count: ${escapeHtml(String(groupItems.length))}</span>
                </div>
                ${
                  groupItems.length
                    ? `<div class="overview-list">${groupItems.map(actionableTaskItemMarkup).join("")}</div>`
                    : '<p class="placeholder">No displayed tasks in this group.</p>'
                }
              </section>
            `;
          })
          .join("")}
      </div>
    </section>
  `;
}

function renderRecentMilestoneEvidence(evidence) {
  if (
    !evidence ||
    evidence.contract_type !== "jarvis_recent_milestone_evidence" ||
    evidence.version !== "0.1" ||
    evidence.read_only !== true ||
    !Array.isArray(evidence.commits) ||
    evidence.commits.length < 1 ||
    evidence.commits.length > 5
  ) {
    return `
      <section class="workstream-status-section safety-card">
        <div class="overview-section-heading">
          <h4>최근 로컬 작업 증거</h4>
          <span class="overview-badge approval-needed">Unavailable</span>
        </div>
        <p class="safety-note">Bounded recent milestone evidence is unavailable. No repository action was created.</p>
      </section>
    `;
  }

  const commits = Array.isArray(evidence.commits) ? evidence.commits : [];
  const headStatus = evidence.head_matches_latest_commit ? "HEAD verified" : "HEAD changed";
  return `
    <section class="workstream-status-section recent-milestone-section">
      <div class="overview-section-heading">
        <div>
          <p class="eyebrow">Bounded local Git evidence</p>
          <h4>최근 로컬 작업 증거</h4>
        </div>
        <div class="overview-badges">
          <span class="overview-badge read-only">Read-only</span>
          <span class="overview-badge ${evidence.head_matches_latest_commit ? "read-only" : "approval-needed"}">${escapeHtml(headStatus)}</span>
        </div>
      </div>
      <p class="muted">현재 HEAD에서 역순으로 수집한 최근 ${escapeHtml(String(commits.length))}개 로컬 커밋입니다. 커밋 제목은 검증 결과가 아니라 작업 증거 요약입니다.</p>
      <div class="recent-milestone-grid">
        ${commits
          .map(
            (commit) => `
              <article class="recent-milestone-card">
                <div class="overview-section-heading">
                  <h5>${escapeHtml(commit.subject || "(no subject)")}</h5>
                  <div class="overview-badges">
                    ${commit.is_head ? '<span class="overview-badge read-only">HEAD</span>' : ""}
                    <span class="overview-badge read-only">${escapeHtml(commit.short_hash || "unknown")}</span>
                  </div>
                </div>
                <p><strong>변경 파일 ${escapeHtml(String(commit.changed_file_count ?? 0))}개</strong></p>
                ${listMarkup(commit.changed_files, "No changed files recorded for this commit.")}
                ${commit.files_truncated ? '<p class="muted">Only the first bounded file names are shown.</p>' : ""}
                ${commit.protected_path_present ? '<p class="safety-note">Protected path jarvis.bat appears in this commit.</p>' : ""}
              </article>
            `,
          )
          .join("")}
      </div>
      <p class="approval-note">이 증거는 읽기 전용 보고 자료입니다. 완료 판정, 승인, 실행, stage, commit, push 또는 PR 권한을 만들지 않습니다.</p>
    </section>
  `;
}

function renderDirectorReport(directorReport) {
  const isRecord = (value) =>
    value !== null && typeof value === "object" && !Array.isArray(value);
  const isNonEmptyTrimmedText = (value) =>
    typeof value === "string" && value.length > 0 && value === value.trim();
  const packageItemsValid =
    Array.isArray(directorReport?.completed_packages) &&
    directorReport.completed_packages.every(
      (item) =>
        isRecord(item) &&
        isNonEmptyTrimmedText(item.work_package_id) &&
        isNonEmptyTrimmedText(item.result_type) &&
        isNonEmptyTrimmedText(item.summary) &&
        typeof item.commit_hash === "string",
    );
  const riskItemsValid =
    Array.isArray(directorReport?.risk_summary) &&
    directorReport.risk_summary.every(
      (item) =>
        isRecord(item) &&
        isNonEmptyTrimmedText(item.severity) &&
        isNonEmptyTrimmedText(item.summary),
    );
  const recommendationValid =
    directorReport?.next_recommendation === null ||
    (isRecord(directorReport?.next_recommendation) &&
      isNonEmptyTrimmedText(directorReport.next_recommendation.work_package_id) &&
      isNonEmptyTrimmedText(directorReport.next_recommendation.summary) &&
      isNonEmptyTrimmedText(directorReport.next_recommendation.user_value));
  const ownerDecisionValid =
    (directorReport?.owner_action === "none" &&
      directorReport?.owner_decision === "") ||
    (directorReport?.owner_action === "decision_required" &&
      isNonEmptyTrimmedText(directorReport?.owner_decision));
  const blockedStateValid =
    directorReport?.status !== "blocked" ||
    directorReport?.owner_action === "decision_required";
  const blockingRiskStateValid =
    !riskItemsValid ||
    !directorReport.risk_summary.some((item) => item.severity === "blocking") ||
    (directorReport?.status === "blocked" &&
      directorReport?.owner_action === "decision_required");
  if (
    !directorReport ||
    directorReport.contract_type !== "jarvis_director_report" ||
    directorReport.version !== "0.1A" ||
    directorReport.source_contract_type !== "hermes_manager_report" ||
    directorReport.derived_view !== true ||
    directorReport.read_only !== true ||
    directorReport.authority_boundary !== "derived_owner_summary_only" ||
    !["in_progress", "milestone_complete", "blocked"].includes(directorReport.status) ||
    !["none", "decision_required"].includes(directorReport.owner_action) ||
    !isNonEmptyTrimmedText(directorReport.milestone_id) ||
    !isNonEmptyTrimmedText(directorReport.milestone_summary) ||
    !isNonEmptyTrimmedText(directorReport.owner_outcome) ||
    !packageItemsValid ||
    !riskItemsValid ||
    !recommendationValid ||
    !ownerDecisionValid ||
    !blockedStateValid ||
    !blockingRiskStateValid
  ) {
    return `
      <section class="workstream-status-section safety-card director-report-section">
        <div class="overview-section-heading">
          <h4>Director Summary</h4>
          <span class="overview-badge approval-needed">Unavailable</span>
        </div>
        <p class="safety-note">The bounded Director Report is unavailable. No Owner outcome, milestone result, decision, or next recommendation was inferred.</p>
      </section>
    `;
  }

  const packages = directorReport.completed_packages;
  const risks = directorReport.risk_summary;
  const recommendation = directorReport.next_recommendation || null;
  const ownerAction = directorReport.owner_action || "decision_required";
  return `
    <section class="workstream-status-section director-report-section" aria-label="Director Summary">
      <div class="overview-section-heading">
        <div>
          <p class="eyebrow">Director to Owner</p>
          <h4>Director Summary</h4>
        </div>
        <div class="overview-badges">
          <span class="overview-badge read-only">Read-only</span>
          <span class="overview-badge">${escapeHtml(directorReport.status || "blocked")}</span>
          <span class="overview-badge ${ownerAction === "none" ? "read-only" : "approval-needed"}">Owner action: ${escapeHtml(ownerAction)}</span>
        </div>
      </div>

      <div class="owner-priority-grid">
        <article class="owner-priority-card reason-card">
          <p class="eyebrow">Milestone</p>
          <h4>지금 진행 중인 결과</h4>
          <p>${escapeHtml(directorReport.milestone_summary || "Not supplied")}</p>
        </article>
        <article class="owner-priority-card outcome-card">
          <p class="eyebrow">Owner outcome</p>
          <h4>Owner가 얻게 된 기능</h4>
          <p>${escapeHtml(directorReport.owner_outcome || "Not supplied")}</p>
        </article>
      </div>

      <dl class="overview-facts compact-facts">
        <div><dt>Milestone ID</dt><dd><code>${escapeHtml(directorReport.milestone_id || "unknown")}</code></dd></div>
        <div><dt>Status</dt><dd>${escapeHtml(directorReport.status || "blocked")}</dd></div>
      </dl>

      <div class="overview-rule-grid">
        <div>
          <strong>완료 package / 검증 commit</strong>
          ${
            packages.length
              ? `<ul class="metadata-list">${packages
                  .map(
                    (item) => `<li><code>${escapeHtml(item.work_package_id || "unknown")}</code> — ${escapeHtml(item.summary || "No summary supplied.")}<br><span class="muted">${escapeHtml(item.commit_hash || "no verified commit")}</span></li>`,
                  )
                  .join("")}</ul>`
              : '<p class="placeholder">No completed package checkpoint is recorded.</p>'
          }
        </div>
        <div>
          <strong>남은 위험</strong>
          ${
            risks.length
              ? `<ul class="metadata-list">${risks
                  .map(
                    (risk) => `<li><code>${escapeHtml(risk.severity || "unknown")}</code> ${escapeHtml(risk.summary || "")}</li>`,
                  )
                  .join("")}</ul>`
              : '<p class="placeholder">None.</p>'
          }
        </div>
        <div>
          <strong>다음 추천</strong>
          ${
            recommendation
              ? `<p><code>${escapeHtml(recommendation.work_package_id || "unknown")}</code><br>${escapeHtml(recommendation.summary || "")}<br><span class="muted">${escapeHtml(recommendation.user_value || "")}</span></p>`
              : '<p class="placeholder">None.</p>'
          }
        </div>
      </div>

      <p class="approval-note">
        <strong>Owner action:</strong> ${escapeHtml(ownerAction)}
        ${directorReport.owner_decision ? `<br>${escapeHtml(directorReport.owner_decision)}` : ""}
      </p>
      <p class="muted">이 요약은 검증된 Manager Report에서 파생된 읽기 전용 Owner view입니다. Manager의 상세 증거를 복제하거나 승인·실행 권한을 만들지 않습니다.</p>
    </section>
  `;
}

function renderManagerReport(managerReport) {
  if (
    !managerReport ||
    managerReport.contract_type !== "hermes_manager_report" ||
    managerReport.version !== "0.1A" ||
    managerReport.source_of_truth !== "master_plan" ||
    managerReport.derived_view !== true ||
    managerReport.read_only !== true ||
    managerReport.authority_boundary !== "derived_reporting_only"
  ) {
    return `
      <section class="workstream-status-section safety-card manager-report-section">
        <div class="overview-section-heading">
          <h4>Hermes Manager Report</h4>
          <span class="overview-badge approval-needed">Unavailable</span>
        </div>
        <p class="safety-note">The bounded Manager Report is unavailable. No milestone result, approval, or next action was inferred.</p>
      </section>
    `;
  }

  const packages = Array.isArray(managerReport.completed_work_packages)
    ? managerReport.completed_work_packages
    : [];
  const risks = Array.isArray(managerReport.risks) ? managerReport.risks : [];
  const conflicts = Array.isArray(managerReport.source_conflicts)
    ? managerReport.source_conflicts
    : [];
  const recommendation = managerReport.next_recommendation || null;
  const ownerAction = managerReport.owner_action || "decision_required";
  return `
    <section class="workstream-status-section manager-report-section" aria-label="Hermes Manager Report">
      <div class="overview-section-heading">
        <div>
          <p class="eyebrow">Manager technical evidence</p>
          <h4>Hermes Manager Report — Detailed Evidence</h4>
        </div>
        <div class="overview-badges">
          <span class="overview-badge read-only">Read-only</span>
          <span class="overview-badge">${escapeHtml(managerReport.status || "blocked")}</span>
          <span class="overview-badge ${ownerAction === "none" ? "read-only" : "approval-needed"}">Owner action: ${escapeHtml(ownerAction)}</span>
        </div>
      </div>

      <div class="owner-priority-grid manager-report-priority">
        <article class="owner-priority-card reason-card">
          <p class="eyebrow">Milestone meaning</p>
          <h4>이번 milestone의 의미</h4>
          <p>${escapeHtml(managerReport.milestone_meaning || "Not supplied")}</p>
        </article>
        <article class="owner-priority-card outcome-card">
          <p class="eyebrow">User outcome</p>
          <h4>사용자가 얻은 결과</h4>
          <p>${escapeHtml(managerReport.user_outcome || "Not supplied")}</p>
        </article>
      </div>

      <dl class="overview-facts compact-facts manager-report-facts">
        <div><dt>전체 목표</dt><dd>${escapeHtml(managerReport.current_goal || "Not supplied")}</dd></div>
        <div><dt>현재 위치</dt><dd>${escapeHtml(managerReport.current_position || "Not supplied")}</dd></div>
        <div><dt>Milestone ID</dt><dd><code>${escapeHtml(managerReport.milestone_id || "unknown")}</code></dd></div>
        <div><dt>Source</dt><dd><code>${escapeHtml(managerReport.source_of_truth)}</code></dd></div>
      </dl>

      <div>
        <p class="eyebrow">Completed work packages</p>
        <div class="manager-report-package-grid">
          ${
            packages.length
              ? packages
                  .map(
                    (item) => `
                      <article class="manager-report-package-card">
                        <div class="overview-section-heading">
                          <h5>${escapeHtml(item.work_package_id || "Unknown package")}</h5>
                          <span class="overview-badge read-only">${escapeHtml(item.result_type || "unknown")}</span>
                        </div>
                        <p>${escapeHtml(item.summary || "No summary supplied.")}</p>
                        <code>${escapeHtml(item.commit_hash || "no commit")}</code>
                      </article>
                    `,
                  )
                  .join("")
              : '<p class="placeholder">No completed package checkpoint is recorded.</p>'
          }
        </div>
      </div>

      <div class="overview-rule-grid manager-report-review-grid">
        <div><strong>검증 근거</strong>${listMarkup(managerReport.evidence_summary, "No evidence supplied.")}</div>
        <div><strong>Source conflicts</strong>${listMarkup(conflicts, "None.")}</div>
        <div>
          <strong>위험</strong>
          ${
            risks.length
              ? `<ul class="metadata-list">${risks
                  .map(
                    (risk) => `<li><code>${escapeHtml(risk.severity || "unknown")}</code> ${escapeHtml(risk.category || "risk")} — ${escapeHtml(risk.summary || "")}</li>`,
                  )
                  .join("")}</ul>`
              : '<p class="placeholder">None.</p>'
          }
        </div>
        <div>
          <strong>다음 추천</strong>
          ${
            recommendation
              ? `<p><code>${escapeHtml(recommendation.work_package_id || "unknown")}</code><br>${escapeHtml(recommendation.summary || "")}<br><span class="muted">${escapeHtml(recommendation.user_value || "")}</span></p>`
              : '<p class="placeholder">None.</p>'
          }
        </div>
      </div>

      <p class="approval-note manager-owner-action">
        <strong>Owner action:</strong> ${escapeHtml(ownerAction)}
        ${managerReport.owner_decision ? `<br>${escapeHtml(managerReport.owner_decision)}` : ""}
      </p>
      <p class="muted">이 화면은 Master Plan과 bounded local Git evidence에서 파생된 읽기 전용 요약입니다. 승인, 실행, stage, commit, push 또는 PR 권한을 만들지 않습니다.</p>
    </section>
  `;
}

function renderProjectControl(projectControl) {
  const cards = projectControl?.project_cards || [];
  if (!cards.length) {
    return `
      <section class="overview-card safety-card">
        <h3>Project Control</h3>
        <p class="placeholder">No trusted project card is available.</p>
      </section>
    `;
  }
  return `
    <section class="overview-card">
      <div class="overview-section-heading">
        <div>
          <p class="eyebrow">Owner Dashboard</p>
          <h3>Project Control</h3>
        </div>
        <div class="overview-badges">
          <span class="overview-badge read-only">Read-only</span>
          <span class="overview-badge">${escapeHtml(projectControl.version || "project_control.v0.1F")}</span>
        </div>
      </div>
      <p class="muted">Current direction comes from ${escapeHtml(projectControl.source || "the tracked master plan")}; live repository facts are refreshed locally.</p>
      <div class="overview-skill-grid">
        ${cards
          .map(
            (card) => {
              const ownerSummary = card.owner_summary || {};
              const directorReport = card.director_report || null;
              const managerReport = card.manager_report || null;
              const ownerDecision = card.owner_decision || null;
              const recentMilestoneEvidence = card.recent_milestone_evidence || null;
              const workstreams = Array.isArray(card.workstreams) ? card.workstreams : [];
              const lockedCapabilities = card.locked_capabilities || card.forbidden_actions || [];
              const approvalState = ownerSummary.approval_state || "blocked";
              const approvalLabel =
                approvalState === "none"
                  ? "No approval needed"
                  : approvalState === "required"
                    ? "Approval required"
                    : "Blocked";
              return `
                <article class="overview-skill-card project-control-card">
                  <div class="overview-section-heading">
                    <h4>${escapeHtml(card.display_name || card.project_id || "Local project")}</h4>
                    <span class="overview-badge ${card.status === "observed" ? "read-only" : ""}">${card.status === "observed" ? "Observed" : "Attention"}</span>
                  </div>

                  <div class="owner-priority-grid">
                    <section class="owner-priority-card reason-card">
                      <p class="eyebrow">Owner context</p>
                      <h4>현재 만드는 이유</h4>
                      <p>${escapeHtml(ownerSummary.current_reason || "Not supplied")}</p>
                    </section>
                    <section class="owner-priority-card outcome-card">
                      <p class="eyebrow">Owner outcome</p>
                      <h4>이 단계가 끝나면 사용자가 얻는 것</h4>
                      <p>${escapeHtml(ownerSummary.owner_outcome || "Not supplied")}</p>
                    </section>
                  </div>

                  <section class="owner-milestone-card">
                    <div class="overview-section-heading">
                      <h4>현재 위치와 다음 결정</h4>
                      <span class="overview-badge ${approvalState === "none" ? "read-only" : "approval-needed"}">${escapeHtml(approvalLabel)}</span>
                    </div>
                    <dl class="overview-facts owner-milestone-facts">
                      ${renderOwnerSelectionFact(ownerDecision)}
                      <div><dt>최근 완료</dt><dd>${escapeHtml(ownerSummary.recent_completed || "Not supplied")}</dd></div>
                      <div><dt>현재 milestone</dt><dd>${escapeHtml(ownerSummary.current_milestone || card.current_milestone || "Not supplied")}</dd></div>
                      <div><dt>다음 사용자 체감 결과</dt><dd>${escapeHtml(ownerSummary.next_user_visible_milestone || card.next_user_visible_milestone || "Not supplied")}</dd></div>
                      <div><dt>다음 단계</dt><dd>${escapeHtml(ownerSummary.recommended_next_step || card.recommended_next_step || "Not supplied")}</dd></div>
                    </dl>
                    <p class="approval-note"><strong>승인 필요 여부:</strong> ${escapeHtml(ownerSummary.approval_note || "Not supplied")}</p>
                  </section>

                  ${renderDirectorReport(directorReport)}

                  ${renderManagerReport(managerReport)}

                  ${renderRecentMilestoneEvidence(recentMilestoneEvidence)}

                  ${managerReport?.owner_action === "none" ? "" : renderOwnerDecision(ownerDecision)}

                  <section class="workstream-status-section">
                    <div class="overview-section-heading">
                      <div>
                        <p class="eyebrow">Single-repo visibility</p>
                        <h4>Jarvis-Core 내부 workstream</h4>
                      </div>
                      <span class="overview-badge read-only">${escapeHtml(String(workstreams.length))} read-only</span>
                    </div>
                    <div class="workstream-status-grid">
                      ${workstreams
                        .map(
                          (workstream) => `
                            <article class="workstream-status-card">
                              <div class="overview-section-heading">
                                <h5>${escapeHtml(workstream.display_name || workstream.workstream_id || "Internal workstream")}</h5>
                                <span class="overview-badge read-only">Read-only</span>
                              </div>
                              <p><strong>현재 상태</strong>${escapeHtml(workstream.status_summary || "Not supplied")}</p>
                              <p><strong>사용자에게 보이는 기능</strong>${escapeHtml(workstream.user_visible_capability || "Not supplied")}</p>
                              <p><strong>다음 안전 단계</strong>${escapeHtml(workstream.next_safe_step || "Not supplied")}</p>
                            </article>
                          `,
                        )
                        .join("")}
                    </div>
                  </section>

                  <div class="overview-rule-grid owner-boundary-grid">
                    <div><strong>잠긴 기능</strong>${listMarkup(lockedCapabilities, "None declared.")}</div>
                    <div><strong>Known protected / untracked</strong>${listMarkup(card.known_protected_untracked, "None declared.")}</div>
                    <div><strong>Validation commands</strong>${listMarkup(card.validation_commands, "None declared.")}</div>
                    <div><strong>Attention</strong>${listMarkup(card.attention_reasons, "No master-plan branch mismatch detected.")}</div>
                  </div>

                  <section class="project-control-technical">
                    <div class="overview-section-heading">
                      <h4>Repository facts</h4>
                      <span class="overview-badge">Technical</span>
                    </div>
                    <dl class="overview-facts compact-facts">
                      <div><dt>Branch</dt><dd>${escapeHtml(card.branch || "unknown")}</dd></div>
                      <div><dt>Live HEAD</dt><dd><code>${escapeHtml(card.live_head || "unknown")}</code></dd></div>
                      <div><dt>Verified implementation</dt><dd><code>${escapeHtml(card.verified_implementation_head || "unknown")}</code></dd></div>
                      <div><dt>Last verified</dt><dd>${escapeHtml(card.last_verified || "unknown")}</dd></div>
                      <div><dt>Current workstream</dt><dd>${escapeHtml(card.current_workstream || "Not supplied")}</dd></div>
                      <div><dt>Working tree</dt><dd><code class="codex-review-status">${escapeHtml(card.working_tree_status || "clean")}</code></dd></div>
                    </dl>
                  </section>
                </article>
              `;
            },
          )
          .join("")}
      </div>
      ${listMarkup(projectControl.notes, "No Project Control notes registered.")}
    </section>
  `;
}

function isOwnerDecisionContract(ownerDecision) {
  return Boolean(
    ownerDecision &&
      ownerDecision.contract_type === "jarvis_owner_decision" &&
      ownerDecision.version === "0.1A" &&
      ownerDecision.read_only === true,
  );
}

// task-0128: only selected_for_proposal names a current Owner selection.
// superseded still carries the old values, but no authority carries forward,
// so it reads as no selection. A selection is never implementation approval.
function ownerDecisionSelection(ownerDecision) {
  if (
    !isOwnerDecisionContract(ownerDecision) ||
    ownerDecision.status !== "selected_for_proposal" ||
    !ownerDecision.desired_outcome
  ) {
    return null;
  }
  const candidates = Array.isArray(ownerDecision.candidates) ? ownerDecision.candidates : [];
  const selected = candidates.find(
    (candidate) => candidate && candidate.workstream_id === ownerDecision.selected_workstream_id,
  );
  if (!selected) {
    return null;
  }
  return {
    workstreamId: selected.workstream_id,
    displayName: selected.display_name || selected.workstream_id,
    desiredOutcome: ownerDecision.desired_outcome,
  };
}

function renderOwnerSelectionFact(ownerDecision) {
  const selection = ownerDecisionSelection(ownerDecision);
  let value = "Not selected";
  if (!isOwnerDecisionContract(ownerDecision)) {
    value = "Unavailable";
  } else if (selection) {
    value = `${escapeHtml(selection.displayName)} (${escapeHtml(selection.workstreamId)}) — ${escapeHtml(selection.desiredOutcome)}`;
  }
  return `<div><dt>현재 선택 workstream</dt><dd>${value}</dd></div>`;
}

function ownerDecisionCandidateBadges(candidate, ownerDecision, selection) {
  // A candidate that is both selected and recommended keeps both badges, so
  // the recommendation is never folded into the selection.
  const badges = [];
  if (selection && candidate.workstream_id === selection.workstreamId) {
    badges.push('<span class="overview-badge source-area">Selected</span>');
  }
  if (candidate.workstream_id === ownerDecision.recommended_workstream_id) {
    badges.push('<span class="overview-badge read-only">Recommended</span>');
  }
  if (!badges.length) {
    badges.push('<span class="overview-badge read-only">Candidate</span>');
  }
  return `<div class="overview-badges">${badges.join("")}</div>`;
}

function renderOwnerDecision(ownerDecision) {
  if (!isOwnerDecisionContract(ownerDecision)) {
    return `
      <section class="workstream-status-section safety-card">
        <div class="overview-section-heading">
          <h4>Owner Decision</h4>
          <span class="overview-badge approval-needed">Unavailable</span>
        </div>
        <p class="safety-note">The bounded Owner Decision contract is unavailable. No selection, approval, or action was created.</p>
      </section>
    `;
  }

  const candidates = Array.isArray(ownerDecision.candidates) ? ownerDecision.candidates : [];
  const selection = ownerDecisionSelection(ownerDecision);
  const selectedWorkstream = selection ? selection.workstreamId : "Not selected";
  const desiredOutcome = selection ? selection.desiredOutcome : "Not provided";
  return `
    <section class="workstream-status-section">
      <div class="overview-section-heading">
        <div>
          <p class="eyebrow">Shared read-only contract</p>
          <h4>다음 workstream 결정</h4>
        </div>
        <div class="overview-badges">
          <span class="overview-badge read-only">Read-only</span>
          <span class="overview-badge">${escapeHtml(ownerDecision.version)}</span>
          <span class="overview-badge approval-needed">${escapeHtml(ownerDecision.status || "blocked")}</span>
        </div>
      </div>
      <p>${escapeHtml(ownerDecision.reason || "No decision reason supplied.")}</p>
      <dl class="overview-facts compact-facts">
        <div><dt>권한 경계</dt><dd><code>${escapeHtml(ownerDecision.authority_boundary || "blocked")}</code></dd></div>
        <div><dt>추천 workstream</dt><dd><code>${escapeHtml(ownerDecision.recommended_workstream_id || "none")}</code></dd></div>
        <div><dt>현재 선택</dt><dd>${escapeHtml(selectedWorkstream)}</dd></div>
        <div><dt>원하는 결과</dt><dd>${escapeHtml(desiredOutcome)}</dd></div>
      </dl>
      <div class="workstream-status-grid">
        ${candidates
          .map(
            (candidate) => `
              <article class="workstream-status-card">
                <div class="overview-section-heading">
                  <h5>${escapeHtml(candidate.display_name || candidate.workstream_id || "Unknown workstream")}</h5>
                  ${ownerDecisionCandidateBadges(candidate, ownerDecision, selection)}
                </div>
                <p><strong>현재 사용자 기능</strong>${escapeHtml(candidate.current_capability || "Not supplied")}</p>
                <p><strong>선택 후 사용자 결과</strong>${escapeHtml(candidate.next_user_outcome || "Not supplied")}</p>
                <div><strong>계속 잠기는 기능</strong>${listMarkup(candidate.locked_capabilities, "None declared.")}</div>
              </article>
            `,
          )
          .join("")}
      </div>
      <div>
        <p class="eyebrow">Conversation response template</p>
        <code>${escapeHtml(ownerDecision.response_template || "No response template supplied.")}</code>
      </div>
      <p class="approval-note">이 화면은 Decision 객체를 읽기만 합니다. 선택, 구현 승인, 저장, 실행, push 또는 PR 권한을 만들지 않습니다.</p>
    </section>
  `;
}

function renderRepoStatus(repo) {
  const workingTree = repo?.working_tree_status || "unknown";
  return `
    <section class="overview-card repo-status-card">
      <h3>Current Repo Status</h3>
      <dl class="overview-facts">
        <div><dt>Branch</dt><dd>${escapeHtml(repo?.branch || "unknown")}</dd></div>
        <div><dt>HEAD</dt><dd>${escapeHtml(repo?.head_short || "unknown")}</dd></div>
        <div><dt>Working tree</dt><dd><code>${escapeHtml(workingTree)}</code></dd></div>
      </dl>
      <p class="muted">${escapeHtml(repo?.protected_path_note || "jarvis.bat remains protected.")}</p>
    </section>
  `;
}

function renderOverviewSkills(skills) {
  if (!skills || !skills.length) {
    return "<p class=\"placeholder\">No skill status loaded.</p>";
  }
  return `
    <div class="overview-skill-grid">
      ${skills
        .map(
          (skill) => `
        <article class="overview-skill-card">
          <span class="status ${escapeHtml(skill.status)}">${escapeHtml(skill.status)}</span>
          <h4>${escapeHtml(skill.display_name)}</h4>
          <p>${escapeHtml(skill.safe_next_action)}</p>
          ${normalizedOverviewItemsMarkup(skill.recent_items, "No recent local examples found.")}
        </article>
      `,
        )
        .join("")}
    </div>
  `;
}

function renderRecentGroups(groups) {
  if (!groups || !groups.length) {
    return `
      <section class="overview-card">
        <h3>Recent Items</h3>
        <p class="placeholder">No read-only recent item groups found yet.</p>
      </section>
    `;
  }
  return groups
    .map(
      (group) => `
    <section class="overview-card recent-group-card">
      <div class="overview-section-heading">
        <h3>${escapeHtml(group.title)}</h3>
        <span class="overview-badge read-only">Read-only metadata</span>
      </div>
      ${normalizedOverviewItemsMarkup(group.items, group.empty_text || "No recent items found yet.")}
    </section>
  `,
    )
    .join("");
}

function renderDiscoveryRules(discovery) {
  const directories = discovery?.safe_directories || [];
  return `
    <section class="overview-card">
      <h3>Read-only Discovery Rules</h3>
      <p class="muted">Jarvis Console lists metadata only from fixed safe directories. It does not edit, delete, generate, or execute files.</p>
      <div class="overview-rule-grid">
        <div>
          <strong>Limits</strong>
          <ul class="metadata-list">
            <li>Max ${escapeHtml(discovery?.max_items_per_directory || "")} items per directory</li>
            <li>Max ${escapeHtml(discovery?.max_total_items || "")} items total per discovery call</li>
            <li>Extensions: ${escapeHtml((discovery?.allowed_extensions || []).join(", "))}</li>
          </ul>
        </div>
        <div>
          <strong>Safe directories</strong>
          <ul class="metadata-list">
            ${directories
              .map((item) => `<li>${escapeHtml(item.path)} ${item.exists ? "" : "(missing)"}</li>`)
              .join("")}
          </ul>
        </div>
      </div>
    </section>
  `;
}

function renderOverview(data) {
  if (!tasksDetails) {
    return;
  }
  tasksDetails.innerHTML = `
    ${renderProjectControl(data.project_control)}
    ${renderRepoStatus(data.repo)}
    <section class="overview-card">
      <h3>Skill Status</h3>
      ${renderOverviewSkills(data.skills)}
    </section>
    ${renderActionableTaskView(data.tasks, data.task_view_counts)}
    ${renderRecentGroups(data.recent_groups)}
    <section class="overview-card safety-card">
      <h3>Safety Notes</h3>
      ${listMarkup(data.notes, "No overview safety notes registered.")}
    </section>
    ${renderDiscoveryRules(data.discovery)}
  `;
}

function renderRecentCommits(commits) {
  if (!commits || !commits.length) {
    return "<p class=\"placeholder\">No recent commits found.</p>";
  }
  return `
    <div class="overview-list">
      ${commits
        .map(
          (commit) => `
        <article class="overview-item history-commit">
          <div class="overview-item-heading">
            <strong>${escapeHtml(commit.subject || "(no subject)")}</strong>
            <div class="overview-badges">
              <span class="overview-badge read-only">Read-only</span>
            </div>
          </div>
          <code class="history-commit-hash">${escapeHtml(commit.hash)}</code>
        </article>
      `,
        )
        .join("")}
    </div>
  `;
}

function renderHistoryDiscovery(discovery) {
  const directories = discovery?.safe_directories || [];
  return `
    <section class="overview-card">
      <h3>Read-only History Discovery</h3>
      <p class="muted">Jarvis Console lists commit and checkpoint metadata only. It does not create commits, checkpoints, reports, or files.</p>
      <div class="overview-rule-grid">
        <div>
          <strong>Limits</strong>
          <ul class="metadata-list">
            <li>Max ${escapeHtml(discovery?.max_commits || "")} commits</li>
            <li>Max ${escapeHtml(discovery?.max_items_per_directory || "")} items per directory</li>
            <li>Extensions: ${escapeHtml((discovery?.allowed_extensions || []).join(", "))}</li>
            <li>Name markers: ${escapeHtml((discovery?.name_markers || []).join(", "))}</li>
          </ul>
        </div>
        <div>
          <strong>Safe directories</strong>
          <ul class="metadata-list history-discovery-list">
            ${directories
              .map((item) => `<li>${escapeHtml(item.path)} ${item.exists ? "" : "(missing)"}</li>`)
              .join("")}
          </ul>
        </div>
      </div>
    </section>
  `;
}

function renderHistory(data) {
  if (!historyDetails) {
    return;
  }
  historyDetails.innerHTML = `
    ${renderRepoStatus(data.repo)}
    <section class="overview-card">
      <div class="overview-section-heading">
        <h3>Recent Commits</h3>
        <span class="overview-badge read-only">Read-only git log</span>
      </div>
      ${renderRecentCommits(data.recent_commits)}
    </section>
    <section class="overview-card">
      <div class="overview-section-heading">
        <h3>Checkpoint Docs</h3>
        <span class="overview-badge read-only">Read-only metadata</span>
      </div>
      ${normalizedOverviewItemsMarkup(data.checkpoint_docs, "No checkpoint docs found yet.")}
    </section>
    <section class="overview-card">
      <div class="overview-section-heading">
        <h3>Related Reports / Examples</h3>
        <span class="overview-badge read-only">Read-only metadata</span>
      </div>
      ${normalizedOverviewItemsMarkup(data.related_items, "No related reports or examples found yet.")}
    </section>
    <section class="overview-card safety-card">
      <h3>Safety Notes</h3>
      ${listMarkup(data.notes, "No history safety notes registered.")}
    </section>
    ${renderHistoryDiscovery(data.discovery)}
  `;
}

async function loadOverview({ announce = true } = {}) {
  const requestGeneration = overviewRequestGeneration + 1;
  overviewRequestGeneration = requestGeneration;
  if (!tasksDetails) {
    overviewSettledGeneration = requestGeneration;
    return {
      result: "failed",
      generation: requestGeneration,
      error: "overview_unavailable",
    };
  }
  if (!overviewHasRendered) {
    tasksDetails.innerHTML = "<p class=\"muted\">Loading Project Control overview...</p>";
  }
  try {
    const response = await fetch("/api/overview");
    const data = await response.json();
    if (requestGeneration !== overviewRequestGeneration) {
      return { result: "stale", generation: requestGeneration };
    }
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderOverview(data);
    overviewHasRendered = true;
    overviewSettledGeneration = requestGeneration;
    if (announce) {
      statusText.textContent = "Project Control overview refreshed: read-only discovery with confirmed status transitions only.";
    }
    return { result: "rendered", generation: requestGeneration };
  } catch (error) {
    if (requestGeneration !== overviewRequestGeneration) {
      return { result: "stale", generation: requestGeneration };
    }
    const message = error?.message || "Overview request failed.";
    if (!overviewHasRendered) {
      tasksDetails.innerHTML = `<p class="safety-note">Overview failed: ${escapeHtml(message)}</p>`;
    }
    overviewSettledGeneration = requestGeneration;
    if (announce) {
      statusText.textContent = overviewHasRendered
        ? `Overview refresh failed; showing the last successful result: ${message}`
        : `Overview failed: ${message}`;
    }
    return {
      result: "failed",
      generation: requestGeneration,
      error: message,
    };
  }
}

function retryOverviewRefresh() {
  return loadOverview();
}

async function loadHistory() {
  if (!historyDetails) {
    return;
  }
  historyDetails.innerHTML = "<p class=\"muted\">Loading read-only history...</p>";
  try {
    const response = await fetch("/api/history");
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderHistory(data);
    statusText.textContent = "Read-only Checkpoints / History refreshed.";
  } catch (error) {
    historyDetails.innerHTML = `<p class="safety-note">History failed: ${escapeHtml(error.message)}</p>`;
    statusText.textContent = `History failed: ${error.message}`;
  }
}

function renderRegistry(status) {
  registrySkills = status.skills || [];
  selectedSkillId = registrySkills[0]?.skill_id || "";
  renderSkillCards(registrySkills);
  if (registrySkills.length) {
    renderSkillDetail(registrySkills[0]);
  }
  renderSkillDetails("hermes_manager", "hermes");
  renderSkillDetails("daily_ai_radar", "radar");
  renderSkillDetails("settings", "settings");
  statusText.textContent = `Ready. Loaded ${registrySkills.length} read-only registry skills.`;
}

async function loadRegistryStatus() {
  try {
    const response = await fetch("/api/status");
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderRegistry(data);
  } catch (error) {
    statusText.textContent = `Registry load failed: ${error.message}`;
  }
}

async function suggestSkill() {
  const message = commandInput.value.trim();
  if (!message) {
    statusText.textContent = "Enter a goal before asking for a suggestion.";
    return;
  }

  try {
    if (!registrySkills.length && registryLoadPromise) {
      await registryLoadPromise;
    }
    const response = await fetch("/api/suggest-skill", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderSuggestion(data);
  } catch (error) {
    statusText.textContent = `Suggestion failed: ${error.message}`;
  }
}

async function prepareVoiceCandidate() {
  const transcript = voiceTranscriptInput?.value.trim() || "";
  if (!transcript) {
    statusText.textContent = "Paste a transcript before preparing a task candidate.";
    return;
  }

  try {
    if (!registrySkills.length && registryLoadPromise) {
      await registryLoadPromise;
    }
    const response = await fetch("/api/voice-inbox/prepare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript }),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    renderVoiceCandidate(data);
  } catch (error) {
    if (voiceResultBox) {
      voiceResultBox.innerHTML = `<p class="safety-note">Voice Inbox failed: ${escapeHtml(error.message)}</p>`;
    }
    statusText.textContent = `Voice Inbox failed: ${error.message}`;
  }
}

async function pasteVoiceTranscriptFromClipboard() {
  try {
    const text = await navigator.clipboard.readText();
    if (voiceTranscriptInput) {
      voiceTranscriptInput.value = text;
    }
    statusText.textContent = "Clipboard text pasted into Voice Inbox. Nothing was sent or run.";
  } catch (error) {
    statusText.textContent = `Paste failed: ${error.message}`;
  }
}

function clearVoiceTranscript() {
  if (voiceTranscriptInput) {
    voiceTranscriptInput.value = "";
  }
  if (voiceResultBox) {
    voiceResultBox.innerHTML = "<p class=\"muted\">No task candidate prepared yet.</p>";
  }
  lastVoiceCandidateData = null;
  createLocalTaskToken = "";
  createLocalTaskConfirmation = "";
  createLocalTaskBusy = false;
  createLocalTaskLastReceipt = null;
  statusText.textContent = "Voice Inbox cleared. No transcript was saved.";
}

async function copyCommand(command, nextAction = "") {
  try {
    await navigator.clipboard.writeText(command);
    hideManualCopyFallback();
    statusText.textContent = nextAction
      ? `Command copied. ${nextAction} Jarvis Console does not run it for you.`
      : "Command copied. Jarvis Console did not run it.";
  } catch (error) {
    const fallbackShown = showManualCopyFallback("Copy Command", command);
    statusText.textContent = fallbackShown
      ? "Clipboard was not available. Copy the command below manually."
      : `Copy failed: ${error.message}`;
  }
}

function hideManualCopyFallback() {
  const fallback = document.getElementById("manualCopyFallback");
  if (fallback) {
    fallback.classList.add("hidden");
  }
}

function showManualCopyFallback(label, text) {
  const fallback = document.getElementById("manualCopyFallback");
  const fallbackText = document.getElementById("manualCopyFallbackText");
  if (!fallback || !fallbackText) {
    return false;
  }
  const heading = fallback.querySelector("h4");
  if (heading) {
    heading.textContent = label ? `Manual copy fallback: ${label}` : "Manual copy fallback";
  }
  fallbackText.value = text;
  fallback.classList.remove("hidden");
  fallbackText.focus();
  fallbackText.select();
  fallbackText.setSelectionRange(0, String(text).length);
  return true;
}

async function copyPlainText(text, successMessage, manualFallbackLabel = "") {
  try {
    await navigator.clipboard.writeText(text);
    hideManualCopyFallback();
    statusText.textContent = successMessage;
  } catch (error) {
    const fallbackShown = manualFallbackLabel ? showManualCopyFallback(manualFallbackLabel, text) : false;
    statusText.textContent = fallbackShown
      ? "Clipboard was not available. Copy the text below manually."
      : `Copy failed: ${error.message}`;
  }
}

tabs.forEach((button) => {
  button.addEventListener("click", () => activateTab(button.dataset.tab));
});

suggestButton.addEventListener("click", suggestSkill);

if (prepareVoiceButton) {
  prepareVoiceButton.addEventListener("click", prepareVoiceCandidate);
}

if (pasteVoiceButton) {
  pasteVoiceButton.addEventListener("click", pasteVoiceTranscriptFromClipboard);
}

if (clearVoiceButton) {
  clearVoiceButton.addEventListener("click", clearVoiceTranscript);
}

if (refreshOverviewButton) {
  refreshOverviewButton.addEventListener("click", () => {
    retryOverviewRefresh();
  });
}

if (refreshHistoryButton) {
  refreshHistoryButton.addEventListener("click", () => {
    loadHistory();
  });
}

commandInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    suggestSkill();
  }
});

skillGrid.addEventListener("click", (event) => {
  const card = event.target.closest("[data-skill-id]");
  if (!card) {
    return;
  }
  loadSkillDetail(card.dataset.skillId);
});

document.addEventListener("click", (event) => {
  const openCreatedTaskButton = event.target.closest(".open-created-task");
  if (openCreatedTaskButton) {
    openCreatedTask();
    return;
  }

  const completionEvidencePreviewButton = event.target.closest(".preview-completion-evidence");
  if (completionEvidencePreviewButton) {
    previewCompletionEvidence(completionEvidencePreviewButton);
    return;
  }

  const completionEvidenceConfirmButton = event.target.closest(".confirm-completion-evidence");
  if (completionEvidenceConfirmButton) {
    confirmCompletionEvidence();
    return;
  }

  const taskTransitionPreviewButton = event.target.closest(".preview-task-transition");
  if (taskTransitionPreviewButton) {
    previewTaskTransition(taskTransitionPreviewButton);
    return;
  }

  const taskTransitionConfirmButton = event.target.closest(".confirm-task-transition");
  if (taskTransitionConfirmButton) {
    confirmTaskTransition();
    return;
  }

  const createLocalTaskPreviewButton = event.target.closest(".preview-create-local-task");
  if (createLocalTaskPreviewButton) {
    previewCreateLocalTask();
    return;
  }

  const createLocalTaskConfirmButton = event.target.closest(".confirm-create-local-task");
  if (createLocalTaskConfirmButton) {
    confirmCreateLocalTask();
    return;
  }

  const detailButton = event.target.closest(".open-skill-details");
  if (detailButton) {
    recommendedSkillId = detailButton.dataset.skillId || "";
    activateTab("skills");
    return;
  }

  const localUrlButton = event.target.closest(".open-local-url");
  if (localUrlButton) {
    const localUrl = localOnlyUrl(localUrlButton.dataset.localUrl);
    if (localUrl) {
      window.open(localUrl, "_blank", "noopener,noreferrer");
      statusText.textContent = "Local URL opened. Jarvis Console did not start the server.";
    }
    return;
  }

  const copyTextButton = event.target.closest(".copy-text");
  if (copyTextButton) {
    copyPlainText(
      copyTextButton.dataset.copyText || "",
      "Text copied. Jarvis Console did not run anything.",
      copyTextButton.dataset.manualCopyLabel
        || copyTextButton.getAttribute("aria-label")
        || "Copy Text",
    );
    return;
  }

  const button = event.target.closest(".copy-command");
  if (!button) {
    return;
  }
  copyCommand(button.dataset.command || "", button.dataset.copyNextAction || "");
});

const manualCopyFallbackClose = document.getElementById("manualCopyFallbackClose");
if (manualCopyFallbackClose) {
  manualCopyFallbackClose.addEventListener("click", () => {
    hideManualCopyFallback();
    statusText.textContent = "Manual copy fallback closed.";
  });
}

// task-0250 (S2a): read-only Progress tab fed by the Console relay of the S1 stream.
// Every string goes in with textContent; nothing here sends a request other than the stream.
const PROGRESS_STREAM_URL = "/api/events/stream";
const PROGRESS_EVENT_KINDS = ["job.accepted", "job.progress", "job.finished"];
const PROGRESS_MAX_TASKS = 20;
const progressStreamStatus = document.getElementById("progressStreamStatus");
const progressReconnectButton = document.getElementById("progressReconnectButton");
const progressList = document.getElementById("progressList");
const progressTasks = new Map();
let progressSource = null;

function setProgressStreamState(state, text) {
  if (!progressStreamStatus) {
    return;
  }
  progressStreamStatus.dataset.state = state;
  progressStreamStatus.textContent = text;
}

function progressEventData(event) {
  try {
    const data = JSON.parse(event.data);
    return data && typeof data === "object" ? data : null;
  } catch (error) {
    return null;
  }
}

function progressLine(label, value) {
  const line = document.createElement("p");
  const name = document.createElement("strong");
  name.textContent = `${label}: `;
  line.appendChild(name);
  line.appendChild(document.createTextNode(String(value)));
  return line;
}

function renderProgress() {
  if (!progressList) {
    return;
  }
  progressList.replaceChildren();
  if (progressTasks.size === 0) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No events yet.";
    progressList.appendChild(empty);
    return;
  }
  const entries = Array.from(progressTasks.values()).sort((a, b) => b.seq - a.seq);
  entries.forEach((entry) => {
    const card = document.createElement("article");
    card.className = "progress-card";
    card.dataset.result = entry.finished ? (entry.finished.ok ? "ok" : "failed") : "running";
    const title = document.createElement("h3");
    title.textContent = entry.taskId;
    card.appendChild(title);
    if (entry.accepted) {
      const flags = ["retry", "resume", "accept", "read_only"].filter((flag) => entry.accepted[flag] === true);
      card.appendChild(progressLine("Accepted", `${entry.accepted.work_kind || "-"}${entry.accepted.mode ? ` (${entry.accepted.mode})` : ""}${flags.length ? ` [${flags.join(", ")}]` : ""}`));
    }
    if (entry.progress) {
      const review = entry.progress.review_pass === true ? " PASS" : entry.progress.review_pass === false ? " not PASS" : "";
      // S1 leaves repairs out when it is not an int of 0 or more, so show it only when present.
      const repairs = typeof entry.progress.repairs === "number" ? ` (repairs ${entry.progress.repairs})` : "";
      card.appendChild(progressLine("Stage", `${entry.progress.stage}${review}${repairs}`));
    }
    if (entry.finished) {
      card.appendChild(progressLine("Result", `${entry.finished.ok ? "ok" : "not ok"}, ${entry.finished.stage}${entry.finished.reason ? `, ${entry.finished.reason}` : ""}`));
    }
    card.appendChild(progressLine("Last event", `#${entry.seq} ${entry.at}`));
    progressList.appendChild(card);
  });
}

function handleProgressEvent(event) {
  const data = progressEventData(event);
  if (!data || typeof data.task_id !== "string" || typeof data.seq !== "number") {
    return;
  }
  const payload = data.payload && typeof data.payload === "object" ? data.payload : {};
  const entry = progressTasks.get(data.task_id) || { taskId: data.task_id, seq: 0, at: "" };
  if (event.type === "job.accepted") {
    entry.accepted = payload;
    entry.progress = null;
    entry.finished = null;
  } else if (event.type === "job.progress") {
    entry.progress = payload;
  } else if (event.type === "job.finished") {
    entry.finished = payload;
  }
  entry.seq = data.seq;
  entry.at = String(data.at || "");
  progressTasks.delete(data.task_id);
  progressTasks.set(data.task_id, entry);
  while (progressTasks.size > PROGRESS_MAX_TASKS) {
    progressTasks.delete(progressTasks.keys().next().value);
  }
  renderProgress();
}

function handleRelayStatus(event) {
  const data = progressEventData(event);
  if (data && data.state === "online") {
    setProgressStreamState("online", "Stream: on");
  } else {
    const reason = data && typeof data.reason === "string" && data.reason ? ` (${data.reason})` : "";
    setProgressStreamState("offline", `Stream: off${reason}. Retrying automatically.`);
  }
}

function startProgressStream() {
  if (progressSource) {
    progressSource.close();
  }
  setProgressStreamState("connecting", "Stream: connecting");
  progressSource = new EventSource(PROGRESS_STREAM_URL);
  PROGRESS_EVENT_KINDS.forEach((kind) => progressSource.addEventListener(kind, handleProgressEvent));
  progressSource.addEventListener("relay.status", handleRelayStatus);
  progressSource.addEventListener("error", () => {
    if (progressSource && progressSource.readyState === EventSource.CLOSED) {
      // A refused relay (for example the two-connection limit) does not retry by itself.
      setProgressStreamState("offline", "Stream: off. Press Reconnect to try again.");
    }
  });
}

if (progressReconnectButton) {
  progressReconnectButton.addEventListener("click", () => startProgressStream());
}

registryLoadPromise = loadRegistryStatus();
// task-0162: Project Control is the first screen, so load it on first entry.
activateTab("tasks");
