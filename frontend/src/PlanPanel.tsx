import BrandedLoader from './BrandedLoader';
import StrategyDecisions, {type Profile} from './StrategyDecisions';
import { useState } from 'react';
import { post, downloadPlan, downloadSaved, type PlanRequest, type Plan, type AnalysisRequest, type Grounded, type StrategyRequest, type FinanceRequest } from './api';
type Props={profile:Profile;analysis:{request:AnalysisRequest;grounded:Grounded}|null;strategy:StrategyRequest|null;finance:FinanceRequest|null;advanced:Record<string,unknown>|null;market:Record<string,unknown>|null};
export default function PlanPanel({profile,analysis,strategy,finance,advanced,market}:Props){
 const [title,setTitle]=useState(''),[currency,setCurrency]=useState('INR'),[busy,setBusy]=useState(false),[error,setError]=useState(''),[preview,setPreview]=useState<{key:string;plan:Plan}|null>(null),[saved,setSaved]=useState<{key:string;id:string}|null>(null);
 const payload:PlanRequest|null=analysis&&strategy&&finance&&title.trim()&&/^[A-Z]{3}$/.test(currency)?{profile,title:title.trim(),currency,request:analysis.request,grounded:analysis.grounded,strategy,financials:Object.fromEntries(Object.entries(finance).filter(([k])=>k!=='horizon')),horizon:Number(finance.horizon??12),...(advanced?{advanced_finance:advanced}:{}),...(market?{market_estimates:market}:{})}:null;
 const key=JSON.stringify(payload);
 const plan=preview?.key===key?preview.plan:null;
 const savedId=saved?.key===key?saved.id:null;
 async function run(action:'preview'|'save'|'pdf'){
  if(!payload||busy)return;
  setBusy(true);setError('');
  try{
   if(action==='preview')setPreview({key,plan:await post<Plan>('plans',payload)});
   else if(action==='save'){const result=await post<{id:string;plan:Plan}>('saved-plans',payload);setSaved({key,id:result.id});setPreview({key,plan:result.plan});}
   else if(savedId)await downloadSaved(savedId);
   else await downloadPlan(payload);
  }catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setBusy(false);}
 }
 return <section><h2>Complete business plan</h2><p>Use the completed analysis, strategy comparison and financial assumptions from the other tabs. Review them before saving.</p>
 <ul><li>AI analysis: {analysis?'Ready':'Complete AI analysis'}</li><li>Business models: {strategy?'Ready':'Compare business models'}</li><li>Advanced finance: {advanced?'Included':'Optional'}</li><li>Market estimates: {market?'Included':'Optional'}</li><li>Financial assumptions: {finance?'Ready':'Calculate scenarios'}</li></ul>
 <form onSubmit={e=>{e.preventDefault();void run('preview');}}>
 <label>Plan title<input required maxLength={200} value={title} disabled={busy} onChange={e=>setTitle(e.target.value)}/></label>
 <label>Currency code (same as financial inputs)<input required pattern="[A-Z]{3}" maxLength={3} value={currency} disabled={busy} onChange={e=>setCurrency(e.target.value.toUpperCase())}/></label>
 <button disabled={!payload||busy}>{busy?'Working…':'Preview business plan'}</button></form>
 {busy&&<BrandedLoader kind="metal" label="Preparing report" compact/>}{error&&<p role="alert" className="error">{error}</p>}
 {plan&&<article className="report-document"><h3>{plan.title}</h3><p>{plan.grounded.analysis.summary}</p><StrategyDecisions data={plan.decision_brief}/><h4>Recommended models</h4><ol>{plan.strategies.map(s=><li key={s.model}>{s.model} — {s.score} points</li>)}</ol><p>{plan.projection.months.length}–month revenue: {plan.projection.total_revenue} {plan.currency}</p><p>Closing cash: {plan.projection.closing_cash} {plan.currency}</p>{plan.advanced_finance_result&&<><h4>Advanced financial results</h4><dl>{Object.entries(plan.advanced_finance_result.base.metrics).filter(([,v])=>v!==null).map(([k,v])=><div key={k}><dt>{k.replaceAll("_"," ")}</dt><dd>{v}</dd></div>)}</dl></>}{plan.market_estimates_result&&<><h4>Market estimates</h4>{plan.market_estimates_result.results.map((m,i)=><p key={i}>{m.name}: {Object.entries(m.estimates).map(([k,v])=>k.toUpperCase()+" "+plan.currency+" "+v).join(" · ")}</p>)}</>}<h4>Limitations</h4><ul>{plan.limitations.map((v,i)=><li key={i}>{v}</li>)}</ul>
 <p>Saving stores your inputs and retrieved evidence in the local database.</p><button disabled={busy||!!savedId} onClick={()=>run('save')}>{savedId?'Saved':'Save to database'}</button>{' '}<button disabled={busy} onClick={()=>run('pdf')}>Download PDF</button>{savedId&&<p role="status">Saved successfully. Refresh the Saved plans tab to view this record.</p>}</article>}
 </section>;
}
