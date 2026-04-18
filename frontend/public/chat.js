// Chat assistant UI. Mounts a floating bubble that opens a chat panel.
// Session history is held in JS memory only -refresh clears it.
//
// Streaming: the browser POSTs to /api/chat and reads the response body
// as a stream, parsing SSE `data:` events and rendering tokens live.

(function () {
  "use strict";

  const MAX_HISTORY = 20; // 10 user + 10 assistant messages kept in memory

  const STATUS_LABELS = {
    classifying: "Analyzing your question…",
    retrieving: "Checking the rulebook…",
    answering: "Composing answer…",
  };

  const WELCOME_MESSAGE = {
    heading:
      "Hi! I can answer questions about Approbation document requirements.",
    body: "Ask me what a document needs, whether a country requires an apostille, or what formal rules apply. I won't guess Bundesland-specific details -I'll point you to the Approbationsbehörde for those.",
  };

  const WELCOME_SUGGESTIONS = [
    "What documents do I need for Approbation?",
    "Does my diploma need an apostille?",
    "How old can the Good Standing certificate be?",
    "Is Iran a Hague Convention member?",
  ];

  const state = {
    open: false,
    history: [], // {role: 'user'|'assistant', content: string}
    sending: false,
    currentAbortController: null,
  };
  const PANEL_ID = "chat";
  const panelStore = window.__KI_CHECK_PANEL_STORE__ || null;

  let elements = null;

  function createElement(tag, attrs = {}, children = []) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (key === "className") el.className = value;
      else if (key === "text") el.textContent = value;
      else if (key === "html") el.innerHTML = value;
      else if (key === "dataset") Object.assign(el.dataset, value);
      else if (key.startsWith("on") && typeof value === "function") {
        el.addEventListener(key.slice(2).toLowerCase(), value);
      } else if (value === true) el.setAttribute(key, "");
      else if (value !== false && value != null) el.setAttribute(key, value);
    }
    for (const child of children) {
      if (child == null) continue;
      el.appendChild(
        typeof child === "string" ? document.createTextNode(child) : child,
      );
    }
    return el;
  }

  function buildUi() {
    // --- floating bubble ---
    const bubble = createElement(
      "button",
      {
        type: "button",
        className: "chat-bubble group",
        "aria-label": "Open the Approbation Q&A assistant",
        title: "Approbation Q&A",
      },
      [
        createElement("span", {
          "aria-hidden": "true",
          className: "material-symbols-outlined",
          text: "chat_bubble",
        }),
        // Custom tooltip that slides in on hover (styled in chat.css)
        createElement("span", {
          className: "chat-bubble-tooltip",
          "aria-hidden": "true",
          text: "Approbation Q&A",
        }),
      ],
    );

    // --- panel ---
    const messagesEl = createElement("div", {
      className: "chat-messages",
      role: "log",
      "aria-live": "polite",
    });
    const inputEl = createElement("textarea", {
      className: "chat-input",
      placeholder: "Ask about a document, rule, or apostille…",
      rows: "1",
      "aria-label": "Chat message",
    });
    const sendButton = createElement("button", {
      type: "submit",
      className: "chat-send",
      "aria-label": "Send message",
      title: "Send",
    }, [
      createElement("span", {
        className: "material-symbols-outlined",
        "aria-hidden": "true",
        text: "send",
      }),
    ]);
    const form = createElement("form", { className: "chat-input-area" }, [
      inputEl,
      sendButton,
    ]);

    const clearButton = createElement("button", {
      type: "button",
      className: "chat-icon-button",
      title: "Clear conversation",
      "aria-label": "Clear conversation",
    }, [
      createElement("span", {
        className: "material-symbols-outlined",
        "aria-hidden": "true",
        text: "refresh",
      }),
    ]);
    const closeButton = createElement("button", {
      type: "button",
      className: "chat-icon-button",
      title: "Close chat",
      "aria-label": "Close chat",
    }, [
      createElement("span", {
        className: "material-symbols-outlined",
        "aria-hidden": "true",
        text: "close",
      }),
    ]);

    const panel = createElement(
      "div",
      {
        className: "chat-panel",
        role: "dialog",
        "aria-label": "Approbation requirements chat",
        hidden: true,
      },
      [
        createElement("div", { className: "chat-header" }, [
          createElement("div", {}, [
            createElement("h2", { text: "Approbation Assistant" }),
            createElement("p", { text: "Answers from the KI-Check rulebook" }),
          ]),
          createElement("div", { className: "chat-header-actions" }, [
            clearButton,
            closeButton,
          ]),
        ]),
        messagesEl,
        form,
        createElement("div", {
          className: "chat-disclaimer",
          text: "Informational only. Binding decisions are made by the Approbationsbehörde.",
        }),
      ],
    );

    document.body.appendChild(bubble);
    document.body.appendChild(panel);

    elements = {
      bubble,
      panel,
      messagesEl,
      inputEl,
      sendButton,
      form,
      clearButton,
      closeButton,
    };

    if (panelStore && typeof panelStore.register === "function") {
      panelStore.register(PANEL_ID, {
        onForceClose: () => {
          setOpen(false, { fromPanelStore: true });
        },
        isEventInside: (target) =>
          Boolean(
            target &&
              (elements.panel.contains(target) || elements.bubble.contains(target)),
          ),
      });
    }

    // --- wire up events ---
    bubble.addEventListener("click", togglePanel);
    closeButton.addEventListener("click", () => setOpen(false));
    clearButton.addEventListener("click", clearConversation);

    form.addEventListener("submit", onSubmit);

    inputEl.addEventListener("input", () => {
      inputEl.style.height = "auto";
      inputEl.style.height = Math.min(inputEl.scrollHeight, 120) + "px";
    });

    inputEl.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        form.requestSubmit();
      }
    });

    // Global Esc: close the chat panel when open, even if focus is
    // inside the textarea. Only handle when *this* panel is open so we
    // don't fight the radar panel's own handler (radar.js has its own).
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && state.open) {
        setOpen(false);
        elements.bubble.focus();
      }
    });

    renderWelcome();
  }

  function togglePanel() {
    setOpen(!state.open);
  }

  function setOpen(open, options = {}) {
    const { fromPanelStore = false } = options;
    state.open = open;
    elements.panel.hidden = !open;
    elements.bubble.setAttribute(
      "aria-label",
      open ? "Close chat assistant" : "Open chat assistant",
    );

    if (panelStore && !fromPanelStore) {
      if (open) {
        panelStore.requestOpen(PANEL_ID);
      } else {
        panelStore.requestClose(PANEL_ID);
      }
    }

    if (open) {
      setTimeout(() => elements.inputEl.focus(), 60);
    } else if (state.currentAbortController) {
      // Don't cancel in-flight request just because the panel closed.
    }
  }

  function clearConversation() {
    if (state.currentAbortController) {
      state.currentAbortController.abort();
      state.currentAbortController = null;
    }
    state.history = [];
    state.sending = false;
    elements.messagesEl.innerHTML = "";
    elements.inputEl.disabled = false;
    elements.sendButton.disabled = false;
    renderWelcome();
  }

  function renderWelcome() {
    const welcome = createElement("div", { className: "chat-welcome" }, [
      createElement("strong", { text: WELCOME_MESSAGE.heading }),
      createElement("p", {
        text: WELCOME_MESSAGE.body,
        style: "margin: 6px 0 0 0;",
      }),
      createElement(
        "div",
        { className: "chat-suggestions" },
        WELCOME_SUGGESTIONS.map((text) =>
          createElement("button", {
            type: "button",
            className: "chat-suggestion",
            text,
            onclick: () => {
              elements.inputEl.value = text;
              elements.form.requestSubmit();
            },
          }),
        ),
      ),
    ]);
    elements.messagesEl.appendChild(welcome);
  }

  function addMessage(role, content) {
    const bubble = createElement("div", { className: `chat-message ${role}` });
    bubble.textContent = content;
    elements.messagesEl.appendChild(bubble);
    scrollToBottom();
    return bubble;
  }

  function addErrorMessage(content) {
    const bubble = createElement("div", {
      className: "chat-message error",
      text: content,
    });
    elements.messagesEl.appendChild(bubble);
    scrollToBottom();
  }

  function addStatusLine(phase) {
    const existing = elements.messagesEl.querySelector(".chat-status");
    if (existing) existing.remove();
    const el = createElement("div", {
      className: "chat-status",
      text: STATUS_LABELS[phase] || phase,
    });
    elements.messagesEl.appendChild(el);
    scrollToBottom();
    return el;
  }

  function removeStatusLine() {
    const existing = elements.messagesEl.querySelector(".chat-status");
    if (existing) existing.remove();
  }

  function scrollToBottom() {
    elements.messagesEl.scrollTop = elements.messagesEl.scrollHeight;
  }

  async function onSubmit(event) {
    event.preventDefault();
    if (state.sending) return;

    const message = elements.inputEl.value.trim();
    if (!message) return;

    // Clear the welcome card on first real interaction.
    const welcome = elements.messagesEl.querySelector(".chat-welcome");
    if (welcome) welcome.remove();

    elements.inputEl.value = "";
    elements.inputEl.style.height = "auto";

    addMessage("user", message);
    state.history.push({ role: "user", content: message });
    trimHistory();

    await sendChatRequest(message);
  }

  function trimHistory() {
    if (state.history.length > MAX_HISTORY) {
      state.history = state.history.slice(-MAX_HISTORY);
    }
  }

  async function sendChatRequest(message) {
    state.sending = true;
    elements.sendButton.disabled = true;
    elements.inputEl.disabled = true;

    addStatusLine("classifying");

    const controller = new AbortController();
    state.currentAbortController = controller;

    let assistantBubble = null;
    let assistantText = "";
    let errored = false;

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body: JSON.stringify({
          message,
          // Send history BEFORE the new user message (it's already been appended
          // locally, so we drop the last item to avoid duplication).
          history: state.history.slice(0, -1),
        }),
        signal: controller.signal,
      });

      if (!response.ok) {
        throw new Error(`Request failed (${response.status})`);
      }
      if (!response.body) {
        throw new Error("Browser does not support streaming responses");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // SSE events are separated by a blank line ("\n\n").
        let eventEnd;
        while ((eventEnd = buffer.indexOf("\n\n")) !== -1) {
          const rawEvent = buffer.slice(0, eventEnd);
          buffer = buffer.slice(eventEnd + 2);

          const dataLines = rawEvent
            .split("\n")
            .filter((line) => line.startsWith("data:"))
            .map((line) => line.slice(5).trim());

          if (dataLines.length === 0) continue;

          let payload;
          try {
            payload = JSON.parse(dataLines.join("\n"));
          } catch (_) {
            continue; // malformed event, skip
          }

          if (payload.type === "status") {
            addStatusLine(payload.phase);
          } else if (payload.type === "token") {
            removeStatusLine();
            if (!assistantBubble) {
              assistantBubble = addMessage("assistant", "");
            }
            assistantText += payload.content || "";
            assistantBubble.textContent = assistantText;
            scrollToBottom();
          } else if (payload.type === "roadmap_ready") {
            // Roadmap was generated in-chat. Persist it so /roadmap.html can
            // render the full view, and append a card to the chat with a
            // clear call-to-action.
            removeStatusLine();
            persistRoadmap(payload.roadmap, payload.intake);
            appendRoadmapCard(payload.roadmap);
          } else if (payload.type === "error") {
            errored = true;
            addErrorMessage(payload.message || "Something went wrong.");
          } else if (payload.type === "done") {
            // Final event. Nothing to do -just stop.
          }
        }
      }

      if (assistantText) {
        state.history.push({ role: "assistant", content: assistantText });
        trimHistory();
      } else if (!errored) {
        addErrorMessage(
          "No answer was returned. Please try rephrasing the question.",
        );
      }
    } catch (error) {
      if (error.name === "AbortError") {
        // User cleared the conversation or closed the tab -ignore.
      } else {
        addErrorMessage(error.message || "Failed to reach the chat service.");
      }
    } finally {
      removeStatusLine();
      state.sending = false;
      state.currentAbortController = null;
      elements.sendButton.disabled = false;
      elements.inputEl.disabled = false;
      elements.inputEl.focus();
    }
  }

  function persistRoadmap(roadmap, intake) {
    if (!roadmap) return;
    try {
      localStorage.setItem("ki-check:roadmap", JSON.stringify(roadmap));
      if (intake) localStorage.setItem("ki-check:intake", JSON.stringify(intake));
    } catch (_) {
      /* storage unavailable - the in-chat card still works for this session */
    }
  }

  function appendRoadmapCard(roadmap) {
    if (!roadmap || !Array.isArray(roadmap.steps)) return;

    const card = createElement("div", { className: "chat-message assistant chat-roadmap-card" });

    const title = createElement("div", { className: "chat-roadmap-title" });
    title.textContent =
      (roadmap.language === "de" ? "Ihre Roadmap: " : "Your roadmap: ") +
      `${roadmap.country_name || roadmap.country_code} → ${roadmap.bundesland_name}`;
    card.appendChild(title);

    const summary = createElement("div", { className: "chat-roadmap-summary" });
    const todoCount = roadmap.steps.filter((s) => s.status === "todo").length;
    const labels = roadmap.language === "de"
      ? { steps: "Schritte offen", cost: "Geschätzte Kosten", time: "Bearbeitungszeit" }
      : { steps: "steps to complete", cost: "estimated cost", time: "processing time" };
    summary.textContent =
      `${todoCount} ${labels.steps} · ` +
      `€${roadmap.total_cost_eur_min}-${roadmap.total_cost_eur_max} ${labels.cost} · ` +
      `${roadmap.estimated_processing_months_min}-${roadmap.estimated_processing_months_max}m ${labels.time}`;
    card.appendChild(summary);

    // Preview the first 4 to-do time-sensitive or high-impact steps.
    const preview = createElement("ul", { className: "chat-roadmap-preview" });
    roadmap.steps
      .filter((s) => s.status === "todo")
      .slice(0, 4)
      .forEach((step) => {
        const li = createElement("li", {});
        const marker = step.is_time_limited ? "⏱ " : "• ";
        li.textContent = marker + step.title;
        if (step.optimal_order_date) {
          const hint = createElement("span", { className: "chat-roadmap-hint" });
          hint.textContent = ` (order by ${step.optimal_order_date})`;
          li.appendChild(hint);
        }
        preview.appendChild(li);
      });
    card.appendChild(preview);

    const button = createElement("a", {
      href: "/roadmap.html",
      className: "chat-roadmap-button",
      target: "_self"
    });
    button.textContent = roadmap.language === "de"
      ? "Vollständige Roadmap öffnen →"
      : "Open full roadmap →";
    card.appendChild(button);

    elements.messagesEl.appendChild(card);
    scrollToBottom();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", buildUi);
  } else {
    buildUi();
  }
})();
