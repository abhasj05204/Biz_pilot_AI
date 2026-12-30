import type { Candidate, Scenario } from './api';
export function StrategyChart({models}:{models:Candidate[]}){
 const max=Math.max(1,...models.map(m=>m.score));
 return <figure className="comparison-chart"><figcaption>Relative rule scores (not probabilities)</figcaption>{models.map(m=><div className="score-row" key={m.model}><span>{m.model}</span><div className="score-track" aria-hidden="true"><div style={{width:Math.max(0,m.score)/max*100+'%'}}/></div><strong>{m.score}</strong></div>)}</figure>;
}
const colors=['var(--chart-1)','#2585f5','var(--chart-2)'];
export function CashChart({scenarios}:{scenarios:Scenario[]}){
 const values=scenarios.flatMap(s=>s.projection.months.map(m=>Number(m.closing_cash)));
 if(!values.length||values.some(v=>!Number.isFinite(v)))return null;
 const lo=Math.min(0,...values),hi=Math.max(0,...values),span=hi-lo||1;
 const months=scenarios.flatMap(s=>s.projection.months.map(m=>m.month)),last=Math.max(1,...months);
 const x=(month:number)=>58+(month-1)*462/Math.max(1,last-1);
 const y=(value:number)=>20+(hi-value)/span*180;
 const fmt=(v:number)=>v.toLocaleString('en-IN',{notation:'compact',maximumFractionDigits:1});
 const ticks=Array.from(new Set([1,...Array.from({length:4},(_,i)=>Math.round(1+(i+1)*(last-1)/5)),last]));
 return <figure className="comparison-chart"><figcaption>Monthly closing cash across scenarios</figcaption><svg viewBox="0 0 550 240" role="img" aria-label="Line chart comparing monthly closing cash. Exact values are in the monthly detail table.">
 {[0,.25,.5,.75,1].map(t=>{const v=lo+t*span;return <g key={t}><line x1="58" x2="520" y1={y(v)} y2={y(v)} stroke="var(--chart-grid)"/><text x="52" y={y(v)+4} textAnchor="end" fontSize="10" fill="currentColor">{fmt(v)}</text></g>})}
 <line x1="58" x2="520" y1={y(0)} y2={y(0)} stroke="currentColor" strokeOpacity=".65" strokeDasharray="4 4"/>
 {ticks.map(m=><text key={m} x={x(m)} y="222" textAnchor="middle" fontSize="11" fill="currentColor">{m}</text>)}
 {scenarios.map((s,i)=><g key={s.name}><polyline points={s.projection.months.map(m=>x(m.month)+','+y(Number(m.closing_cash))).join(' ')} fill="none" stroke={colors[i%3]} strokeWidth="2.5" strokeDasharray={i===0?'5 3':i===2?'2 3':undefined} strokeLinejoin="round" strokeLinecap="round"/>{s.projection.months.map(m=><circle key={m.month} cx={x(m.month)} cy={y(Number(m.closing_cash))} fill={colors[i%3]} r={last>24?2:3}><title>{s.name} · Month {m.month}: {m.closing_cash}</title></circle>)}</g>)}
 </svg><div className="chart-legend">{scenarios.map((s,i)=><span key={s.name}><i style={{background:colors[i%3]}}/>{s.name}: {s.projection.closing_cash}</span>)}</div><small>Horizontal axis: month. Dashed horizontal reference: zero cash. Hover points for exact balances.</small></figure>;
}
