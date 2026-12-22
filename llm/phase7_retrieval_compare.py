"""Compare actual local RAG modes on identical labeled questions and corpus."""
import argparse
import hashlib
import json
from pathlib import Path

from phase7_rag_eval import ROOT, POSITIVE, NEGATIVE, evaluate
from app.corpus import load_corpus
from app.retrieval import LexicalIndex, chunk_document
from app.dense_retrieval import DenseIndex, HybridIndex, LocalEmbedder, model_fingerprint


def compare(manifest, embedder=None, *, ks=(1,3,5)):
    docs = list(load_corpus(manifest))
    chunks = [c for d in docs for c in chunk_document(d)]
    known = {d.source_id for d in docs}
    if not chunks or not all(set(ids) <= known for _,ids in POSITIVE):
        raise ValueError('Missing benchmark documents')
    if not ks or any(type(k) is not int or not 1<=k<=20 for k in ks) or len(set(ks))!=len(ks):
        raise ValueError('Invalid k list')
    lexical = LexicalIndex(chunks)
    indices = {'lexical':lexical}
    if embedder is not None:
        dense = DenseIndex(chunks,embedder)
        indices.update(dense=dense,hybrid=HybridIndex(lexical,dense))
    return {'documents':len(docs),'chunks':len(chunks),
            'corpus_sha256':hashlib.sha256(json.dumps([vars(d) for d in docs],sort_keys=True,
                ensure_ascii=False).encode()).hexdigest(),
            'cases_sha256':hashlib.sha256(json.dumps([POSITIVE,NEGATIVE],
                ensure_ascii=False).encode()).hexdigest(),
            'embedding_model_fingerprint':embedder.model_id if embedder is not None else None,
            'modes':{name:{str(k):evaluate(index,POSITIVE,NEGATIVE,k=k) for k in ks}
                     for name,index in indices.items()},
            'limitations':['Corpus-aware development queries, not independent benchmark.',
                           'Positive retrieval for unsupported facts is not a claim of hallucination.',
                           'Scores are not calibrated across modes; do not compare their magnitudes.',
                           'No answer generation or release decision.']}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--manifest',type=Path,default=ROOT/'rag/knowledge/manifest.json')
    p.add_argument('--local-model',type=Path,help='Optional previously downloaded verified local embedder')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():
        raise ValueError('Choose a fresh result path')
    embedder=LocalEmbedder(str(a.local_model),model_fingerprint(a.local_model)) if a.local_model else None
    result=compare(a.manifest,embedder)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2))
