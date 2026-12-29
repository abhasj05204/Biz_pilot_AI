import {useState} from 'react';
import {post, type StrategyRequest, type AnalysisRequest} from './api';
import StrategyDecisions, {ProfileFields, type Decisions, type Profile} from './StrategyDecisions';

type Props = {strategy:StrategyRequest|null; finance:Record<string,unknown>|null; market:Record<string,unknown>|null;
  request:AnalysisRequest; setRequest:(v:AnalysisRequest)=>void; profile:Profile; setProfile:(p:Profile)=>void;
  openModels:()=>void; openFinance:()=>void};
export default function StrategyWorkbench(p:Props){
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[response,setResponse]=useState<{key:string;data:Decisions}|null>(null);
  const finance=p.profile.use_plan_financials?p.finance:null;
  const inputs={request:p.request,profile:p.profile,strategy:p.strategy,finance,market:p.market};
  const key=JSON.stringify(inputs);
  return <section><h2>Strategy brief</h2><form onSubmit={async e=>{
    e.preventDefault();setBusy(true);setError('');setResponse(null);
    try{setResponse({key,data:await post<Decisions>('guarded/strategy-brief',inputs)});}
    catch(e){setError(e instanceof Error?e.message:'Strategy brief unavailable.');}finally{setBusy(false);}
  }}><fieldset disabled={busy}><legend>Business and decision</legend>
  <label>Strategy offer description<textarea required minLength={10} maxLength={10000} value={p.request.idea} onChange={e=>p.setRequest({...p.request,idea:e.target.value})}/></label>
  <label>Strategy geography<input required maxLength={200} value={p.request.geography} onChange={e=>p.setRequest({...p.request,geography:e.target.value})}/></label>
  <label>Strategy operating constraints<input maxLength={3000} value={p.request.constraints} onChange={e=>p.setRequest({...p.request,constraints:e.target.value})}/></label>
  <ProfileFields profile={p.profile} change={p.setProfile} currency={String(p.finance?.currency??'INR')}/>
  {!p.strategy&&<button type="button" onClick={p.openModels}>Set business model assumptions</button>}
  {p.profile.use_plan_financials&&!p.finance&&<button type="button" onClick={p.openFinance}>Confirm advanced finance inputs</button>}
  <button disabled={!p.strategy||busy||(p.profile.use_plan_financials&&!p.finance)}>{busy?'Preparing brief…':'Generate strategy brief'}</button></fieldset></form>
  {error&&<p role="alert">{error}</p>}{response?.key===key&&<StrategyDecisions data={response.data}/>}</section>;
}
