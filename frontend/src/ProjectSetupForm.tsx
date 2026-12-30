import type {FormEvent} from 'react';
import {ProfileFields} from './StrategyDecisions';
import type {ProjectSetup} from './projectApi';

export default function ProjectSetupForm({draft,editing,busy,change,onSubmit,onCancel}:{draft:ProjectSetup;editing:boolean;busy:boolean;change:(draft:ProjectSetup)=>void;onSubmit:(e:FormEvent)=>void;onCancel:()=>void}){
 const update=(key:keyof ProjectSetup['request'],value:string)=>change({...draft,request:{...draft.request,[key]:value}});
 const flags=draft.strategy;
 const label=(k:string)=>k.replaceAll('_',' ');
 return <section className="report"><h2>{editing?'Edit business context':'Create business project'}</h2><form onSubmit={onSubmit}><fieldset disabled={busy}>
 <label>Project title<input required maxLength={200} value={draft.title} onChange={e=>change({...draft,title:e.target.value})}/></label>
 <label>Business description<textarea required minLength={10} maxLength={10000} value={draft.request.idea} onChange={e=>update('idea',e.target.value)}/></label>
 <label>Geography<input required maxLength={200} value={draft.request.geography} onChange={e=>update('geography',e.target.value)}/></label>
 <label>Objectives, resources and constraints<textarea maxLength={3000} value={draft.request.constraints} onChange={e=>update('constraints',e.target.value)}/></label>
 <label>Project currency<select disabled={editing} value={draft.currency} onChange={e=>change({...draft,currency:e.target.value,profile:{...draft.profile,budget_currency:draft.profile.pilot_budget?e.target.value:null}})}>{['INR','USD','EUR','GBP'].map(c=><option key={c}>{c}</option>)}</select></label>
 <ProfileFields profile={draft.profile} change={profile=>change({...draft,profile})} currency={draft.currency}/>
 <label><input type="checkbox" checked={!!flags} onChange={e=>change({...draft,strategy:e.target.checked?{delivery:'physical',recurring_need:false,has_inventory:false,serves_businesses:false,low_capital:false}:null})}/>Provide business model assumptions (review each field)</label>
 {flags&&<><label>Delivery<select value={flags.delivery} onChange={e=>change({...draft,strategy:{...flags,delivery:e.target.value}})}>{['physical','digital','hybrid'].map(d=><option key={d}>{d}</option>)}</select></label>{(['recurring_need','has_inventory','serves_businesses','low_capital'] as const).map(k=><label key={k}><input type="checkbox" checked={flags[k]} onChange={e=>change({...draft,strategy:{...flags,[k]:e.target.checked}})}/>{label(k)}</label>)}</>}
 <button type="submit" className="primary">{editing?'Update project':'Create project'}</button><button type="button" onClick={onCancel}>Cancel</button></fieldset></form></section>;
}
