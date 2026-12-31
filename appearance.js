// Shared by the Next.js workspace, the standalone lab and the public replay.
(() => {
  const key = "atlas.appearance.v1";
  const root = document.documentElement;
  const media = matchMedia("(prefers-color-scheme: dark)");
  const modes = ["light", "dark", "system"];
  let mode = "system";
  function apply() {
    root.dataset.theme =
      mode === "system" ? (media.matches ? "dark" : "light") : mode;
    document.querySelectorAll("atlas-appearance").forEach((el) => el.sync?.());
  }
  function read() {
    try {
      const stored = localStorage.getItem(key);
      mode = modes.includes(stored) ? stored : "system";
    } catch {}
    apply();
  }
  read();
  media.addEventListener("change", apply);
  window.addEventListener("pageshow", read);
  window.addEventListener("storage", (e) => {
    if (!e.key || e.key === key) read();
  });
  const icons = {
    rays:
      '<path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
    system:
      '<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M12 18v3m-4 0h8"/>',
  };
  const icon = (path) =>
    '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' +
    path +
    "</svg>";
  class Appearance extends HTMLElement {
    connectedCallback() {
      if (this.shadowRoot) return;
      const box = this.attachShadow({ mode: "open" });
      box.innerHTML = `<style>
  :host{display:inline-flex;flex-shrink:0;--paper:#fbfaf7;--ink:#152839;--muted:#526474;--line:#c9cfce;--tint:#eeefeb;--accent:#ab481d}
  :host([dark]){--paper:#121e2b;--ink:#f2f5f7;--muted:#b3c3d1;--line:#435366;--tint:#203042;--accent:#ffbb89}
  *{box-sizing:border-box}
  button{display:flex;align-items:center;justify-content:center;gap:8px;color:var(--ink);background:none;cursor:pointer;border:0;font:500 14px Plex,Arial,sans-serif;border-radius:7px;min-height:40px;padding:0 12px}
  button:hover{background:var(--tint)}
  button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  svg{width:18px;height:18px;flex:none}
  dialog{color:var(--ink);background:var(--paper);padding:24px;border:1px solid var(--line);border-radius:16px;width:min(420px,94vw);margin:auto;box-shadow:0 24px 80px #07132240;font:15px/1.45 Plex,Arial,sans-serif;text-align:left;letter-spacing:normal}
  dialog::backdrop{background:#06152680;backdrop-filter:blur(4px)}
  h2{font:500 29px/1.15 SourceSerif,SerifAtlas,Georgia,serif;margin:0;letter-spacing:-.03em}
  p{font-size:14px;color:var(--muted);margin:9px 0 18px}
  .close{position:absolute;top:15px;right:13px}
  .choices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
  .choices button{flex-direction:column;justify-content:flex-start;gap:9px;padding:4px 4px 8px;border:1px solid var(--line);font-size:14px}
  .choices button[aria-pressed=true]{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent);color:var(--accent);background:var(--tint)}
  .mini{border-radius:4px;display:block;width:100%;height:61px;border:1px solid #7893a34a;position:relative;overflow:hidden;background:linear-gradient(90deg,#e1e4e0 24%,#fcfaf5 24%)}
  .mini:after{content:'';position:absolute;inset:12% 8% 39% 30%;border-radius:3px;background:linear-gradient(145deg,#0b2339 25%,#37699a 57%,#f3a068 62%,#153251 63%)}
  .mini:before{content:'';position:absolute;inset:71% 10% 12% 30%;background:#afbdc8;border-radius:2px}
  .dark{background:linear-gradient(90deg,#0a121e 24%,#1c2b3d 24%)}
  .system{background:linear-gradient(90deg,#daddda 24%,#fff 24% 50%,#162436 50%)}
  .status{margin:16px 0 0;font-size:13px}
  @media(max-width:1050px){.trigger span{display:none}.trigger{padding:0;width:40px}}
  @media(max-width:390px){dialog{padding:19px 14px}.choices{gap:7px}}
  @media(prefers-reduced-motion:no-preference){dialog[open]{animation:enter .16s ease-out}@keyframes enter{from{opacity:0;transform:translateY(6px)}}}
  .monitor,.sky,.rays{transform-origin:center}
  [data-appearance=system] .sky,[data-appearance=dark] .rays,.trigger:not([data-appearance=system]) .monitor{opacity:0;scale:.6}
  [data-appearance=dark] .orb{d:path("M11 3C8 10 14 16 21 14C17 26 0 18 5 8Q7 4 11 3Z")}
  @media(prefers-reduced-motion:no-preference){
    .orb{transition:d 180ms ease-out}
    .monitor,.sky,.rays{transition:opacity 140ms,scale 180ms}
    button:active{scale:.97}button{transition:scale 100ms}
  }
  </style>
  <button class="trigger" type="button" aria-label="Appearance" aria-haspopup="dialog" title="Appearance"><span>Appearance</span></button>
  <dialog aria-labelledby="appearance-title"><button type="button" class="close" aria-label="Close appearance">${icon('<path d="m6 6 12 12M18 6 6 18"/>')}</button>
  <h2 id="appearance-title">Appearance</h2><p>Choose how Atlas looks in this browser.</p>
  <div class="choices">${modes.map((m) => '<button type="button" data-mode="' + m + '"><span aria-hidden="true" class="mini ' + m + '"></span>' + m[0].toUpperCase() + m.slice(1) + "</button>").join("")}</div>
  <p class="status" role="status"></p></dialog>`;
      const dialog = box.querySelector("dialog");
      box.querySelector(".trigger").onclick = () => {
        dialog.showModal();
        box.querySelector("[aria-pressed=true]").focus();
      };
      box.querySelector(".close").onclick = () => dialog.close();
      dialog.onclick = (e) => {
        if (e.target !== dialog) return;
        const bounds = dialog.getBoundingClientRect();
        if (
          e.clientX < bounds.left ||
          e.clientX > bounds.right ||
          e.clientY < bounds.top ||
          e.clientY > bounds.bottom
        )
          dialog.close();
      };
      for (const btn of box.querySelectorAll("[data-mode]")) {
        btn.onclick = () => {
          mode = btn.dataset.mode;
          apply();
          try {
            localStorage.setItem(key, mode);
          } catch {
            box.querySelector(".status").textContent =
              "Browser storage unavailable. Applied to this page only.";
          }
        };
      }
      this.sync();
    }
    sync() {
      if (!this.shadowRoot) return;
      this.toggleAttribute("dark", root.dataset.theme === "dark");
      const trigger = this.shadowRoot.querySelector(".trigger");
      trigger.dataset.appearance = mode;
      if (!trigger.querySelector("svg")) {
        trigger.insertAdjacentHTML("afterbegin", icon(
          '<g class="monitor">' + icons.system + '</g>' +
          '<g class="sky"><path class="orb" d="M12 8C17 8 17 16 12 16C7 16 7 8 12 8Q12 8 12 8Z"/>' +
          '<g class="rays">' + icons.rays + '</g></g>'
        ));
      }
      this.shadowRoot
        .querySelectorAll("[data-mode]")
        .forEach((b) =>
          b.setAttribute("aria-pressed", String(b.dataset.mode === mode)),
        );
      this.shadowRoot.querySelector(".status").textContent =
        mode === "system"
          ? "Following your device · " + root.dataset.theme + " mode"
          : "Using " + mode + " mode across Atlas.";
    }
  }
  customElements.define("atlas-appearance", Appearance);
})();
