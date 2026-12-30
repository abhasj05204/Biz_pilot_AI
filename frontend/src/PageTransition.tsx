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
 const [leaving,setLeaving]=useState(false);
 useEffect(()=>{
  // Start the dwell clock after the loader has been committed to the DOM.
  const timer=window.setTimeout(()=>setLeaving(true),transition.duration);
  return ()=>window.clearTimeout(timer);
 },[transition]);
 useEffect(()=>{
  if(!leaving)return;
  const timer=window.setTimeout(()=>finish(transition.id),180);
  return ()=>window.clearTimeout(timer);
 },[leaving,finish,transition.id]);
 return <div className={'bp-page-transition'+(leaving?' bp-page-transition-exit':'')} data-page-transition={transition.kind} aria-hidden="true">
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
