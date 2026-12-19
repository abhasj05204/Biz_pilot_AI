"""Optional local sentence-transformer adapter."""
class SentenceEmbedder:
    def __init__(self, model_path: str, model_id: str):
        from sentence_transformers import SentenceTransformer
        self.model_id = model_id
        self.model = SentenceTransformer(model_path,local_files_only=True,trust_remote_code=False,device='cpu')

    def encode(self,texts):
        return self.model.encode(texts,convert_to_numpy=True,show_progress_bar=False).tolist()
