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
