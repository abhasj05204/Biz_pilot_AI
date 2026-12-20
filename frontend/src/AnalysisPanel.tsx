import { useState } from 'react';
import { post, type Grounded } from './api';
export default function AnalysisPanel(){
 const [idea,setIdea]=useState(''),[geography,setGeography]=useState('India'),[constraints,setConstraints]=useState('');
 const [result,setResult]=useState<Grounded|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 return <section><h2>Business intelligence</h2><p>Generate hypotheses grounded in the configured knowledge corpus.</p>
 <form onSubmit={async e=>{e.preventDefault();setBusy(true);setError('');setResult(null);try{setResult(await post<Grounded>('intelligence/grounded',{idea,geography,constraints}));}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setBusy(false);}}}>
 <label>Business idea<textarea required minLength={10} maxLength={10000} value={idea} onChange={e=>setIdea(e.target.value)} placeholder="Describe your business and customer problem"/></label>
 <label>Target geography<input required maxLength={200} value={geography} onChange={e=>setGeography(e.target.value)}/></label>
 <label>Constraints<textarea maxLength={3000} value={constraints} onChange={e=>setConstraints(e.target.value)} placeholder="Budget, resources, timeline"/></label>
 <button disabled={busy}>{busy?'Analyzing…':'Generate grounded analysis'}</button></form>
 {error&&<p role="alert" className="error">{error}</p>}
 {result&&<div className="results" aria-live="polite"><h3>Executive summary</h3><p>{result.analysis.summary}</p>
 <h3>Assumptions</h3><ul>{result.analysis.assumptions.map((v,i)=><li key={i}>{v}</li>)}</ul>
 <h3>Target audiences</h3>{result.analysis.audiences.map((a,i)=><article key={i}><h4>{a.segment}</h4><p>{a.needs.join(' · ')}</p><p>Validate: {a.validation_method}</p></article>)}
 <h3>Monetization and pricing</h3>{result.analysis.monetization.map((m,i)=><article key={i}><h4>{m.revenue_model}</h4><p>{m.pricing_approach}</p><p>Assumptions: {m.assumptions.join('; ')}</p></article>)}
 <h3>Risks</h3>{result.analysis.risks.map((r,i)=><article key={i}><h4>{r.category} · likelihood {r.likelihood} · impact {r.impact}</h4><p>{r.description}</p><p>Mitigation: {r.mitigation}</p></article>)}
 <h3>Go-to-market</h3><ol>{result.analysis.launch_steps.map((s,i)=><li key={i}>{s.action} — {s.channel}. Measure: {s.success_metric}</li>)}</ol>
 <h3>Validation questions</h3><ul>{result.analysis.validation_questions.map((q,i)=><li key={i}>{q}</li>)}</ul>
 <h3>Retrieved evidence</h3><p>Cited IDs: {result.citations.join(', ')||'None'}. Retrieval does not establish factual accuracy.</p>{result.evidence.map(e=><article key={e.evidence_id}><h4>{e.evidence_id} · {e.title}</h4><p>{e.excerpt}</p><small>{e.url}</small></article>)}</div>}
 </section>;
}
