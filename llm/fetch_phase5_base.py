"""Fetch only the hash-pinned small public pilot model; never fetch user data."""
import argparse
import hashlib
import json
from pathlib import Path
import requests

MODEL_ID = 'HuggingFaceTB/SmolLM2-135M-Instruct'
REVISION = '12fd25f77366fa6b3b4b768ec3050bf629380bac'
FILES = {
    'special_tokens_map.json':'2b7379f3ae813529281a5c602bc5a11c1d4e0a99107aaa597fe936c1e813ca52',
    'model.safetensors':'5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c',
    'tokenizer.json':'9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c',
    'generation_config.json':'87b916edaaab66b3899b9d0dd0752727dff6666686da0504d89ae0a6e055a013',
    'tokenizer_config.json':'4ec77d44f62efb38d7e044a1db318f6a939438425312dfa333b8382dbad98df',
    'config.json':'8eb740e8bbe4cff95ea7b4588d17a2432deb16e8075bc5828ff7ba9be94d982a',
    'README.md':'4f97533ad95b1b2fea15fbc075c01b94578ebdd7c8138888fa43fa3abd530dc4',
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
                    if count>300_000_000:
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
