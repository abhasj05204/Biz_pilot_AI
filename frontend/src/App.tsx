import {lazy,Suspense,useEffect,useState} from 'react';
import {ThemeProvider} from './Theme';
import BrandedLoader from './BrandedLoader';
import GlassEffects from './GlassEffects';
const Landing=lazy(()=>import('./Landing'));
const WorkspaceRoot=lazy(()=>import('./WorkspaceRoot'));
export default function App(){const [path,setPath]=useState(location.pathname);useEffect(()=>{const change=()=>setPath(location.pathname);window.addEventListener('popstate',change);return()=>window.removeEventListener('popstate',change);},[]);return <ThemeProvider><GlassEffects/><Suspense fallback={<div className="entry-loading"><BrandedLoader kind="cinematic" label="Opening BizPilot AI"/></div>}>{path==='/workspace'||path.startsWith('/workspace/')?<WorkspaceRoot/>:<Landing/>}</Suspense></ThemeProvider>;}
