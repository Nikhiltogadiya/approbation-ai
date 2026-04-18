(function () {
  "use strict";

  const nav = document.querySelector(".landing-nav");
  if (!nav) {
    return;
  }

  const navLinks = Array.from(nav.querySelectorAll('a.nav-link[href^="#"]'));
  if (!navLinks.length) {
    return;
  }

  const prefersReducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  ).matches;

  function getHeaderOffset() {
    return Math.ceil(nav.getBoundingClientRect().height) + 8;
  }

  function getTargetTop(target) {
    const headerOffset = getHeaderOffset();
    const targetTop =
      window.scrollY + target.getBoundingClientRect().top - headerOffset;
    return Math.max(0, targetTop);
  }

  function animateWindowScroll(targetY, durationMs) {
    const startY = window.scrollY;
    const distance = targetY - startY;

    if (Math.abs(distance) < 1) {
      return;
    }

    const startedAt = performance.now();
    const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);

    function tick(now) {
      const elapsed = now - startedAt;
      const progress = Math.min(1, elapsed / durationMs);
      const eased = easeOutCubic(progress);
      window.scrollTo(0, startY + distance * eased);
      if (progress < 1) {
        window.requestAnimationFrame(tick);
      }
    }

    window.requestAnimationFrame(tick);
  }

  function scrollToSection(target) {
    const targetY = getTargetTop(target);

    if (prefersReducedMotion) {
      window.scrollTo(0, targetY);
      return;
    }

    const distance = Math.abs(targetY - window.scrollY);
    const duration = Math.max(380, Math.min(900, 320 + distance * 0.24));
    animateWindowScroll(targetY, duration);
  }

  function setActiveLink(activeId) {
    navLinks.forEach((link) => {
      const isActive = link.getAttribute("href") === `#${activeId}`;
      link.classList.toggle("is-active", isActive);
      if (isActive) {
        link.setAttribute("aria-current", "page");
      } else {
        link.removeAttribute("aria-current");
      }
    });
  }

  const sectionById = new Map();
  navLinks.forEach((link) => {
    const id = link.getAttribute("href").slice(1);
    const target = document.getElementById(id);
    if (target) {
      sectionById.set(id, target);
    }
  });

  navLinks.forEach((link) => {
    link.addEventListener("click", (event) => {
      const id = link.getAttribute("href").slice(1);
      const target = sectionById.get(id);
      if (!target) {
        return;
      }

      event.preventDefault();
      scrollToSection(target);
      setActiveLink(id);
      window.history.replaceState(null, "", `#${id}`);
    });
  });

  const sectionIds = Array.from(sectionById.keys());
  if (sectionIds.length) {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (visible.length) {
          setActiveLink(visible[0].target.id);
        }
      },
      {
        root: null,
        rootMargin: `-${getHeaderOffset()}px 0px -52% 0px`,
        threshold: [0.2, 0.35, 0.5, 0.65],
      },
    );

    sectionById.forEach((section) => observer.observe(section));
  }

  const initialHash = window.location.hash.replace("#", "");
  if (initialHash && sectionById.has(initialHash)) {
    setActiveLink(initialHash);
  } else if (sectionIds.length) {
    setActiveLink(sectionIds[0]);
  }
})();
