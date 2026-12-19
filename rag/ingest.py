"""Run from repository root: python -m rag.ingest MANIFEST INDEX MODEL_PATH MODEL_ID."""
import argparse
from pathlib import Path
from backend.app.corpus import ingest
from backend.app.vector_index import VectorIndex
from rag.embedder import SentenceEmbedder

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest',type=Path)
    parser.add_argument('index',type=Path)
    parser.add_argument('model_path')
    parser.add_argument('model_id')
    args = parser.parse_args()
    args.index.parent.mkdir(parents=True,exist_ok=True)
    index = VectorIndex(args.index,SentenceEmbedder(args.model_path,args.model_id))
    print(f'Ingested {ingest(args.manifest,index)} reviewed documents')

if __name__ == '__main__':
    main()
