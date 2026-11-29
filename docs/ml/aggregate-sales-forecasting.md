# SellerOS aggregate sales forecasting research

SML-13 evaluates a synthetic, store-isolated forecast of total delivered units over the next seven completed store-local days. It is research only and must not be interpreted as revenue, profit, stock demand, seller performance, or an automated business decision.

## Methods and temporal boundary

For each store, the experiment compares one direct Ridge regression with direct seven-day trailing-mean and seasonal-naive baselines. It also calculates a bottom-up seasonal-naive sum across product series. Every method scores the identical chronological validation target dates; no random split or cross-store pooled row is used. The Ridge inputs use only prior aggregate daily delivered units, target weekday, and horizon day.

MAE, RMSE, and WAPE are calculated from the common store-level observations. WAPE returns an explicit undefined code when total actual units are zero. The lowest validation MAE can be recorded as a research selection, but it is not promotion or release qualification because ML-DR-07 remains unresolved.

## Coverage gate

All product series belonging to the store must pass the existing complete-history and forecast eligibility checks and have aligned calendars. Any unknown coverage, sparse/ineligible product, or date misalignment returns `unavailable_incomplete_product_coverage`, lists excluded product IDs/reasons, and evaluates no partial bottom-up total. Existing generated synthetic datasets intentionally include ineligible cases, so they are expected to exercise this unavailable state.

No aggregate artifact, API, UI chart, seller database write, public benchmark, confidence interval, recommendation, or live inference is added by SML-13. The existing product-level API remains the only forecast transport and remains safety-gated.
