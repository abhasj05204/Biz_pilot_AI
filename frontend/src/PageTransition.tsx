import {createContext,useCallback,useContext,useEffect,useRef,useState,type ReactNode} from 'react';
import BrandedLoader,{type LoaderKind} from './BrandedLoader';
import './pageTransition.css';

type Transition={id:number;kind:LoaderKind;label:string;duration:number};
type Start=(kind:LoaderKind,label:string,duration?:number)=>void;
const TransitionContext=createContext<Start>(()=>{});
const motionQuery='(prefers-reduced-motion: reduce)';
const metallic=new Set(['Financial intelligence','Market intelligence','Business strategy','Scenario analysis','Reports','Strategy report','New analysis','Manual tools','Guarded tools']);
export const workspaceLoader=(page:string):LoaderKind=>metallic.has(page)?'metal':'glass';
export const usePageTransition=()=>useContext(TransitionContext);

function TransitionLayer({transition,finish}:{transition:Transition;finish:(id:number)=>void}){
 const [settled,setSettled]=useState(false);
 const [leaving,setLeaving]=useState(false);
 const layer=useRef<HTMLDivElement>(null);
 useEffect(()=>{
  // Let the overlay paint before starting the dwell clock. Wait for the
  // actual letter animations as well, so busy rendering cannot cut them short.
  let active=true,timer=0;
  const safety=window.setTimeout(()=>{if(active)setSettled(true);},transition.duration+1000);
  const frame=requestAnimationFrame(()=>{
   const letters=Array.from(layer.current?.querySelectorAll('.bp-loader-word span')||[]);
   const animations=letters.flatMap(letter=>letter.getAnimations());
   const dwell=new Promise<void>(resolve=>{timer=window.setTimeout(resolve,transition.duration);});
   Promise.all([dwell,Promise.allSettled(animations.map(animation=>animation.finished))]).then(()=>{
    if(active)setSettled(true);
   });
  });
  return ()=>{active=false;cancelAnimationFrame(frame);window.clearTimeout(timer);window.clearTimeout(safety);};
 },[transition]);
 useEffect(()=>{
  // Always show the complete wordmark before the fade, even if the
  // renderer stalled or an individual CSS animation was cancelled.
  if(!settled)return;
  const timer=window.setTimeout(()=>setLeaving(true),180);
  return ()=>window.clearTimeout(timer);
 },[settled]);
 useEffect(()=>{
  if(!leaving)return;
  const timer=window.setTimeout(()=>finish(transition.id),180);
  return ()=>window.clearTimeout(timer);
 },[leaving,finish,transition.id]);
 return <div ref={layer} className={'bp-page-transition'+(settled?' bp-page-transition-settled':'')+(leaving?' bp-page-transition-exit':'')} data-page-transition={transition.kind} aria-hidden="true">
  <div className="bp-transition-halo"/>
  <BrandedLoader kind={transition.kind} label={transition.label} decorative/>
 </div>;
}

export function PageTransitionProvider({children}:{children:ReactNode}){
 const sequence=useRef(0);
 const [transition,setTransition]=useState<Transition|null>(()=>window.matchMedia(motionQuery).matches?null:{
  id:0,kind:'cinematic',label:'Opening BizPilot AI',duration:location.pathname.startsWith('/workspace')?2000:2500
 });
 const finish=useCallback((id:number)=>setTransition(current=>current?.id===id?null:current),[]);
 // Independent deadline at provider level, so a stuck child animation or
 // suspended paint cannot hold the decorative overlay indefinitely.
 useEffect(()=>{
  if(!transition)return;
  const deadline=window.setTimeout(()=>finish(transition.id),transition.duration+1800);
  return ()=>window.clearTimeout(deadline);
 },[transition,finish]);
 const start=useCallback<Start>((kind,label,duration=1500)=>{
  if(window.matchMedia(motionQuery).matches)return;
  setTransition({id:++sequence.current,kind,label,duration});
 },[]);
 useEffect(()=>{
  const preference=window.matchMedia(motionQuery);
  const change=()=>{if(preference.matches)setTransition(null);};
  preference.addEventListener('change',change);
  // Keyboard users must not have to wait for a purely decorative animation.
  const key=(event:KeyboardEvent)=>{if(event.key==='Tab'||event.key==='Escape')setTransition(null);};
  window.addEventListener('keydown',key);
  return ()=>{preference.removeEventListener('change',change);window.removeEventListener('keydown',key);};
 },[]);
 return <TransitionContext.Provider value={start}>{children}{transition&&<TransitionLayer key={transition.id} transition={transition} finish={finish}/>}</TransitionContext.Provider>;
}
