import {apiFetch,post,type StrategyRequest} from './api';
import {emptyProfile,type Profile} from './StrategyDecisions';

export type ProjectRow={id:string;title:string;version:number;created_at?:string};
export type ProjectSetup={title:string;request:{idea:string;geography:string;constraints:string};currency:string;profile:Profile;strategy:StrategyRequest|null};
export type ProjectDetails=ProjectRow&{state:{project:ProjectSetup;turns:unknown[];saved_plan_ids:string[]}};
export const newProjectSetup=():ProjectSetup=>({title:'',request:{idea:'',geography:'India',constraints:''},currency:'INR',profile:{...emptyProfile},strategy:null});
export async function projectRequest<T>(path:string,init:RequestInit={}):Promise<T>{
 const r=await apiFetch('/api/v1/conversations'+path,init);
 if(!r.ok){const b=await r.json().catch(()=>null);throw Error(typeof b?.detail==='string'?b.detail:'Project request failed (HTTP '+r.status+').');}
 return r.status===204?undefined as T:await r.json() as T;
}
export function listProjects(offset=0){return projectRequest<ProjectRow[]>('?limit=50&offset='+offset);}
export function getProject<T extends ProjectDetails=ProjectDetails>(id:string){return projectRequest<T>('/'+encodeURIComponent(id));}
export function saveProject<T extends ProjectDetails=ProjectDetails>(draft:ProjectSetup,existing:ProjectRow|null){
 return existing?projectRequest<T>('/'+encodeURIComponent(existing.id),{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({version:existing.version,project:draft})}):post<T>('conversations',draft);
}
export function deleteProject(project:ProjectRow){return projectRequest<void>('/'+encodeURIComponent(project.id)+'?version='+project.version,{method:'DELETE'});}
