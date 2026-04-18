const prefersReducedMotion = window.matchMedia(
  "(prefers-reduced-motion: reduce)",
).matches;

function animateElement(
  element,
  keyframes,
  { delay = 0, duration = 700, easing = "cubic-bezier(0.22, 1, 0.36, 1)" } = {},
) {
  if (!element || prefersReducedMotion) {
    return;
  }
  element.animate(keyframes, {
    delay,
    duration,
    easing,
    fill: "both",
  });
}

function animateStaggered(
  elements,
  createKeyframes,
  { startDelay = 0, step = 80, duration = 700, easing } = {},
) {
  Array.from(elements).forEach((element, index) => {
    animateElement(element, createKeyframes(element, index), {
      delay: startDelay + index * step,
      duration,
      easing,
    });
  });
}

function observeOnce(target, callback, threshold = 0.2) {
  if (!target || typeof callback !== "function") {
    return;
  }
  if (prefersReducedMotion) {
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) {
          return;
        }
        callback();
        observer.unobserve(entry.target);
      });
    },
    { threshold },
  );

  observer.observe(target);
}

function runLandingAnimations() {
  const landingRoot = document.querySelector(".landing-body");
  if (!landingRoot || prefersReducedMotion) {
    return;
  }

  // 1) Hero: text left->right and image bottom->position.
  const heroTextItems = document.querySelectorAll("#hero .flex.flex-col.gap-6 > *");
  animateStaggered(
    heroTextItems,
    () => [
      { opacity: 0, transform: "translate3d(-56px, 0, 0)" },
      { opacity: 1, transform: "translate3d(0, 0, 0)" },
    ],
    {
      startDelay: 60,
      step: 90,
      duration: 760,
    },
  );

  const heroVisual = document.querySelector("#hero .hero-visual");
  animateElement(
    heroVisual,
    [
      { opacity: 0, transform: "translate3d(0, 84px, 0)" },
      { opacity: 1, transform: "translate3d(0, 0, 0)" },
    ],
    { delay: 180, duration: 950 },
  );

  // 2) Ten phases: right->left wave and settle centered.
  const tenPhasesSection = document.getElementById("ten-phases");
  observeOnce(
    tenPhasesSection,
    () => {
      const steps = tenPhasesSection.querySelectorAll(".journey-step");
      animateStaggered(
        steps,
        (_, index) => {
          const waveOffset = Math.sin(index * 0.55) * 14;
          return [
            { opacity: 0, transform: `translate3d(90px, ${waveOffset}px, 0)` },
            { opacity: 1, transform: "translate3d(-5px, 2px, 0)" },
            { opacity: 1, transform: "translate3d(0, 0, 0)" },
          ];
        },
        {
          step: 125,
          duration: 1300,
        },
      );
    },
    0.55,
  );

  // 3) Capabilities: half from left, half from right.
  const capabilitiesSection = document.getElementById("capabilities");
  observeOnce(
    capabilitiesSection,
    () => {
      const cards = Array.from(
        capabilitiesSection.querySelectorAll(".capability-card"),
      );
      const total = cards.length;
      const midpoint = Math.ceil(total / 2);
      cards.forEach((card, index) => {
        const fromLeft = index < midpoint;
        const mirrorDistance = Math.min(index, total - index - 1);
        animateElement(
          card,
          [
            {
              opacity: 0,
              transform: `translate3d(${fromLeft ? -70 : 70}px, 0, 0)`,
            },
            { opacity: 1, transform: "translate3d(0, 0, 0)" },
          ],
          {
            delay: mirrorDistance * 100,
            duration: 720,
          },
        );
      });
    },
    0.45,
  );

  // 4) Real exchange: typing effect + blinking cursor.
  const exchangeSection = document.getElementById("for-whom");
  const typingTarget = document.getElementById("exchangeTyping");
  observeOnce(
    exchangeSection,
    () => {
      if (!typingTarget || typingTarget.dataset.typedStarted) {
        return;
      }
      const fullText =
        typingTarget.dataset.typedText || typingTarget.textContent || "";
      const normalized = fullText.replace(/\s+/g, " ").trim();
      typingTarget.dataset.typedStarted = "true";
      typingTarget.textContent = "";

      const cursor = document.createElement("span");
      cursor.className = "exchange-typing-cursor";
      cursor.textContent = "|";
      typingTarget.appendChild(cursor);

      let charIndex = 0;
      const typeNext = () => {
        if (charIndex >= normalized.length) {
          return;
        }
        cursor.insertAdjacentText("beforebegin", normalized[charIndex]);
        charIndex += 1;
        window.setTimeout(typeNext, 16 + Math.random() * 20);
      };
      typeNext();
    },
    0.5,
  );

  // 5) Coverage: minimal fade in.
  const coverageSection = document.getElementById("coverage");
  observeOnce(
    coverageSection,
    () => {
      const coverageGroups = coverageSection.querySelectorAll(".doc-class-group");
      animateStaggered(
        coverageGroups,
        () => [{ opacity: 0 }, { opacity: 1 }],
        {
          step: 50,
          duration: 420,
          easing: "ease-out",
        },
      );
    },
    0.45,
  );
}

function runAppSurfaceAnimations() {
  if (document.querySelector(".landing-body") || prefersReducedMotion) {
    return;
  }

  const appSections = document.querySelectorAll(
    "main > section, main > .viewer-column > section",
  );
  animateStaggered(
    appSections,
    () => [
      { opacity: 0, transform: "translateY(10px)" },
      { opacity: 1, transform: "translateY(0)" },
    ],
    {
      startDelay: 30,
      step: 50,
      duration: 450,
    },
  );
}

runLandingAnimations();
runAppSurfaceAnimations();
