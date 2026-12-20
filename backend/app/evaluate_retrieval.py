"""Run a labeled source-level retrieval evaluation without an LLM."""
import argparse
import hashlib
import json
from pathlib import Path
from .rag_service import load_index
from .retrieval_eval import evaluate

def main():
    p=argparse.ArgumentParser()
    p.add_argument('manifest')
    p.add_argument('cases')
    p.add_argument('--mode',choices=['lexical','dense','hybrid'],default='lexical')
    p.add_argument('--model-path')
    p.add_argument('--k',type=int,default=5)
    args=p.parse_args()
    cases=Path(args.cases).read_bytes()
    index=load_index(args.manifest,args.mode,args.model_path)
    result=evaluate(index,json.loads(cases),k=args.k)
    print(json.dumps({'mode':args.mode,'cases_sha256':hashlib.sha256(cases).hexdigest(),'manifest_sha256':hashlib.sha256(Path(args.manifest).read_bytes()).hexdigest(),'metrics':result},indent=2))

if __name__=='__main__':
    main()
