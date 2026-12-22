"""Fetch only the hash-pinned public Qwen2.5-0.5B-Instruct base model."""
import argparse
import hashlib
import json
from pathlib import Path
import requests

MODEL_ID = 'Qwen/Qwen2.5-0.5B-Instruct'
REVISION = '7ae557604adf67be50417f59c2c2f167def9a775'
FILES = {
    "merges.txt": "599bab54075088774b1733fde865d5bd747cbcc7a547c5bc12610e874e26f5e3",
    "model.safetensors": "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe",
    "LICENSE": "832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e",
    "tokenizer.json": "c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539",
    "generation_config.json": "e558847a8b4402616f1273797b015104dc266fe4b520056fca88823ba8f8ebe6",
    "tokenizer_config.json": "5b5d4f65d0acd3b2d56a35b56d374a36cbc1c8fa5cf3b3febbbfabf22f359583",
    "config.json": "18e18afcaccafade98daf13a54092927904649e1dd4eba8299ab717d5d94ff45",
    "vocab.json": "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910",
    "README.md": "b19c806a904db6dc878a0462e70b551f6b7ac78dfbb88c2eb966ca2b9109ae15"
}

def fetch(output):
    output.mkdir(parents=True,exist_ok=False)
    for file,expected in FILES.items():
        tmp=output/(file+'.part')
        digest=hashlib.sha256()
        count=0
        with requests.get(f'https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{file}',
                          stream=True,timeout=(20,120)) as response:
            response.raise_for_status()
            with tmp.open('xb') as f:
                for chunk in response.iter_content(chunk_size=1024*1024):
                    count+=len(chunk)
                    if count>1_100_000_000:
                        raise ValueError('Unexpected model file size')
                    digest.update(chunk); f.write(chunk)
        if digest.hexdigest()!=expected:
            raise ValueError(f'Checksum mismatch: {file}')
        tmp.rename(output/file)
        print(f'{file}: {count} bytes, sha256 verified',flush=True)
    receipt={'model_id':MODEL_ID,'revision':REVISION,'license':'apache-2.0','files':FILES}
    (output/'source.json').write_text(json.dumps(receipt,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    fetch(p.parse_args().output)
