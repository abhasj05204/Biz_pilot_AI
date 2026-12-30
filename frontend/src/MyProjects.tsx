import {useEffect,useState,type FormEvent} from 'react';
import {ArrowRight,FolderOpen,Plus,Search,RefreshCw,MessageCircle,FileText,Pencil,Trash2} from 'lucide-react';
import GlassIcon from './GlassIcon';
import BrandedLoader from './BrandedLoader';
import ProjectSetupForm from './ProjectSetupForm';
import {type ProjectRow,type ProjectDetails,newProjectSetup,listProjects,getProject,saveProject,deleteProject} from './projectApi';
import './myProjects.css';

export default function MyProjects({openAdvisor}:{openAdvisor:(id:string)=>void}){
 const [rows,setRows]=useState<ProjectRow[]>([]),[offset,setOffset]=useState(0),[filter,setFilter]=useState('');
 const [selected,setSelected]=useState<ProjectDetails|null>(null),[draft,setDraft]=useState(newProjectSetup),[editing,setEditing]=useState(false);
 const [busy,setBusy]=useState(true),[loaded,setLoaded]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[confirmDelete,setConfirmDelete]=useState(false);
 const run=async(fn:()=>Promise<void>)=>{setBusy(true);setError('');setNotice('');try{await fn();}catch(e){setError(e instanceof Error?e.message:'Project request failed.');}finally{setBusy(false);}};
 async function refresh(skip=0){setRows(await listProjects(skip));setOffset(skip);setLoaded(true);}
 useEffect(()=>{void run(()=>refresh());},[]);
 function clearSelection(){setSelected(null);setEditing(false);setConfirmDelete(false);}
 async function select(id:string){await run(async()=>{const p=await getProject(id);setSelected(p);setDraft(p.state.project);setEditing(false);setConfirmDelete(false);});}
 function create(){clearSelection();setDraft(newProjectSetup());setEditing(true);setError('');setNotice('');}
 async function save(e:FormEvent){e.preventDefault();await run(async()=>{const p=await saveProject(draft,selected);setSelected(p);setDraft(p.state.project);setEditing(false);setConfirmDelete(false);setNotice(selected?'Project updated.':'Project created.');setFilter('');await refresh();});}
 async function remove(){if(!selected||!confirmDelete)return;await run(async()=>{await deleteProject(selected);clearSelection();setNotice('Project deleted. Saved plan snapshots remain in Saved plans.');await refresh();});}
 const visible=rows.filter(p=>p.title.toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase()));
 return <div className="my-projects"><header className="projects-heading"><div><h1>My projects</h1><p>Organize your businesses, update project context and continue your work in the advisor.</p></div><button type="button" className="primary projects-create" disabled={busy||editing} onClick={create}><Plus size={19}/> New project</button></header>
 <div className="projects-toolbar glass-panel"><label className="projects-search"><Search size={18} aria-hidden="true"/><input aria-label="Filter projects on this page" placeholder="Filter projects on this page" value={filter} onChange={e=>setFilter(e.target.value)}/></label><button type="button" disabled={busy||editing} onClick={()=>void run(async()=>{await refresh(offset);if(selected){setSelected(await getProject(selected.id));setConfirmDelete(false);}})}><RefreshCw size={16}/> Refresh</button></div>
 {error&&<p role="alert" className="error">{error}</p>}{notice&&<p role="status">{notice}</p>}{busy&&<BrandedLoader kind="glass" compact label="Updating your projects"/>}
 {editing&&<ProjectSetupForm draft={draft} editing={!!selected} busy={busy} change={setDraft} onSubmit={save} onCancel={()=>setEditing(false)}/>}
 {!editing&&selected&&<section className="report project-detail" aria-label="Project details"><div className="project-detail-heading"><GlassIcon icon={FolderOpen} tone="violet"/><div><h2>{selected.title}</h2><p>{selected.state.project.request.geography} · {selected.state.project.currency}</p></div><button type="button" onClick={clearSelection} disabled={busy}>Close details</button></div><p className="project-description">{selected.state.project.request.idea}</p>
 <div className="project-detail-metrics"><div><MessageCircle size={18}/><strong>{selected.state.turns.length}</strong><span>Conversation turns</span></div><div><FileText size={18}/><strong>{selected.state.saved_plan_ids.length}</strong><span>Saved snapshots</span></div></div>
 <div className="project-actions"><button type="button" className="primary" disabled={busy} onClick={()=>openAdvisor(selected.id)}>Open advisor <ArrowRight size={17}/></button><button type="button" disabled={busy} onClick={()=>{setDraft(selected.state.project);setEditing(true);}}><Pencil size={16}/> Edit context</button></div>
 <details className="project-delete"><summary>Delete project</summary><p>Deletes this project and its conversation. Saved plan snapshots remain in Saved plans.</p><label><input type="checkbox" checked={confirmDelete} onChange={e=>setConfirmDelete(e.target.checked)}/> Confirm project deletion</label><button type="button" disabled={busy||!confirmDelete} onClick={()=>void remove()}><Trash2 size={16}/> Delete project permanently</button></details></section>}
 {loaded&&rows.length===0&&!editing&&!busy&&<section className="glass-panel projects-empty"><GlassIcon icon={FolderOpen} tone="violet"/><h2>No projects yet</h2><p>Create a business project to keep its context, conversations and saved plans together.</p><button type="button" className="primary" onClick={create}><Plus size={18}/> Create your first project</button></section>}
 {loaded&&rows.length>0&&<section aria-label="Business projects"><div className="projects-list-heading"><h2>Business projects</h2><span>{visible.length} of {rows.length} on this page</span></div>{visible.length===0&&<p>No projects match this filter.</p>}<div className="projects-grid">{visible.map(row=><article className="glass-panel project-card" key={row.id}><GlassIcon icon={FolderOpen} tone="violet"/><h3>{row.title}</h3>{row.created_at&&<p className="project-card-date">Created {new Date(row.created_at).toLocaleDateString()}</p>}<div className="project-card-actions"><button type="button" disabled={busy||editing} aria-label={'Manage '+row.title} onClick={()=>void select(row.id)}>Manage</button><button type="button" className="primary" disabled={busy||editing} aria-label={'Continue '+row.title+' in advisor'} onClick={()=>openAdvisor(row.id)}>Continue <ArrowRight size={16}/></button></div></article>)}</div></section>}
 {loaded&&(offset>0||rows.length>=50)&&<div className="project-pagination"><button type="button" disabled={busy||editing||offset===0} onClick={()=>void run(()=>refresh(Math.max(0,offset-50)))}>Previous</button><button type="button" disabled={busy||editing||rows.length<50} onClick={()=>void run(()=>refresh(offset+50))}>Next</button></div>}
 </div>;
}
