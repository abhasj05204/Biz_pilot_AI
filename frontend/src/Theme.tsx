import {createContext,useContext,useEffect,useState,type ReactNode} from 'react';
import {Moon,Sun} from 'lucide-react';
type Preference='dark'|'light'|'system';
const Theme=createContext<{preference:Preference;dark:boolean;setPreference:(v:Preference)=>void}>({preference:'system',dark:true,setPreference:()=>{}});
const system=()=>window.matchMedia('(prefers-color-scheme: dark)').matches;
export function ThemeProvider({children}:{children:ReactNode}){
 const [preference,setPreference]=useState<Preference>(()=>{try{const v=localStorage.getItem('bizpilot-theme');if(v==='dark'||v==='light'||v==='system')return v;}catch{}return 'dark';});
 const [systemDark,setSystemDark]=useState(system);
 useEffect(()=>{const m=window.matchMedia('(prefers-color-scheme: dark)');const update=()=>setSystemDark(m.matches);update();m.addEventListener('change',update);return()=>m.removeEventListener('change',update);},[]);
 const dark=preference==='system'?systemDark:preference==='dark';
 useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light';document.documentElement.style.colorScheme=dark?'dark':'light';try{localStorage.setItem('bizpilot-theme',preference);}catch{}},[dark,preference]);
 return <Theme.Provider value={{preference,dark,setPreference}}>{children}</Theme.Provider>;
}
export const useTheme=()=>useContext(Theme);
export function ThemeToggle(){const {dark,setPreference}=useTheme();return <button type="button" className="theme-toggle" aria-label="Toggle theme" title={dark?'Switch to light':'Switch to dark'} onClick={()=>setPreference(dark?'light':'dark')}>{dark?<Sun size={19}/>:<Moon size={19}/>}</button>;}
