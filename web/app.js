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
