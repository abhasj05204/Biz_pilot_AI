import {useEffect} from 'react';

// Delegation avoids per-card listeners and updates only a single active surface on each frame.
export default function GlassEffects(){
 useEffect(()=>{
  const media=matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');
  let active:HTMLElement|null=null,frame=0,x=0,y=0;
  function reset(){
   if(active){active.style.removeProperty('--glass-x');active.style.removeProperty('--glass-y');active.style.removeProperty('--glass-rx');active.style.removeProperty('--glass-ry');active.removeAttribute('data-glass-active');active=null;}
   cancelAnimationFrame(frame);frame=0;
  }
  function draw(){
   frame=0;if(!active||!active.isConnected)return;
   const r=active.getBoundingClientRect();if(!r.width||!r.height)return;
   const px=Math.min(1,Math.max(0,(x-r.left)/r.width)),py=Math.min(1,Math.max(0,(y-r.top)/r.height));
   active.style.setProperty('--glass-x',(px*100)+'%');active.style.setProperty('--glass-y',(py*100)+'%');active.style.setProperty('--glass-rx',((.5-py)*5)+'deg');active.style.setProperty('--glass-ry',((px-.5)*5)+'deg');
  }
  function move(e:PointerEvent){
   if(!media.matches||e.pointerType==='touch'){reset();return;}
   const item=e.target instanceof Element?e.target.closest<HTMLElement>('[data-glass-pop]'):null;
   if(item?.matches(':disabled'))return;
   if(item!==active){reset();active=item;active?.setAttribute('data-glass-active','true');}
   if(active){x=e.clientX;y=e.clientY;if(!frame)frame=requestAnimationFrame(draw);}
  }
  const onOut=(e:PointerEvent)=>{if(active&&!(e.relatedTarget instanceof Node&&active.contains(e.relatedTarget)))reset();};
  document.addEventListener('pointermove',move,{passive:true});document.addEventListener('pointerout',onOut);document.addEventListener('pointercancel',reset);media.addEventListener('change',reset);
  return()=>{reset();document.removeEventListener('pointermove',move);document.removeEventListener('pointerout',onOut);document.removeEventListener('pointercancel',reset);media.removeEventListener('change',reset);};
 },[]);return null;
}
