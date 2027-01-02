import { useEffect, useState, type FormEvent } from 'react';
import { post, type FinanceRequest } from './api';
import BrandedLoader from './BrandedLoader';
import MarketFacts, {type HistoricalFact} from './MarketFacts';
import ProjectionChart from './ProjectionChart';

type Values = Record<string,string>;
type Variant = {name:string; changes:Values; sensitivity:boolean};
type Metric = string | null;
type Evaluation = {metrics:Record<string,Metric>; break_even_units:number|null; first_nonnegative_operating_month:number|null;
  first_negative_cash_month:number|null; startup_payback_month:number|null; annual:{year:number;revenue:string;operating_cash_flow:string;closing_cash:string}[];
  projection:{months:{month:number;units:string;revenue:string;operating_cash_flow:string;closing_cash:string}[];closing_cash:string;total_revenue:string;total_operating_cash_flow:string};
  risks:{code:string;message:string;mitigation:string}[]; assumptions:Record<string,unknown>};
type Analysis={currency:string;horizon:number;legacy_inputs:FinanceRequest;base:Evaluation;scenarios:(Evaluation&{name:string})[];sensitivity:{name:string;field:string;closing_cash_delta:string;operating_profit_delta:string;runway_delta:Metric}[];limitations:string[]};
type Sized={currency:string;results:{name:string;method:string;geography:string;estimates:Record<string,string>;estimated_buyers:Metric;evidence:HistoricalFact|null}[];limitations:string[]};

const core=[['monthly_units','Starting monthly units / active subscribers'],['unit_price','Price per sale / monthly subscriber / transaction value'],['unit_cost','All variable costs per unit'],['monthly_fixed_cost','Monthly fixed expenses'],['initial_cash','Initial available cash'],['startup_cost','Upfront startup cost'],['monthly_growth_pct','Net monthly unit growth (%)']] as const;
const optional=[['cogs_per_unit','Direct COGS per unit'],['monthly_interest','Monthly interest expense'],['monthly_tax','Monthly tax expense'],['acquisition_spend','Customer acquisition spend (same period as count)'],['new_customers','New customers acquired'],['inventory','Inventory balance'],['receivables','Receivables balance'],['payables','Payables balance']] as const;
const labels:Record<string,string>=Object.fromEntries([...core,...optional,['take_rate_pct','Transaction take rate (%)'],['monthly_churn_pct','Monthly subscriber churn (%)']]);
const title=(k:string)=>k.replaceAll('_',' ');
const counts=new Set(['monthly_units','new_customers','buyers','population_year']);
function numeric(values:Values) {
  return Object.fromEntries(Object.entries(values).filter(([,v])=>v.trim()!=='').map(([k,v])=>[k,counts.has(k)?Number(v):v]));
}

function Metrics({result,currency}:{result:Evaluation;currency:string}){
 const nonmoney=new Set(['contribution_margin_pct','gross_margin_pct','operating_margin_pct','net_margin_pct','margin_of_safety_pct','operating_roi_pct','constant_loss_runway_months','ltv_cac','acquisition_payback_months','monthly_churn_pct']);
 const months=result.projection.months,axis=months.map(m=>String(m.month));
 return <>
   <dl>{Object.entries(result.metrics).map(([k,v])=><div key={k}><dt>{title(k)}</dt><dd>{v===null?'Not applicable / insufficient inputs':nonmoney.has(k)?v:currency+' '+v}</dd></div>)}
   <div><dt>Break-even units</dt><dd>{result.break_even_units??'Unreachable'}</dd></div>
   <div><dt>First nonnegative operating month</dt><dd>{result.first_nonnegative_operating_month??'Outside horizon'}</dd></div>
   <div><dt>First cash shortfall</dt><dd>{result.first_negative_cash_month===0?'At startup':result.first_negative_cash_month??'None'}</dd></div>
   <div><dt>Startup cost payback month</dt><dd>{result.startup_payback_month??'Not reached / not applicable'}</dd></div></dl>
   <h4>Financial risks</h4>{result.risks.length?<ul>{result.risks.map(r=><li key={r.code}>{r.message} {r.mitigation}</li>)}</ul>:<p>No configured risk flags triggered; this is not a guarantee.</p>}
   <ProjectionChart title="Closing cash by month" unit={currency} labels={axis} series={[{name:'Closing cash',values:months.map(m=>m.closing_cash)}]}/>
   <ProjectionChart title="Revenue and operating cash flow" unit={currency} labels={axis} series={[{name:'Revenue',values:months.map(m=>m.revenue)},{name:'Operating cash flow',values:months.map(m=>m.operating_cash_flow)}]}/>
   <h4>Annual projection totals</h4><table><thead><tr><th>Year</th><th>Revenue</th><th>Operating cash flow</th><th>Closing cash</th></tr></thead><tbody>{result.annual.map(y=><tr key={y.year}><td>{y.year}</td><td>{y.revenue}</td><td>{y.operating_cash_flow}</td><td>{y.closing_cash}</td></tr>)}</tbody></table>
   <details><summary>Monthly projection table ({currency})</summary><div className="table-wrap"><table><thead><tr><th>Month</th><th>Units</th><th>Revenue</th><th>Operating cash flow</th><th>Closing cash</th></tr></thead><tbody>{result.projection.months.map(m=><tr key={m.month}><td>{m.month}</td><td>{m.units}</td><td>{m.revenue}</td><td>{m.operating_cash_flow}</td><td>{m.closing_cash}</td></tr>)}</tbody></table></div></details>
 </>;
}
export type AdvancedSelection={request:Record<string,unknown>;legacy:FinanceRequest};
function Finance({onComplete,prefill}:{onComplete:(v:AdvancedSelection|null)=>void;prefill?:{inputs:Values;currency:string}}){
 const [model,setModel]=useState('product'),[currency,setCurrency]=useState(prefill?.currency??'INR'),[horizon,setHorizon]=useState(12);
 const [values,setValues]=useState<Values>(prefill?.inputs??{}),[variants,setVariants]=useState<Variant[]>([]),[confirmed,setConfirmed]=useState(false),[result,setResult]=useState<Analysis>(),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const fields=[...core,...optional,...(model==='subscription'?[['monthly_churn_pct','Monthly subscriber churn (%)']] as const:[]),...(['marketplace','commission'].includes(model)?[['take_rate_pct','Transaction take rate (%)']] as const:[])];
 const validKeys=new Set<string>(fields.map(([k])=>k));
 const filter=(v:Values)=>Object.fromEntries(Object.entries(v).filter(([k])=>validKeys.has(k)));
 function invalidate(){setConfirmed(false);setResult(undefined);setError('');onComplete(null);}
 async function submit(e:FormEvent){e.preventDefault();if(!confirmed)return;setBusy(true);setError('');setResult(undefined);
  const base={model,...numeric(filter(values))};
  const build=(v:Variant)=>({name:v.name,assumptions:{...base,...numeric(filter(v.changes))}});
  onComplete(null);
  try{const request={confirmed,currency,horizon,base,scenarios:variants.filter(v=>!v.sensitivity).map(build),sensitivity:variants.filter(v=>v.sensitivity).map(build)};const data=await post<Analysis>('guarded/financial-analysis',request);setResult(data);onComplete({request,legacy:{...data.legacy_inputs,horizon}});}
  catch(e){setError(e instanceof Error?e.message:'Calculation failed.');}finally{setBusy(false);}
 }
 function updateVariant(i:number, v:Variant){invalidate();setVariants(old=>old.map((x,j)=>j===i?v:x));}
 return <section>
 <h2>Advanced financial analysis</h2><p>Enter your own assumptions in one currency. Growth is net monthly unit growth. For commission models, the price is transaction value and the take rate gives recognised revenue. Blank optional inputs remain unknown.</p>
 <form onSubmit={submit}><fieldset disabled={busy}>
 <div className="fields">
 <label>Business model<select value={model} onChange={e=>{invalidate();setModel(e.target.value);setVariants([])}}>{['product','retail','service','subscription','marketplace','commission'].map(m=><option key={m}>{m}</option>)}</select></label>
 <label>Currency<select value={currency} onChange={e=>{invalidate();setCurrency(e.target.value)}}>{['INR','USD','EUR','GBP'].map(c=><option key={c}>{c}</option>)}</select></label>
 <label>Projection horizon<select value={horizon} onChange={e=>{invalidate();setHorizon(Number(e.target.value))}}>{[12,24,36].map(h=><option key={h} value={h}>{h} months</option>)}</select></label>
 {fields.map(([k,label])=><label key={k}>{label}<input type="number" required={core.some(([f])=>f===k)||k==='take_rate_pct'} min={k==='monthly_growth_pct'?-100:0} max={k.endsWith('_pct')?100:counts.has(k)?1e8:999999999999.99} step={counts.has(k)?1:k.endsWith('_pct')?0.01:0.01} value={values[k]??''} onChange={e=>{invalidate();setValues({...values,[k]:e.target.value})}}/></label>)}
 </div>
 <h3>Scenarios and single-variable sensitivity</h3><p>Each scenario starts from your base assumptions. Enter overrides only. A sensitivity case changes exactly one input.</p>
 {variants.map((v,i)=><fieldset key={i}><legend>Variation {i+1}</legend><label>Name<input required maxLength={50} value={v.name} onChange={e=>updateVariant(i,{...v,name:e.target.value})}/></label>
 <label><input type="checkbox" checked={v.sensitivity} onChange={e=>updateVariant(i,{...v,sensitivity:e.target.checked,changes:{}})}/>Single-variable sensitivity</label>
 <div className="fields">{fields.map(([k,label])=><label key={k}>{label}<input type="number" disabled={v.sensitivity&&Object.entries(v.changes).some(([f,val])=>f!==k&&val!=='')} min={k==='monthly_growth_pct'?-100:0} max={k.endsWith('_pct')?100:counts.has(k)?1e8:999999999999.99} step={counts.has(k)?1:0.01} placeholder={values[k]??'Unchanged'} value={v.changes[k]??''} onChange={e=>updateVariant(i,{...v,changes:{...v.changes,[k]:e.target.value}})}/></label>)}</div>
 <button type="button" onClick={()=>{invalidate();setVariants(old=>old.filter((_,j)=>i!==j))}}>Remove variation</button></fieldset>)}
 <button type="button" disabled={variants.length>=5} onClick={()=>{invalidate();setVariants([...variants,{name:'',changes:{},sensitivity:false}])}}>Add scenario</button>
 <label><input type="checkbox" checked={confirmed} onChange={e=>{setConfirmed(e.target.checked);if(!e.target.checked){setResult(undefined);onComplete(null);}}}/>I confirm these assumptions and periods are correct.</label>
 <button type="submit" disabled={!confirmed||busy}>{busy?'Calculating…':'Calculate advanced finance'}</button>
 </fieldset></form>
 {busy&&<BrandedLoader kind="metal" label="Calculating confirmed inputs" compact/>}{error&&<p role="alert">{error}</p>}
 {result&&<div aria-live="polite"><h3>Base results ({result.currency})</h3><Metrics result={result.base} currency={result.currency}/>
 {result.scenarios.length>0&&<><h3>Scenario comparison</h3><table><thead><tr><th>Scenario</th><th>Revenue</th><th>Operating cash flow</th><th>Closing cash</th></tr></thead><tbody>{[{name:'Base',...result.base},...result.scenarios].map(s=><tr key={s.name}><td>{s.name}</td><td>{s.projection.total_revenue}</td><td>{s.projection.total_operating_cash_flow}</td><td>{s.projection.closing_cash}</td></tr>)}</tbody></table>{result.scenarios.map(s=><details key={s.name}><summary>{s.name} details</summary><Metrics result={s} currency={result.currency}/></details>)}</>}
 {result.sensitivity.length>0&&<><h3>Sensitivity ranked by closing cash impact</h3><table><thead><tr><th>Variation</th><th>Input</th><th>Cash delta</th><th>Profit delta</th><th>Runway delta (months)</th></tr></thead><tbody>{result.sensitivity.map(s=><tr key={s.name}><td>{s.name}</td><td>{labels[s.field]??title(s.field)}</td><td>{s.closing_cash_delta}</td><td>{s.operating_profit_delta}</td><td>{s.runway_delta??'Not comparable'}</td></tr>)}</tbody></table></>}
 <ul>{result.limitations.map(x=><li key={x}>{x}</li>)}</ul></div>}
 </section>;
}

type Estimate={method:string; values:Values};
function Market({onComplete}:{onComplete:(v:Record<string,unknown>|null)=>void}){
 const [currency,setCurrency]=useState('INR'),[items,setItems]=useState<Estimate[]>([{method:'bottom_up',values:{}}]),[confirmed,setConfirmed]=useState(false),[result,setResult]=useState<Sized>(),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 function changed(){setConfirmed(false);setResult(undefined);setError('');onComplete(null);}
 function update(i:number,item:Estimate){changed();setItems(old=>old.map((x,j)=>j===i?item:x));}
 function fields(method:string){return method==='bottom_up'?[['buyers','Potential buyers'],['annual_spend','Annual spend per buyer']]:method==='top_down'?[['annual_market_revenue','Annual market revenue assumption']]:[['population_year','Historical year'],['eligible_pct','Eligible population (%)'],['annual_spend','Annual spend per eligible person']];}
 async function submit(e:FormEvent){e.preventDefault();if(!confirmed)return;setBusy(true);setError('');setResult(undefined);
 onComplete(null);
 try{const request={confirmed,currency,estimates:items.map(item=>({method:item.method,...numeric(item.values)}))};setResult(await post<Sized>('guarded/market-analysis',request));onComplete(request);}
 catch(e){setError(e instanceof Error?e.message:'Market analysis failed.');}finally{setBusy(false);}}
 return <section><h2>Advanced market sizing</h2><p>Estimates are conditional on assumptions. A historical national population is only a denominator, not a verified business market.</p><form onSubmit={submit}><fieldset disabled={busy}>
 <label>Market currency<select value={currency} onChange={e=>{changed();setCurrency(e.target.value)}}>{['INR','USD','EUR','GBP'].map(c=><option key={c}>{c}</option>)}</select></label>
 {items.map((item,i)=><fieldset key={i}><legend>Estimate {i+1}</legend>
 <label>Method<select value={item.method} onChange={e=>update(i,{method:e.target.value,values:{}})}><option value="bottom_up">Bottom-up buyers</option><option value="top_down">Top-down revenue</option><option value="population_assumption">Historical population denominator</option></select></label>
 {['name','geography'].map(k=><label key={k}>{title(k)}<input required maxLength={80} value={item.values[k]??''} onChange={e=>update(i,{...item,values:{...item.values,[k]:e.target.value}})}/></label>)}
 {[...fields(item.method),['serviceable_pct','Serviceable share (%)'],['capture_pct','Capture of serviceable share (%)']].map(([k,l])=><label key={k}>{l}<input required type="number" min={k==='population_year'?1960:0} max={k.endsWith('_pct')?100:k==='population_year'?2099:k==='buyers'?1e10:999999999999.99} step={counts.has(k)?1:0.01} value={item.values[k]??''} onChange={e=>update(i,{...item,values:{...item.values,[k]:e.target.value}})}/></label>)}
 {items.length>1&&<button type="button" onClick={()=>{changed();setItems(old=>old.filter((_,j)=>j!==i))}}>Remove estimate</button>}</fieldset>)}
 <button type="button" disabled={items.length>=4} onClick={()=>{changed();setItems([...items,{method:'top_down',values:{}}])}}>Add comparison estimate</button>
 <label><input type="checkbox" checked={confirmed} onChange={e=>{setConfirmed(e.target.checked);if(!e.target.checked){setResult(undefined);onComplete(null);}}}/>I confirm all sizing assumptions.</label><button disabled={!confirmed||busy}>{busy?'Calculating…':'Calculate market estimates'}</button></fieldset></form>
 {busy&&<BrandedLoader kind="metal" label="Calculating confirmed inputs" compact/>}{error&&<p role="alert">{error}</p>}{result&&<div aria-live="polite">{result.results.map((r,i)=><article key={i} className="market-size-result glass-panel"><h3>{r.name} · {r.geography}</h3>{Object.entries(r.estimates).map(([k,v])=><div key={k} className="market-size-row"><strong>{k.toUpperCase()}: {result.currency} {v}</strong><div className="market-size-track" aria-hidden="true"><div style={{width:Number(r.estimates.tam)>0?Math.min(100,Math.max(0,Number(v)/Number(r.estimates.tam)*100))+'%':'0%'}}/></div></div>)}{r.evidence&&<MarketFacts facts={[r.evidence]}/>}</article>)}<ul>{result.limitations.map(x=><li key={x}>{x}</li>)}</ul></div>}
 </section>;
}
export default function AdvancedFinance({onFinance,onMarket,initialTab='finance',prefill}:{onFinance:(v:AdvancedSelection|null)=>void;onMarket:(v:Record<string,unknown>|null)=>void;initialTab?:'finance'|'market';prefill?:{inputs:Values;currency:string}}){const [tab,setTab]=useState(initialTab);useEffect(()=>setTab(initialTab),[initialTab]);return <section><nav><button aria-pressed={tab==='finance'} onClick={()=>setTab('finance')}>Financial projections</button><button aria-pressed={tab==='market'} onClick={()=>setTab('market')}>Market sizing methods</button></nav><div hidden={tab!=='finance'}><Finance onComplete={onFinance} prefill={prefill}/></div><div hidden={tab!=='market'}><Market onComplete={onMarket}/></div></section>}

