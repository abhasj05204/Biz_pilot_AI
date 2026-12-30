import {useId} from 'react';
type Series={name:string;values:string[]};
const colors=['var(--chart-1)','var(--chart-2)','var(--chart-3)'];

// Display only server-returned values. Axes and SVG coordinates are display transforms;
// exact decimal strings remain unchanged in the legend, tooltips and data tables.
export default function ProjectionChart({title,unit,labels,series}:{title:string;unit:string;labels:string[];series:Series[]}){
 const id=useId();const values=series.flatMap(s=>s.values.map(Number));
 if(!labels.length||!series.length||!values.length||values.some(v=>!Number.isFinite(v))||series.some(s=>s.values.length!==labels.length))return null;
 const lo=Math.min(0,...values),hi=Math.max(0,...values),span=hi-lo||1;
 const y=(v:number)=>190-(v-lo)/span*152,x=(i:number)=>68+i*440/Math.max(1,labels.length-1);
 const format=(n:number)=>n.toLocaleString('en-IN',{notation:'compact',maximumFractionDigits:1});
 const ticks=Array.from(new Set(Array.from({length:6},(_,i)=>Math.round(i*(labels.length-1)/5))));
 return <figure className="comparison-chart projection-chart"><figcaption id={id}>{title} ({unit})</figcaption>
 <svg viewBox="0 0 550 235" role="img" aria-labelledby={id}>
 {[0,.25,.5,.75,1].map(t=>{const v=lo+t*span;return <g key={t}><line x1="68" x2="508" y1={y(v)} y2={y(v)} stroke="var(--chart-grid)"/><text x="62" y={y(v)+4} textAnchor="end" fill="currentColor" fontSize="10">{format(v)}</text></g>})}
 <line x1="68" x2="508" y1={y(0)} y2={y(0)} stroke="currentColor" strokeOpacity=".7" strokeDasharray="4 5"/>
 {ticks.map(i=><text key={i} x={x(i)} y="213" textAnchor="middle" fill="currentColor" fontSize="10">{labels[i]}</text>)}
 {series.map((s,j)=><g key={s.name}><polyline points={s.values.map((v,i)=>x(i)+','+y(Number(v))).join(' ')} stroke={colors[j%3]} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" fill="none" strokeDasharray={j===1?'5 3':j===2?'2 3':undefined}/>{s.values.map((v,i)=><circle key={i} fill={colors[j%3]} cx={x(i)} cy={y(Number(v))} r={labels.length>24?2:3}><title>{s.name} · Month {labels[i]}: {unit} {v}</title></circle>)}</g>)}
 </svg><div className="chart-legend">{series.map((s,i)=><span key={s.name}><i style={{background:colors[i%3]}}/>{s.name}</span>)}</div><small>Month · zero reference shown as dashed line. Exact values are in the monthly projection table.</small></figure>;
}
