# Historical Colab workflows

These are optional historical experiments. They require private Drive inputs under BizPilot_AI_Central. Do not run them to start the web app. Use a separate copy of the workspace when reproducing old results. Preserve the original splits and checkpoint folders.

- Global_Engineering.ipynb validates previously downloaded archives and builds partitions. Review global_engineering_batch.json for source failures. Overlap between sources remains unresolved.
- Final_Dataset_Audit.ipynb needs the previous dataset repair manifest. It checks synthetic tool calls and flags possible duplicates. A successful audit does not grant data rights.
- V2_Overnight_Recovery.ipynb targets the historical audited snapshot and V2 checkpoints. It can write to the previous run directory. Retain for comparison only. It is not the recommended demo model.

Notebook outputs are stripped. No raw data, credentials or model weights are included. Colab dependencies and private source availability must be checked before attempting a rerun.
