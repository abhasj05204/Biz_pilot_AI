import {useState} from 'react';
import {Globe2,Search} from 'lucide-react';
import {post} from './api';
import MarketFacts,{type HistoricalFact} from './MarketFacts';
import BrandedLoader from './BrandedLoader';
import GlassIcon from './GlassIcon';
const indicators=[['gdp','GDP (nominal USD)'],['gdp per capita','GDP per capita'],['gdp growth','GDP growth (annual %)'],['population','Population'],['inflation','Inflation (annual %)'],['unemployment','Unemployment'],['household consumption','Household consumption']] as const;
type Result={status:string;facts?:HistoricalFact[];detail?:string};
export default function MarketExplorer(){
 const [country,setCountry]=useState('India'),[second,setSecond]=useState(''),[indicator,setIndicator]=useState<string>('gdp'),[year,setYear]=useState(String(new Date().getFullYear()-2)),[result,setResult]=useState<Result|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const invalidate=()=>{setResult(null);setError('');};
 return <section className="market-explorer glass-panel"><div className="market-intro"><GlassIcon icon={Globe2} tone="glacier"/><div><h2>Historical market explorer</h2><p>Look up exact country-level observations, or compare two countries using the same indicator and year. Coverage depends on the reviewed snapshot configured by the operator.</p></div></div>
 <form onSubmit={async e=>{e.preventDefault();invalidate();setBusy(true);try{const query=second.trim()?'compare '+indicator+' of '+country.trim()+' and '+second.trim()+' in '+year:indicator+' of '+country.trim()+' in '+year;setResult(await post<Result>('guarded/evidence',{intent:'specific_fact',query}));}catch(e){setError(e instanceof Error?e.message:'Evidence lookup failed.');}finally{setBusy(false);}}}><fieldset disabled={busy}><div className="fields"><label>Country or ISO code<input required maxLength={100} value={country} onChange={e=>{setCountry(e.target.value);invalidate();}}/></label><label>Compare with (optional)<input maxLength={100} value={second} placeholder="e.g. United States" onChange={e=>{setSecond(e.target.value);invalidate();}}/></label><label>Historical indicator<select value={indicator} onChange={e=>{setIndicator(e.target.value);invalidate();}}>{indicators.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label><label>Completed year<input type="number" min={1960} max={new Date().getFullYear()-1} required step={1} value={year} onChange={e=>{setYear(e.target.value);invalidate();}}/></label></div><button className="primary" type="submit"><Search/> Check historical evidence</button></fieldset></form>
 {busy&&<BrandedLoader kind="metal" label="Checking historical evidence" compact/>}{error&&<p role="alert" className="error">{error}</p>}{result&&<div aria-live="polite"><p>{result.detail||'No verified observation returned.'}</p>{result.status==='verified_facts'&&result.facts?.length?<MarketFacts facts={result.facts}/>:<p>No exact verified statistic available. BizPilot has not substituted another period, country or estimate.</p>}</div>}
 </section>;
}
