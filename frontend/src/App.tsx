import AdvancedFinance, {type AdvancedSelection} from './AdvancedFinance';
import QuestionRouter from './QuestionRouter';
import Calculators from './Calculators';
import Studio from './Studio';
import { useState } from 'react';
import AccountGate from './AccountGate';
import AnalysisPanel from './AnalysisPanel';
import StrategyPanel from './StrategyPanel';
import FinancePanel from './FinancePanel';
import HistoryPanel from './HistoryPanel';
import PlanPanel from './PlanPanel';
import type { AnalysisRequest, Grounded, StrategyRequest, FinanceRequest } from './api';
export default function App(){return <AccountGate><Studio manual={<Workspace/>}/></AccountGate>;}
function Workspace(){
 const [tab,setTab]=useState('analysis');
 const [analysis,setAnalysis]=useState<{request:AnalysisRequest;grounded:Grounded}|null>(null),[strategy,setStrategy]=useState<StrategyRequest|null>(null),[finance,setFinance]=useState<FinanceRequest|null>(null);
 const [advanced,setAdvanced]=useState<AdvancedSelection|null>(null),[markets,setMarkets]=useState<Record<string,unknown>|null>(null);
 return <main><header><p className="eyebrow">BIZPILOT AI · V1</p><h1>Business strategy workspace</h1><p>Explore your idea, compare business models and test financial assumptions.</p></header>
 <nav aria-label="Workspace sections">{[['questions','Ask BizPilot'],['analysis','AI analysis'],['strategy','Business models'],['quick','Calculators'],['finance','Financial planner'],['advanced','Advanced finance'],['plan','Business plan'],['history','Saved plans']].map(([k,label])=><button type="button" key={k} aria-pressed={tab===k} onClick={()=>setTab(k)}>{label}</button>)}</nav>
 <div hidden={tab!=='questions'}><QuestionRouter onAdvanced={()=>setTab('advanced')}/></div>
 <div hidden={tab!=='analysis'}><AnalysisPanel onComplete={setAnalysis}/></div><div hidden={tab!=='strategy'}><StrategyPanel onComplete={setStrategy}/></div><div hidden={tab!=='finance'}><FinancePanel onComplete={v=>{setAdvanced(null);setFinance(v);}}/></div>
 <div hidden={tab!=='advanced'}><AdvancedFinance onFinance={v=>{if(v)setFinance(v.legacy);else if(advanced)setFinance(null);setAdvanced(v);}} onMarket={setMarkets}/></div><div hidden={tab!=='quick'}><Calculators/></div>
 <div hidden={tab!=='plan'}><PlanPanel analysis={analysis} strategy={strategy} finance={finance} advanced={advanced?.request??null} market={markets}/></div><div hidden={tab!=='history'}><HistoryPanel/></div><footer>BizPilot AI · Development workspace</footer></main>;
}
