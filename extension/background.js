// background.js — Service Worker
// Maintains WebSocket connection to Flask backend and dispatches tasks to content script

const BACKEND_URL = "ws://localhost:5000/ws/extension";
const RECONNECT_DELAY = 5000;

let ws = null;
let linkedinTabId = null;
let isConnected = false;

// --- WebSocket connection ---
function connectWS() {
  if (ws && ws.readyState === WebSocket.OPEN) return;

  ws = new WebSocket(BACKEND_URL);

  ws.onopen = () => {
    isConnected = true;
    console.log("[LI Auto] Connected to backend");
    updateBadge("ON", "#057642");
    ws.send(JSON.stringify({ type: "hello", status: "extension_connected" }));
  };

  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    console.log("[LI Auto] Received:", msg.type);
    handleBackendMessage(msg);
  };

  ws.onclose = () => {
    isConnected = false;
    updateBadge("OFF", "#cc1016");
    console.log("[LI Auto] Disconnected, reconnecting...");
    setTimeout(connectWS, RECONNECT_DELAY);
  };

  ws.onerror = (err) => {
    console.error("[LI Auto] WS error:", err);
    ws.close();
  };
}

function sendToBackend(msg) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(msg));
  }
}

// --- Handle commands from backend ---
function handleBackendMessage(msg) {
  switch (msg.type) {
    case "execute_task":
      executeTask(msg.task);
      break;
    case "ping":
      sendToBackend({ type: "pong" });
      break;
    default:
      console.warn("[LI Auto] Unknown message type:", msg.type);
  }
}

async function executeTask(task) {
  // Find or create a LinkedIn tab
  const tab = await getLinkedInTab();
  if (!tab) {
    sendToBackend({
      type: "task_result",
      task_id: task.id,
      status: "error",
      detail: "No LinkedIn tab found. Please open linkedin.com",
    });
    return;
  }

  linkedinTabId = tab.id;

  // Navigate the tab to the target URL BEFORE messaging the content script.
  // Content scripts are destroyed on navigation, so we must navigate first,
  // wait for the new page (and its fresh content script) to load, then send the task.
  const ACCEPT_URL = "https://www.linkedin.com/mynetwork/invitation-manager/";
  const targetUrl = task.payload.url || task.payload.search_url
    || (task.action === "accept" ? ACCEPT_URL : null);
  if (targetUrl) {
    await chrome.tabs.update(tab.id, { url: targetUrl, active: true });
    await waitForTabLoad(tab.id);
    // Extra delay for content script injection + LinkedIn SPA hydration
    await new Promise((r) => setTimeout(r, 3000));
  }

  // Send task to the (newly injected) content script
  try {
    const response = await chrome.tabs.sendMessage(tab.id, {
      type: "execute_task",
      task: task,
    });
    sendToBackend({
      type: "task_result",
      task_id: task.id,
      ...response,
    });
  } catch (err) {
    sendToBackend({
      type: "task_result",
      task_id: task.id,
      status: "error",
      detail: `Content script error: ${err.message}`,
    });
  }
}

function waitForTabLoad(tabId) {
  return new Promise((resolve) => {
    const listener = (id, info) => {
      if (id === tabId && info.status === "complete") {
        chrome.tabs.onUpdated.removeListener(listener);
        resolve();
      }
    };
    chrome.tabs.onUpdated.addListener(listener);
  });
}

async function getLinkedInTab() {
  // Try existing tab first
  if (linkedinTabId) {
    try {
      const tab = await chrome.tabs.get(linkedinTabId);
      if (tab && tab.url && tab.url.includes("linkedin.com")) {
        await chrome.tabs.update(tab.id, { active: true });
        return tab;
      }
    } catch (e) {
      linkedinTabId = null;
    }
  }

  // Search for any LinkedIn tab
  const tabs = await chrome.tabs.query({ url: "https://www.linkedin.com/*" });
  if (tabs.length > 0) {
    linkedinTabId = tabs[0].id;
    return tabs[0];
  }

  // Open new tab
  const tab = await chrome.tabs.create({ url: "https://www.linkedin.com/feed/", active: false });
  linkedinTabId = tab.id;
  // Wait for tab to load
  await new Promise((resolve) => {
    const listener = (tabId, info) => {
      if (tabId === tab.id && info.status === "complete") {
        chrome.tabs.onUpdated.removeListener(listener);
        resolve();
      }
    };
    chrome.tabs.onUpdated.addListener(listener);
  });
  return tab;
}

// --- Badge ---
function updateBadge(text, color) {
  chrome.action.setBadgeText({ text });
  chrome.action.setBadgeBackgroundColor({ color });
}

// --- Status for popup ---
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "get_status") {
    sendResponse({ connected: isConnected, tabId: linkedinTabId });
    return true;
  }
  if (msg.type === "task_result_from_content") {
    // Forward content script results to backend
    sendToBackend(msg.data);
    return;
  }
});

// --- Init ---
connectWS();

// Keep alive via alarm (Manifest V3 service workers can go idle)
chrome.alarms.create("keepalive", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "keepalive") {
    if (!isConnected) connectWS();
  }
});
