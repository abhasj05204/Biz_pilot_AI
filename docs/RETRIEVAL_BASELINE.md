# Retrieval baseline
Local word-based chunking and TF-IDF cosine retrieval preserve source ID, title, URL and word offset. This is a lexical baseline for future dense retrieval comparison, not completed RAG. No external documents acquired or indexed. No embedding model or vector database selected. Before connecting to generation, add provenance validation, corpus licensing, retrieval evaluation and prompt-injection safeguards.

The industry training CLI expects reviewed labeled CSV data with company/duplicate group IDs. It compares a TF-IDF logistic regression classifier with a majority baseline on a grouped holdout. No actual model or metrics exist yet. Use a separate validation split before tuning, and never load untrusted joblib files.
