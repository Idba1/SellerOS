# Product recommendation research

SML-29 uses an isolated fixed synthetic invoice-basket fixture because UCI Online Retail data has not been separately approved and public item IDs cannot be mapped to SellerOS SKUs. Each basket preserves invoice boundaries and timestamp; cancelled, returned, nonpositive and singleton lines are excluded. No customer identifiers, clickstream events, ratings, or feedback labels are used.

The earliest 70% of baskets form the training window and later baskets form the chronological holdout. A popularity baseline and item-item cosine co-occurrence ranker are evaluated as basket-completion methods. They cannot claim future purchase intent. Candidate items are constrained to the supplied catalog set; self-recommendations are excluded. The evaluation reports precision@K, recall@K, NDCG@K and catalog coverage.

This is research-only. Public products are not SellerOS products, and no API, UI, SKU mapping, seller recommendation, ranking, pricing decision, or automated action is enabled.

## Fixed-fixture experiment result

The executed six-invoice synthetic fixture produced four held-out completion contexts at `K=2`. Popularity and cosine co-occurrence each measured precision@2 `0.50`, recall@2 `1.00`, NDCG@2 `0.8155`, and catalog coverage `0.75`. This tie is a property of the tiny deterministic fixture, not evidence of seller recommendation quality, model superiority, or real-world purchase behavior.
