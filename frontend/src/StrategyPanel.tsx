import { useState } from 'react';
import { post, type Candidate } from './api';
export default function StrategyPanel(){
 const [delivery,setDelivery]=useState('hybrid'),[flags,setFlags]=useState({recurring_need:false,has_inventory:false,serves_businesses:false,low_capital:false});
 const [result,setResult]=useState<Candidate[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const labels={recurring_need:'Recurring customer need',has_inventory:'Owns inventory',serves_businesses:'Serves business customers',low_capital:'Limited startup capital'};
 return <section><h2>Business model comparison</h2><p>Rank five models using transparent rules, not predicted success probabilities.</p><form onSubmit={async e=>{e.preventDefault();setBusy(true);setError('');setResult([]);try{setResult(await post<Candidate[]>('strategies/recommend',{delivery,...flags}));}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setBusy(false);}}}>
 <label>Delivery type<select value={delivery} onChange={e=>setDelivery(e.target.value)}><option value="physical">Physical</option><option value="digital">Digital</option><option value="hybrid">Hybrid</option></select></label>
 {(Object.keys(flags) as (keyof typeof flags)[]).map(k=><label className="check" key={k}><input type="checkbox" checked={flags[k]} onChange={e=>setFlags({...flags,[k]:e.target.checked})}/>{labels[k]}</label>)}
 <button disabled={busy}>{busy?'Comparing…':'Compare models'}</button></form>{error&&<p role="alert" className="error">{error}</p>}
 <div aria-live="polite">{result.map((r,i)=><article key={r.model}><h3>{i+1}. {r.model}</h3><strong>Rule score: {r.score} points</strong><ul>{r.reasons.map((v,j)=><li key={j}>{v}</li>)}</ul></article>)}</div></section>;
}
