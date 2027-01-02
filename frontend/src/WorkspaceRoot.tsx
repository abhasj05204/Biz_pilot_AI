import StrategyWorkbench from "./StrategyWorkbench";
import {emptyProfile} from "./StrategyDecisions";
import AdvancedFinance, {type AdvancedSelection} from './AdvancedFinance';
import QuestionRouter from './QuestionRouter';

import Calculators from './Calculators';
import Studio from './Studio';
import { lazy,Suspense,useEffect,useState } from 'react';
import {EvidenceTool} from './GuardedTools';
import MarketExplorer from './MarketExplorer';
import BrandedLoader from './BrandedLoader';
import {usePageTransition} from './PageTransition';
import GlassIcon, {type GlassTone} from './GlassIcon';
import {Sparkles,MessageCircle,ChartNoAxesCombined,Globe2,Target,BriefcaseBusiness,Calculator,FileText,BookOpen,Compass,SlidersHorizontal,type LucideIcon} from 'lucide-react';
const ProjectAdvisor=lazy(()=>import('./ProjectAdvisor'));
import AccountGate from './AccountGate';
import AnalysisPanel from './AnalysisPanel';
import StrategyPanel from './StrategyPanel';
import FinancePanel from './FinancePanel';
import HistoryPanel from './HistoryPanel';
import PlanPanel from './PlanPanel';
import ReportStudio from './ReportStudio';
import type { AnalysisRequest, Grounded, StrategyRequest, FinanceRequest } from './api';
export default function WorkspaceRoot(){return <AccountGate><Studio manual={(entry,revision)=><Workspace entry={entry} revision={revision}/>}/></AccountGate>;}
const pageIcons:Record<string,[LucideIcon,GlassTone]>={questions:[Sparkles,'glacier'],project:[MessageCircle,'glacier'],analysis:[Compass,'cobalt'],strategy:[BriefcaseBusiness,'violet'],decisions:[Target,'violet'],quick:[Calculator,'mint'],finance:[SlidersHorizontal,'amber'],advanced:[ChartNoAxesCombined,'mint'],market:[Globe2,'cobalt'],plan:[FileText,'violet'],history:[BookOpen,'glacier']};
function Workspace({entry,revision}:{entry:string;revision:number}){
 const [profile,setProfile]=useState(emptyProfile),[context,setContext]=useState({idea:'',geography:'',constraints:''});
 const [tab,setTab]=useState(entry);
 const transition=usePageTransition();
 function openTab(next:string){
  if(next===tab)return;
  const labels:Record<string,string>={questions:'Ask BizPilot',project:'advisor',analysis:'analysis',strategy:'business models',decisions:'strategy brief',quick:'calculators',finance:'financial planner',advanced:'advanced finance',market:'market research',plan:'business plan',history:'saved plans'};
  transition(['questions','project','history'].includes(next)?'glass':'metal','Opening '+(labels[next]||'workspace'));
  setTab(next);
 }
 useEffect(()=>setTab(entry),[entry,revision]);
 const [analysis,setAnalysis]=useState<{request:AnalysisRequest;grounded:Grounded}|null>(null),[strategy,setStrategy]=useState<StrategyRequest|null>(null),[finance,setFinance]=useState<FinanceRequest|null>(null);
 const [financePrefill,setFinancePrefill]=useState<{inputs:Record<string,string>;currency:string}>(),[prefillRevision,setPrefillRevision]=useState(0);
 const [advanced,setAdvanced]=useState<AdvancedSelection|null>(null),[markets,setMarkets]=useState<Record<string,unknown>|null>(null);
 const [PageIcon,tone]=pageIcons[tab]??[Compass,"cobalt"];
 return <main><header className="workspace-page-heading"><GlassIcon icon={PageIcon} tone={tone}/><div><p className="eyebrow">BIZPILOT AI · V1</p><h1>{({questions:'Ask BizPilot',quick:'Financial calculators',finance:'Scenario analysis',advanced:'Financial intelligence',market:'Market intelligence',decisions:'Business strategy',strategy:'Business models',plan:'Report studio',history:'Saved plans',analysis:'Manual analysis'} as Record<string,string>)[tab]||'Business strategy workspace'}</h1><p>Explore your idea, compare business models and test financial assumptions.</p></div></header>
 <nav aria-label="Workspace sections">{[['questions','Ask BizPilot'],['project','Persistent advisor'],['analysis','AI analysis'],['strategy','Business models'],['decisions','Strategy brief'],['quick','Calculators'],['finance','Financial planner'],['advanced','Advanced finance'],['market','Market research'],['plan','Business plan'],['history','Saved plans']].map(([k,label])=><button type="button" key={k} aria-pressed={tab===k} onClick={()=>openTab(k)}>{label}</button>)}</nav>
 <div hidden={tab!=='questions'}><QuestionRouter onStrategy={question=>{setProfile({...profile,question});openTab('decisions');}} onAdvanced={prefill=>{if(prefill){setFinancePrefill(prefill);setPrefillRevision(v=>v+1);setAdvanced(null);setFinance(null);}openTab('advanced');}}/></div>
 {tab==='project'&&<Suspense fallback={<BrandedLoader label="Opening projects"/>}><ProjectAdvisor/></Suspense>}
 <div hidden={tab!=='analysis'}><AnalysisPanel onComplete={v=>{setAnalysis(v);if(v){setContext(v.request);setProfile(emptyProfile);}}}/></div><div hidden={tab!=='strategy'}><StrategyPanel onComplete={setStrategy}/></div><div hidden={tab!=='finance'}><button className="quiet" type="button" onClick={()=>openTab('advanced')}>Build custom scenarios and sensitivity analysis</button><FinancePanel onComplete={v=>{setAdvanced(null);setFinance(v);}}/></div>
 <div hidden={tab!=='advanced'&&tab!=='market'}>{tab==='market'&&<MarketExplorer/>}<AdvancedFinance key={prefillRevision} prefill={financePrefill} initialTab={tab==='market'?'market':'finance'} onFinance={v=>{if(v)setFinance(v.legacy);else if(advanced)setFinance(null);setAdvanced(v);}} onMarket={setMarkets}/>{tab==='market'&&<EvidenceTool/>}</div><div hidden={tab!=='quick'}><Calculators/></div>
 <div hidden={tab!=='decisions'}><StrategyWorkbench strategy={strategy} profile={profile} setProfile={setProfile} request={context} setRequest={setContext} finance={advanced?.request??null} market={markets} openModels={()=>openTab('strategy')} openFinance={()=>openTab('advanced')}/></div>
 <div hidden={tab!=='plan'}>{tab==='plan'&&<ReportStudio/>}<PlanPanel profile={analysis&&JSON.stringify(analysis.request)===JSON.stringify(context)?profile:emptyProfile} analysis={analysis} strategy={strategy} finance={finance} advanced={advanced?.request??null} market={markets}/></div><div hidden={tab!=='history'}><HistoryPanel/></div></main>;
}

