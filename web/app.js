const messages = document.getElementById("messages");
const form = document.getElementById("chatForm");
const promptBox = document.getElementById("prompt");
const send = document.getElementById("send");
const agentBar = document.getElementById("agentBar");
let conversationId = null;

function addBubble(role, text) {
  const node = document.createElement("div");
  node.className = "bubble " + role;
  const who = document.createElement("div");
  who.className = "who";
  who.textContent = role === "user" ? "YOU" : "TORIUS · LEAD AGENT";
  const body = document.createElement("div");
  body.textContent = text;
  node.append(who, body);
  messages.append(node);
  messages.scrollTop = messages.scrollHeight;
}
function clearWelcome() {
  const welcome = messages.querySelector(".welcome");
  if (welcome) welcome.remove();
}
async function checkStatus() {
  const dot = document.getElementById("statusDot");
  const label = document.getElementById("statusText");
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    dot.classList.toggle("ready", data.ready);
    label.textContent = data.ready ? "AI connection ready" : "API key required";
  } catch {
    label.textContent = "Server connection unavailable";
  }
}
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = promptBox.value.trim();
  if (!message) return;
  clearWelcome();
  addBubble("user", message);
  promptBox.value = "";
  send.disabled = true;
  send.textContent = "Working…";
  agentBar.textContent = "Lead Agent is assigning specialists…";
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({message, conversation_id: conversationId})
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Request failed");
    conversationId = data.conversation_id;
    addBubble("assistant", data.response);
    agentBar.innerHTML = "";
    const wrap = document.createElement("div");
    wrap.className = "agent-pills";
    data.agents.forEach((name) => {
      const pill = document.createElement("span");
      pill.textContent = name;
      wrap.append(pill);
    });
    agentBar.append(wrap);
  } catch (error) {
    addBubble("assistant", "I couldn't complete that task. " + error.message);
    agentBar.textContent = "Check your API key and server logs.";
  } finally {
    send.disabled = false;
    send.textContent = "Send ↑";
    promptBox.focus();
  }
});
document.getElementById("newChat").addEventListener("click", () => {
  conversationId = null;
  messages.innerHTML = "";
  const welcome = document.createElement("div");
  welcome.className = "welcome";
  welcome.innerHTML = '<div class="welcome-icon">T</div><h2>New task started</h2><p>Give your development team its next task.</p>';
  messages.append(welcome);
  agentBar.textContent = "Ready for a new task";
  promptBox.focus();
});
document.querySelectorAll("[data-prompt]").forEach(button => {
  button.addEventListener("click", () => {
    promptBox.value = button.dataset.prompt;
    promptBox.focus();
  });
});
promptBox.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});
checkStatus();


// Godot workspace tools: inspect first, review proposals, then explicitly apply.
const projectName = document.getElementById("projectName");
const projectInfo = document.getElementById("projectInfo");
const projectFile = document.getElementById("projectFile");
const filePreview = document.getElementById("filePreview");
const proposalArea = document.getElementById("proposalArea");
let pendingProposal = null;

async function scanProject() {
  projectInfo.textContent = "Scanning allowed text files…";
  try {
    const response = await fetch("/api/project/status");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Project scan failed");
    projectName.textContent = data.project_name;
    projectInfo.textContent = data.file_count + " supported files found" + (data.truncated ? " (first 400 shown)" : "");
    projectFile.innerHTML = '<option value="">Select a project file</option>';
    data.files.forEach(path => {
      const option = document.createElement("option");
      option.value = path;
      option.textContent = path;
      projectFile.append(option);
    });
    filePreview.textContent = "Choose a file and press Inspect.";
  } catch (error) {
    projectName.textContent = "Project not connected";
    projectInfo.textContent = error.message;
  }
}
document.getElementById("scanProject").addEventListener("click", scanProject);
document.getElementById("readProjectFile").addEventListener("click", async () => {
  if (!projectFile.value) return;
  filePreview.textContent = "Reading…";
  try {
    const response = await fetch("/api/project/read", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({path:projectFile.value})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Read failed");
    filePreview.textContent = data.content;
  } catch (error) { filePreview.textContent = error.message; }
});
document.getElementById("proposeChanges").addEventListener("click", async () => {
  const task = document.getElementById("codeTask").value.trim();
  if (!task) { proposalArea.textContent = "Describe the code change first."; return; }
  proposalArea.textContent = "Torius is inspecting the selected project files and drafting a proposal…";
  try {
    const response = await fetch("/api/project/propose", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({task, files: projectFile.value ? [projectFile.value] : []})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Proposal failed");
    pendingProposal = data.id;
    proposalArea.replaceChildren();
    const summary = document.createElement("p");
    summary.textContent = data.summary || "Review the proposed changes below.";
    proposalArea.append(summary);
    if (!data.changes.length) {
      const empty = document.createElement("p");
      empty.textContent = "No safe changes were proposed.";
      proposalArea.append(empty);
    }
    data.changes.forEach(change => {
      const title = document.createElement("strong");
      title.textContent = change.path;
      const reason = document.createElement("p");
      reason.textContent = change.reason;
      const preview = document.createElement("pre");
      preview.className = "file-preview";
      preview.textContent = change.content;
      proposalArea.append(title, reason, preview);
    });
    if (data.changes.length) {
      const confirm = document.createElement("label");
      confirm.className = "confirm-line";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      const text = document.createElement("span");
      text.textContent = "I reviewed this proposal and approve applying these files";
      confirm.append(checkbox, text);
      const apply = document.createElement("button");
      apply.type = "button";
      apply.textContent = "Apply approved changes";
      apply.disabled = true;
      checkbox.addEventListener("change", () => apply.disabled = !checkbox.checked);
      apply.addEventListener("click", async () => {
        apply.disabled = true;
        apply.textContent = "Applying…";
        try {
          const result = await fetch("/api/project/proposals/" + pendingProposal + "/apply", {
            method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({confirm:true})
          });
          const payload = await result.json();
          if (!result.ok) throw new Error(payload.detail || "Apply failed");
          proposalArea.append(document.createTextNode("Applied: " + payload.applied.join(", ") + ". Backup ID: " + payload.backup_id));
          await scanProject();
        } catch (error) {
          apply.disabled = false;
          apply.textContent = "Apply approved changes";
          proposalArea.append(document.createTextNode(error.message));
        }
      });
      proposalArea.append(confirm, apply);
    }
  } catch (error) { proposalArea.textContent = error.message; }
});
