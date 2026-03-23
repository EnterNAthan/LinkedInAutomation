// background.js — Service Worker
// Maintains WebSocket connection to Flask backend and dispatches tasks to content script

const BACKEND_URL = "ws://localhost:5000/ws/extension";
const RECONNECT_DELAY = 5000;

let ws = null;
let isConnected = false;

// Two independent tabs: one for pipeline actions, one for scrape/accept
const tabIds = {
  pipeline: null,
  scrape: null,
};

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

/**
 * Determine which tab role a task should use.
 * Pipeline actions (visit, connect, message) use the "pipeline" tab.
 * Scrape and accept use the "scrape" tab so they don't interfere.
 */
function getTabRole(action) {
  return action === "scrape" || action === "accept" ? "scrape" : "pipeline";
}

async function executeTask(task) {
  const role = getTabRole(task.action);
  const tab = await getOrCreateTab(role);

  if (!tab) {
    sendToBackend({
      type: "task_result",
      task_id: task.id,
      status: "error",
      detail: "No LinkedIn tab found. Please open linkedin.com",
    });
    return;
  }

  // Navigate the tab to the target URL BEFORE messaging the content script.
  const ACCEPT_URL = "https://www.linkedin.com/mynetwork/invitation-manager/";
  const targetUrl =
    task.payload.url ||
    task.payload.search_url ||
    (task.action === "accept" ? ACCEPT_URL : null);

  if (targetUrl) {
    await chrome.tabs.update(tab.id, { url: targetUrl, active: false });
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

/**
 * Get or create a LinkedIn tab for the given role ("pipeline" or "scrape").
 * Each role maintains its own tab so both can operate in parallel.
 */
async function getOrCreateTab(role) {
  // Try existing cached tab
  const cachedId = tabIds[role];
  if (cachedId) {
    try {
      const tab = await chrome.tabs.get(cachedId);
      if (tab && tab.url && tab.url.includes("linkedin.com")) {
        return tab;
      }
    } catch (e) {
      // Tab was closed or invalid
      tabIds[role] = null;
    }
  }

  // Search for any LinkedIn tab not already claimed by the other role
  const otherRole = role === "pipeline" ? "scrape" : "pipeline";
  const otherTabId = tabIds[otherRole];
  const tabs = await chrome.tabs.query({ url: "https://www.linkedin.com/*" });

  for (const tab of tabs) {
    if (tab.id !== otherTabId) {
      tabIds[role] = tab.id;
      return tab;
    }
  }

  // Open new tab
  const tab = await chrome.tabs.create({
    url: "https://www.linkedin.com/feed/",
    active: false,
  });
  tabIds[role] = tab.id;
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
    sendResponse({
      connected: isConnected,
      pipelineTabId: tabIds.pipeline,
      scrapeTabId: tabIds.scrape,
    });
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
