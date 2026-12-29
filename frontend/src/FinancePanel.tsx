import BrandedLoader from './BrandedLoader';
import { CashChart } from './ComparisonCharts';
import { useState } from 'react';
import { post, type Scenario, type FinanceRequest } from './api';
const fields=[['monthly_units','Monthly units','100','1'],['unit_price','Selling price per unit','100','0.01'],['unit_cost','Variable cost per unit','60','0.01'],['monthly_fixed_cost','Monthly fixed cost','2000','0.01'],['initial_cash','Initial cash','10000','0.01'],['startup_cost','Startup cost','5000','0.01'],['monthly_growth','Monthly growth (decimal)','0','0.0001']] as const;
const money=(v:string)=>Number(v).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
export default function FinancePanel({onComplete}:{onComplete:(value:FinanceRequest|null)=>void}){
 const [values,setValues]=useState<Record<string,string>>(Object.fromEntries(fields.map(([k,,v])=>[k,v])));
 const [horizon,setHorizon]=useState(12);
 const [results,setResults]=useState<Scenario[]>([]),[selected,setSelected]=useState('base'),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const active=results.find(r=>r.name===selected);
 return <section><h2>Financial scenario planner</h2><p>Illustrative inputs below. Replace with your own assumptions. All monetary values must use the same currency.</p>
 <form onSubmit={async e=>{e.preventDefault();setBusy(true);setError('');setResults([]);onComplete(null);try{const base={...values,monthly_units:Number(values.monthly_units)};setResults(await post<Scenario[]>('financials/scenarios',{base,horizon}));onComplete({...base,horizon});setSelected('base');}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setBusy(false);}}}>
 <label>Planning horizon<select value={horizon} disabled={busy} onChange={e=>{setHorizon(Number(e.target.value));setResults([]);onComplete(null);}}>{[12,24,36].map(h=><option key={h} value={h}>{h} months</option>)}</select></label>
 <div className="fields">{fields.map(([k,label,,step])=><label key={k}>{label}<input type="number" required step={step} min={k==='monthly_growth'?-1:0} max={k==='monthly_growth'?1:k==='monthly_units'?76923076:undefined} value={values[k]} disabled={busy} onChange={e=>{setValues({...values,[k]:e.target.value});setResults([]);onComplete(null);}}/></label>)}</div>
 <button disabled={busy}>{busy?'Calculating…':'Calculate '+horizon+'-month scenarios'}</button></form>
 {busy&&<BrandedLoader kind="metal" label="Comparing scenarios" compact/>}{error&&<p role="alert" className="error">{error}</p>}
 {results.length>0&&<div aria-live="polite"><h3>Scenario comparison</h3><p>Downside: 70% of base sales; upside: 130%. Other inputs unchanged.</p><div className="scenario-grid">{results.map(r=><article key={r.name}><h3>{r.name}</h3><p>Revenue <strong>{money(r.projection.total_revenue)}</strong></p><p>Operating cash flow <strong>{money(r.projection.total_operating_cash_flow)}</strong></p><p>Closing cash <strong>{money(r.projection.closing_cash)}</strong></p><p>Break-even units: {r.break_even_units??'Not attainable at this margin'}</p><p>First cash shortfall: {r.first_negative_cash_month===null?'None':r.first_negative_cash_month===0?'At startup':'Month '+r.first_negative_cash_month}</p></article>)}</div>
 <CashChart scenarios={results}/><label>Monthly detail<select value={selected} onChange={e=>setSelected(e.target.value)}>{results.map(r=><option key={r.name}>{r.name}</option>)}</select></label>
 {active&&<div className="table-wrap"><table><thead><tr>{['Month','Units','Revenue','Variable cost','Fixed cost','Cash flow','Closing cash'].map(v=><th key={v}>{v}</th>)}</tr></thead><tbody>{active.projection.months.map(m=><tr key={m.month}><td>{m.month}</td><td>{m.units}</td>{[m.revenue,m.variable_cost,m.fixed_cost,m.operating_cash_flow,m.closing_cash].map((v,i)=><td key={i}>{money(v)}</td>)}</tr>)}</tbody></table></div>}</div>}
 <p className="note">Simplified cash model, excluding taxes, financing, inventory timing and working capital. Not a forecast of guaranteed results.</p></section>;
}
