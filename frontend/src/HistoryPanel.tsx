import StrategyDecisions, {type Decisions} from './StrategyDecisions';
import { useState } from 'react';
import {apiFetch,downloadSaved} from './api';
type Summary={id:string;title:string;geography:string;currency:string;created_at:string};
type Detail=Summary&{plan:{decision_brief?:Decisions|null;grounded:{analysis:{summary:string}};projection:{total_revenue:string;closing_cash:string}}};
export default function HistoryPanel(){
 const [rows,setRows]=useState<Summary[]>([]),[detail,setDetail]=useState<Detail|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[loaded,setLoaded]=useState(false),[offset,setOffset]=useState(0);
 async function load(next:number){setBusy(true);setError('');try{const r=await apiFetch('/api/v1/saved-plans?limit=20&offset='+next);if(!r.ok)throw Error('History unavailable (HTTP '+r.status+')');setRows(await r.json());setOffset(next);setLoaded(true);}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setBusy(false);}}
 async function open(id:string){setBusy(true);setError('');setDetail(null);try{const r=await apiFetch('/api/v1/saved-plans/'+id);if(!r.ok)throw Error('Plan unavailable');setDetail(await r.json());}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setBusy(false);}}
 return <section><h2>Saved business plans</h2><p>Saved plans for the current workspace.</p><button disabled={busy} onClick={()=>load(0)}>Refresh history</button>{error&&<p role="alert" className="error">{error}</p>}{busy&&<p role="status">Loading…</p>}{loaded&&!busy&&!error&&!rows.length&&<p>No plans on this page.</p>}
 {rows.map(r=><article key={r.id}><h3>{r.title}</h3><p>{r.geography} · {r.currency} · {new Date(r.created_at).toLocaleString()}</p><button disabled={busy} onClick={()=>open(r.id)}>View summary</button>{' '}<button disabled={busy} onClick={async()=>{setBusy(true);setError('');try{await downloadSaved(r.id);}catch(e){setError(e instanceof Error?e.message:'Download failed');}finally{setBusy(false);}}}>Download PDF</button></article>)}
 {loaded&&<div><button disabled={busy||offset===0} onClick={()=>load(Math.max(0,offset-20))}>Previous</button>{' '}<button disabled={busy||rows.length<20} onClick={()=>load(offset+20)}>Next</button></div>}
 {detail&&<article><h3>{detail.title}</h3><p>{detail.plan.grounded.analysis.summary}</p><p>Revenue: {detail.plan.projection.total_revenue} {detail.currency}</p><p>Closing cash: {detail.plan.projection.closing_cash} {detail.currency}</p>{detail.plan.decision_brief&&<StrategyDecisions data={detail.plan.decision_brief}/>}</article>}</section>;
}

