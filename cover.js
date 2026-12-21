// The artwork is isolated from the app so the first action works without a framework.
(() => {
 const base=new URL(".",document.currentScript.src);
 const type=new FontFace("CoverDisplay","url("+new URL("display.ttf",base)+")");
 document.fonts.add(type);
 type.load().catch(()=>{ /* system fallback keeps the title visible offline */ });
 customElements.define("project-cover",class extends HTMLElement {
  connectedCallback(){
   if(this.shadowRoot)return;
   // Keep the opening scene on external arrivals, not on workspace/lab transitions.
   if(document.referrer){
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
    .shortcut:hover:after,.shortcut:focus-visible:after{transform:scaleX(1)}
    .foot button{box-shadow:0 4px 20px #040e1814}
    @media(prefers-reduced-motion:no-preference){.shortcut:after{transition:transform .32s ease}.foot button{transition:transform .3s}.foot button:hover{transform:translateY(-3px)}}
    @media(max-width:820px){.foot{flex-direction:column;gap:14px}.foot p{text-align:center}}
    @media(max-width:450px){.shortcut{font-size:13px}.foot button{gap:9px;padding:13px 15px;font-size:14px}.actions{gap:16px}}
    @media(max-width:359px){.actions{gap:10px}.foot button{font-size:13px;padding:10px 11px}.shortcut{font-size:12px}}
    .beam{background:linear-gradient(108deg,transparent 26%,#fff3da0a 40%,#fff9df52 50%,#fff8e00a 58%,transparent 72%);mix-blend-mode:screen;transform:translateX(-120%);z-index:3}
    .foot{position:absolute;inset:auto 5% max(5%,env(safe-area-inset-bottom)) 5%;display:flex;align-items:center;justify-content:space-between;gap:18px;z-index:4}
    .foot p{margin:0;text-align:left;font:450 clamp(16px,1.45vw,23px)/1.35 system-ui,sans-serif;max-width:32ch;text-wrap:balance}
    button{background:#ffedcf;color:#031326;border:none;border-radius:60px;cursor:pointer;display:inline-flex;align-items:center;gap:24px;padding:16px 23px;font:600 15px/1.2 system-ui,sans-serif;white-space:nowrap}
    button span{font-size:20px;font-weight:400}
    button:focus-visible{outline:3px solid #ffedcf;outline-offset:5px}
    .frame:after{content:"";position:absolute;inset:60% 0 0;background:linear-gradient(transparent,#031326 99%);pointer-events:none}
    @media(max-width:650px){.foot{flex-direction:column;gap:20px;bottom:6%}.foot p{text-align:center}.title{top:18%}button{padding:14px 20px}}
    @media(prefers-reduced-motion:no-preference){
      .beam{animation:cross 2.6s .55s cubic-bezier(.32,.1,.32,1) both}
      .title{animation:rise 1.1s cubic-bezier(.19,.82,.26,1) backwards}
      .foot{animation:rise .85s .22s cubic-bezier(.19,.82,.26,1) backwards}
      button span{transition:transform .3s}
      button:hover span{transform:translateY(4px)}
      @keyframes cross{from{transform:translateX(-115%)}to{transform:translateX(115%)}}
      @keyframes rise{from{opacity:0;transform:translateY(30px)}}
      @supports(animation-timeline:view()){
        .frame{animation:drift linear both;animation-timeline:view();animation-range:exit 0% exit 100%}
        @keyframes drift{to{transform:translateY(14%) scale(1.085)}}
      }
    }
    
    .frame{background:linear-gradient(#031326,#0756a4 51%,#031326)}
    .photo,.front{inset:auto;top:19%;left:63%;width:max(216vw,262svh);aspect-ratio:3;transform:translateX(-76.7%);background:url("${new URL('ridge.png',base)}") center/100% 100% no-repeat}
    .photo{mask-image:linear-gradient(transparent,#000 24%)}
    .front{clip-path:polygon(0 60%,34% 53%,44% 49%,50% 37%,54% 40%,59% 34%,63% 31%,66% 24%,69% 26%,72% 20%,74% 19%,76.7% 13.3%,79% 19%,82% 24%,85% 31%,87% 27%,91% 34%,94% 29%,100% 42%,100% 100%,0 100%)}
    .title{font-size:min(32vw,46svh);top:3%;letter-spacing:-.045em}
    @media(max-width:750px){.title{font-size:38vw;top:18%}.front,.photo{top:26%;left:72%;width:228svh}}
    @media(max-aspect-ratio:1/2){.title{top:23%}}
    
   </style><section aria-label="Atlas"><div class="frame"><div class="photo"></div><div class="title">Atlas</div><div class="front"></div></div>
   <div class="beam"></div><div class="foot"><p>Follow an incident from the first signal to the evidence.</p><div class="actions"><button type="button">Explore Atlas <span aria-hidden="true">↓</span></button><a class="shortcut" href="https://github.com/AnishChinnam/atlas/blob/main/docs/routing-robustness.md">Read the study ↗</a></div></div></section>`;
   const button=root.querySelector('button');
   const go=()=>{
    const target=document.querySelector(this.getAttribute('target')||'main');
    if(!target)return;
    target.tabIndex=-1;
    target.focus({preventScroll:true});
    target.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth',block:'start'});
   };
   button.onclick=go;
   import(new URL("entrance.js",base).href).then(({mount})=>{
     if(this.isConnected)this.release=mount(this);
   }).catch(()=>{ /* The static cover and native jump remain usable offline. */ });
   this.addEventListener('pointerenter',()=>{
     const beam=root.querySelector('.beam');
     const anim=beam.getAnimations()[0];
     if(anim?.playState==='finished')anim.play();
   });
   if(this.hasAttribute('workspace'))button.firstChild.textContent="Open workspace ";
  }
  disconnectedCallback(){this.release?.()}
 });
})();
