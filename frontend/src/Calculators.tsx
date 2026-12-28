import { useState, type FormEvent } from 'react';
import { post } from './api';

const fields = {
  financial_metrics: [
    ['units','Monthly units sold',100], ['price','Price per unit',100],
    ['variable_cost','Cost per unit',60], ['fixed_cost','Monthly fixed costs',5000],
    ['cash','Cash available',12000],
  ],
  market_size: [
    ['buyers','Potential buyers',10000], ['annual_spend','Annual spend per buyer',500],
    ['serviceable_pct','Serviceable share (%)',40], ['capture_pct','Share of serviceable market captured (%)',5],
  ],
} as const;
type Tool = keyof typeof fields;
type Result = Record<string, string | number | null>;
const labels: Record<string,string> = {
  revenue:'Monthly revenue', profit:'Monthly operating profit', contribution:'Contribution per unit',
  break_even_units:'Minimum units to break even', runway_months:'Cash runway (months)',
  tam:'Total market (TAM)', sam:'Serviceable market (SAM)', som:'Obtainable market (SOM)',
};

export default function Calculators() {
  const [tool,setTool] = useState<Tool>('financial_metrics');
  const [result,setResult] = useState<Result>();
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  function clear() { setResult(undefined); setError(''); }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const args = Object.fromEntries(fields[tool].map(([key]) =>
      [key, key === 'buyers' || key === 'units' ? Number(data.get(key)) : data.get(key)]));
    clear();
    setBusy(true);
    try {
      setResult(await post<Result>('guarded/calculate', {tool, arguments: args}));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Calculation failed. Please retry.');
    } finally { setBusy(false); }
  }
  return <section>
    <h2>Business calculators</h2>
    <p>Replace the example values with your estimates. Use one currency throughout.</p>
    <label>Calculation
      <select disabled={busy} value={tool} onChange={e => { clear(); setTool(e.target.value as Tool); }}>
        <option value="financial_metrics">Profit, break-even and runway</option>
        <option value="market_size">Annual market size</option>
      </select>
    </label>
    <p>{tool === 'financial_metrics'
      ? 'Assumes constant sales and costs. Runway uses operating loss as monthly cash burn.'
      : 'Multiply buyers by annual spend, then apply the serviceable share and capture share in order.'}</p>
    <form key={tool} onSubmit={submit} onChange={clear}>
      {fields[tool].map(([key,label,value]) => {
        const count = key === 'units' || key === 'buyers';
        return <label key={key}>{label}
          <input name={key} required disabled={busy} type="number" min="0"
            max={count ? 1e9 : key.endsWith('_pct') ? 100 : 1e12}
            step={count ? 1 : 0.01} defaultValue={value}/>
        </label>;
      })}
      <button disabled={busy} type="submit">{busy ? 'Calculating…' : 'Calculate'}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    <div aria-live="polite">{result && <>
      <dl>{Object.entries(result).map(([key,value]) => <div key={key}>
        <dt>{labels[key]}</dt>
        <dd><strong>{value ?? (key === 'runway_months' ? 'No operating loss' : 'Unreachable at this price')}</strong></dd>
      </div>)}</dl>
      {Number(result.contribution) <= 0 && <p>Each sale contributes zero or less toward fixed costs. Review price and unit cost.</p>}
    </>}</div>
  </section>;
}
