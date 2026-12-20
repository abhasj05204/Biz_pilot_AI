# Private PDF corpus preparation

The local inventory contains 19 PDFs, with two confirmed duplicate copies.
Five distinct titles have preliminary Creative Commons notices. These notices
are not publisher-level verification. No books are approved by this change.

Use a private registry copied from rag/pdf_registry.example.json. Verify the
original publisher URL, author, exact license, SHA256, and third-party material
before approving a file. Exclude documents with exceptions that cannot be
safely separated. Noncommercial material must not enter commercial use.
Preserve attribution and applicable share-alike terms. Review permission to
send excerpts to any external inference provider separately.

Install rag/pdf_requirements.txt into a local environment. From repository root:
```
python rag/pdf_ingest.py --registry PRIVATE_REGISTRY.json --source-dir PRIVATE_PDFS --output PRIVATE_NEW_CORPUS --mode academic
python -m unittest discover -s rag -p test_pdf_ingest.py
```
All placeholder paths must be replaced; output must be outside the repository.
The builder writes page text and a manifest compatible in shape with the
existing knowledge manifest. It does not change the active manifest or
perform embedding generation. Inspect text quality and retrieval behavior
before switching the backend to the new manifest. Keep original notes as a
separate source; this command does not merge them automatically.

Never commit source PDFs, extracted text, or derived private indexes.
