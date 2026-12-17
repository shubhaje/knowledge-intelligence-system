const messages = document.getElementById("messages");
const composer = document.getElementById("composer");
const question = document.getElementById("question");
const sendBtn = document.getElementById("send");
const fileInput = document.getElementById("file-input");
const dropzone = document.getElementById("dropzone");
const uploadStatus = document.getElementById("upload-status");
const docList = document.getElementById("doc-list");
const clearBtn = document.getElementById("clear-chat");

function scrollToEnd() {
  messages.scrollTop = messages.scrollHeight;
}

function addMessage(kind, text) {
  const note = messages.querySelector(".empty");
  if (note) note.remove();
  const el = document.createElement("div");
  el.className = "msg " + kind;
  if (kind.startsWith("bot")) {
    const body = document.createElement("div");
    body.className = "text";
    body.textContent = text;
    el.appendChild(body);
  } else {
    el.textContent = text;
  }
  messages.appendChild(el);
  scrollToEnd();
  return el;
}

function showSources(el, sources) {
  if (!sources || !sources.length) return;
  const wrap = document.createElement("div");
  wrap.className = "sources";
  sources.forEach((s) => {
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = s.page ? `${s.file}, page ${s.page}` : s.file;
    wrap.appendChild(chip);
  });
  el.appendChild(wrap);
}

async function loadDocuments() {
  try {
    const res = await fetch("/documents");
    const data = await res.json();
    docList.innerHTML = "";
    if (!data.documents.length) {
      docList.innerHTML = '<li class="doc-empty">Nothing uploaded yet.</li>';
      return;
    }
    data.documents.forEach((name) => {
      const li = document.createElement("li");
      li.textContent = name;
      docList.appendChild(li);
    });
  } catch (err) {
    console.error(err);
  }
}

function setStatus(text, kind) {
  uploadStatus.textContent = text;
  uploadStatus.className = "upload-status" + (kind ? " " + kind : "");
}

async function uploadFile(file) {
  if (!file) return;
  setStatus(`Reading ${file.name}. The first upload also loads the embedding model, so it can take a minute.`);
  const form = new FormData();
  form.append("file", file);
  try {
    const res = await fetch("/upload", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Upload failed.");
    setStatus(`${data.message} (${data.chunks} chunks)`, "ok");
    loadDocuments();
  } catch (err) {
    setStatus(err.message, "error");
  } finally {
    fileInput.value = "";
  }
}

fileInput.addEventListener("change", () => uploadFile(fileInput.files[0]));

["dragenter", "dragover"].forEach((evt) =>
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.add("drag");
  })
);
["dragleave", "drop"].forEach((evt) =>
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.remove("drag");
  })
);
dropzone.addEventListener("drop", (e) => uploadFile(e.dataTransfer.files[0]));

composer.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = question.value.trim();
  if (!text) return;

  addMessage("user", text);
  question.value = "";
  question.style.height = "auto";
  sendBtn.disabled = true;
  const pending = addMessage("bot pending", "Searching your documents...");

  try {
    const res = await fetch("/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Something went wrong.");
    pending.classList.remove("pending");
    pending.querySelector(".text").textContent = data.answer;
    showSources(pending, data.sources);
  } catch (err) {
    pending.classList.remove("pending");
    pending.classList.add("error");
    pending.querySelector(".text").textContent = err.message;
  } finally {
    sendBtn.disabled = false;
    question.focus();
    scrollToEnd();
  }
});

question.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    composer.requestSubmit();
  }
});
question.addEventListener("input", () => {
  question.style.height = "auto";
  question.style.height = Math.min(question.scrollHeight, 160) + "px";
});

clearBtn.addEventListener("click", async () => {
  await fetch("/reset", { method: "POST" });
  messages.innerHTML = "";
  const note = document.createElement("div");
  note.className = "empty";
  note.innerHTML = '<p class="empty-title">Conversation cleared</p><p>Your documents are still available. Ask a new question.</p>';
  messages.appendChild(note);
});

loadDocuments();
