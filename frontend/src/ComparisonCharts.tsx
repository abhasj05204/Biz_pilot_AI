import type { Candidate, Scenario } from './api';
export function StrategyChart({models}:{models:Candidate[]}){
 const max=Math.max(1,...models.map(m=>m.score));
 return <figure className="comparison-chart"><figcaption>Relative rule scores (not probabilities)</figcaption>{models.map(m=><div className="score-row" key={m.model}><span>{m.model}</span><div className="score-track" aria-hidden="true"><div style={{width:Math.max(0,m.score)/max*100+'%'}}/></div><strong>{m.score}</strong></div>)}</figure>;
}
const colors=['#9a3412','#244d9b','#087f5b'];
export function CashChart({scenarios}:{scenarios:Scenario[]}){
 const values=scenarios.flatMap(s=>s.projection.months.map(m=>Number(m.closing_cash)));
 if(!values.length||values.some(v=>!Number.isFinite(v)))return null;
 const lo=Math.min(0,...values),hi=Math.max(0,...values),span=hi-lo||1;
 const x=(month:number)=>58+(month-1)*42;
 const y=(value:number)=>20+(hi-value)/span*180;
 const fmt=(v:number)=>v.toLocaleString('en-IN',{notation:'compact',maximumFractionDigits:1});
 return <figure className="comparison-chart"><figcaption>Monthly closing cash across scenarios</figcaption><svg viewBox="0 0 550 240" role="img" aria-label="Line chart comparing monthly closing cash. Exact values are in the monthly detail table.">
 {[0,.25,.5,.75,1].map(t=>{const v=lo+t*span;return <g key={t}><line x1="58" x2="520" y1={y(v)} y2={y(v)} stroke="#dce3ee"/><text x="52" y={y(v)+4} textAnchor="end" fontSize="10" fill="currentColor">{fmt(v)}</text></g>})}
 <line x1="58" x2="520" y1={y(0)} y2={y(0)} stroke="#64748b" strokeDasharray="4 4"/>
 {[1,3,6,9,12].map(m=><text key={m} x={x(m)} y="222" textAnchor="middle" fontSize="11" fill="currentColor">{m}</text>)}
 {scenarios.map((s,i)=><polyline key={s.name} points={s.projection.months.map(m=>x(m.month)+','+y(Number(m.closing_cash))).join(' ')} fill="none" stroke={colors[i%3]} strokeWidth="2.5" strokeDasharray={i===0?'5 3':i===2?'2 3':undefined}/>)}
 </svg><div className="chart-legend">{scenarios.map((s,i)=><span key={s.name}><i style={{background:colors[i%3]}}/>{s.name}: {fmt(Number(s.projection.closing_cash))}</span>)}</div><small>Horizontal axis: month. Dashed horizontal reference: zero cash.</small></figure>;
}
