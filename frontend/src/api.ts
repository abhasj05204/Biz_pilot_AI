import type {Profile, Decisions} from './StrategyDecisions';
let accessToken: string|null=null;
let expired: (()=>void)|null=null;
export function setSession(token:string|null,onExpired:(()=>void)|null=null){accessToken=token;expired=onExpired;}
export async function apiFetch(path:string,init:RequestInit={}){
 const headers=new Headers(init.headers);
 if(accessToken)headers.set('Authorization','Bearer '+accessToken);
 const sent=accessToken;
 const response=await fetch(path,{...init,headers,signal:init.signal??AbortSignal.timeout(90000)});
 if(response.status===401&&sent&&sent===accessToken){accessToken=null;expired?.();}
 return response;
}
export async function downloadSaved(id:string){
 const r=await apiFetch('/api/v1/saved-plans/'+encodeURIComponent(id)+'/pdf');
 if(!r.ok)throw Error('PDF export failed (HTTP '+r.status+')');
 const blob=await r.blob();
 if(blob.type!=='application/pdf')throw Error('Unexpected report format');
 const url=URL.createObjectURL(blob);
 const a=document.createElement('a');a.href=url;a.download='bizpilot-plan.pdf';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
export type Analysis = {
 summary: string; assumptions: string[];
 risks: {category:string; description:string; likelihood:string; impact:string; mitigation:string}[];
 audiences: {segment:string; needs:string[]; validation_method:string}[];
 monetization: {revenue_model:string; pricing_approach:string; assumptions:string[]}[];
 launch_steps: {action:string; channel:string; success_metric:string}[];
 validation_questions:string[];
};
export type Grounded = {analysis:Analysis; citations:string[]; evidence:{evidence_id:string; source_id:string; word_offset:number; title:string; url:string; excerpt:string; scope?:string}[]};
export type Candidate = {model:string; score:number; reasons:string[]};
export type Month = {month:number; units:number; revenue:string; variable_cost:string; fixed_cost:string; operating_cash_flow:string; closing_cash:string};
export type Scenario = {name:string; break_even_units:number|null; first_negative_cash_month:number|null; projection:{months:Month[]; total_revenue:string; total_operating_cash_flow:string; closing_cash:string}};
export async function post<T>(path:string, payload:unknown):Promise<T> {
 const response = await apiFetch('/api/v1/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(90000)});
 if (!response.ok) {
  const body = await response.json().catch(()=>null);
  throw new Error(typeof body?.detail === 'string' ? body.detail : response.status===422 ? 'Check input values and required fields.' : 'Request failed (HTTP '+response.status+').');
 }
 return await response.json() as T;
}

export type AnalysisRequest={idea:string;geography:string;constraints:string};
export type StrategyRequest={delivery:string;recurring_need:boolean;has_inventory:boolean;serves_businesses:boolean;low_capital:boolean};
export type FinanceRequest=Record<string,string|number>;
export type PlanRequest={profile?:Profile|null;title:string;currency:string;request:AnalysisRequest;grounded:Grounded;strategy:StrategyRequest;financials:FinanceRequest;horizon?:number;advanced_finance?:Record<string,unknown>;market_estimates?:Record<string,unknown>};
export type Plan={profile?:Profile|null;decision_brief?:Decisions|null;title:string;currency:string;grounded:Grounded;strategies:Candidate[];projection:Scenario['projection'];limitations:string[];advanced_finance_result?:{base:{metrics:Record<string,string|null>};scenarios:{name:string;projection:{closing_cash:string}}[]}|null;market_estimates_result?:{results:{name:string;estimates:Record<string,string>}[]}|null};
export async function downloadPlan(payload:PlanRequest){
 const r=await apiFetch('/api/v1/plans/pdf',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(90000)});
 if(!r.ok)throw Error('PDF export failed (HTTP '+r.status+')');
 const blob=await r.blob();
 if(blob.type!=='application/pdf')throw Error('Unexpected report format');
 const url=URL.createObjectURL(blob);
 const link=document.createElement('a');link.href=url;link.download='bizpilot-plan.pdf';document.body.appendChild(link);link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(url),30000);
}
