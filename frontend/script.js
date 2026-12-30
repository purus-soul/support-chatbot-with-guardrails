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
const authPanel = document.getElementById("authPanel");
const otpRequestForm = document.getElementById("otpRequestForm");
const otpVerifyForm = document.getElementById("otpVerifyForm");
const emailInput = document.getElementById("emailInput");
const otpInput = document.getElementById("otpInput");
const requestOtpButton = document.getElementById("requestOtpButton");
const verifyOtpButton = document.getElementById("verifyOtpButton");
const changeEmailButton = document.getElementById("changeEmailButton");
const authMessage = document.getElementById("authMessage");
const userBadge = document.getElementById("userBadge");
const logoutButton = document.getElementById("logoutButton");
const welcomeTemplate = document.getElementById("welcomePanel")?.cloneNode(true) || null;

let activeController = null;
let pendingEmail = "";

const MODE_LABELS = {
    deterministic_returns: { label: "Verified policy", cls: "mode-deterministic" },
    deterministic_tracking: { label: "Verified policy", cls: "mode-deterministic" },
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
    // Adjust rows attribute instead of inline style so strict CSP style-src 'self' holds.
    const lines = messageInput.value.split("\n").length;
    messageInput.rows = Math.min(Math.max(lines, 1), 5);
}

function setAuthMessage(text, isError = false) {
    authMessage.textContent = text;
    authMessage.classList.toggle("error", isError);
}

function showChatView(email = null) {
    authPanel.hidden = true;
    chatBody.hidden = false;
    chatForm.hidden = false;
    clearButton.hidden = false;

    if (email) {
        userBadge.textContent = email;
        userBadge.hidden = false;
        logoutButton.hidden = false;
    } else {
        userBadge.hidden = true;
        logoutButton.hidden = true;
    }
    messageInput.focus();
}

function showAuthView(notice = "") {
    authPanel.hidden = false;
    chatBody.hidden = true;
    chatForm.hidden = true;
    clearButton.hidden = true;
    userBadge.hidden = true;
    logoutButton.hidden = true;
    otpRequestForm.hidden = false;
    otpVerifyForm.hidden = true;
    otpInput.value = "";
    setAuthMessage(notice, false);
    emailInput.focus();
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

async function parseJsonSafely(response) {
    const rawText = await response.text();
    if (!rawText) return null;

    try {
        return JSON.parse(rawText);
    } catch {
        return null;
    }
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

async function checkAuthStatus() {
    try {
        const response = await fetch("/auth/status");
        const data = await parseJsonSafely(response);
        if (!response.ok || !data) {
            showChatView();
            return;
        }

        if (data.auth_required && !data.authenticated) {
            showAuthView();
        } else {
            showChatView(data.authenticated ? data.email : null);
        }
    } catch {
        showChatView();
    }
}

otpRequestForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const email = emailInput.value.trim();
    if (!email) return;

    requestOtpButton.disabled = true;
    setAuthMessage("Sending verification code...");

    try {
        const response = await fetch("/auth/request-otp", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email }),
        });
        const data = await parseJsonSafely(response);

        if (!response.ok) {
            throw new Error(data?.detail || "Could not send verification code.");
        }

        pendingEmail = email;
        otpRequestForm.hidden = true;
        otpVerifyForm.hidden = false;
        otpInput.value = "";
        otpInput.focus();
        setAuthMessage(data?.message || "Verification code sent.");
    } catch (error) {
        setAuthMessage(error.message || "Could not send verification code.", true);
    } finally {
        requestOtpButton.disabled = false;
    }
});

otpVerifyForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const code = otpInput.value.trim();
    if (!pendingEmail || !code) return;

    verifyOtpButton.disabled = true;
    setAuthMessage("Verifying code...");

    try {
        const response = await fetch("/auth/verify-otp", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: pendingEmail, code }),
        });
        const data = await parseJsonSafely(response);

        if (!response.ok) {
            throw new Error(data?.detail || "Invalid or expired code.");
        }

        setAuthMessage("");
        showChatView(data?.email || pendingEmail);
    } catch (error) {
        setAuthMessage(error.message || "Invalid or expired code.", true);
    } finally {
        verifyOtpButton.disabled = false;
    }
});

changeEmailButton.addEventListener("click", () => {
    otpRequestForm.hidden = false;
    otpVerifyForm.hidden = true;
    otpInput.value = "";
    setAuthMessage("");
    emailInput.focus();
});

logoutButton.addEventListener("click", async () => {
    try {
        await fetch("/auth/logout", { method: "POST" });
    } catch {
        // Always reset the UI even if logout request fails.
    }
    resetConversation();
    showAuthView("You have been signed out.");
});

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

        if (response.status === 401) {
            showAuthView("Your session expired. Please sign in again.");
            return;
        }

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
        if (!chatForm.hidden) {
            messageInput.focus();
        }
    }
});

checkHealth();
checkAuthStatus();
updateCharCount();
