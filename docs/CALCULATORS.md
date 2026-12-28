# Founder demo and V3 evaluation

Open the manual workspace and choose Calculators. No GPU, provider key or trained adapter is needed. The POST /api/v1/guarded/calculate endpoint uses the workspace account policy. It takes explicit tool and arguments fields. The calculator does not save inputs or add them to a plan.

1. Calculate with the example values. Expect 10,000 revenue, −1,000 monthly operating profit, 125 break-even units and 12 months of runway.
2. Change units to 125. Profit should be zero with no operating loss. Changing the price to 60 should make break-even unreachable with positive fixed costs.
3. Choose Annual market size. Expect 5,000,000 TAM, 2,000,000 SAM and 100,000 SOM. These are estimates from supplied assumptions, not measured demand.
4. Check that a capture share of 101 is blocked. Switch tools and check that old results disappear.

## Reproduce from repository root

Install backend/requirements.txt, then run

    (cd backend && python -m unittest discover -s tests -p test_calculators.py)
    python llm/check_v3.py /private/path/bizpilot_v3_regression_report.json
    (cd frontend && npm ci && npm run build)

Compare the aggregate output to v3-summary.json. The script replays synthetic reference arguments and reads saved model scores. It does not run inference. The 15 strategy and 15 abstention examples are outside the tool score. Base reached 59/60 after parsing fenced outputs, with zero literal JSON responses. V2 reached 5/60 and V3 reached 30/60. Keep automatic execution disabled. Before considering promotion, grade fresh questions separately for argument extraction, unsupported claims and usefulness.

The V3 Colab notebook requires the private audited splits and prior adapter in the configured Drive folder. Check the NF4 preflight before training. The recorded experiment stopped after epoch 3 with checkpoint 167 best by validation loss. Keep the raw report, weights and datasets private. The notebook is for reproducing experiments only.
