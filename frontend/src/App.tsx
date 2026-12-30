import {lazy,Suspense,useEffect,useState} from 'react';
import {ThemeProvider} from './Theme';
import BrandedLoader from './BrandedLoader';
import {PageTransitionProvider,usePageTransition} from './PageTransition';
import GlassEffects from './GlassEffects';
const Landing=lazy(()=>import('./Landing'));
const WorkspaceRoot=lazy(()=>import('./WorkspaceRoot'));
function Routes(){const transition=usePageTransition();const [path,setPath]=useState(location.pathname);useEffect(()=>{const change=()=>{if(location.pathname!==path){transition('cinematic','Opening BizPilot AI',2000);setPath(location.pathname);}};window.addEventListener('popstate',change);return()=>window.removeEventListener('popstate',change);},[path,transition]);return <><GlassEffects/><Suspense fallback={<div className="entry-loading"><BrandedLoader kind="cinematic" label="Opening BizPilot AI"/></div>}>{path==='/workspace'||path.startsWith('/workspace/')?<WorkspaceRoot/>:<Landing/>}</Suspense></>;}
export default function App(){return <ThemeProvider><PageTransitionProvider><Routes/></PageTransitionProvider></ThemeProvider>;}
