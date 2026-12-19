import "./vendor/motion-mini-15.0.3.js";

const animate = globalThis.Motion.animate;
const reducedMotionQuery = "(prefers-reduced-motion: reduce)";
const reducedMotion = matchMedia(reducedMotionQuery);
const running = new Map();

function stop(panel) {
  const animation = running.get(panel);
  running.delete(panel);
  animation?.cancel();
}

function stopForPreferenceChange() {
  if (matchMedia(reducedMotionQuery).matches) {
    for (const panel of running.keys()) stop(panel);
  }
}

if (reducedMotion.addEventListener) reducedMotion.addEventListener("change", stopForPreferenceChange);
else reducedMotion.addListener?.(stopForPreferenceChange);

export function updateNavigationMotion(panel, open) {
  stop(panel);
  if (!open || panel.hidden || matchMedia(reducedMotionQuery).matches) return;

  const fromBottom = panel.classList.contains("mobile-nav-panel")
    && document.documentElement.classList.contains("pwa-bottom-nav");
  const tokens = getComputedStyle(panel);
  const duration = Number.parseFloat(tokens.getPropertyValue(fromBottom ? "--motion-slow" : "--motion-normal")) / 1000;
  const offset = tokens.getPropertyValue("--motion-offset").trim();
  if (!Number.isFinite(duration) || duration <= 0) return;
  const animation = animate(panel, {
    opacity: [0.9, 1],
    transform: [`translateY(${fromBottom ? "" : "-"}${offset})`, "translateY(0)"],
  }, { duration, ease: "easeOut" });
  running.set(panel, animation);
  const release = () => {
    if (running.get(panel) === animation) running.delete(panel);
  };
  Promise.resolve(animation).then(release, release);
}
