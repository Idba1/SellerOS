# Stockout risk method

SML-27 accepts only a verified as-of stock reconstruction from SML-26, an eligible fresh seven-day `forecast-v1-daily` demand result, an explicitly known inbound-supply tuple (an empty tuple means verified no inbound supply), and an optional known supplier lead time. It subtracts each daily demand estimate from stock after any same-day inbound receipt. `days_of_cover` is the number of complete forecast days before the first projected balance at or below zero.

This is deterministic coverage arithmetic, not a stockout probability, demand distribution, procurement recommendation, or automatic reorder. If lead time is known, the result can state whether projected stockout is within that lead time; if it is absent, the result reports `lead_time_unknown`. Probability is always null.

The current production data adapter has no verified inbound/lead-time values and no mature stockout labels. It therefore produces unavailable coverage/risk states rather than assuming no inbound supply or training a classifier. Sales may be stockout-censored, so observed delivered units cannot establish lost demand. No PR-AUC, recall, calibration, false-alert burden, or trained-model metric exists for this task because supervised evaluation is not justified.
