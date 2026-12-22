"""Optional local semantic retrieval; no remote inference or implicit model download."""
from pathlib import Path
from functools import lru_cache
import hashlib
from threading import Lock
from .vector_index import normalize

@lru_cache(maxsize=4)
def _hash_model(files):
    h=hashlib.sha256()
    for name,path,_,_,_ in files:
        h.update(name.encode()+b'\0')
        with open(path,'rb') as f:
            h.update(hashlib.file_digest(f,'sha256').digest())
    return h.hexdigest()


def model_fingerprint(model_path):
    root=Path(model_path).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('Expected local model directory')
    files=[]
    for path in sorted(root.rglob('*')):
        if not path.is_file() or any(part.startswith('.') for part in path.relative_to(root).parts):
            continue
        st=path.stat()
        files.append((path.relative_to(root).as_posix(),str(path),st.st_size,st.st_mtime_ns,st.st_ctime_ns))
    if not files:
        raise ValueError('Empty model directory')
    return _hash_model(tuple(files))


class LocalEmbedder:
    def __init__(self, model_path, model_id=None):
        path=Path(model_path).resolve(strict=True)
        if not path.is_dir():
            raise ValueError('Expected local model directory')
        from sentence_transformers import SentenceTransformer
        self.model_id=model_id or model_fingerprint(path)
        self.model=SentenceTransformer(str(path),device='cpu',local_files_only=True,trust_remote_code=False,model_kwargs={'use_safetensors':True})
        self.lock=Lock()

    def encode(self,texts):
        with self.lock:
            return self.model.encode(texts,batch_size=16,show_progress_bar=False,convert_to_numpy=True).tolist()

class DenseIndex:
    def __init__(self,chunks,embedder, snapshot=None):
        self.chunks=list(chunks)
        self.embedder=embedder
        if not self.chunks:
            raise ValueError('Empty corpus')
        self.cache_hit=False
        if snapshot is not None:
            from .vector_snapshot import fingerprint_chunks
            fingerprint=fingerprint_chunks(self.chunks)
            vectors=snapshot.load(fingerprint,embedder.model_id,len(self.chunks))
            if vectors is not None:
                self.cache_hit=True
                self.vectors=vectors
                return
        vectors=embedder.encode([c.text for c in self.chunks])
        if len(vectors)!=len(self.chunks):
            raise ValueError('Embedding count mismatch')
        self.vectors=[normalize(v) for v in vectors]
        if len({len(v) for v in self.vectors})!=1:
            raise ValueError('Embedding dimension mismatch')
        if snapshot is not None:
            self.vectors=snapshot.replace(fingerprint,embedder.model_id,self.vectors)

    def search(self,query,k=5):
        if k<1:
            raise ValueError('Invalid k')
        if not query.strip():
            return []
        encoded=self.embedder.encode([query])
        if len(encoded)!=1:
            raise ValueError('Invalid query embedding count')
        q=normalize(encoded[0])
        if len(q)!=len(self.vectors[0]):
            raise ValueError('Embedding dimension mismatch')
        hits=[(c,sum(a*b for a,b in zip(q,v))) for c,v in zip(self.chunks,self.vectors)]
        return sorted(hits,key=lambda h:(-h[1],h[0].source_id,h[0].offset))[:k]

class HybridIndex:
    def __init__(self,lexical,dense):
        self.lexical=lexical
        self.dense=dense

    def search(self,query,k=5):
        if k<1:
            raise ValueError('Invalid k')
        scores={}
        for index in (self.lexical,self.dense):
            for rank,(chunk,_) in enumerate(index.search(query,max(20,k)),1):
                scores[chunk]=scores.get(chunk,0)+1/(60+rank)
        return sorted(scores.items(),key=lambda h:(-h[1],h[0].source_id,h[0].offset))[:k]
