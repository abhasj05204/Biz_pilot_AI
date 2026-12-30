import type {LucideIcon} from 'lucide-react';
export type GlassTone='cobalt'|'glacier'|'violet'|'mint'|'amber';
export default function GlassIcon({icon:Icon,tone='cobalt',small=false}:{icon:LucideIcon;tone?:GlassTone;small?:boolean}){
 return <i className={'glass-icon glass-icon-'+tone+(small?' glass-icon-small':'')} aria-hidden="true"><Icon strokeWidth={1.8}/></i>;
}
