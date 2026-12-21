// Finite compositor animations. Native wheel and touch scrolling stay independent.
export function mount(host) {
  const root = host.shadowRoot;
  const frame = root.querySelector(".frame");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  if (reduce.matches || !frame.animate || host.getBoundingClientRect().bottom <= 0) return;
  const animations = [];
  function play(el, frames, duration, delay) {
    animations.push(el.animate(frames, {
      duration, delay, easing:"cubic-bezier(.22,.68,.32,1)", fill:"backwards"
    }));
  }
  const title = root.querySelector(".title");
  const label = title.textContent;
  title.setAttribute("aria-label",label);
  const chars = Array.from(label, letter => {
    const span = document.createElement("span");
    span.setAttribute("aria-hidden","true");
    span.style.display = "inline-block";
    span.textContent = letter;
    return span;
  });
  title.replaceChildren(...chars);
  chars.forEach((span,i) => play(span, [
    {transform:"translateY(23%) rotate(-4deg)",opacity:0},
    {transform:"none",opacity:1}
  ], 780, i*65));
  function stop() {
    animations.forEach(animation => animation.cancel());
    reduce.removeEventListener("change", stop);
  }
  reduce.addEventListener("change", stop);
  Promise.allSettled(animations.map(a => a.finished)).then(stop);
  return stop;
}
