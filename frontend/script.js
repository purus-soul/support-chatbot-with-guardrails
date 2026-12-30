
const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const chatBody = document.getElementById("chatBody");
const sendButton = document.getElementById("sendButton");

function addMessage(text, type) {
    const message = document.createElement("div");
    message.className = `message ${type}`;
    message.textContent = text;
    chatBody.appendChild(message);
    chatBody.scrollTop = chatBody.scrollHeight;
    return message;
}

document.querySelectorAll(".suggestion").forEach((button) => {
    button.addEventListener("click", () => {
        messageInput.value = button.textContent;
        messageInput.focus();
    });
});

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = messageInput.value.trim();

    if (!message || sendButton.disabled) return;

    const welcome = document.querySelector(".welcome");
    if (welcome) welcome.remove();

    addMessage(message, "user");
    messageInput.value = "";
    sendButton.disabled = true;
    sendButton.textContent = "Wait...";

    const loadingMessage = addMessage("Thinking...", "bot");

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ message })
        });

        const data = await response.json();
        loadingMessage.remove();

        if (!response.ok) {
            throw new Error(data.detail || "Something went wrong.");
        }

        addMessage(data.answer, "bot");

    } catch (error) {
        loadingMessage.remove();
        addMessage(error.message || "Unable to connect to the support service.", "error");
    } finally {
        sendButton.disabled = false;
        sendButton.textContent = "Send ↑";
        messageInput.focus();
    }
});
