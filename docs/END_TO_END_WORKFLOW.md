# End-to-end local workflow

After applying Alembic migration 0002 and starting backend and frontend, complete AI analysis, compare business models, and calculate financial scenarios. Open Business plan, enter title and matching currency, preview, save and download PDF. Refresh Saved plans and retrieve the stored PDF.

Acceptance checks:
- Plan preview is disabled until all three modules complete successfully.
- Editing any upstream input invalidates its completed result and disables plan generation until rerun.
- Editing title or currency invalidates the displayed preview and save confirmation.
- Failed requests show errors; successful save is acknowledged only after API response.
- Download returns a PDF; stored report uses the saved snapshot.
- Reload clears unsaved in-memory inputs but saved plans remain in PostgreSQL.

This is a local single-user workflow. Browser automation and actual live end-to-end verification remain pending. Preview is a summary; the PDF contains the full plan. No new ML or RAG corpus work is included.
