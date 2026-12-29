import type { Grounded } from './api';

export type Profile = {
  stage: string; buyer: string; industry: string; capacity: string; channel: string; question: string;
  use_plan_financials: boolean; pilot_budget?: string | null; budget_currency?: string | null;
};
export const emptyProfile: Profile = {
  stage: 'unspecified', buyer: '', industry: '', capacity: '', channel: 'unspecified', question: '', use_plan_financials: false,
};
export type Decisions = {
  decision: 'stabilize' | 'validate' | 'controlled_pilot'; questions: string[]; assumptions: string[];
  financial_metrics: Record<string, string | number | null>; currency: string | null;
  competitor_status: string; evidence_status: string; guidance: Grounded['evidence'];
  sections: {title: string; rows: {topic: string; action: string; decision: string; likelihood?:string|null; impact?:string|null; indicator?:string|null; contingency?:string|null; priority?:string|null; dependency?:string|null; kpi?:string|null}[]}[];
};

export function ProfileFields({profile, change, currency}: {profile: Profile; change:(p:Profile)=>void; currency:string}) {
  return <fieldset><legend>Strategy context</legend><div className="fields">
    <label>Business stage<select value={profile.stage} onChange={e=>change({...profile,stage:e.target.value})}>
      {['unspecified','idea','early','growing','established'].map(x=><option key={x}>{x}</option>)}</select></label>
    <label>Distribution model<select value={profile.channel} onChange={e=>change({...profile,channel:e.target.value})}>
      {['unspecified','B2B','B2C','D2C','B2B2C'].map(x=><option key={x}>{x}</option>)}</select></label>
    {([['buyer','Paying customer'],['industry','Industry'],['capacity','Available team and weekly capacity'],['question','Strategy question (English or Hinglish)']] as const).map(([key,label])=>
      <label key={key}>{label}<input maxLength={key==='question'?1500:200} value={profile[key]} onChange={e=>change({...profile,[key]:e.target.value})}/></label>)}
    {['INR','USD','GBP','EUR'].includes(currency)&&<label>Pilot budget ({currency})<input type="number" min="0" step=".01" value={profile.pilot_budget??''}
      onChange={e=>change({...profile,pilot_budget:e.target.value||null,budget_currency:e.target.value?currency:null})}/></label>}
    <label><input type="checkbox" checked={profile.use_plan_financials} onChange={e=>change({...profile,use_plan_financials:e.target.checked})}/>
      I confirm the planner inputs for strategy decisions</label></div></fieldset>;
}

export default function StrategyDecisions({data}:{data?:Decisions|null}) {
  if(!data)return <p>This snapshot has no strategy decision brief.</p>;
  const labels={stabilize:'Stabilize cash and contribution',validate:'Validate the offer',controlled_pilot:'Run a controlled pilot'};
  return <article aria-label="Strategy decisions"><h2>{labels[data.decision]}</h2>
    {data.questions.length>0&&<section><h3>Inputs to confirm</h3><ul>{data.questions.map(q=><li key={q}>{q}</li>)}</ul></section>}
    <details><summary>Assumptions</summary><ul>{data.assumptions.map(a=><li key={a}>{a}</li>)}</ul></details>
    {Object.keys(data.financial_metrics).length>0&&<details><summary>Financial checks ({data.currency})</summary><dl>
      {Object.entries(data.financial_metrics).filter(([,v])=>v!==null).map(([k,v])=><div key={k}><dt>{k.replaceAll('_',' ')}</dt><dd>{v}</dd></div>)}</dl></details>}
    {data.sections.map(block=><details key={block.title}><summary>{block.title}</summary>
      {block.title==='Competitive positioning'&&<p>Verified competitor records are unavailable. Use these research questions to fill the comparison.</p>}
      <div style={{overflowX:"auto"}}><table><thead><tr><th>Decision area</th><th>Action</th><th>How to decide</th></tr></thead><tbody>
        {block.rows.map(r=><tr key={r.topic}><th scope="row">{r.topic}</th><td>{r.action}{r.likelihood&&<p>Likelihood: {r.likelihood} · Impact: {r.impact}</p>}{r.priority&&<p>Priority: {r.priority} · Depends on: {r.dependency}</p>}</td><td>{r.decision}{r.indicator&&<p>Monitor: {r.indicator}</p>}{r.contingency&&<p>Contingency: {r.contingency}</p>}{r.kpi&&<p>Measure: {r.kpi}</p>}</td></tr>)}</tbody></table></div></details>)}
    <details><summary>Research sources</summary>{data.guidance.length?data.guidance.map(s=><p key={s.evidence_id}>
      <a href={s.url} rel="noreferrer" target="_blank">{s.title}</a> · Methodology · {s.source_id}</p>):<p>Guidance evidence is unavailable for this brief.</p>}</details>
  </article>;
}
