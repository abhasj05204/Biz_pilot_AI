import {useEffect,useState} from 'react';
import {apiFetch,post} from './api';
import BrandedLoader from './BrandedLoader';
import GlassIcon, {type GlassTone} from './GlassIcon';
import {FileText,FileChartColumn,ChartNoAxesCombined,Globe2,Target,BriefcaseBusiness,ShieldAlert} from 'lucide-react';
import './reportStudio.css';

const TYPES=[['comprehensive','Comprehensive business plan'],['executive','Executive business summary'],['financial','Financial feasibility report'],['market','Market research report'],['strategy','Business strategy and growth report'],['investor','Investor-oriented business brief'],['risk','Scenario and risk assessment report']] as const;
const reportIcons=[FileText,FileChartColumn,ChartNoAxesCombined,Globe2,Target,BriefcaseBusiness,ShieldAlert] as const;
const reportTones:GlassTone[]=['cobalt','glacier','mint','cobalt','violet','amber','amber'];
const chartColors=['var(--chart-1)','var(--chart-2)','var(--chart-3)'];
const SECTIONS=[['business','Business overview'],['customers','Customer intelligence'],['models','Business models and pricing'],['market','Market research'],['finance','Financial feasibility'],['projections','Financial projections'],['scenarios','Scenarios and sensitivity'],['strategy','Strategy frameworks'],['risk','Risk assessment'],['roadmap','Execution roadmap']] as const;
type Summary={id:string;title:string;geography:string;currency:string;created_at:string};
type Chart={title:string;unit:string;kind:'line'|'bar';labels:string[];series:Record<string,string[]>};
type Block={title:string;paragraphs:string[];headers:string[];rows:string[][];chart:Chart|null;url:string|null};
type Document={report_id:string;schema_version:string;renderer_version:string;title:string;business_name:string;geography:string;currency:string;snapshot_id:string;snapshot_date:string;generated_date:string;sections:{key:string;title:string;blocks:Block[]}[]};
function safeUrl(value:string|null){if(!value)return null;try{const url=new URL(value);return ['http:','https:'].includes(url.protocol)&&!url.username&&!url.password?url.href:null;}catch{return null;}}
function Plot({chart}:{chart:Chart}){
 const entries=Object.entries(chart.series),all=entries.flatMap(([,a])=>a.map(Number));
 if(!all.length||all.some(v=>!Number.isFinite(v)))return <p>Chart unavailable; exact figures below.</p>;
 const lo=Math.min(0,...all),hi=Math.max(0,...all),span=hi===lo?1:hi-lo;
 const y=(v:number)=>140-100*(v-lo)/span,x=(i:number)=>65+i*330/Math.max(chart.labels.length-1,1);
 return <figure className="f09-chart"><figcaption>{chart.title} ({chart.unit})</figcaption>
 <svg viewBox="0 0 420 175" role="img" aria-label={chart.title+' in '+chart.unit}>
 {[0,1,2,3,4].map(i=>{const v=lo+span*i/4;return <g key={i}><line x1="65" x2="395" y1={y(v)} y2={y(v)} stroke="var(--chart-grid)"/><text x="59" y={y(v)+3} textAnchor="end" fill="currentColor" fontSize="8">{v.toLocaleString('en',{notation:'compact',maximumFractionDigits:2})}</text></g>})}
 <line x1="65" x2="395" y1={y(0)} y2={y(0)} stroke="currentColor"/>
 {entries.map(([name,values],j)=><g key={name} stroke={chartColors[j%3]} fill={chartColors[j%3]}>{chart.kind==='line'?<polyline fill="none" strokeWidth="2" points={values.map((v,i)=>x(i)+','+y(Number(v))).join(' ')}/>:null}{values.map((v,i)=>chart.kind==='line'?<circle key={i} cx={x(i)} cy={y(Number(v))} r="3"><title>{name} · {chart.labels[i]}: {v} {chart.unit}</title></circle>:<rect key={i} x={65+(i+.5)*330/chart.labels.length-8+j*9-entries.length*4.5} y={Math.min(y(0),y(Number(v)))} width="9" height={Math.abs(y(Number(v))-y(0))} rx="2"><title>{name} · {chart.labels[i]}: {v} {chart.unit}</title></rect>)}</g>)}
 {chart.labels.map((l,i)=>chart.kind==='bar'||chart.labels.length<=6||i===0||i===chart.labels.length-1||(i+1)%6===0?<text key={i} x={chart.kind==='bar'?65+(i+.5)*330/chart.labels.length:x(i)} y="157" textAnchor="middle" fontSize="8" fill="currentColor">{l.slice(0,12)}</text>:null)}
 </svg><div className="f09-legend">{entries.map(([n],i)=><span key={n}><i style={{background:chartColors[i%3]}}/>{n}</span>)}</div>
 <details><summary>Exact chart data</summary><div className="table-wrap"><table><thead><tr><th scope="col">Period / case</th>{entries.map(([n])=><th scope="col" key={n}>{n} ({chart.unit})</th>)}</tr></thead><tbody>{chart.labels.map((l,i)=><tr key={i}><td>{l}</td>{entries.map(([n,a])=><td key={n}>{a[i]}</td>)}</tr>)}</tbody></table></div></details></figure>;
}
export default function ReportStudio({snapshotId}:{snapshotId?:string}){
 const [rows,setRows]=useState<Summary[]>([]),[selected,setSelected]=useState(snapshotId||''),[offset,setOffset]=useState(0),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[loaded,setLoaded]=useState(false);
 const [type,setType]=useState<string>('comprehensive'),[title,setTitle]=useState(''),[custom,setCustom]=useState(false),[sections,setSections]=useState<string[]>(SECTIONS.map(([k])=>k)),[charts,setCharts]=useState(true),[detailed,setDetailed]=useState(true),[preview,setPreview]=useState<{key:string;document:Document}|null>(null);
 const options={report_type:type,title:title.trim()||null,sections:custom?sections:null,charts,detailed_tables:detailed};
 const key=JSON.stringify([selected,options]),doc=preview?.key===key?preview.document:null;
 async function run(action:()=>Promise<void>){setBusy(true);setError('');setNotice('');try{await action();}catch(e){setError(e instanceof Error?e.message:'Report request failed.');}finally{setBusy(false);}}
 async function load(next=0){await run(async()=>{const r=await apiFetch('/api/v1/saved-plans?limit=20&offset='+next);if(!r.ok)throw Error('Could not load snapshots (HTTP '+r.status+').');setRows(await r.json());setOffset(next);setLoaded(true);});}
 useEffect(()=>{if(!snapshotId)void load();},[snapshotId]);
 async function generate(){if(!selected)return;await run(async()=>{const d=await post<Document>('saved-plans/'+encodeURIComponent(selected)+'/report',options);setPreview({key,document:d});});}
 async function download(){if(!doc)return;await run(async()=>{const r=await apiFetch('/api/v1/saved-plans/'+encodeURIComponent(selected)+'/report/pdf',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(options)});if(!r.ok)throw Error('PDF generation failed (HTTP '+r.status+').');if(r.headers.get('X-BizPilot-Report-Id')!==doc.report_id||r.headers.get('content-type')!=='application/pdf')throw Error('Report changed; preview again.');const url=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=url;a.download='bizpilot-plan.pdf';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);setNotice('Report downloaded.');});}
 return <section className="f09-studio"><h2>Professional business reports</h2><p>Choose an immutable saved plan, then customize and preview the report before exporting.</p>
 {!snapshotId&&<><button type="button" disabled={busy} onClick={()=>load(0)}>Refresh report snapshots</button>{loaded&&!rows.length&&<p>No saved plans on this page. Save a confirmed project plan first.</p>}
 <label>Saved report snapshot<select value={rows.some(r=>r.id===selected)?selected:''} disabled={busy} onChange={e=>setSelected(e.target.value)}><option value="">Select a saved plan</option>{rows.map(r=><option key={r.id} value={r.id}>{r.title} · {r.geography} · {new Date(r.created_at).toLocaleDateString()}</option>)}</select></label>
 {loaded&&<div className="row"><button type="button" disabled={busy||offset===0} onClick={()=>{setSelected('');void load(Math.max(0,offset-20));}}>Previous snapshots</button><button type="button" disabled={busy||rows.length<20} onClick={()=>{setSelected('');void load(offset+20);}}>Next snapshots</button></div>}</>}
 <form onSubmit={e=>{e.preventDefault();void generate();}}><fieldset disabled={busy}><div className="f10-report-options" role="group" aria-label="Report templates">{TYPES.map(([k,n],i)=><button type="button" key={k} className="f10-report-option" data-glass-pop aria-label={"Select "+n} aria-pressed={type===k} onClick={()=>{setType(k);setCustom(false);}}><GlassIcon icon={reportIcons[i]} tone={reportTones[i]}/><span>{n}</span></button>)}</div><label>Report type<select value={type} onChange={e=>{setType(e.target.value);setCustom(false);}}>{TYPES.map(([k,n])=><option key={k} value={k}>{n}</option>)}</select></label>
 <label>Custom report title<input maxLength={200} placeholder="Optional" value={title} onChange={e=>setTitle(e.target.value)}/></label>
 <label className="check"><input type="checkbox" checked={charts} onChange={e=>setCharts(e.target.checked)}/>Include charts</label>
 <label className="check"><input type="checkbox" checked={detailed} onChange={e=>setDetailed(e.target.checked)}/>Include monthly financial tables</label>
 <label className="check"><input type="checkbox" checked={custom} onChange={e=>setCustom(e.target.checked)}/>Customize sections</label>
 {custom&&<div className="f09-section-options">{SECTIONS.map(([k,n])=><label key={k} className="check"><input type="checkbox" checked={sections.includes(k)} onChange={e=>setSections(e.target.checked?[...sections,k]:sections.filter(v=>v!==k))}/>{n}</label>)}</div>}
 <p className="note">Executive summary, sources and methodology always remain included.</p>
 <button type="submit" disabled={!selected||busy}>Preview report</button></fieldset></form>
 {busy&&<BrandedLoader kind="metal" label="Preparing report" compact/>}{error&&<p role="alert" className="error">{error}</p>}{notice&&<p role="status">{notice}</p>}
 {doc&&<article className="report-document f09-preview" aria-label="Canonical report preview">
 <header><p className="eyebrow">BIZPILOT AI / PRIVATE WORKING DOCUMENT</p><h3>{doc.title}</h3><h4>{doc.business_name}</h4><p>{doc.geography} · {doc.currency} · {doc.generated_date}</p><small>Report {doc.report_id} · version {doc.schema_version} · snapshot {doc.snapshot_id}</small></header>
 <button type="button" disabled={busy} onClick={()=>void download()}>Download report PDF</button>
 <nav aria-label="Report contents">{doc.sections.map(s=><a key={s.key} href={'#f09-'+doc.report_id+'-'+s.key}>{s.title}</a>)}</nav>
 {doc.sections.map(s=><div className="f09-report-section" key={s.key} id={'f09-'+doc.report_id+'-'+s.key}><h3>{s.title}</h3>{s.blocks.map((b,i)=><div key={i} className="f09-block">{b.title&&<h4>{b.title}</h4>}{b.paragraphs.map((p,j)=><p key={j}>{p}</p>)}{safeUrl(b.url)&&<a href={safeUrl(b.url)!} target="_blank" rel="noopener noreferrer">{b.url}</a>}{b.rows.length>0&&<div className="table-wrap"><table aria-label={b.title||s.title}><thead><tr>{b.headers.map((h,j)=><th scope="col" key={j}>{h}</th>)}</tr></thead><tbody>{b.rows.map((r,j)=><tr key={j}>{r.map((v,k)=><td key={k}>{v}</td>)}</tr>)}</tbody></table></div>}{b.chart&&<Plot chart={b.chart}/>}</div>)}</div>)}</article>}
 </section>;
}
