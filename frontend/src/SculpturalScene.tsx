import {lazy,Suspense,useEffect,useState} from 'react';
const GlassSculpture=lazy(()=>import('./GlassSculpture'));
type Variant='hero'|'workspace';
function Fallback(){return <div className="sculpture" data-renderer="fallback" aria-hidden="true"><div className="sculpture-fallback"><div className="fallback-orb"/><div className="fallback-ribbon r-one"/><div className="fallback-ribbon r-two"/><div className="fallback-ribbon r-three"/></div></div>}
export default function SculpturalScene({variant='hero'}:{variant?:Variant}){
 const eligible=()=>!matchMedia('(max-width: 650px)').matches&&!matchMedia('(prefers-reduced-motion: reduce)').matches;
 const [desktop,setDesktop]=useState(eligible);
 useEffect(()=>{const queries=[matchMedia('(max-width: 650px)'),matchMedia('(prefers-reduced-motion: reduce)')];const change=()=>setDesktop(eligible());queries.forEach(q=>q.addEventListener('change',change));return()=>queries.forEach(q=>q.removeEventListener('change',change));},[]);
 return desktop?<Suspense fallback={<Fallback/>}><GlassSculpture variant={variant}/></Suspense>:<Fallback/>;
}
