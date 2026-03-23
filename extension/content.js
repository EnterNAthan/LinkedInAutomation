// content.js — Injected into LinkedIn pages
// Executes automation tasks with human-like behavior

// ============================================================
// VISIBILITY OVERRIDE — Make LinkedIn think tab is always active
// This allows automation to run in a background tab.
// ============================================================
Object.defineProperty(document, "visibilityState", { get: () => "visible" });
Object.defineProperty(document, "hidden", { get: () => false });
document.addEventListener("visibilitychange", (e) => e.stopImmediatePropagation(), true);

// ============================================================
// SELECTORS — Update these when LinkedIn changes its DOM
// ============================================================
const SEL = {
  // Profile page (multiple selectors — LinkedIn changes its DOM frequently)
  profileName: [
    "h1.text-heading-xlarge",
    "h1.inline.t-24.v-align-middle.break-words",
    "h1.text-heading-xlarge.inline.t-24",
    ".pv-text-details__left-panel h1",
    "section.pv-top-card h1",
    ".ph5 h1",
    "h1",
  ],
  profileTitle: [
    "div.text-body-medium",
    "div.text-body-medium.break-words",
    ".pv-text-details__left-panel .text-body-medium",
  ],
  connectButton: "button.pv-s-profile-actions--connect",
  moreButton: "button.artdeco-dropdown__trigger.pv-s-profile-actions__overflow-toggle",
  dropdownItems: "div.artdeco-dropdown__item",
  messageButton: "button.pv-s-profile-actions--message",

  // Connect dialog
  addNoteButton: "button[aria-label='Add a note']",
  noteTextarea: "textarea[name='message']",
  sendButton: "button[aria-label='Send now']",
  sendWithoutNote: "button[aria-label='Send without a note']",

  // Messaging
  msgTextarea: "div.msg-form__contenteditable",
  msgSendButton: "button.msg-form__send-button",

  // Search results (multiple selectors for resilience against LinkedIn DOM changes)
  searchResults: [
    ".reusable-search__result-container",
    "li.artdeco-list__item",
    ".search-results-container li",
  ],
  searchResultLink: [
    "a.app-aware-link[href*='/in/']",
    "a[href*='/in/']",
  ],
  searchResultName: [
    "span.entity-result__title-text a span[aria-hidden='true']",
    "span.entity-result__title-text span[dir='ltr'] span[aria-hidden='true']",
    ".entity-result__title-text a span",
    "a[href*='/in/'] span[aria-hidden='true']",
  ],
  searchResultTitle: [
    "div.entity-result__primary-subtitle",
    ".entity-result__primary-subtitle",
  ],
  searchResultCompany: [
    "div.entity-result__secondary-subtitle",
    ".entity-result__secondary-subtitle",
  ],
  nextPageButton: [
    "button.artdeco-pagination__button--next",
    "button[aria-label='Next']",
    "button[aria-label='Suivant']",
  ],

  // Invitations
  invitationCards: "li.invitation-card",
  invitationAccept: "button[aria-label*='Accept']",
  invitationName: "span.invitation-card__name",

  // Modal
  modalDismiss: "button[aria-label='Dismiss']",
};

// ============================================================
// HUMANIZER — Random delays, human typing, natural scrolling
// ============================================================
function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function rand(min, max) {
  return Math.random() * (max - min) + min;
}

async function humanDelay(minSec = 2, maxSec = 5) {
  await sleep(rand(minSec * 1000, maxSec * 1000));
}

async function humanType(element, text) {
  element.focus();
  for (const char of text) {
    // Use input events to simulate real typing
    element.textContent += char;
    element.dispatchEvent(new Event("input", { bubbles: true }));
    await sleep(rand(50, 160));
  }
}

async function humanTypeInput(element, text) {
  element.focus();
  element.value = "";
  for (const char of text) {
    element.value += char;
    element.dispatchEvent(new Event("input", { bubbles: true }));
    await sleep(rand(50, 160));
  }
}

async function smoothScroll(px = 500) {
  const steps = Math.floor(rand(5, 12));
  const stepPx = px / steps;
  for (let i = 0; i < steps; i++) {
    window.scrollBy(0, stepPx + rand(-20, 20));
    await sleep(rand(80, 250));
  }
}

async function scrollToBottom() {
  const totalScroll = document.body.scrollHeight - window.innerHeight;
  let scrolled = 0;
  while (scrolled < totalScroll * 0.7) {
    const chunk = rand(200, 500);
    window.scrollBy(0, chunk);
    scrolled += chunk;
    await sleep(rand(300, 900));
  }
}

function waitForElement(selector, timeout = 10000) {
  return new Promise((resolve, reject) => {
    const el = document.querySelector(selector);
    if (el) return resolve(el);

    const observer = new MutationObserver(() => {
      const el = document.querySelector(selector);
      if (el) {
        observer.disconnect();
        resolve(el);
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });

    setTimeout(() => {
      observer.disconnect();
      reject(new Error(`Element not found: ${selector}`));
    }, timeout);
  });
}

/**
 * Like waitForElement but accepts an array of selectors.
 * Resolves as soon as ANY selector matches.
 */
function waitForAnyElement(selectors, timeout = 10000) {
  if (typeof selectors === "string") return waitForElement(selectors, timeout);

  return new Promise((resolve, reject) => {
    // Check if any selector already matches
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el) return resolve(el);
    }

    const observer = new MutationObserver(() => {
      for (const sel of selectors) {
        const el = document.querySelector(sel);
        if (el) {
          observer.disconnect();
          resolve(el);
          return;
        }
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });

    setTimeout(() => {
      observer.disconnect();
      reject(new Error(`No element found for selectors: ${selectors.join(", ")}`));
    }, timeout);
  });
}

function safeClick(el) {
  el.scrollIntoView({ behavior: "smooth", block: "center" });
  return sleep(rand(300, 800)).then(() => {
    el.click();
  });
}

// ============================================================
// TASK HANDLERS
// ============================================================

async function visitProfile(payload) {
  // Navigation is handled by background.js — we're already on the profile page
  // The visit succeeds as long as the page loaded — scraping the name is a bonus
  let name = "Unknown";
  try {
    await waitForAnyElement(SEL.profileName, 15000);
    name = queryFirst(document, SEL.profileName)?.textContent?.trim() || "Unknown";
  } catch (e) {
    console.warn("[LI Auto] Could not find profile name, continuing anyway:", e.message);
  }

  await humanDelay(2, 4);
  await smoothScroll(800);
  await humanDelay(3, 8);
  await smoothScroll(600);
  await humanDelay(1, 3);

  return { status: "success", name };
}

async function sendConnection(payload) {
  // Navigation is handled by background.js — we're already on the profile page
  await waitForAnyElement(SEL.profileName, 15000);
  await humanDelay(2, 4);

  const name = queryFirst(document, SEL.profileName)?.textContent?.trim() || "Unknown";

  // Try direct connect button
  let connectBtn = document.querySelector(SEL.connectButton);

  // Try More dropdown if not found
  if (!connectBtn) {
    const moreBtn = document.querySelector(SEL.moreButton);
    if (moreBtn) {
      await safeClick(moreBtn);
      await humanDelay(0.5, 1);
      const items = document.querySelectorAll(SEL.dropdownItems);
      for (const item of items) {
        if (item.textContent.includes("Connect") || item.textContent.includes("Connexion")) {
          connectBtn = item;
          break;
        }
      }
    }
  }

  if (!connectBtn) {
    return { status: "error", name, detail: "Connect button not found" };
  }

  await safeClick(connectBtn);
  await humanDelay(1, 2);

  if (payload.note) {
    try {
      const addNoteBtn = await waitForElement(SEL.addNoteButton, 5000);
      await safeClick(addNoteBtn);
      await humanDelay(0.5, 1);

      const textarea = await waitForElement(SEL.noteTextarea, 5000);
      await humanTypeInput(textarea, payload.note);
      await humanDelay(0.5, 1.5);

      const sendBtn = await waitForElement(SEL.sendButton, 5000);
      await safeClick(sendBtn);
    } catch (e) {
      // Fallback: send without note
      try {
        const btn = await waitForElement(SEL.sendWithoutNote, 3000);
        await safeClick(btn);
      } catch (e2) {
        const btn = await waitForElement(SEL.sendButton, 3000);
        await safeClick(btn);
      }
    }
  } else {
    try {
      const btn = await waitForElement(SEL.sendWithoutNote, 3000);
      await safeClick(btn);
    } catch (e) {
      const btn = await waitForElement(SEL.sendButton, 3000);
      await safeClick(btn);
    }
  }

  await humanDelay(1, 2);
  return { status: "success", name };
}

async function sendMessage(payload) {
  // Navigation is handled by background.js — we're already on the profile page
  await waitForAnyElement(SEL.profileName, 15000);
  await humanDelay(2, 4);

  const name = queryFirst(document, SEL.profileName)?.textContent?.trim() || "Unknown";

  // Click message button
  let msgBtn = document.querySelector(SEL.messageButton);
  if (!msgBtn) {
    // Try finding any button with "Message" text
    const buttons = document.querySelectorAll("button");
    for (const btn of buttons) {
      if (btn.textContent.includes("Message") || btn.textContent.includes("Envoyer")) {
        msgBtn = btn;
        break;
      }
    }
  }

  if (!msgBtn) {
    return { status: "error", name, detail: "Message button not found" };
  }

  await safeClick(msgBtn);
  await humanDelay(2, 3);

  const textarea = await waitForElement(SEL.msgTextarea, 10000);
  await safeClick(textarea);
  await humanDelay(0.3, 0.7);
  await humanType(textarea, payload.message);
  await humanDelay(1, 2);

  const sendBtn = await waitForElement(SEL.msgSendButton, 5000);
  await safeClick(sendBtn);
  await humanDelay(1, 2);

  return { status: "success", name };
}

async function acceptInvitations(payload) {
  // Navigation is handled by background.js — we're already on the invitations page
  await humanDelay(2, 4);
  await scrollToBottom();

  const cards = document.querySelectorAll(SEL.invitationCards);
  const maxAccept = payload.max_accept || 10;
  const accepted = [];

  for (let i = 0; i < Math.min(cards.length, maxAccept); i++) {
    const card = cards[i];
    try {
      const name = card.querySelector(SEL.invitationName)?.textContent?.trim() || "Unknown";
      const acceptBtn = card.querySelector(SEL.invitationAccept);
      if (acceptBtn) {
        await safeClick(acceptBtn);
        await humanDelay(1, 3);
        accepted.push(name);
      }
    } catch (e) {
      // Skip this one
    }
  }

  return { status: "success", accepted, count: accepted.length };
}

// Try multiple selectors, return first match
function queryFirst(parent, selectors) {
  if (typeof selectors === "string") return parent.querySelector(selectors);
  for (const sel of selectors) {
    const el = parent.querySelector(sel);
    if (el) return el;
  }
  return null;
}

function queryAllFirst(parent, selectors) {
  if (typeof selectors === "string") return parent.querySelectorAll(selectors);
  for (const sel of selectors) {
    const els = parent.querySelectorAll(sel);
    if (els.length > 0) return els;
  }
  return [];
}

async function scrapeSearch(payload) {
  // Navigation is handled by background.js — we're already on the search page
  await humanDelay(2, 4);

  const profiles = [];
  const maxPages = payload.max_pages || 5;

  for (let page = 0; page < maxPages; page++) {
    await scrollToBottom();
    await humanDelay(1, 2);

    const results = queryAllFirst(document, SEL.searchResults);
    console.log(`[LI Auto] Page ${page + 1}: found ${results.length} result containers`);

    if (results.length === 0) {
      // Fallback: find all profile links directly on the page
      console.log("[LI Auto] No containers found, trying direct link scan");
      const allLinks = document.querySelectorAll("a[href*='/in/']");
      console.log(`[LI Auto] Found ${allLinks.length} direct /in/ links`);
      for (const link of allLinks) {
        let url = link.href.split("?")[0];
        if (!url.match(/linkedin\.com\/in\/[^/]+\/?$/)) continue;
        if (profiles.some((p) => p.linkedin_url === url)) continue;

        // Try to get name from the link or its parent
        const nameText = link.querySelector("span[aria-hidden='true']")?.textContent?.trim()
          || link.textContent?.trim() || "";
        const parts = nameText.split(" ").filter(Boolean);

        // Walk up to find a container-like parent for title/company
        const container = link.closest("li") || link.parentElement;

        profiles.push({
          linkedin_url: url,
          first_name: parts[0] || "",
          last_name: parts.slice(1).join(" ") || "",
          title: queryFirst(container, SEL.searchResultTitle)?.textContent?.trim() || "",
          company: queryFirst(container, SEL.searchResultCompany)?.textContent?.trim() || "",
        });
      }
    } else {
      for (const result of results) {
        try {
          const link = queryFirst(result, SEL.searchResultLink);
          let url = link?.href || "";
          if (!url.includes("/in/")) continue;
          url = url.split("?")[0];

          if (profiles.some((p) => p.linkedin_url === url)) continue;

          const nameEl = queryFirst(result, SEL.searchResultName);
          const nameText = nameEl?.textContent?.trim() || "";
          const parts = nameText.split(" ").filter(Boolean);

          profiles.push({
            linkedin_url: url,
            first_name: parts[0] || "",
            last_name: parts.slice(1).join(" ") || "",
            title: queryFirst(result, SEL.searchResultTitle)?.textContent?.trim() || "",
            company: queryFirst(result, SEL.searchResultCompany)?.textContent?.trim() || "",
          });
        } catch (e) {
          console.warn("[LI Auto] Error scraping result:", e);
        }
      }
    }

    console.log(`[LI Auto] Total profiles so far: ${profiles.length}`);

    // Next page
    const nextBtn = queryFirst(document, SEL.nextPageButton);
    if (!nextBtn || nextBtn.disabled) break;
    await safeClick(nextBtn);
    await humanDelay(3, 6);
  }

  console.log(`[LI Auto] Scrape complete: ${profiles.length} profiles`);
  return { status: "success", profiles, count: profiles.length };
}

// ============================================================
// MESSAGE LISTENER — Receives tasks from background.js
// ============================================================
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type !== "execute_task") return;

  const task = msg.task;

  (async () => {
    try {
      let result;
      switch (task.action) {
        case "visit":
          result = await visitProfile(task.payload);
          break;
        case "connect":
          result = await sendConnection(task.payload);
          break;
        case "message":
          result = await sendMessage(task.payload);
          break;
        case "accept":
          result = await acceptInvitations(task.payload);
          break;
        case "scrape":
          result = await scrapeSearch(task.payload);
          break;
        default:
          result = { status: "error", detail: `Unknown action: ${task.action}` };
      }
      sendResponse(result);
    } catch (err) {
      sendResponse({ status: "error", detail: err.message });
    }
  })();

  return true; // Keep channel open for async response
});

// Notify that content script is ready
console.log("[LI Auto] Content script loaded on", window.location.href);
