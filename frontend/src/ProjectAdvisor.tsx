import { useEffect, useState, useRef, type FormEvent } from 'react';
import {Sparkles,FolderOpen,Plus,Copy,Check,Send,MessageCircle} from 'lucide-react';
import GlassIcon from './GlassIcon';
import { apiFetch, post, downloadSaved, type Grounded, type StrategyRequest, type Plan } from './api';
import MarketFacts, { type HistoricalFact } from './MarketFacts';
import StrategyDecisions, { emptyProfile, ProfileFields, type Profile, type Decisions } from './StrategyDecisions';
import BrandedLoader from './BrandedLoader';
import ReportStudio from './ReportStudio';
import AdvancedFinance, { type AdvancedSelection } from './AdvancedFinance';

type Metrics = Record<string,string|number|null>;
type Assumptions = {confirmed:Record<string,string>;pending:Record<string,string>;issues:Record<string,string>};
type Setup = {title:string;request:{idea:string;geography:string;constraints:string};currency:string;profile:Profile;strategy:StrategyRequest|null};
type Task={intent:string;status:string;message:string;inputs:Record<string,string>;missing:string[];issues:Record<string,string>;result:Metrics|null;recommendation?:string;origin?:string;evidence?:{evidence:Grounded['evidence'];facts:HistoricalFact[]}};
type AdvancedResult={currency:string;base:{metrics:Metrics;break_even_units:number|null;risks:{code:string;message:string;mitigation:string}[];projection:{months:{month:number;revenue:string;operating_cash_flow:string;closing_cash:string}[]}};scenarios:{name:string;metrics:Metrics;break_even_units:number|null}[];sensitivity:{name:string;field:string;closing_cash_delta:string;operating_profit_delta:string}[];limitations:string[]};
type MarketResult={currency:string;results:{name:string;geography:string;estimates:Metrics;evidence:HistoricalFact|null}[];limitations:string[]};
type Answer={tasks:Task[];finance:AdvancedResult|null;market:MarketResult|null;decision:Decisions|null;note:string;current_finance:Metrics|null;current_market:Metrics|null};
type Turn={action:string;query:string;answer:Answer;changes:Record<string,Record<string,string>>};
type Row={id:string;title:string;version:number};
type Project=Row&{state:{project:Setup;financial:Assumptions;market_size:Assumptions;advanced_finance:unknown;turns:Turn[];saved_plan_ids:string[]}};
const setup=():Setup=>({title:'',request:{idea:'',geography:'India',constraints:''},currency:'INR',profile:{...emptyProfile},strategy:null});
const names:Record<string,string>={revenue:'Monthly revenue',profit:'Monthly operating profit',break_even_units:'Break-even units',operating_margin_pct:'Operating margin (%)',runway_months:'Runway (months)',price:'Price per unit',units:'Monthly paid units',variable_cost:'Variable cost per unit',fixed_cost:'Monthly fixed expenses',cash:'Available cash'};
const label=(k:string)=>names[k]??k.replaceAll('_',' ');
function Table({values,title}:{values:Metrics;title:string}){return <div className="guard-table"><table aria-label={title}><caption>{title}</caption><tbody>{Object.entries(values).map(([k,v])=><tr key={k}><th scope="row">{label(k)}</th><td>{v===null?'Unknown / not applicable':v}</td></tr>)}</tbody></table></div>;}
function ResponseCard({answer}:{answer:Answer}){
 const response=useRef<HTMLDivElement>(null);const [copyStatus,setCopyStatus]=useState('');
 async function copy(){try{if(!response.current||!navigator.clipboard)throw Error('Clipboard unavailable');await navigator.clipboard.writeText(response.current.innerText);setCopyStatus('Copied');}catch{setCopyStatus('Copy unavailable — select the response text manually.');}}
 return <><div className="advisor-message"><GlassIcon icon={Sparkles} tone="glacier" small/><strong>BizPilot response</strong><button className="copy-response" type="button" onClick={()=>void copy()} aria-label="Copy response">{copyStatus==='Copied'?<Check/>:<Copy/>}{copyStatus==='Copied'?'Copied':'Copy'}</button></div>{copyStatus&&<small role="status">{copyStatus}</small>}<div className="advisor-answer" ref={response}>{answer.tasks.map((t,i)=><section key={i}>
 <h4>{label(t.intent)} · {label(t.status)}</h4><p>{t.message}</p>
 {t.recommendation&&<p>{t.recommendation} <small>({t.origin})</small></p>}
 {t.missing.length>0&&<p className="advisor-missing">Missing inputs: {t.missing.map(label).join(', ')}</p>}
 {Object.entries(t.issues).map(([key,v])=><p key={key} className="error">{label(key)}: {v}</p>)}
 {!!Object.keys(t.inputs).length&&<Table values={t.inputs} title="Assumptions submitted"/>}
 {t.result&&<Table values={t.result} title="Calculated results"/>}
 {t.evidence?.facts&&<MarketFacts facts={t.evidence.facts}/>}
 {t.evidence?.evidence.map(e=><blockquote key={e.evidence_id}><p>{e.excerpt}</p><a href={e.url} target="_blank" rel="noreferrer">{e.title}</a> · {e.evidence_id}<p><small>{e.scope||'General methodology only'}</small></p></blockquote>)}
 </section>)}
 {answer.finance&&<details open><summary>Advanced finance ({answer.finance.currency})</summary><Table title="Confirmed financial metrics" values={{...answer.finance.base.metrics,break_even_units:answer.finance.base.break_even_units}}/>
 {answer.finance.base.risks.map(r=><p key={r.code}>{r.message} {r.mitigation}</p>)}
 <details><summary>Monthly projection</summary><div className="guard-table"><table><thead><tr><th>Month</th><th>Revenue</th><th>Operating cash flow</th><th>Closing cash</th></tr></thead><tbody>{answer.finance.base.projection.months.map(m=><tr key={m.month}><td>{m.month}</td><td>{m.revenue}</td><td>{m.operating_cash_flow}</td><td>{m.closing_cash}</td></tr>)}</tbody></table></div></details>
 {answer.finance.scenarios.map(c=><details key={c.name}><summary>{c.name}</summary><Table values={{...c.metrics,break_even_units:c.break_even_units}} title="Scenario metrics"/></details>)}
 {answer.finance.sensitivity.map(c=><p key={c.name}>{c.name}: {label(c.field)} · Closing cash change {c.closing_cash_delta} · profit change {c.operating_profit_delta}</p>)}
 {answer.finance.limitations.map(x=><p key={x}><small>{x}</small></p>)}</details>}
 {answer.market&&<details open><summary>Advanced market sizing ({answer.market.currency})</summary>{answer.market.results.map((m,i)=><div key={i}><Table title={m.name+' · '+m.geography} values={m.estimates}/>{m.evidence&&<MarketFacts facts={[m.evidence]}/>}</div>)}{answer.market.limitations.map(x=><p key={x}>{x}</p>)}</details>}
 {answer.decision&&<details open><summary>Strategy recommendations</summary><StrategyDecisions data={answer.decision}/></details>}
 {answer.note&&<p>{answer.note}</p>}
 </div></>;
}
async function request<T>(path:string,init:RequestInit={}):Promise<T>{
 const r=await apiFetch('/api/v1/conversations'+path,init);
 if(!r.ok){const b=await r.json().catch(()=>null);throw Error(typeof b?.detail==='string'?b.detail:'Project request failed (HTTP '+r.status+').');}
 return r.status===204?undefined as T:await r.json() as T;
}
export default function ProjectAdvisor({initialProjectId}:{initialProjectId?:string}={}){
 const [rows,setRows]=useState<Row[]>([]),[project,setProject]=useState<Project|null>(null),[draft,setDraft]=useState<Setup>(setup),[editor,setEditor]=useState(false),[query,setQuery]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState(''),[useAI,setUseAI]=useState(false),[advanced,setAdvanced]=useState(false),[finance,setFinance]=useState<AdvancedSelection|null>(null),[market,setMarket]=useState<Record<string,unknown>|null>(null),[opened,setOpened]=useState<{id:string;plan:Plan}|null>(null),[deleteCheck,setDeleteCheck]=useState(false),[offset,setOffset]=useState(0);
 const run=async(fn:()=>Promise<void>)=>{setBusy(true);setError('');try{await fn();}catch(e){setError(e instanceof Error?e.message:'Request failed.');}finally{setBusy(false);}};
 async function refresh(skip=0){setRows(await request<Row[]>('?limit=50&offset='+skip));setOffset(skip);}
 function accept(p:Project){setProject(p);setDraft(p.state.project);}
 function choose(p:Project){accept(p);setEditor(false);setQuery('');setAdvanced(false);setFinance(null);setMarket(null);setOpened(null);setDeleteCheck(false);}
 useEffect(()=>{void run(async()=>{await refresh();if(initialProjectId)choose(await request<Project>('/'+encodeURIComponent(initialProjectId)));});},[initialProjectId]);
 async function open(id:string){await run(async()=>choose(await request<Project>('/'+id)));}
 async function saveSetup(e:FormEvent){e.preventDefault();await run(async()=>{
  const p=project?await request<Project>('/'+project.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({version:project.version,project:draft})}):await post<Project>('conversations',draft);
  choose(p);await refresh();
 });}
 async function send(action:string,extra:Record<string,unknown>={}){if(!project)return;await run(async()=>{
  const p=await post<Project>('conversations/'+project.id+'/turns',{version:project.version,action,...extra});
  accept(p);if(action==='ask')setQuery('');setAdvanced(false);setFinance(null);setMarket(null);setOpened(null);
 });}
 const update=(key:keyof Setup['request'],value:string)=>setDraft(d=>({...d,request:{...d.request,[key]:value}}));
 const flags=draft.strategy;
 const pending=project&&[project.state.financial,project.state.market_size].some(a=>Object.keys(a.pending).length||Object.keys(a.issues).length);
 const last=project?.state.turns.at(-1);
 return <div className="project-advisor"><header><h1>Project advisor</h1><p>Ask business questions, retain confirmed assumptions and resume a project. Your previous answers are snapshots, not current forecasts.</p></header>
 <div className="advisor-layout">
 <div className="advisor-project-list report"><h2>Business projects</h2><button type="button" className="project-new" disabled={busy} onClick={()=>{setProject(null);setDraft(setup());setEditor(true);setQuery('');setOpened(null);setAdvanced(false);}}><Plus/>New project</button>
 {rows.length===0&&<p>No projects yet.</p>}{rows.map(r=><button type="button" key={r.id} aria-pressed={r.id===project?.id} disabled={busy} onClick={()=>void open(r.id)}>{r.title}</button>)}
 <div><button type="button" disabled={busy||offset===0} onClick={()=>void run(()=>refresh(Math.max(0,offset-50)))}>Previous</button> <button type="button" disabled={busy||rows.length<50} onClick={()=>void run(()=>refresh(offset+50))}>Next</button></div>
 <button type="button" disabled={busy} onClick={()=>void run(async()=>{await refresh(offset);if(project)choose(await request<Project>('/'+project.id));})}>Reload projects</button></div>
 <div className="advisor-main">{error&&<p role="alert" className="error">{error}</p>}{busy&&<BrandedLoader kind="glass" label="Updating your project" compact/>}
 {editor&&<section className="report"><h2>{project?'Edit business context':'Create business project'}</h2><form onSubmit={saveSetup}><fieldset disabled={busy}>
 <label>Project title<input required maxLength={200} value={draft.title} onChange={e=>setDraft({...draft,title:e.target.value})}/></label>
 <label>Business description<textarea required minLength={10} maxLength={10000} value={draft.request.idea} onChange={e=>update('idea',e.target.value)}/></label>
 <label>Geography<input required maxLength={200} value={draft.request.geography} onChange={e=>update('geography',e.target.value)}/></label>
 <label>Objectives, resources and constraints<textarea maxLength={3000} value={draft.request.constraints} onChange={e=>update('constraints',e.target.value)}/></label>
 <label>Project currency<select disabled={!!project} value={draft.currency} onChange={e=>setDraft({...draft,currency:e.target.value,profile:{...draft.profile,budget_currency:draft.profile.pilot_budget?e.target.value:null}})}>{['INR','USD','EUR','GBP'].map(c=><option key={c}>{c}</option>)}</select></label>
 <ProfileFields profile={draft.profile} change={profile=>setDraft({...draft,profile})} currency={draft.currency}/>
 <label><input type="checkbox" checked={!!flags} onChange={e=>setDraft({...draft,strategy:e.target.checked?{delivery:'physical',recurring_need:false,has_inventory:false,serves_businesses:false,low_capital:false}:null})}/>Provide business model assumptions (review each field)</label>
 {flags&&<><label>Delivery<select value={flags.delivery} onChange={e=>setDraft({...draft,strategy:{...flags,delivery:e.target.value}})}>{['physical','digital','hybrid'].map(d=><option key={d}>{d}</option>)}</select></label>{(['recurring_need','has_inventory','serves_businesses','low_capital'] as const).map(k=><label key={k}><input type="checkbox" checked={flags[k]} onChange={e=>setDraft({...draft,strategy:{...flags,[k]:e.target.checked}})}/>{label(k)}</label>)}</>}
 <button type="submit" className="primary">{project?'Update project':'Create project'}</button><button type="button" onClick={()=>setEditor(false)}>Cancel</button></fieldset></form></section>}
 {!editor&&!project&&<section className="report advisor-empty"><GlassIcon icon={MessageCircle} tone="glacier"/><div><h2>Start with your business</h2><p>Create a project or reopen an existing conversation.</p></div></section>}
 {!editor&&project&&<>
 <section className="report"><div className="advisor-context"><GlassIcon icon={FolderOpen}/><div><h2>{project.title}</h2><p>{project.state.project.request.idea} · {project.state.project.request.geography} · {project.state.project.currency}</p></div></div><button type="button" disabled={busy} onClick={()=>setEditor(true)}>Edit context</button>
 <label><input type="checkbox" checked={deleteCheck} onChange={e=>setDeleteCheck(e.target.checked)}/>Confirm project deletion (saved plan snapshots remain in Saved plans)</label><button type="button" disabled={busy||!deleteCheck} onClick={()=>void run(async()=>{await request('/'+project.id+'?version='+project.version,{method:'DELETE'});setProject(null);setOpened(null);setDeleteCheck(false);await refresh();})}>Delete project</button></section>
 <section className="report"><h3>Project memory</h3>{(['financial','market_size'] as const).map(key=>{const a=project.state[key];return <details key={key} open={!!Object.keys(a.pending).length}><summary>{label(key)} assumptions</summary>{Object.keys(a.confirmed).length>0&&<Table title="Confirmed (previous values if revision pending)" values={a.confirmed}/>}
 {Object.keys(a.pending).length>0&&<Table title="Pending changes" values={a.pending}/>}
 {Object.entries(a.issues).map(([k,v])=><p key={k}>{label(k)}: {v}</p>)}{!Object.keys(a.confirmed).length&&!Object.keys(a.pending).length&&<p>No inputs confirmed.</p>}</details>})}
 {pending&&<><button type="button" disabled={busy||!!query.trim()} onClick={()=>void send('confirm')}>Confirm project assumptions</button><button type="button" disabled={busy} onClick={()=>void send('reject')}>Reject pending revisions</button></>}
 {last?.answer.current_finance&&<Table title="Current operating metrics" values={last.answer.current_finance}/>}
 {last?.answer.current_market&&<Table title="Current market estimates" values={last.answer.current_market}/>}</section>
 <section className="report"><h3>Conversation</h3>{project.state.turns.length===0&&<p>Ask your first business question. You can also supply explicit context, e.g. “buyer: office workers; stage: early”.</p>}
 <div className="advisor-timeline" aria-live="polite">{project.state.turns.map((t,i)=><details key={i} open={i===project.state.turns.length-1}><summary>{t.query||label(t.action)} {i!==project.state.turns.length-1?' · historical':''}</summary><ResponseCard answer={t.answer}/></details>)}</div>
 <div className="advisor-starters" aria-label="Suggested questions">{["Calculate my monthly operating profit","Plan a go-to-market strategy","What risks should I validate first?"].map(q=><button type="button" key={q} disabled={busy} onClick={()=>setQuery(q)}>{q}</button>)}</div><form className="advisor-composer" onSubmit={e=>{e.preventDefault();void send('ask',{query,use_ai:useAI});}}><label>Project question<textarea required maxLength={2000} rows={3} value={query} onChange={e=>setQuery(e.target.value)} placeholder="Calculate monthly profit, or ask for a go-to-market strategy."/></label>
 <label><input type="checkbox" checked={useAI} onChange={e=>setUseAI(e.target.checked)}/>Allow configured optional AI to choose guarded advice</label><button type="submit" className="primary" disabled={busy||!query.trim()}><Send/>Send project message</button></form></section>
 <section className="report"><h3>Advanced calculation inputs</h3><p>Use confirmed structured inputs for projections, CAC/LTV, scenarios, ROI and sizing. The form is a preview until you attach its confirmed result to the project using its currency.</p><button type="button" onClick={()=>setAdvanced(!advanced)}>{advanced?'Hide':'Open'} advanced project inputs</button>
 {advanced&&<><AdvancedFinance key={project.id} onFinance={setFinance} onMarket={setMarket}/><button type="button" disabled={busy||!finance} onClick={()=>void send('finance',{finance:finance?.request})}>Attach confirmed finance</button><button type="button" disabled={busy||!market} onClick={()=>void send('market',{market})}>Attach confirmed market sizing</button></>}</section>
 <section className="report"><h3>Saved project plans</h3><p>Save a complete confirmed advanced-finance plan and strategy profile. Revisions create new immutable snapshots.</p><button type="button" disabled={busy||!!pending||!project.state.project.strategy||!project.state.advanced_finance} onClick={()=>void run(async()=>{accept(await post<Project>('conversations/'+project.id+'/plans',{version:project.version}));setOpened(null);})}>Save current project plan</button>
 {project.state.saved_plan_ids.map((id,i)=><div key={id}><button type="button" disabled={busy} onClick={()=>void run(async()=>setOpened(await request<{id:string;plan:Plan}>('/'+project.id+'/plans/'+id)))}>Open snapshot {i+1}</button> <button type="button" disabled={busy} onClick={()=>void run(()=>downloadSaved(id))}>Download PDF {i+1}</button></div>)}
 {opened&&<article className="report-document"><h4>{opened.plan.title} · saved snapshot</h4><p>{opened.plan.grounded.analysis.summary}</p><p>Closing cash: {opened.plan.projection.closing_cash}</p><StrategyDecisions data={opened.plan.decision_brief}/><button type="button" onClick={()=>setOpened(null)}>Close snapshot</button><ReportStudio key={opened.id} snapshotId={opened.id}/></article>}</section>
 </>}</div></div></div>;
}
