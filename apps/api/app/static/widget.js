(() => {
  const script = document.currentScript;
  const assistantId = script?.dataset.assistantId;
  if (!script || !assistantId) return;

  const apiBase = (script.dataset.apiBase || new URL(script.src, window.location.href).origin).replace(/\/$/, "");
  const host = document.createElement("div");
  host.style.position = "fixed";
  host.style.right = "20px";
  host.style.bottom = "20px";
  host.style.zIndex = "2147483000";
  const shadow = host.attachShadow({ mode: "open" });
  shadow.innerHTML = `
    <style>
      *{box-sizing:border-box;font-family:Arial,Helvetica,sans-serif}
      .launcher{border:0;border-radius:999px;background:#155b43;color:#fff;padding:14px 20px;font-size:15px;font-weight:700;box-shadow:0 5px 22px #0003;cursor:pointer}
      .panel{position:absolute;right:0;bottom:64px;width:min(360px,calc(100vw - 32px));height:min(520px,calc(100vh - 120px));display:none;flex-direction:column;overflow:hidden;border:1px solid #d8e2da;border-radius:16px;background:#fff;box-shadow:0 12px 42px #0003}
      .panel.open{display:flex}.head{display:flex;align-items:center;justify-content:space-between;padding:16px;background:#143c31;color:#fff}.head strong{font-size:15px}.close{border:0;background:transparent;color:#fff;font-size:23px;cursor:pointer}
      .messages{display:flex;flex:1;flex-direction:column;gap:10px;overflow:auto;padding:14px;background:#f7f8f5}.bubble{max-width:90%;padding:10px 12px;border-radius:12px;background:#fff;color:#25352c;font-size:14px;line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere}.bubble.visitor{align-self:flex-end;background:#dceee4}.bubble a{display:block;margin-top:7px;color:#155b43;font-size:12px}
      .form{display:flex;gap:8px;padding:12px;border-top:1px solid #e1e5dc}.input{min-width:0;flex:1;padding:11px;border:1px solid #bdc9bf;border-radius:8px;font-size:14px}.send{border:0;border-radius:8px;background:#155b43;color:#fff;padding:0 14px;font-weight:700;cursor:pointer}.send:disabled{opacity:.55;cursor:wait}
    </style>
    <section class="panel" aria-label="Chat with our assistant" aria-live="polite">
      <header class="head"><strong>Ask us anything</strong><button class="close" type="button" aria-label="Close chat">×</button></header>
      <div class="messages"></div>
      <form class="form"><input class="input" maxlength="1000" placeholder="Type your message…" aria-label="Your message" required><button class="send" type="submit">Send</button></form>
    </section>
    <button class="launcher" type="button" aria-expanded="false">Chat with us</button>
  `;
  document.body.appendChild(host);

  const panel = shadow.querySelector(".panel");
  const launcher = shadow.querySelector(".launcher");
  const close = shadow.querySelector(".close");
  const messages = shadow.querySelector(".messages");
  const form = shadow.querySelector(".form");
  const input = shadow.querySelector(".input");
  const send = shadow.querySelector(".send");
  let greeted = false;

  function appendMessage(text, role, citations = []) {
    const bubble = document.createElement("div");
    bubble.className = `bubble ${role}`;
    bubble.textContent = text;
    citations.forEach((citation) => {
      if (!citation.url) return;
      const link = document.createElement("a");
      link.href = citation.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = `Source: ${citation.title}`;
      bubble.appendChild(link);
    });
    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;
  }

  function setOpen(open) {
    panel.classList.toggle("open", open);
    launcher.setAttribute("aria-expanded", String(open));
    if (open) {
      input.focus();
      if (!greeted) {
        greeted = true;
        appendMessage("Hi! I'm here to help with information from this website. What would you like to know?", "assistant");
      }
    }
  }

  launcher.addEventListener("click", () => setOpen(!panel.classList.contains("open")));
  close.addEventListener("click", () => setOpen(false));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message) return;
    appendMessage(message, "visitor");
    input.value = "";
    send.disabled = true;
    send.textContent = "…";
    try {
      const response = await fetch(`${apiBase}/api/v1/public/assistants/${assistantId}/messages`, {
        method: "POST",
        headers: { "Content-Type": "text/plain;charset=UTF-8" },
        body: JSON.stringify({ message }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "The assistant could not reply. Please try again later.");
      appendMessage(result.answer, "assistant", result.citations || []);
    } catch (error) {
      appendMessage(error instanceof Error ? error.message : "The assistant could not reply. Please try again later.", "assistant");
    } finally {
      send.disabled = false;
      send.textContent = "Send";
      input.focus();
    }
  });
})();
