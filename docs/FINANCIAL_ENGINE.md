# Financial engine foundation

Deterministic 12-month cash projection from user-supplied unit sales, prices, variable and fixed costs, opening cash, startup costs and monthly demand growth. Decimal arithmetic with half-up currency rounding; demand grows before rounding to whole units each month. Opening cash is reduced by startup cost once. Closing cash reconciles with cumulative operating cash flow. Negative cash is retained, not hidden.

This simplified model assumes immediate payment and collection, constant unit economics, two-decimal currency and no taxes, debt, inventory, depreciation or working capital. It is not a full accounting forecast. No AI-generated assumptions or currency conversion. API exposure, scenario comparison and persistence remain pending.
