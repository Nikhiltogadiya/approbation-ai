(function () {
  "use strict";

  const STORE_KEY = "__KI_CHECK_PANEL_STORE__";
  if (window[STORE_KEY]) {
    return;
  }

  const listeners = new Map();
  const LOCK_CLASS = "panel-scroll-locked";
  let activePanelId = null;
  let originalOverflow = "";
  let originalPaddingRight = "";
  let backgroundScrollHandlersAttached = false;

  const SCROLL_KEYS = new Set([
    "ArrowUp",
    "ArrowDown",
    "PageUp",
    "PageDown",
    "Home",
    "End",
    " ",
  ]);

  function getScrollbarWidth() {
    return window.innerWidth - document.documentElement.clientWidth;
  }

  function lockBodyScroll() {
    if (document.body.classList.contains(LOCK_CLASS)) {
      return;
    }

    originalOverflow = document.body.style.overflow;
    originalPaddingRight = document.body.style.paddingRight;

    const scrollbarWidth = getScrollbarWidth();
    document.body.style.overflow = "hidden";
    if (scrollbarWidth > 0) {
      document.body.style.paddingRight = `${scrollbarWidth}px`;
    }
    document.body.classList.add(LOCK_CLASS);
  }

  function unlockBodyScroll() {
    if (!document.body.classList.contains(LOCK_CLASS)) {
      return;
    }
    document.body.style.overflow = originalOverflow;
    document.body.style.paddingRight = originalPaddingRight;
    document.body.classList.remove(LOCK_CLASS);
  }

  function syncScrollLock() {
    if (activePanelId) {
      lockBodyScroll();
      attachBackgroundScrollHandlers();
      return;
    }
    detachBackgroundScrollHandlers();
    unlockBodyScroll();
  }

  function isEventInsideActivePanel(eventTarget) {
    if (!activePanelId) {
      return false;
    }
    const active = listeners.get(activePanelId);
    if (!active || typeof active.isEventInside !== "function") {
      return false;
    }
    return active.isEventInside(eventTarget);
  }

  function closeActivePanelFromBackgroundScroll() {
    if (!activePanelId) {
      return;
    }
    const active = listeners.get(activePanelId);
    if (active && typeof active.onForceClose === "function") {
      active.onForceClose();
      return;
    }
    requestClose(activePanelId);
  }

  function onBackgroundWheelOrTouch(event) {
    if (!activePanelId || isEventInsideActivePanel(event.target)) {
      return;
    }
    closeActivePanelFromBackgroundScroll();
  }

  function onBackgroundScrollKey(event) {
    if (!activePanelId || !SCROLL_KEYS.has(event.key)) {
      return;
    }
    if (isEventInsideActivePanel(event.target)) {
      return;
    }
    closeActivePanelFromBackgroundScroll();
  }

  function attachBackgroundScrollHandlers() {
    if (backgroundScrollHandlersAttached) {
      return;
    }
    document.addEventListener("wheel", onBackgroundWheelOrTouch, {
      capture: true,
      passive: true,
    });
    document.addEventListener("touchmove", onBackgroundWheelOrTouch, {
      capture: true,
      passive: true,
    });
    document.addEventListener("keydown", onBackgroundScrollKey, true);
    backgroundScrollHandlersAttached = true;
  }

  function detachBackgroundScrollHandlers() {
    if (!backgroundScrollHandlersAttached) {
      return;
    }
    document.removeEventListener("wheel", onBackgroundWheelOrTouch, true);
    document.removeEventListener("touchmove", onBackgroundWheelOrTouch, true);
    document.removeEventListener("keydown", onBackgroundScrollKey, true);
    backgroundScrollHandlersAttached = false;
  }

  function register(panelId, handlers) {
    listeners.set(panelId, handlers || {});
  }

  function unregister(panelId) {
    if (activePanelId === panelId) {
      activePanelId = null;
      syncScrollLock();
    }
    listeners.delete(panelId);
  }

  function requestOpen(panelId) {
    if (activePanelId === panelId) {
      syncScrollLock();
      return;
    }

    const previousPanelId = activePanelId;
    activePanelId = panelId;

    if (previousPanelId) {
      const previous = listeners.get(previousPanelId);
      if (previous && typeof previous.onForceClose === "function") {
        previous.onForceClose();
      }
    }

    syncScrollLock();
  }

  function requestClose(panelId) {
    if (activePanelId !== panelId) {
      return;
    }

    activePanelId = null;
    syncScrollLock();
  }

  function getActivePanelId() {
    return activePanelId;
  }

  window[STORE_KEY] = {
    register,
    unregister,
    requestOpen,
    requestClose,
    getActivePanelId,
  };
})();
