import { useState } from 'react';
import AnalysisPanel from './AnalysisPanel';
import StrategyPanel from './StrategyPanel';
import FinancePanel from './FinancePanel';
export default function App(){
 const [tab,setTab]=useState('analysis');
 return <main><header><p className="eyebrow">BIZPILOT AI · V1</p><h1>Business strategy workspace</h1><p>Explore your idea, compare business models and test financial assumptions.</p></header>
 <nav aria-label="Workspace sections">{[['analysis','AI analysis'],['strategy','Business models'],['finance','Financial planner']].map(([k,label])=><button type="button" key={k} aria-pressed={tab===k} onClick={()=>setTab(k)}>{label}</button>)}</nav>
 <div hidden={tab!=='analysis'}><AnalysisPanel/></div><div hidden={tab!=='strategy'}><StrategyPanel/></div><div hidden={tab!=='finance'}><FinancePanel/></div>
 <footer>Local development workspace · No account or cloud persistence yet.</footer></main>;
}
