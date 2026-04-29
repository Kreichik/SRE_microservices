const result = document.getElementById("result");
const themeToggle = document.getElementById("themeToggle");
const loadButton = document.getElementById("loadProducts");
const loginForm = document.getElementById("loginForm");
const usernameInput = document.getElementById("username");
const passwordInput = document.getElementById("password");
const logoutBtn = document.getElementById("logoutBtn");
const authStatus = document.getElementById("authStatus");

const orderForm = document.getElementById("orderForm");
const orderItemInput = document.getElementById("orderItem");
const orderQuantityInput = document.getElementById("orderQuantity");
const createOrderBtn = document.getElementById("createOrderBtn");
const orderResult = document.getElementById("orderResult");

const chatForm = document.getElementById("chatForm");
const chatMessageInput = document.getElementById("chatMessage");
const sendChatBtn = document.getElementById("sendChatBtn");
const loadChatBtn = document.getElementById("loadChatBtn");
const chatResult = document.getElementById("chatResult");

const TOKEN_KEY = "authToken";
const THEME_KEY = "theme";

function setTheme(mode) {
  const isDark = mode === "dark";
  document.documentElement.dataset.theme = isDark ? "dark" : "light";
  themeToggle.textContent = isDark ? "Light" : "Dark";
  localStorage.setItem(THEME_KEY, isDark ? "dark" : "light");
}

themeToggle.addEventListener("click", () => {
  const current = localStorage.getItem(THEME_KEY) || "light";
  setTheme(current === "dark" ? "light" : "dark");
});

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function setAuthUI() {
  const token = getToken();
  if (token) {
    authStatus.textContent = "Authenticated. Token received from auth_service.";
    loadButton.disabled = false;
    createOrderBtn.disabled = false;
    sendChatBtn.disabled = false;
    loadChatBtn.disabled = false;
  } else {
    authStatus.textContent = "Not authenticated.";
    loadButton.disabled = true;
    createOrderBtn.disabled = true;
    sendChatBtn.disabled = true;
    loadChatBtn.disabled = true;
  }
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  authStatus.textContent = "Signing in...";
  try {
    const username = usernameInput.value.trim();
    const password = passwordInput.value;
    const response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    localStorage.setItem(TOKEN_KEY, data.token || "");
    setAuthUI();
    result.textContent = "Login successful. You can now request products.";
    orderResult.textContent = "Ready to create an order.";
    chatResult.textContent = "Ready to send a chat message.";
  } catch (error) {
    authStatus.textContent = `Login failed: ${error}`;
  }
});

logoutBtn.addEventListener("click", () => {
  localStorage.removeItem(TOKEN_KEY);
  setAuthUI();
  result.textContent = "Logged out.";
  orderResult.textContent = "Login to create an order.";
  chatResult.textContent = "Login to send a message.";
});

loadButton.addEventListener("click", async () => {
  const token = getToken();
  if (!token) {
    result.textContent = "Please login first.";
    return;
  }
  result.textContent = "Loading...";
  try {
    const response = await fetch("/api/products/products", {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    result.textContent = JSON.stringify(data, null, 2);
  } catch (error) {
    result.textContent = `Request failed: ${error}`;
  }
});

setAuthUI();

setTheme(localStorage.getItem(THEME_KEY) || "light");

async function loadChatMessages() {
  const token = getToken();
  if (!token) {
    chatResult.textContent = "Please login first.";
    return;
  }
  chatResult.textContent = "Loading messages...";
  try {
    const response = await fetch("/api/chat/messages", {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data) || data.length === 0) {
      chatResult.textContent = "No messages yet.";
      return;
    }
    const lines = data.map((m) => `[${m.id}] ${m.username}: ${m.message}`);
    chatResult.textContent = lines.join("\n");
  } catch (error) {
    chatResult.textContent = `Load messages failed: ${error}`;
  }
}

orderForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const token = getToken();
  if (!token) {
    orderResult.textContent = "Please login first.";
    return;
  }

  const item = orderItemInput.value.trim();
  const quantity = Number(orderQuantityInput.value);
  if (!item) {
    orderResult.textContent = "Item is required.";
    return;
  }
  if (!Number.isFinite(quantity) || quantity < 1) {
    orderResult.textContent = "Quantity must be >= 1.";
    return;
  }

  orderResult.textContent = "Creating order...";
  try {
    const response = await fetch("/api/orders/orders", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ item, quantity }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    orderResult.textContent = JSON.stringify(data, null, 2);
  } catch (error) {
    orderResult.textContent = `Create order failed: ${error}`;
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const token = getToken();
  if (!token) {
    chatResult.textContent = "Please login first.";
    return;
  }

  const message = chatMessageInput.value.trim();
  if (!message) {
    chatResult.textContent = "Message is required.";
    return;
  }

  chatResult.textContent = "Sending message...";
  try {
    const response = await fetch("/api/chat/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ message }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    chatResult.textContent = `Sent as ${data.username || "unknown"}.\nRefreshing...`;
    chatMessageInput.value = "";
    await loadChatMessages();
  } catch (error) {
    chatResult.textContent = `Send chat failed: ${error}`;
  }
});

loadChatBtn.addEventListener("click", loadChatMessages);
