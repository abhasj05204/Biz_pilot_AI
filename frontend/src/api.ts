export type Analysis = {
 summary: string; assumptions: string[];
 risks: {category:string; description:string; likelihood:string; impact:string; mitigation:string}[];
 audiences: {segment:string; needs:string[]; validation_method:string}[];
 monetization: {revenue_model:string; pricing_approach:string; assumptions:string[]}[];
 launch_steps: {action:string; channel:string; success_metric:string}[];
 validation_questions:string[];
};
export type Grounded = {analysis:Analysis; citations:string[]; evidence:{evidence_id:string; title:string; url:string; excerpt:string}[]};
export type Candidate = {model:string; score:number; reasons:string[]};
export type Month = {month:number; units:number; revenue:string; variable_cost:string; fixed_cost:string; operating_cash_flow:string; closing_cash:string};
export type Scenario = {name:string; break_even_units:number|null; first_negative_cash_month:number|null; projection:{months:Month[]; total_revenue:string; total_operating_cash_flow:string; closing_cash:string}};
export async function post<T>(path:string, payload:unknown):Promise<T> {
 const response = await fetch('/api/v1/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(90000)});
 if (!response.ok) {
  const body = await response.json().catch(()=>null);
  throw new Error(typeof body?.detail === 'string' ? body.detail : response.status===422 ? 'Check input values and required fields.' : 'Request failed (HTTP '+response.status+').');
 }
 return await response.json() as T;
}
