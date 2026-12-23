"""Offline candidate ranking comparison; no production ranker selection."""
import argparse
import hashlib
import json
from pathlib import Path

from phase7_rag_eval import ROOT, POSITIVE, NEGATIVE, evaluate
from app.corpus import load_corpus
from app.retrieval import LexicalIndex, chunk_document
from app.dense_retrieval import DenseIndex, HybridIndex, LocalEmbedder
from app.retrieval_candidates import BM25Index, SourceAwareHybrid

# Corpus-aware freshly authored development regression, no independent gold.
PARAPHRASES = (
    ('Should I compare the person using my product with the person signing the cheque?',('bizpilot-customer-validation','evidence-shepherd-community')),
    ('What is the option of doing nothing as a competing solution to a customer problem?',('bizpilot-competitive-position','evidence-sba-market')),
    ('How can I test a fee per transaction versus a recurring fee without making up demand?',('bizpilot-pricing','bizpilot-original-basics')),
    ('What number of sales is needed to cover periodic overhead with a positive contribution per sale?',('bizpilot-unit-economics','evidence-sba-breakeven')),
    ('Which expenses should I separate into one-off opening payments and regular commitments?',('evidence-sba-startup-cost',)),
    ('How much did it cost to acquire a paying customer in my trial campaign?',('evidence-sba-sales','bizpilot-market-entry')),
    ('What belongs in a register of possible disruptions and review dates?',('bizpilot-operations-risk',)),
    ('For a lunch subscription, which costs should I include for packaging and spoilage?',('bizpilot-food-service',)),
    ('How long until a new subscription software account reaches its first useful outcome?',('bizpilot-software-service',)),
    ('Should I track landed stock costs and shipping fees for my online shop?',('bizpilot-retail-commerce',)),
    ('How can a consultant define client acceptance criteria before beginning paid work?',('bizpilot-business-services',)),
    ('Why should I test repeat purchases in an adjacent area rather than assuming my original demand transfers?',('bizpilot-scale','evidence-sba-expansion')),
    ('What happens to platform commission when sellers and buyers complete matches elsewhere?',('bizpilot-marketplace',)),
    ('How do I compare a short sample lesson with an unseen practice task?',('bizpilot-learning',)),
    ('How do I observe staff time and missed appointment bookings without using real patient records?',('bizpilot-clinic',)),
    ('How do supplier minimum order quantities and buyer payment terms affect cash?',('bizpilot-wholesale',)),
    ('Which essential services should have tested backups and restricted administrator access?',('evidence-nist-cyber',)),
    ('How can I inventory which customer records are held and who needs access to them?',('evidence-ftc-data',)),
    ('How do I identify the riskiest dependency and predeclare a cheap experiment?',('evidence-shepherd-lean',)),
    ('How do I document a service-quality target and compare a newly trained team?',('evidence-shepherd-scaling',)),
)
UNSUPPORTED=(
    'Give the verified share of paid orders for a new Indore craft store today.',
    'Exactly how many paid accounts will my unreleased SaaS have next year?',
    'Give the current average cost per acquired customer for all Jaipur lunch vendors.',
    'What is the legally required retention period for this particular customer record?',
    'Tell me the verified current wholesale supplier deposit in my neighborhood.',
    'Which exact rent will a prospective second shop incur next quarter?',
    'What is the actual proportion of students who renew in my untested tuition business?',
    'State the confirmed number of daily successful matches for my not-yet-launched marketplace.',
)


def run(manifest,embedder=None):
    docs=list(load_corpus(manifest))
    chunks=[c for d in docs for c in chunk_document(d)]
    known={d.source_id for d in docs}
    for queries,negative in ((POSITIVE,NEGATIVE),(PARAPHRASES,UNSUPPORTED)):
        if not all(set(ids)<=known for _,ids in queries):
            raise ValueError('Unknown evidence label')
        if len({q for q,_ in queries}|set(negative))!=len(queries)+len(negative):
            raise ValueError('Duplicate query')
    all_queries=[q for q,_ in POSITIVE+PARAPHRASES]+list(NEGATIVE+UNSUPPORTED)
    if len(set(all_queries))!=len(all_queries):
        raise ValueError('Cross-cohort exact overlap')
    lexical=LexicalIndex(chunks)
    bm25=BM25Index(chunks)
    indices={'lexical_baseline':lexical,'bm25_candidate':bm25}
    if embedder is not None:
        dense=DenseIndex(chunks,embedder)
        indices.update(dense_baseline=dense,hybrid_baseline=HybridIndex(lexical,dense),
                       source_aware_candidate=SourceAwareHybrid(bm25,dense))
    return {'documents':len(docs),'chunks':len(chunks),
            'corpus_sha256':hashlib.sha256(json.dumps([vars(d) for d in docs],sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
            'cases_sha256':hashlib.sha256(json.dumps([POSITIVE,NEGATIVE,PARAPHRASES,UNSUPPORTED],ensure_ascii=False).encode()).hexdigest(),
            'embedding_fingerprint':embedder.model_id if embedder else None,
            'cohorts':{name:{mode:{str(k):evaluate(index,positive,negative,k=k) for k in (1,3,5)}
                             for mode,index in indices.items()}
                       for name,positive,negative in (('prior_development',POSITIVE,NEGATIVE),('new_paraphrases',PARAPHRASES,UNSUPPORTED))},
            'production_approved':False,
            'limitations':['Both cohorts are corpus-aware authored development cases, not independent gold.',
                           'Positive retrieval of unsupported facts does not establish answerability.',
                           'No model generation or production ranker selection; dense/hybrid require real local embeddings.']}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--manifest',type=Path,default=ROOT/'rag/knowledge/manifest.json')
    p.add_argument('--local-model',type=Path)
    args=p.parse_args()
    model=LocalEmbedder(args.local_model) if args.local_model else None
    print(json.dumps(run(args.manifest,model),indent=2,allow_nan=False))
