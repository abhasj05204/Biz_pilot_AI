export type HistoricalFact = {
  evidence_id: string; title: string; country: string; year: number;
  value: string; unit: string; url: string; snapshot_date: string;
  publication_date: string | null; scope: string; license: string; license_url: string;
};

export default function MarketFacts({ facts }: { facts: HistoricalFact[] }) {
  return <>{facts.map(fact => <article key={fact.evidence_id}>
          <h4>{fact.title} — {fact.country}, {fact.year}</h4>
          <p><strong>{fact.value} {fact.unit}</strong></p>
          <p>{fact.scope} Snapshot date: {fact.snapshot_date}. Observation publication date: {fact.publication_date ?? 'not supplied'}.</p>
          <p><a href={fact.url} target="_blank" rel="noreferrer">World Bank WDI · {fact.evidence_id}</a> · <a href={fact.license_url} target="_blank" rel="noreferrer">{fact.license}</a></p>
        </article>)}</>;
}
