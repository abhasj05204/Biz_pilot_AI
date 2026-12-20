"""Optional local semantic retrieval; no remote inference or implicit model download."""
from pathlib import Path
from threading import Lock
from .vector_index import normalize

class LocalEmbedder:
    def __init__(self, model_path):
        path=Path(model_path).resolve(strict=True)
        if not path.is_dir():
            raise ValueError('Expected local model directory')
        from sentence_transformers import SentenceTransformer
        self.model=SentenceTransformer(str(path),device='cpu',local_files_only=True,trust_remote_code=False)
        self.lock=Lock()

    def encode(self,texts):
        with self.lock:
            return self.model.encode(texts,batch_size=16,show_progress_bar=False,convert_to_numpy=True).tolist()

class DenseIndex:
    def __init__(self,chunks,embedder):
        self.chunks=list(chunks)
        self.embedder=embedder
        if not self.chunks:
            raise ValueError('Empty corpus')
        vectors=embedder.encode([c.text for c in self.chunks])
        if len(vectors)!=len(self.chunks):
            raise ValueError('Embedding count mismatch')
        self.vectors=[normalize(v) for v in vectors]
        if len({len(v) for v in self.vectors})!=1:
            raise ValueError('Embedding dimension mismatch')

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
