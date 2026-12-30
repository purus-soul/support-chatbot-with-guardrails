const MAX_LENGTH = 2000;
const REQUEST_TIMEOUT_MS = 90000;

const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const chatBody = document.getElementById("chatBody");
const sendButton = document.getElementById("sendButton");
const clearButton = document.getElementById("clearButton");
const charCount = document.getElementById("charCount");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");
const welcomeTemplate = document.getElementById("welcomePanel")?.cloneNode(true) || null;

let activeController = null;

const MODE_LABELS = {
    deterministic_returns: { label: "Verified policy", cls: "mode-deterministic" },
    deterministic_unavailable: { label: "Policy gap notice", cls: "mode-deterministic" },
    verified_llm: { label: "Verified LLM", cls: "mode-verified" },
    fallback: { label: "Safe fallback", cls: "mode-fallback" },
};

function updateCharCount() {
    const length = messageInput.value.length;
    charCount.textContent = `${length} / ${MAX_LENGTH}`;
    charCount.classList.toggle("near-limit", length >= MAX_LENGTH - 200);
}

function autoResizeInput() {
    messageInput.style.height = "auto";
    messageInput.style.height = `${Math.min(messageInput.scrollHeight, 120)}px`;
}

function addMessage(text, type, metadata = null) {
    const group = document.createElement("div");
    group.className = `message-group ${type}`;

    const message = document.createElement("div");
    message.className = `message ${type}`;
    message.textContent = text;
    group.appendChild(message);

    if (metadata && type === "bot") {
        const metaRow = document.createElement("div");
        metaRow.className = "message-meta";

        const modeInfo = MODE_LABELS[metadata.response_mode];
        if (modeInfo) {
            const modeChip = document.createElement("span");
            modeChip.className = `meta-chip ${modeInfo.cls}`;
            modeChip.textContent = modeInfo.label;
            metaRow.appendChild(modeChip);
        }

        if (Array.isArray(metadata.sources)) {
            metadata.sources.forEach((source) => {
                const sourceChip = document.createElement("span");
                sourceChip.className = "meta-chip";
                sourceChip.textContent = source;
                metaRow.appendChild(sourceChip);
            });
        }

        if (typeof metadata.latency_ms === "number") {
            const latencyChip = document.createElement("span");
            latencyChip.className = "meta-chip";
            latencyChip.textContent = `${(metadata.latency_ms / 1000).toFixed(2)}s`;
            metaRow.appendChild(latencyChip);
        }

        if (metaRow.childElementCount > 0) {
            group.appendChild(metaRow);
        }
    }

    chatBody.appendChild(group);
    chatBody.scrollTop = chatBody.scrollHeight;
    return group;
}

function bindSuggestions() {
    chatBody.querySelectorAll(".suggestion").forEach((button) => {
        button.addEventListener("click", () => {
            messageInput.value = button.textContent;
            updateCharCount();
            autoResizeInput();
            messageInput.focus();
        });
    });
}

function resetConversation() {
    if (activeController) {
        activeController.abort();
        activeController = null;
    }

    chatBody.textContent = "";
    if (welcomeTemplate) {
        chatBody.appendChild(welcomeTemplate.cloneNode(true));
        bindSuggestions();
    }

    messageInput.value = "";
    updateCharCount();
    autoResizeInput();
    sendButton.disabled = false;
    sendButton.textContent = "Send ↑";
    messageInput.focus();
}

async function checkHealth() {
    try {
        const response = await fetch("/health");
        if (!response.ok) throw new Error("Health check failed");
        statusDot.classList.remove("offline");
        statusText.textContent = "AI support · Local model";
    } catch {
        statusDot.classList.add("offline");
        statusText.textContent = "Service unreachable";
    }
}

async function parseJsonSafely(response) {
    const rawText = await response.text();
    if (!rawText) return null;

    try {
        return JSON.parse(rawText);
    } catch {
        return null;
    }
}

bindSuggestions();
clearButton.addEventListener("click", resetConversation);

messageInput.addEventListener("input", () => {
    updateCharCount();
    autoResizeInput();
});

messageInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        chatForm.requestSubmit();
    }
});

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = messageInput.value.trim();
    if (!message || sendButton.disabled) return;

    const welcome = chatBody.querySelector(".welcome");
    if (welcome) welcome.remove();

    addMessage(message, "user");
    messageInput.value = "";
    updateCharCount();
    autoResizeInput();

    sendButton.disabled = true;
    sendButton.textContent = "Wait...";

    const loadingMessage = addMessage("Thinking...", "bot");
    const controller = new AbortController();
    activeController = controller;
    const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ message }),
            signal: controller.signal,
        });

        const data = await parseJsonSafely(response);
        loadingMessage.remove();

        if (!response.ok) {
            const detail = data?.detail || `Request failed (HTTP ${response.status}).`;
            throw new Error(detail);
        }

        if (!data || typeof data.answer !== "string") {
            throw new Error("Received an unexpected response from the support service.");
        }

        addMessage(data.answer, "bot", {
            response_mode: data.response_mode,
            sources: data.sources,
            latency_ms: data.latency_ms,
        });
    } catch (error) {
        loadingMessage.remove();
        if (error.name === "AbortError") {
            addMessage("Request timed out or was cancelled. Please try again.", "error");
        } else {
            addMessage(
                error.message || "Unable to connect to the support service.",
                "error"
            );
        }
    } finally {
        window.clearTimeout(timeoutId);
        if (activeController === controller) {
            activeController = null;
        }
        sendButton.disabled = false;
        sendButton.textContent = "Send ↑";
        messageInput.focus();
    }
});

checkHealth();
updateCharCount();
