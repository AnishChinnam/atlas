(() => {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const ease = "cubic-bezier(.22,.68,.32,1)";
  const running = new WeakMap();
  function enter(el, x = 0, y = 4) {
    if (!el || reduced.matches || document.hidden) return;
    const prev = running.get(el);
    const style = getComputedStyle(el);
    const from =
      prev?.playState === "running"
        ? { translate: style.translate, opacity: style.opacity }
        : { translate: x + "px " + y + "px", opacity: 0.62 };
    prev?.cancel();
    running.set(
      el,
      el.animate([from, { translate: "0px 0px", opacity: 1 }], {
        duration: 180,
        easing: ease,
      }),
    );
  }
  const desktop = matchMedia(
    "(hover:hover) and (pointer:fine) and (prefers-reduced-motion:no-preference)",
  );
  document.addEventListener("pointerover", (e) => {
    if (!desktop.matches || e.pointerType !== "mouse") return;
    const btn = e
      .composedPath()
      .find((n) => n.matches?.(".poster .edge a, .actions button"));
    if (
      !btn ||
      btn.contains(e.relatedTarget) ||
      !(
        btn.matches(".poster .edge a") ||
        btn.getRootNode().host?.matches("project-cover")
      )
    )
      return;
    const rect = btn.getBoundingClientRect();
    function move(event) {
      if (!desktop.matches || event.buttons) return reset();
      const dx = event.clientX - rect.left - rect.width / 2,
        dy = event.clientY - rect.top - rect.height / 2;
      const strength = Math.min(0.1, 5.9 / Math.hypot(dx, dy));
      btn.style.translate = dx * strength + "px " + dy * strength + "px";
    }
    function reset() {
      btn.style.removeProperty("translate");
    }
    btn.addEventListener("pointermove", move);
    btn.addEventListener(
      "pointerleave",
      () => {
        reset();
        btn.removeEventListener("pointermove", move);
      },
      { once: true },
    );
  });
  function indicator(group, selected) {
    if (!group) return;
    group.classList.add("motion-rail");
    function place() {
      const active = group.querySelector(selected);
      if (!active || !active.offsetWidth) return;
      const vertical = group.matches(".bar nav") && innerWidth > 900;
      const x = vertical ? -26 : active.offsetLeft,
        y = vertical
          ? active.offsetTop
          : active.offsetTop + active.offsetHeight - 3;
      group.style.setProperty(
        "--rail-pos",
        "translate(" + x + "px," + y + "px)",
      );
      group.style.setProperty(
        "--rail-w",
        (vertical ? 3 : active.offsetWidth) + "px",
      );
      group.style.setProperty(
        "--rail-h",
        (vertical ? active.offsetHeight : 3) + "px",
      );
    }
    place();
    new ResizeObserver(place).observe(group);
    new MutationObserver(place).observe(group, {
      subtree: true,
      attributes: true,
      attributeFilter: ["class", "aria-selected", "aria-pressed"],
    });
    document.fonts.ready.then(place);
  }

  indicator(document.querySelector(".bar nav"), "button.active");
  document.addEventListener(
    "click",
    (event) => {
      const btn = event.target.closest(".case-nav button[aria-label]");
      if (!btn) return;
      const sign =
        (btn.ariaLabel === "Next case" ? 1 : -1) *
        (getComputedStyle(btn).direction === "rtl" ? -1 : 1);
      requestAnimationFrame(() =>
        enter(document.querySelector("#body .grid"), sign * 12, 0),
      );
    },
    true,
  );
})();

// Scroll the cover's strands into a narrow beam as the workspace enters.
(() => {
  function mount() {
    const cover = document.querySelector('project-cover, .poster');
    if (!cover) return;
    if (cover.localName === 'project-cover' && !cover.shadowRoot) {
      customElements.whenDefined('project-cover').then(() => { if (cover.shadowRoot) mount(); });
      return;
    }
    const root = cover.shadowRoot || cover;
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    canvas.setAttribute('aria-hidden', 'true');
    canvas.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:1';
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const art = root.querySelector('.frame, .poster img, img');
    const smooth = x => {
      const t = Math.min(1, Math.max(0, x));
      return t * t * (3 - 2 * t);
    };
    if (!window.ViewTimeline || !CSS.supports('animation-range: exit 0% exit 100%')) return;

    // Rasterize only on size changes. Native scroll timelines move the finished layer.
    const resize = new ResizeObserver(([entry]) => {
      const {width, height} = entry.contentRect;
      if (!width || !height || reduced.matches) return;
      const progress = .48;
      const rise = 1, fade = 1;
      const ratio = Math.min(devicePixelRatio, 1.25, 1440 / width);
      const w = Math.round(width * ratio), h = Math.round(height * ratio);
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      ctx.clearRect(0, 0, w, h);
      const count = width < 600 ? 32 : 64;
      const ink = ctx.createLinearGradient(0, 0, w, 0);
      ink.addColorStop(0, '#ffd997');
      ink.addColorStop(.5, '#fff9e8');
      ink.addColorStop(1, '#ffd997');
      ctx.strokeStyle = ink;
      ctx.fillStyle = ink;
      for (let i = 0; i < count; i++) {
        const lane = 2 * i / (count - 1) - 1;
        const phase = progress * 4 + lane * .85;
        const end = 1 - .055 * Math.sin(i * 17) ** 2;
        ctx.globalAlpha = rise * fade * (.2 + .5 * (i % 7) / 6);
        ctx.lineWidth = ratio * (i % 6 ? .75 : 1.6);
        ctx.beginPath();
        let y;
        for (let j = 0; j <= 96; j++) {
          const x = j / 96 * end;
          const spread = .25 + .85 * x;
          const strand = Math.sin(x * 6 + phase) * spread + lane * .36;
          y = h * (.42 + .4 * progress + .16 * strand * fade);
          ctx.lineTo(w * x, y);
        }
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(w * end, y, ratio * (i % 7 ? 1.6 : 3), 0, 2 * Math.PI);
        ctx.fill();
      }
    });
    const animations = [];
    function sync() {
      resize.disconnect();
      animations.splice(0).forEach(animation => animation.cancel());
      canvas.remove();
      if (reduced.matches) return;
      const timeline = new ViewTimeline({subject: cover});
      const timing = {timeline, rangeStart: 'exit 0%', rangeEnd: 'exit 90%', fill: 'both'};
      canvas.style.opacity = '0';
      root.append(canvas);
      resize.observe(cover);
      animations.push(canvas.animate([
        {opacity: 0, transform: 'translate3d(-18%, -12%, 0) scaleY(.65)'},
        {opacity: .9, transform: 'translate3d(0, 0, 0) scaleY(1)', offset: .45},
        {opacity: 0, transform: 'translate3d(12%, 27%, 0) scaleY(.48)'}
      ], timing));
      if (art) animations.push(art.animate([{scale: '1'}, {scale: '1.11'}], timing));
    }
    reduced.addEventListener('change', sync);
    sync();
  }
  if (document.readyState !== 'complete' && !document.querySelector('project-cover, .poster')) document.addEventListener('DOMContentLoaded', mount);
  else mount();
})();
