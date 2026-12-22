"""Measured source/page retrieval on a fixed question suite, without an LLM."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from .corpus import load_corpus
from .dense_retrieval import DenseIndex, HybridIndex, LocalEmbedder
from .retrieval import LexicalIndex, chunk_document
from .vector_snapshot import VectorSnapshot, fingerprint_chunks


def evaluate_rankings(index, cases, ks=(1, 3, 5)):
    if not cases or not any(c['relevant_source_ids'] for c in cases):
        raise ValueError('At least one labeled answerable question required')
    rows = []
    for case in cases:
        start = perf_counter()
        hits = index.search(case['query'], max(ks))
        latency = (perf_counter() - start) * 1000
        ids = [c.source_id for c, _ in hits]
        ranked = [[c.source_id, c.offset] for c, _ in hits]
        rows.append({'id': case['id'], 'relevant': case['relevant_source_ids'],
                     'ranked': ranked, 'top_score': hits[0][1] if hits else None,
                     'latency_ms': latency, 'ids': ids})
    positive = [r for r in rows if r['relevant']]
    negative = [r for r in rows if not r['relevant']]
    metrics = {}
    for k in ks:
        matched = [set(r['ids'][:k]) & set(r['relevant']) for r in positive]
        metrics[str(k)] = {
            'hit_rate': mean(bool(x) for x in matched),
            'recall': mean(len(m)/len(set(r['relevant'])) for m, r in zip(matched, positive)),
            'precision': mean(len(m)/k for m in matched),
            'mrr': mean(next((1/i for i, v in enumerate(r['ids'][:k], 1)
                             if v in r['relevant']), 0) for r in positive),
        }
    ordered = sorted(r['latency_ms'] for r in rows)
    return {'answerable': len(positive), 'unanswerable': len(negative), 'metrics': metrics,
            'unanswerable_with_positive_candidate': sum(r['top_score'] is not None and r['top_score'] > 0 for r in negative),
            'unanswerable_with_any_candidate': sum(bool(r['ranked']) for r in negative),
            'latency_ms_p50': median(ordered),
            'latency_ms_p95': ordered[min(len(ordered)-1, int(0.95*(len(ordered)-1)))],
            'cases': [{k:v for k,v in r.items() if k!='ids'} for r in rows]}


def run(manifest, case_path, model_path, index_path, *, private=False):
    manifest = Path(manifest)
    cases_file = Path(case_path)
    metadata = json.loads(manifest.read_text(encoding='utf-8'))
    if (metadata.get('purpose') == 'private_evaluation') != private:
        raise ValueError('Private evaluation must be explicitly selected; runtime corpus is separate')
    documents = list(load_corpus(manifest, allow_private_evaluation=private))
    chunks = [c for d in documents for c in chunk_document(d)]
    suite = json.loads(cases_file.read_text(encoding='utf-8'))
    cases = suite['cases']
    ids = {d.source_id for d in documents}
    if len({c['id'] for c in cases}) != len(cases) or any(
        not c['query'].strip() or not set(c['relevant_source_ids']) <= ids for c in cases
    ):
        raise ValueError('Invalid query labels')
    lexical = LexicalIndex(chunks)
    embedder = LocalEmbedder(model_path)
    start = perf_counter()
    dense = DenseIndex(chunks, embedder, VectorSnapshot(index_path))
    build_seconds = perf_counter()-start
    # Independently reopen the on-disk snapshot and confirm identical top hits.
    start = perf_counter()
    reopened = DenseIndex(chunks, embedder, VectorSnapshot(index_path))
    reopen_seconds = perf_counter()-start
    if not reopened.cache_hit or reopened.vectors != dense.vectors:
        raise ValueError('Vector snapshot round-trip failed')
    hybrid = HybridIndex(lexical, dense)
    return {'purpose':'private_evaluation' if private else 'runtime_corpus_evaluation',
            'label_provenance':suite['label_provenance'],
            'corpus_sha256':fingerprint_chunks(chunks),
            'manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest(),
            'cases_sha256':hashlib.sha256(cases_file.read_bytes()).hexdigest(),
            'model_fingerprint':embedder.model_id,
            'documents':len(documents), 'chunks':len(chunks),
            'words':sum(len(d.text.split()) for d in documents),
            'dimensions':len(dense.vectors[0]), 'snapshot_reopen_verified':True,
            'index_seconds':build_seconds,'index_reopen_seconds':reopen_seconds,
            'index_bytes':Path(index_path).stat().st_size,
            'retrieval':{name:evaluate_rankings(index,cases) for name,index in
                         [('lexical',lexical),('dense',dense),('hybrid',hybrid)]}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('cases',type=Path)
    p.add_argument('--model-path',required=True,type=Path)
    p.add_argument('--index-path',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--private-evaluation',action='store_true')
    args=p.parse_args()
    repo=Path(__file__).resolve().parents[2]
    if args.private_evaluation and any(path.resolve().is_relative_to(repo) for path in (args.output,args.index_path)):
        raise ValueError('Private evaluation output must remain outside repository')
    result=run(args.manifest,args.cases,args.model_path,args.index_path,private=args.private_evaluation)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='retrieval'}))
    for mode,r in result['retrieval'].items():
        print(mode,json.dumps({k:v for k,v in r.items() if k!='cases'}))


if __name__=='__main__':
    main()
