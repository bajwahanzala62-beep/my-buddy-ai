const chat = document.getElementById("chat-box");
const input = document.getElementById("message");
const historyList = document.getElementById("historyList");
const historyEmpty = document.getElementById("historyEmpty");

const muteBtn = document.getElementById("muteBtn");
const stopVoiceBtn = document.getElementById("stopVoiceBtn");
const themeBtn = document.getElementById("themeBtn");
const clearChatBtn = document.getElementById("clearChatBtn");
const micBtn = document.getElementById("micBtn");

const sidebar = document.getElementById("sidebar");
const sidebarOverlay = document.getElementById("sidebarOverlay");
const menuBtn = document.getElementById("menuBtn");
const sidebarClose = document.getElementById("sidebarClose");

const attachBtn = document.getElementById("attachBtn");
const imageInput = document.getElementById("imageInput");
const imagePreview = document.getElementById("imagePreview");
const imagePreviewThumb = document.getElementById("imagePreviewThumb");
const previewFileIcon = document.getElementById("previewFileIcon");
const imagePreviewName = document.getElementById("imagePreviewName");
const removeImageBtn = document.getElementById("removeImageBtn");

let voiceEnabled = localStorage.getItem("mb_voice") !== "off";
let theme = localStorage.getItem("mb_theme") || "dark";
let currentConversationId = null;

let selectedFile = null;
let selectedFilePreviewUrl = null;
const MAX_IMAGE_MB = 4;
const MAX_PDF_MB = 8;

const WELCOME_HTML = `
    <div class="bot-message">
        <div class="avatar bot-avatar"><i class="fa-solid fa-robot"></i></div>
        <div class="bubble">
            <div class="bubble-text">Hey, I'm My Buddy 👋<br>What can I help you with today?</div>
        </div>
    </div>
`;

// ---------- init ----------

applyTheme(theme);
applyMuteIcon();
loadConversations();

// ---------- helpers ----------

function formatTime(dateStr) {
    const d = dateStr ? new Date(dateStr + "Z") : new Date();
    if (isNaN(d.getTime())) return "";
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function dateGroupLabel(dateStr) {
    const d = new Date(dateStr + "Z");
    if (isNaN(d.getTime())) return "Earlier";

    const now = new Date();
    const startOfDay = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate());

    const diffDays = Math.round((startOfDay(now) - startOfDay(d)) / 86400000);

    if (diffDays <= 0) return "Today";
    if (diffDays === 1) return "Yesterday";
    if (diffDays < 7) return "This week";
    return "Earlier";
}

function renderMarkdown(text) {
    try {
        return marked.parse(text);
    } catch (e) {
        return escapeHtml(text);
    }
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

function scrollToBottom() {
    chat.scrollTop = chat.scrollHeight;
}

function appendUserMessage(text, timestamp, attachment) {
    // attachment: { type: "image", url } or { type: "pdf", name } or null

    let attachmentHtml = "";

    if (attachment && attachment.type === "image") {
        attachmentHtml = `<img class="bubble-image" src="${attachment.url}" alt="Attached image">`;
    } else if (attachment && attachment.type === "pdf") {
        attachmentHtml = `
            <div class="bubble-file-chip">
                <i class="fa-solid fa-file-pdf"></i>
                <span>${escapeHtml(attachment.name)}</span>
            </div>
        `;
    }

    const el = document.createElement("div");
    el.className = "user-message";
    el.innerHTML = `
        <div class="avatar user-avatar"><i class="fa-solid fa-user"></i></div>
        <div class="bubble">
            ${attachmentHtml}
            <div class="bubble-text">${escapeHtml(text)}</div>
            <div class="bubble-time">${formatTime(timestamp)}</div>
        </div>
    `;
    chat.appendChild(el);
}

function appendBotMessage(text, timestamp) {
    const el = document.createElement("div");
    el.className = "bot-message";
    el.innerHTML = `
        <div class="avatar bot-avatar"><i class="fa-solid fa-robot"></i></div>
        <div class="bubble">
            <div class="bubble-text">${renderMarkdown(text)}</div>
            <div class="bubble-time">${formatTime(timestamp)}</div>
        </div>
    `;
    chat.appendChild(el);
}

function appendLoading() {
    const el = document.createElement("div");
    el.className = "bot-message loading";
    el.id = "loading";
    el.innerHTML = `
        <div class="avatar bot-avatar"><i class="fa-solid fa-robot"></i></div>
        <div class="bubble">
            <span class="dot"></span><span class="dot"></span><span class="dot"></span>
        </div>
    `;
    chat.appendChild(el);
    scrollToBottom();
    return el;
}

function appendError(msg) {
    const el = document.createElement("div");
    el.className = "bot-message error";
    el.innerHTML = `
        <div class="avatar bot-avatar"><i class="fa-solid fa-triangle-exclamation"></i></div>
        <div class="bubble"><div class="bubble-text">${escapeHtml(msg)}</div></div>
    `;
    chat.appendChild(el);
    scrollToBottom();
}

// ---------- attachment (image or PDF) ----------

attachBtn.addEventListener("click", () => imageInput.click());

imageInput.addEventListener("change", () => {

    const file = imageInput.files[0];
    if (!file) return;

    const isImage = file.type.startsWith("image/");
    const isPdf = file.type === "application/pdf";

    if (!isImage && !isPdf) {
        alert("Please select an image or a PDF file.");
        imageInput.value = "";
        return;
    }

    const maxMb = isImage ? MAX_IMAGE_MB : MAX_PDF_MB;

    if (file.size > maxMb * 1024 * 1024) {
        alert(`${isImage ? "Images" : "PDFs"} must be under ${maxMb}MB.`);
        imageInput.value = "";
        return;
    }

    selectedFile = file;

    if (isImage) {
        selectedFilePreviewUrl = URL.createObjectURL(file);
        imagePreviewThumb.src = selectedFilePreviewUrl;
        imagePreviewThumb.style.display = "block";
        previewFileIcon.style.display = "none";
    } else {
        selectedFilePreviewUrl = null;
        imagePreviewThumb.style.display = "none";
        previewFileIcon.style.display = "flex";
    }

    imagePreviewName.textContent = file.name;
    imagePreview.classList.add("visible");
});

removeImageBtn.addEventListener("click", clearSelectedFile);

function clearSelectedFile() {
    selectedFile = null;
    selectedFilePreviewUrl = null;
    imageInput.value = "";
    imagePreview.classList.remove("visible");
}

// ---------- send / receive (streaming) ----------

async function sendMessage() {

    const text = input.value.trim();
    if (text === "" && !selectedFile) return;

    const fileToSend = selectedFile;
    const isImageAttachment = fileToSend && fileToSend.type.startsWith("image/");

    let bubbleAttachment = null;
    let fallbackText = "";

    if (fileToSend) {
        if (isImageAttachment) {
            bubbleAttachment = { type: "image", url: selectedFilePreviewUrl };
            fallbackText = "📎 Sent an image";
        } else {
            bubbleAttachment = { type: "pdf", name: fileToSend.name };
            fallbackText = `📎 Sent ${fileToSend.name}`;
        }
    }

    appendUserMessage(text || fallbackText, null, bubbleAttachment);
    clearSelectedFile();
    input.value = "";

    const loadingEl = appendLoading();
    scrollToBottom();

    const formData = new FormData();
    formData.append("message", text);
    formData.append("voice_enabled", voiceEnabled ? "true" : "false");
    formData.append("conversation_id", currentConversationId || "");
    if (fileToSend) formData.append("attachment", fileToSend);

    let fullText = "";
    let bubbleTextEl = null;

    try {

        const response = await fetch("/chat", {
            method: "POST",
            body: formData
        });

        if (!response.ok || !response.body) {
            const data = await response.json().catch(() => ({}));
            throw new Error(data.reply || "Server error");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {

            const { done, value } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const events = buffer.split("\n\n");
            buffer = events.pop();

            for (const evt of events) {

                if (!evt.startsWith("data: ")) continue;

                let payload;
                try {
                    payload = JSON.parse(evt.slice(6));
                } catch (e) {
                    continue;
                }

                if (payload.conversation_id) {
                    currentConversationId = payload.conversation_id;
                }

                if (payload.delta) {

                    fullText += payload.delta;

                    if (!bubbleTextEl) {
                        // Replace the loading dots with a live streaming bubble
                        loadingEl.classList.remove("loading");
                        loadingEl.removeAttribute("id");
                        loadingEl.innerHTML = `
                            <div class="avatar bot-avatar"><i class="fa-solid fa-robot"></i></div>
                            <div class="bubble">
                                <div class="bubble-text"></div>
                                <div class="bubble-time">${formatTime()}</div>
                            </div>
                        `;
                        bubbleTextEl = loadingEl.querySelector(".bubble-text");
                    }

                    bubbleTextEl.innerHTML = renderMarkdown(fullText);
                    scrollToBottom();
                }

                if (payload.done) {
                    loadConversations();
                }
            }
        }

        if (!bubbleTextEl) {
            document.getElementById("loading")?.remove();
            appendError("My Buddy didn't respond. Please try again.");
        }

    } catch (error) {

        console.error(error);
        document.getElementById("loading")?.remove();
        appendError(error.message || "Couldn't reach My Buddy. Check your connection and try again.");

    }
}

input.addEventListener("keypress", function (e) {
    if (e.key === "Enter") sendMessage();
});

// ---------- voice input ----------

function startVoice() {

    if (!("webkitSpeechRecognition" in window)) {
        alert("Speech recognition isn't supported in this browser.");
        return;
    }

    const recognition = new webkitSpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    micBtn.classList.add("listening");
    recognition.start();

    recognition.onresult = function (event) {
        input.value = event.results[0][0].transcript;
        sendMessage();
    };

    recognition.onerror = function () {
        alert("Couldn't recognize voice. Please try again.");
    };

    recognition.onend = function () {
        micBtn.classList.remove("listening");
    };
}

// ---------- mute / stop voice ----------

function applyMuteIcon() {
    muteBtn.innerHTML = voiceEnabled
        ? '<i class="fa-solid fa-volume-high"></i>'
        : '<i class="fa-solid fa-volume-xmark"></i>';
    muteBtn.classList.toggle("active", !voiceEnabled);
    muteBtn.title = voiceEnabled ? "Mute voice replies" : "Unmute voice replies";
}

muteBtn.addEventListener("click", () => {
    voiceEnabled = !voiceEnabled;
    localStorage.setItem("mb_voice", voiceEnabled ? "on" : "off");
    applyMuteIcon();
});

stopVoiceBtn.addEventListener("click", async () => {
    try {
        await fetch("/stop-voice", { method: "POST" });
    } catch (e) {
        console.error(e);
    }
});

// ---------- theme ----------

function applyTheme(t) {
    document.documentElement.setAttribute("data-theme", t);
    themeBtn.innerHTML = t === "dark"
        ? '<i class="fa-solid fa-moon"></i>'
        : '<i class="fa-solid fa-sun"></i>';
}

themeBtn.addEventListener("click", () => {
    theme = theme === "dark" ? "light" : "dark";
    localStorage.setItem("mb_theme", theme);
    applyTheme(theme);
});

// ---------- new chat ----------

clearChatBtn.addEventListener("click", () => {
    currentConversationId = null;
    chat.innerHTML = WELCOME_HTML;
    clearSelectedFile();
    input.focus();
    highlightActiveConversation();
    closeSidebar();
});

// ---------- conversations sidebar ----------

async function loadConversations() {

    try {

        const response = await fetch("/conversations");
        const data = await response.json();
        const items = data.conversations || [];

        historyList.querySelectorAll(".history-group-label, .history-item").forEach(el => el.remove());

        if (items.length === 0) {
            historyEmpty.style.display = "block";
            return;
        }

        historyEmpty.style.display = "none";

        let lastGroup = null;

        items.forEach(item => {

            const group = dateGroupLabel(item.updated_at);

            if (group !== lastGroup) {
                const label = document.createElement("div");
                label.className = "history-group-label";
                label.textContent = group;
                historyList.appendChild(label);
                lastGroup = group;
            }

            const el = document.createElement("div");
            el.className = "history-item";
            el.dataset.id = item.id;
            if (item.id === currentConversationId) el.classList.add("active");

            el.innerHTML = `
                <span class="history-item-title">${escapeHtml(item.title)}</span>
                <button class="history-delete" aria-label="Delete conversation" title="Delete">
                    <i class="fa-solid fa-trash"></i>
                </button>
            `;

            el.addEventListener("click", () => openConversation(item.id));

            el.querySelector(".history-delete").addEventListener("click", (e) => {
                e.stopPropagation();
                deleteConversation(item.id);
            });

            historyList.appendChild(el);
        });

    } catch (e) {
        console.error(e);
    }
}

function highlightActiveConversation() {
    historyList.querySelectorAll(".history-item").forEach(el => {
        el.classList.toggle("active", Number(el.dataset.id) === currentConversationId);
    });
}

async function openConversation(conversationId) {

    try {

        const response = await fetch(`/conversation/${conversationId}`);
        const data = await response.json();
        const messages = data.messages || [];

        currentConversationId = conversationId;
        chat.innerHTML = "";
        clearSelectedFile();

        if (messages.length === 0) {
            chat.innerHTML = WELCOME_HTML;
        } else {
            messages.forEach(m => {
                appendUserMessage(m.user_message, m.created_at);
                appendBotMessage(m.ai_message, m.created_at);
            });
        }

        scrollToBottom();
        highlightActiveConversation();
        closeSidebar();
        input.focus();

    } catch (e) {
        console.error(e);
    }
}

async function deleteConversation(conversationId) {

    if (!confirm("Delete this conversation? This can't be undone.")) return;

    try {

        await fetch(`/conversation/${conversationId}`, { method: "DELETE" });

        if (conversationId === currentConversationId) {
            currentConversationId = null;
            chat.innerHTML = WELCOME_HTML;
        }

        loadConversations();

    } catch (e) {
        console.error(e);
    }
}

// ---------- mobile sidebar ----------

function openSidebar() {
    sidebar.classList.add("open");
    sidebarOverlay.classList.add("open");
}

function closeSidebar() {
    sidebar.classList.remove("open");
    sidebarOverlay.classList.remove("open");
}

menuBtn.addEventListener("click", openSidebar);
sidebarClose.addEventListener("click", closeSidebar);
sidebarOverlay.addEventListener("click", closeSidebar);
