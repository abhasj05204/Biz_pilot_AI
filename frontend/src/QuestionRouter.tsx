import { useState, type FormEvent } from 'react';
import { post, type Grounded } from './api';

import MarketFacts, { type HistoricalFact } from './MarketFacts';

type Task = {
  intent: string;
  recommendation?: string;
  origin?: string;
  status: string;
  message: string;
  inputs: Record<string, string>;
  missing: string[];
  issues: Record<string, string>;
  currency: string | null;
  result: Record<string, string | number | null> | null;
  evidence: { evidence: Grounded['evidence']; facts?: HistoricalFact[] } | null;
};

const labels: Record<string, string> = {
  financial: 'Financial calculation', units: 'Monthly units',
  fixed_cost: 'Monthly fixed cost', price: 'Price per unit',
  variable_cost: 'Variable cost per unit', annual_spend: 'Annual spend per buyer',
  capture_pct: 'Capture share (%)', serviceable_pct: 'Serviceable share (%)',
  revenue: 'Monthly revenue', profit: 'Monthly operating profit',
  contribution: 'Contribution per unit', runway_months: 'Runway (months)',
};
const label = (key: string) => labels[key] ?? key.replaceAll('_', ' ');

export default function QuestionRouter({onAdvanced,onStrategy}:{onAdvanced?:(prefill?:{inputs:Record<string,string>;currency:string})=>void;onStrategy?:(q:string)=>void}) {
  const [useAI, setUseAI] = useState(false);
  const [query, setQuery] = useState('');
  const [turns, setTurns] = useState<string[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [submitted, setSubmitted] = useState<{ query: string; history: string[] }>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function send(turn: { query: string; history: string[] }, confirmed: boolean) {
    setBusy(true);
    setError('');
    try {
      const response = await post<Task[]>('guarded/route', { ...turn, confirmed, use_ai: useAI });
      setTasks(response);
      if (!confirmed) {
        setTurns([...turn.history, turn.query].slice(-5));
        setSubmitted(turn);
        setQuery('');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not route this question.');
    } finally {
      setBusy(false);
    }
  }

  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (query.trim()) void send({ query: query.trim(), history: turns }, false);
  }

  return <section>
    <h2>Ask BizPilot</h2>
    <p>Ask for a calculation or business guidance. For a calculation, name each input and its period.</p>
    <form onSubmit={ask}>
      <label htmlFor="business-question">{turns.length ? 'Follow-up question' : 'Business question'}</label>
      <textarea id="business-question" value={query} onChange={event => setQuery(event.target.value)}
        required maxLength={2000} rows={4} disabled={busy}
        placeholder="Calculate profit. Monthly units 150, price ₹400, unit cost ₹240, fixed cost ₹12,000, cash ₹50,000." />
      <label><input type="checkbox" checked={useAI} disabled={busy}
        onChange={event => setUseAI(event.target.checked)} />
        Let the configured AI provider choose advice using this question, recent questions and guidance excerpts
      </label>
      <button type="submit" disabled={busy || !query.trim()}>{busy ? 'Working…' : 'Ask'}</button>
      {turns.length > 0 && <button type="button" disabled={busy} onClick={() => {
        setTurns([]); setTasks([]); setSubmitted(undefined); setQuery(''); setError('');
      }}>Start a new question</button>}
    </form>
    {error && <p role="alert">{error}</p>}
    <div aria-live="polite">
      {submitted && <p><strong>Your question</strong> {submitted.query}</p>}
      {tasks.map(task => <section key={task.intent}>
        <h3>{label(task.intent)}</h3>
        <p>{task.message}</p>
        {task.intent === "financial_analysis" && onAdvanced && <button type="button" onClick={()=>onAdvanced(task.currency&&task.inputs.acquisition_spend&&task.inputs.new_customers?{inputs:{acquisition_spend:task.inputs.acquisition_spend,new_customers:task.inputs.new_customers},currency:task.currency}:undefined)}>Open advanced finance</button>}
        {onStrategy && ['strategy','competitors','market_research','gtm','risk','growth'].includes(task.intent) && <button type="button" onClick={()=>onStrategy(submitted?.query??turns[turns.length-1]??'')}>Open strategy brief</button>}
        {task.recommendation && <div>
          <strong>Suggested next step ({task.origin})</strong>
          <p>{task.recommendation}</p>
        </div>}
        {task.missing.length > 0 && <p>Missing inputs: {task.missing.map(label).join(', ')}</p>}
        {Object.keys(task.issues).length > 0 && <ul>
          {Object.entries(task.issues).map(([key, issue]) => <li key={key}>{label(key)} — {issue}</li>)}
        </ul>}
        {Object.keys(task.inputs).length > 0 && <dl>
          {Object.entries(task.inputs).map(([key, value]) => <div key={key}><dt>{label(key)}</dt><dd>{value}</dd></div>)}
        </dl>}
        {task.currency && <p>Currency: {task.currency}</p>}
        {task.result && <dl>
          {Object.entries(task.result).map(([key, value]) => <div key={key}><dt>{label(key)}</dt>
            <dd>{value ?? (key === 'runway_months' ? 'No operating loss' : 'Unreachable at this price')}</dd>
          </div>)}
        </dl>}
        {task.evidence?.facts && <MarketFacts facts={task.evidence.facts} />}
        {task.evidence?.evidence.map(item => <blockquote key={item.evidence_id}>
          <p>{item.excerpt}</p><cite><a href={item.url} target="_blank" rel="noreferrer">{item.title}</a> · {item.evidence_id}</cite><p>{item.scope || "General methodology; not verified local statistics."}</p>
        </blockquote>)}
      </section>)}
    </div>
    {submitted && tasks.some(task => task.status === 'confirm') &&
      <button type="button" disabled={busy || Boolean(query.trim())}
        onClick={() => void send(submitted, true)}>Confirm and calculate</button>}
  </section>;
}

