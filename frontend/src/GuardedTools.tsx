import BrandedLoader from './BrandedLoader';
import { useState } from 'react';
import MarketFacts, { type HistoricalFact } from './MarketFacts';
import { post, type Grounded, type Scenario } from './api';

const fields = {
  monthly_units: 'First-month paid units',
  unit_price: 'Selling price per unit',
  unit_cost: 'Variable cost per unit',
  monthly_fixed_cost: 'Monthly fixed expenses',
  initial_cash: 'Cash before setup',
  startup_cost: 'One-time setup cost',
  monthly_growth: 'Monthly demand growth (fraction)',
  downside_sales_factor: 'Downside demand multiplier',
  upside_sales_factor: 'Upside demand multiplier',
} as const;
type Field = keyof typeof fields;
type FinancialIntent = 'financials/project' | 'financials/scenarios';
type EvidenceIntent = 'general_guidance' | 'specific_fact';
type FinancialResult =
  | { status: 'clarify'; missing: Field[] }
  | { status: 'ready'; intent: 'financials/project'; projection: Scenario['projection'] }
  | { status: 'ready'; intent: 'financials/scenarios'; scenarios: Scenario[] };
type EvidenceResult = {
  status: 'guidance_only' | 'needs_verified_evidence' | 'no_evidence' | 'verified_facts';
  evidence: Grounded['evidence'];
  facts?: HistoricalFact[];
  detail?: string | null;
  retrieval_mode: 'lexical' | 'dense' | 'hybrid' | null;
};

function message(error: unknown) {
  return error instanceof Error ? error.message : 'Request failed. Try again.';
}

function ProjectionTable({ projection }: { projection: Scenario['projection'] }) {
  return <>
    <p><strong>Closing cash: {projection.closing_cash}</strong> · Revenue: {projection.total_revenue} · Operating cash flow: {projection.total_operating_cash_flow}</p>
    <div className="guard-table">
      <table>
        <caption>Monthly results in the currency you entered</caption>
        <thead><tr><th>Month</th><th>Units</th><th>Revenue</th><th>Cash flow</th><th>Closing cash</th></tr></thead>
        <tbody>{projection.months.map(month => <tr key={month.month}>
          <td>{month.month}</td><td>{month.units}</td><td>{month.revenue}</td>
          <td>{month.operating_cash_flow}</td><td>{month.closing_cash}</td>
        </tr>)}</tbody>
      </table>
    </div>
  </>;
}

function FinancialTool() {
  const [intent, setIntent] = useState<FinancialIntent>('financials/project');
  const [values, setValues] = useState<Partial<Record<Field, string>>>({});
  const [confirmed, setConfirmed] = useState(false);
  const [result, setResult] = useState<FinancialResult | null>(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const shown = (Object.keys(fields) as Field[]).filter(key =>
    intent === 'financials/scenarios' || !key.endsWith('_factor'));
  function invalidate() { setConfirmed(false); setResult(null); setError(''); }
  async function calculate() {
    setBusy(true); setResult(null); setError('');
    try {
      const payload: Record<string, string | number> = {};
      for (const field of shown) {
        const value = values[field]?.trim();
        if (!value) continue;
        if (field === 'monthly_units') {
          if (!/^\d+$/.test(value) || !Number.isSafeInteger(Number(value))) throw Error('Enter whole paid units.');
          payload[field] = Number(value);
        } else {
          payload[field] = value;
        }
      }
      setResult(await post<FinancialResult>('guarded/financials', { intent, confirmed, values: payload }));
    } catch (e) { setError(message(e)); }
    finally { setBusy(false); }
  }
  return <section className="report">
    <h2>Confirmed financial assumptions</h2>
    <p>Leave unknown values blank. Enter zero explicitly if applicable. Use one currency consistently; no currency conversion is performed.</p>
    <form onSubmit={e => { e.preventDefault(); void calculate(); }}>
      <fieldset disabled={busy}>
        <label>Calculation<select value={intent} onChange={e => { setIntent(e.target.value as FinancialIntent); invalidate(); }}>
          <option value="financials/project">12-month projection</option>
          <option value="financials/scenarios">Compare three scenarios</option>
        </select></label>
        <div className="fields">{shown.map(field => <label key={field}>
          {fields[field]}
          <input inputMode={field === 'monthly_units' ? 'numeric' : 'decimal'} maxLength={32}
            value={values[field] ?? ''} placeholder="Unknown"
            onChange={e => { setValues(previous => ({ ...previous, [field]: e.target.value })); invalidate(); }} />
        </label>)}</div>
        <p><small>Growth of 0 means flat demand; 0.05 means 5% growth per month. For scenario multipliers, 0.7 means 70% of baseline demand.</small></p>
        <label className="check"><input type="checkbox" checked={confirmed}
          onChange={e => { setConfirmed(e.target.checked); setResult(null); setError(''); }} />
          I confirm the entered values are my assumptions; blank fields are unknown.
        </label>
        <button type="submit" className="primary" disabled={!confirmed || busy}>{busy ? 'Checking…' : 'Check and calculate'}</button>
      </fieldset>
    </form>
    {busy&&<BrandedLoader kind="metal" label="Checking your request" compact/>}{error && <p role="alert" className="error">{error}</p>}
    {result?.status === 'clarify' && <div role="status"><h3>More information needed</h3>
      <p>No calculation performed. Please enter:</p>
      <ul>{result.missing.map(field => <li key={field}>{fields[field]}</li>)}</ul>
    </div>}
    {result?.status === 'ready' && <div role="status"><h3>Calculated from confirmed inputs</h3>
      {result.intent === 'financials/project' ? <ProjectionTable projection={result.projection} /> :
        result.scenarios.map(scenario => <details key={scenario.name} open={scenario.name === 'base'}>
          <summary>{scenario.name} · Closing cash {scenario.projection.closing_cash}</summary>
          <p>Break-even units: {scenario.break_even_units ?? 'Not attainable with these margins'} · First negative cash month: {scenario.first_negative_cash_month ?? 'None'}</p>
          <ProjectionTable projection={scenario.projection} />
        </details>)}
      <p><small>Hypothetical projections exclude taxes, financing and working capital. No model generated these numbers.</small></p>
    </div>}
  </section>;
}

export function EvidenceTool() {
  const [intent, setIntent] = useState<EvidenceIntent | ''>('');
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<EvidenceResult | null>(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  function invalidate() { setResult(null); setError(''); }
  async function retrieve() {
    setBusy(true); invalidate();
    try { setResult(await post<EvidenceResult>('guarded/evidence', { intent, query })); }
    catch (e) { setError(message(e)); }
    finally { setBusy(false); }
  }
  return <section className="report">
    <h2>Evidence and guidance</h2>
    <p>Search reviewed planning notes or look up supported historical country statistics. This tool does not generate facts.</p>
    <form onSubmit={e => { e.preventDefault(); void retrieve(); }}>
      <fieldset disabled={busy}>
        <label>What do you need?<select required value={intent} onChange={e => { setIntent(e.target.value as EvidenceIntent | ''); invalidate(); }}>
          <option value="">Choose the request type</option>
          <option value="general_guidance">General planning guidance</option>
          <option value="specific_fact">A specific current or local fact</option>
        </select></label>
        <label>Question<textarea aria-label="Question" required maxLength={4000} value={query}
          onChange={e => { setQuery(e.target.value); invalidate(); }} placeholder="What would you like to investigate?" /></label>
        <button type="submit" className="primary" disabled={!intent || !query.trim() || busy}>{busy ? 'Checking…' : 'Check evidence'}</button>
      </fieldset>
    </form>
    {busy&&<BrandedLoader kind="metal" label="Checking your request" compact/>}{error && <p role="alert" className="error">{error}</p>}
    {result?.status === 'needs_verified_evidence' && <p role="status">Needs verified evidence. Planning notes cannot establish this specific fact. No factual answer or citation was generated.</p>}
    {result?.status === 'verified_facts' && <div role="status"><p>{result.detail}</p><MarketFacts facts={result.facts ?? []} /></div>}
    {result?.status === 'needs_verified_evidence' && result.detail && <p>{result.detail}</p>}
    {result?.status === 'no_evidence' && <p role="status">No relevant guidance found.</p>}
    {result?.status === 'guidance_only' && <div>
      <p role="status">General guidance only · {result.retrieval_mode} retrieval. These notes do not establish local statistics or claim accuracy.</p>
      {result.evidence.map(e => <article key={e.evidence_id}>
        <h3>{e.title}</h3><p>{e.excerpt}</p>
        {e.scope && <p><small>{e.scope}</small></p>}
        <small><a href={e.url} target="_blank" rel="noreferrer">Source</a> · {e.source_id} · word offset {e.word_offset}</small>
      </article>)}
    </div>}
  </section>;
}

export default function GuardedTools() {
  return <div className="guarded-tools">
    <header><h1>Guarded tools</h1><p>Run local calculations and scope-limited retrieval without sending data to an AI provider.</p></header>
    <FinancialTool />
    <EvidenceTool />
  </div>;
}
