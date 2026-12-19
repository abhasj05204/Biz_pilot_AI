from app.config import Settings


def test_gitignored_local_env_file_is_supported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv('BIZPILOT_LLM_MODEL', raising=False)
    monkeypatch.delenv('BIZPILOT_RAG_MANIFEST', raising=False)
    (tmp_path / '.env').write_text(
        'BIZPILOT_LLM_MODEL=openai/gpt-oss-120b\n'
        'BIZPILOT_RAG_MANIFEST=../rag/knowledge/manifest.json\n',
        encoding='utf-8',
    )
    settings = Settings()
    assert settings.llm_model == 'openai/gpt-oss-120b'
    assert settings.rag_manifest == '../rag/knowledge/manifest.json'
