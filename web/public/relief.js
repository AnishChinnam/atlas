// Draw a relief print once. Only the two landscape planes move during scrolling.
customElements.define("atlas-relief",class extends HTMLElement {
  connectedCallback(){
    if(this.shadowRoot)return;
    const root=this.attachShadow({mode:"open"});
    root.innerHTML=`<style>
    :host{position:absolute;inset:0;overflow:hidden;display:block;background:#10192d;isolation:isolate}
    canvas{position:absolute;inset:-6%;width:112%;height:112%;transition:transform .55s cubic-bezier(.2,.7,.3,1)}
    :host:after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#061225b8,transparent 67%),linear-gradient(0deg,#071225bd,transparent 48%);pointer-events:none}
    @media(max-width:700px){canvas{width:155%;left:-46%}:host:after{background:linear-gradient(0deg,#061125 0%,#06112599 45%,transparent 80%)}}
    @media(prefers-reduced-motion:no-preference){
      canvas{animation:dawn .9s cubic-bezier(.18,.72,.21,1) backwards}
      canvas+canvas{animation-delay:.1s}
      @keyframes dawn{from{opacity:.3;translate:0 4%}}
    }
    </style><canvas width="2048" height="820"></canvas><canvas width="2048" height="820"></canvas>`;
    const planes=[...root.querySelectorAll('canvas')];
    const sky=planes[0].getContext('2d');
    const glow=sky.createRadialGradient(1480,287,52,1480,287,1060);
    ['#ffa464','#de6748','#71435c','#203057','#0c1b36'].forEach((c,i)=>glow.addColorStop([0,.19,.37,.66,1][i],c));
    sky.fillStyle=glow;sky.fillRect(0,0,2048,820);
    let seed=517;
    const random=()=>((seed=seed*16807%2147483647)/2147483647);
    for(let i=0;i<850;i++){
      sky.fillStyle='rgba(255,230,194,'+random()*.74+')';
      sky.fillRect(random()*2048,random()*450,2,2);
    }
    sky.fillStyle='#ffe8ad';sky.beginPath();sky.arc(1480,287,158,0,Math.PI*2);sky.fill();
    for(const r of [176,207,259]){
      sky.strokeStyle='#ffdea65c';sky.lineWidth=1.4;sky.beginPath();sky.arc(1480,287,r,0,Math.PI*2);sky.stroke();
    }
    // Each cross-section follows the same ridges, with receding contour spacing.
    for(let i=0;i<77;i++){
      const c=planes[+(i>=33)].getContext('2d'),t=i/76;
      c.beginPath();c.moveTo(0,860);
      for(let x=0;x<=2052;x+=4){
        const u=x+93*Math.sin(t*6+x/310)+i*1.6;
        const peak=(a,w,h)=>Math.max(0,1-Math.abs(u-a)/w)*h;
        const h=peak(1310,380,255)+peak(1760,310,178)+peak(950,220,109)+peak(410,450,95);
        const ripple=34*Math.sin(u/94+i*.08)+18*Math.cos(u/36)+8*Math.sin(u/13)+4*Math.cos(u/5);
        c.lineTo(x,450+450*t*t+75*t-(h+ripple)*(1-t*.84)+56*Math.sin(x/285+t*9));
      }
      c.lineTo(2052,860);c.closePath();
      c.fillStyle=i<5?'#763e51':i<12?'#473454':i<33?'#202d50':'#0b1a34';c.fill();
      c.lineWidth=i%6===0?2.3:1.3;
      c.strokeStyle=i<16?'#ffc5919c':i<33?'#eca39d96':'#75b8e180';c.stroke();
    }
    const hero=this.parentElement, scroll=hero.closest(".welcome")||window;
    const reduce=matchMedia('(prefers-reduced-motion: reduce)');
    let dx=0,dy=0,frame;
    const move=()=>{
      if(frame)return;
      frame=requestAnimationFrame(()=>{
        frame=0;
        const y=Math.min(240,Math.max(0,-hero.getBoundingClientRect().top));
        planes.forEach((plane,i)=>plane.style.transform=reduce.matches?'none':
          'translate3d('+dx*(i?20:8)+'px,'+(dy*(i?9:4)+y*(i?.023:.055))+'px,0)');
      });
    };
    const point=e=>{
      if(e.pointerType==="touch")return;
      const r=hero.getBoundingClientRect();
      dx=.5-(e.clientX-r.left)/r.width;dy=.5-(e.clientY-r.top)/r.height;move();
    };
    const reset=()=>{dx=dy=0;move()};
    hero.addEventListener('pointermove',point);hero.addEventListener('pointerleave',reset);
    scroll.addEventListener('scroll',move,{passive:true});reduce.addEventListener('change',reset);
    this.dispose=()=>{scroll.removeEventListener('scroll',move);reduce.removeEventListener('change',reset);
      hero.removeEventListener('pointermove',point);hero.removeEventListener('pointerleave',reset);cancelAnimationFrame(frame)};
  }
  disconnectedCallback(){this.dispose?.()}
});
