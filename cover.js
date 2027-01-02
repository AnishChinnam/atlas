// The artwork is isolated from the app so the first action works without a framework.
(() => {
 const base=new URL(".",document.currentScript.src);
 const type=new FontFace("CoverDisplay","url("+new URL("display.ttf",base)+")");
 document.fonts.add(type);
 type.load().catch(()=>{ /* system fallback keeps the title visible offline */ });
 document.addEventListener("click",event=>{
   if(!event.target.closest?.("[data-atlas-home]"))return;
   document.querySelector("project-cover")?.showTitle(event.detail===0);
 });
 customElements.define("project-cover",class extends HTMLElement {
  showTitle(immediate=false){
   this.returning=true;
   this.style.removeProperty("display");
   if(!this.shadowRoot)this.connectedCallback();
   this.tabIndex=-1;
   this.focus({preventScroll:true});
   this.scrollIntoView({block:"start",behavior:immediate||matchMedia("(prefers-reduced-motion:reduce)").matches?"instant":"smooth"});
  }
  connectedCallback(){
   if(this.shadowRoot)return;
   // Keep the opening scene on external arrivals, not on workspace/lab transitions.
   if(!this.returning && document.referrer){
     const from=new URL(document.referrer);
     if(from.origin===location.origin && from.pathname!==location.pathname &&
        ['/atlas/','/atlas/workspace/','/lab','/lab/'].includes(from.pathname)){
       this.style.display="none";
       return;
     }
   }
   const root=this.attachShadow({mode:'open'});
   root.innerHTML=`<style>
    :host{display:block;isolation:isolate;position:relative;z-index:40;background:#031326;color:#ffedcf;overflow:hidden;font:500 16px/1.4 system-ui,sans-serif}
    *{box-sizing:border-box}
    section{height:100vh;height:100svh;min-height:480px;position:relative;overflow:hidden}
    .frame,.art,.beam,.front,.photo{position:absolute;inset:0;pointer-events:none}
    .frame{overflow:hidden}
    .title{position:absolute;inset:10% 0 auto;text-align:center;letter-spacing:-.052em;font-family:CoverDisplay,Georgia,serif;font-weight:400;line-height:.98;white-space:nowrap;margin:0}

    .actions{display:flex;align-items:center;gap:clamp(14px,2vw,36px)}
    .shortcut{font:500 15px/1.25 system-ui,sans-serif;color:inherit;white-space:nowrap;text-decoration:none;position:relative;padding:12px 0}
    .shortcut:after{content:'';position:absolute;bottom:6px;left:0;right:0;height:1px;background:currentColor;transform-origin:left;transform:scaleX(.28)}
    .shortcut:focus-visible:after{transform:scaleX(1)}
    .foot button{box-shadow:0 4px 20px #040e1814}
    @media(prefers-reduced-motion:no-preference){.shortcut:after{transition:transform .32s ease}}
    @media(max-width:820px){.foot{flex-direction:column;gap:14px}.foot p{text-align:center}}
    @media(max-width:450px){.shortcut{font-size:13px}.foot button{gap:9px;padding:13px 15px;font-size:14px}.actions{gap:16px}}
    @media(max-width:359px){.actions{gap:10px}.foot button{font-size:13px;padding:10px 11px}.shortcut{font-size:12px}}
    .beam{background:linear-gradient(108deg,transparent 26%,#fff3da0a 40%,#fff9df52 50%,#fff8e00a 58%,transparent 72%);transform:translateX(-120%);z-index:3}
    .foot{position:absolute;inset:auto 5% max(5%,env(safe-area-inset-bottom)) 5%;display:flex;align-items:center;justify-content:space-between;gap:18px;z-index:4}
    .foot p{margin:0;text-align:left;font:450 clamp(16px,1.45vw,23px)/1.35 system-ui,sans-serif;max-width:32ch;text-wrap:balance}
    button{background:#ffedcf;color:#031326;border:none;border-radius:60px;cursor:pointer;display:inline-flex;align-items:center;gap:24px;padding:16px 23px;font:600 15px/1.2 system-ui,sans-serif;white-space:nowrap}
    button span{font-size:20px;font-weight:400}
    button:focus-visible{outline:3px solid #ffedcf;outline-offset:5px}
    .frame:after{content:"";position:absolute;inset:60% 0 0;background:linear-gradient(transparent,#031326 99%);pointer-events:none}
    @media(max-width:650px){.foot{flex-direction:column;gap:20px;bottom:6%}.foot p{text-align:center}.title{top:18%}button{padding:14px 20px}}
    @media(prefers-reduced-motion:no-preference){
      .beam{animation:cross 1.85s .3s cubic-bezier(.32,.1,.32,1) both}

      .foot{animation:rise .85s .22s cubic-bezier(.19,.82,.26,1) backwards}
      button span{transition:transform .3s}

      @keyframes cross{from{transform:translateX(-115%)}to{transform:translateX(115%)}}
      @keyframes rise{from{opacity:0;transform:translateY(30px)}}
      @supports(animation-timeline:view()){
        .frame{animation:drift linear both;animation-timeline:view();animation-range:exit 0% exit 100%}
        @keyframes drift{to{transform:translateY(7%)}}
      }
    }

    .frame{background:linear-gradient(#031326,#0756a4 51%,#031326)}
    .photo,.front{inset:auto;top:19%;left:63%;width:max(216vw,262svh);aspect-ratio:3;transform:translateX(-76.7%);background:url("${new URL('ridge.webp',base)}") center/100% 100% no-repeat}
    @media(prefers-reduced-motion:no-preference){
      .front::after{content:"";position:absolute;left:42%;top:10%;width:13%;height:45%;background:linear-gradient(110deg,transparent 20%,#ffbb6045 44%,#fff2c987 53%,transparent 77%);animation:sunrise 14s ease-in-out infinite}
      @keyframes sunrise{0%{transform:translateX(-65%);opacity:0}18%,47%{opacity:.8}72%,100%{transform:translateX(410%);opacity:0}}
      .frame::before{content:"";position:absolute;left:36%;top:5%;width:52%;height:58%;background:radial-gradient(ellipse,#72ccff80,transparent 68%);animation:dawn 9s ease-in-out alternate infinite}
      @keyframes dawn{from{opacity:.32;transform:translateX(-18%)}to{opacity:1;transform:translateX(12%)}}
      :host([resting]) .front::after,:host([resting]) .frame::before{animation-play-state:paused}
    }
    .photo{mask-image:linear-gradient(transparent,#000 24%)}
    .front{clip-path:polygon(0 60%,34% 53%,44% 49%,50% 37%,54% 40%,59% 34%,63% 31%,66% 24%,69% 26%,72% 20%,74% 19%,76.7% 13.3%,79% 19%,82% 24%,85% 31%,87% 27%,91% 34%,94% 29%,100% 42%,100% 100%,0 100%)}
    .title{font-size:min(32vw,46svh);top:3%;letter-spacing:-.045em}
    @media(max-width:750px){.title{font-size:38vw;top:18%}.front,.photo{top:26%;left:72%;width:228svh}}
    @media(max-aspect-ratio:1/2){.title{top:23%}}


    .mast,.facts{position:absolute;left:5%;right:5%;display:flex;align-items:center;justify-content:space-between;z-index:5;font:500 clamp(13px,1.05vw,17px)/1.2 system-ui,sans-serif;letter-spacing:-.018em}
    .mast{top:max(1.6%,env(safe-area-inset-top))}
    .mast span,.mast a{display:inline-flex;align-items:center;gap:10px}
    .mast a{color:inherit;text-decoration:none;min-height:42px}
    .mast svg{width:26px;height:26px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linejoin:round}
    .mast a svg{width:17px;height:17px}
    .facts{bottom:max(3%,env(safe-area-inset-bottom));padding-top:clamp(12px,2svh,24px);border-top:1px solid color-mix(in srgb,currentColor 32%,transparent)}
    .facts span{display:inline-flex;gap:10px;align-items:center}
    .facts svg{width:19px;height:19px;stroke:currentColor;fill:none;stroke-width:1.55;stroke-linecap:round;stroke-linejoin:round}
    .foot{bottom:12%;gap:20px}
    .foot p{font:500 clamp(22px,2.5vw,50px)/1.09 system-ui,sans-serif;letter-spacing:-.045em;max-width:26ch;text-wrap:balance}
    .foot button{border-radius:9px;position:relative;overflow:hidden;padding:17px 23px}
    .foot button:before{content:'';position:absolute;inset:0;background:linear-gradient(110deg,transparent 20%,#fff7,transparent 75%);transform:translateX(-110%)}
    .foot .shortcut{font-size:15px}
    .mast a,.actions :is(button,a){min-height:44px;box-sizing:border-box}
    .actions a{display:inline-flex;align-items:center}
    .mast:focus-within,.foot:focus-within{animation:none}
    :is(a,button):focus-visible{outline:3px solid currentColor;outline-offset:3px;box-shadow:0 0 0 4px #fff,0 0 0 6px #111;transition:none}
    .shortcut:focus-visible:after{transition:none}
    section:after{content:"";position:absolute;inset:49% 0 0;background:linear-gradient(transparent,#031326 84%);pointer-events:none}
    @media(prefers-reduced-motion:no-preference){
      .mast{animation:rise .65s ease-out backwards}
      .facts span{animation:rise .7s .38s cubic-bezier(.2,.75,.2,1) backwards}
      .facts span:nth-child(2){animation-delay:.48s}
      .facts span:nth-child(3){animation-delay:.58s}
      @media(hover:hover) and (pointer:fine){
        .shortcut:hover:after{transform:scaleX(1)}
        button:hover span{transform:translateY(3px)}
        .foot button:hover:before{transform:translateX(110%);transition:transform .38s}
      .mast a svg{transition:transform .2s}
      .mast a:hover svg{transform:translate(2px,-2px)}
      }
    }
    @media(max-width:820px){
      .mast{top:max(6px,env(safe-area-inset-top));font-size:13px}
      .mast svg{width:21px}
      .foot{bottom:13%;gap:15px}
      .foot p{font-size:clamp(20px,5.6vw,27px);max-width:27ch}
      .facts{font-size:clamp(11px,3.1vw,14px);gap:10px;text-align:center;align-items:start}
      .facts span{flex:1;flex-direction:column;gap:5px;text-wrap:balance}
      .facts svg{width:16px;height:16px}
      .foot button{padding:14px 15px;font-size:14px}
      .foot .shortcut{font-size:13px}
    }
    @media(max-height:700px) and (max-width:820px){.facts svg{display:none}.facts{padding-top:9px}.foot p{font-size:18px}.foot{gap:10px}}
    @media(max-height:570px){.facts{display:none}.foot{bottom:5%}.mast{top:0}.foot p{font-size:18px}}
    @media(max-width:360px){.foot button{padding:13px 10px;font-size:13px}.actions{gap:10px}}
@media(prefers-reduced-motion:no-preference){
    .actions button{transition:translate 140ms ease-out,scale 150ms ease-out,background-color 160ms}
    .actions button:active{scale:.97;transition-duration:150ms}
   }
    .mast{animation:none;top:0}
    .mast>span{padding-top:12px}
    .mast a{background:#ffedcf;color:#061a2e;padding:9px 18px;border-radius:0 0 18px 18px;gap:12px}
    @media(prefers-reduced-motion:no-preference){
      .mast a{transition:padding .35s cubic-bezier(.2,.8,.2,1),border-radius .3s}
      @media(hover:hover) and (pointer:fine){.mast a:hover{padding:15px 28px;border-radius:0 0 26px 26px}}
      .frame{animation:summit 1.25s cubic-bezier(.2,.74,.13,1) backwards}
      @keyframes summit{from{clip-path:inset(34% 35% round 22px);scale:.95}to{clip-path:inset(0 round 0);scale:1}}
      .beam{animation-delay:.55s}
    }
    @media(min-width:900px){.foot p{font-size:clamp(28px,3.05vw,54px);max-width:22ch}}
</style><section aria-label="Atlas"><div class="frame"><div class="photo"></div><div class="title" role="heading" aria-level="1">Atlas</div><div class="front"></div></div>
   <div class="mast"><span><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M1 19 10 4l4 7 2-3 7 11H1Zm6 0 6-10"/></svg>Incident research</span><a href="https://github.com/AnishChinnam/atlas" target="_blank" rel="noopener">Source code<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M5 19 19 5M6 5h13v13"/></svg></a></div><div class="beam"></div><div class="foot"><p>Trace a service failure from the first alert to the evidence.</p><div class="actions"><button type="button">Explore Atlas <span aria-hidden="true">↓</span></button><a class="shortcut" href="https://github.com/AnishChinnam/atlas/blob/main/docs/routing-robustness.md">Read the study ↗</a></div></div><div class="facts"><span><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M9 3v5m6-5v5M5 8h14v3a7 7 0 0 1-14 0ZM12 18v4"/></svg>9 MCP tools</span><span><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M6 3h12v18H6zM9 8h6m-6 4h6m-6 4h3"/></svg>240 test questions</span><span><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 21V10m0 6L4 8V4m8 12 8-8V4M12 7V3"/></svg>3 tool routes</span></div></section>`;
   this.watch=new IntersectionObserver(([entry])=>this.toggleAttribute("resting",!entry.isIntersecting));
   this.watch.observe(this);
   const button=root.querySelector('button');
   const go=(e)=>{
    const target=document.querySelector(this.getAttribute('target')||'main');
    if(!target)return;
    target.tabIndex=-1;
    target.focus({preventScroll:true});
    target.scrollIntoView({behavior:e.detail===0||matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth',block:'start'});
   };
   button.onclick=go;
   import(new URL("entrance.js",base).href).then(({mount})=>{
     if(this.isConnected)this.release=mount(this);
   }).catch(()=>{ /* The static cover and native jump remain usable offline. */ });

   if(this.hasAttribute('workspace'))button.firstChild.textContent="Open workspace ";
  }
  disconnectedCallback(){this.watch?.disconnect();this.release?.()}
 });
})();
