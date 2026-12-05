# Synthetic catalogue image and category audit

Date: 2026-12-06  
Mode: LOCAL_ONLY, read-only inspection of `selleros_dev` / `Rupkotha`

## Scope and evidence

The audit inspected the existing synthetic catalogue by product name, category, image metadata and authenticated browser retrieval. No migration, seed, upload, replacement, deletion or other database write was performed.

| Check | Result |
| --- | --- |
| Products | 80 |
| Products with at least one image | 80/80 |
| Image records | 81 total |
| Generated catalogue images | 80 PNG records, 720×480, deterministic generic renderer |
| Additional gallery image | 1 existing 750×1000 WebP on Aloe Vera Skincare Set; not overwritten |
| Missing/failed retrievals | None after settled authenticated browser capture |
| External licensing | No external image source is referenced by the seed renderer; generated assets are synthetic |

The generated renderer uses a generic geometric illustration (circle and rectangle). It is therefore not a semantically representative product photograph. This is a presentation limitation, not a missing-media failure.

## Category correction manifest (applied under owner authorization)

The deterministic seed cycles categories independently of names. The 20-name pattern is repeated four times. The initial audit estimated 68 mismatches, but the apply-time row-level comparison found 72/80 mismatched rows; only Jamdani Saree and Printed Three Piece families were aligned across all suffixes.

| Product name | Current category | Proposed category |
| --- | --- | --- |
| Cotton Saree | Men’s Fashion | Women’s Fashion / Traditional Clothing |
| Embroidered Kurti | Jewelry | Women’s Fashion / Traditional Clothing |
| Salwar Kameez | Bags & Accessories | Traditional Clothing |
| Chiffon Hijab | Beauty & Skincare | Women’s Fashion |
| Cotton Panjabi | Footwear | Men’s Fashion / Traditional Clothing |
| Casual T-shirt | Home & Lifestyle | Women’s/Men’s Fashion |
| Women’s Handbag | Electronics Accessories | Bags & Accessories |
| Leather Wallet | Gifts & Lifestyle | Bags & Accessories |
| Fashion Earrings | Women’s Fashion | Jewelry |
| Bangles | Men’s Fashion | Jewelry |
| Sneakers | Traditional Clothing | Footwear |
| Sandals | Jewelry | Footwear |
| Phone Cover | Bags & Accessories | Electronics Accessories |
| Wireless Earbuds | Beauty & Skincare | Electronics Accessories |
| Kitchen Accessories | Footwear | Home & Lifestyle |
| Aloe Vera Skincare Set | Home & Lifestyle | Beauty & Skincare |
| Eid Gift Box | Electronics Accessories | Gifts & Lifestyle |
| Desk Organizer | Gifts & Lifestyle | Home & Lifestyle |

The pre-change comparison found 72 mismatches (the earlier 68-row estimate did not
count every repeated suffix). The owner-authorized correction applied the mapping
above to all 80 `RUP-SYN-P-*` rows. Product IDs, names, SKUs, prices, costs,
variants, inventory, orders, customers, expenses and notifications were not
rewritten.

## Final local correction evidence (2026-12-06)

| Check | Before | After |
| --- | ---: | ---: |
| Scoped products | 80 | 80 |
| Category mismatches | 72 | 0 |
| Product-image records | 81 | 81 |
| Unique image hashes | 81 | 81 |
| Generated primary media | 80 generic PNGs (720×480) | 80 deterministic semantic WebP illustrations (960×640) |
| Existing Aloe Vera gallery WebP | hash `8cd6dc5b…db8a82d` | unchanged, same hash |
| Variants / customers / orders / items | 120 / 400 / 2,000 / 3,999 | unchanged |
| Stock / movements / expenses | 160 / 3,760 / 250 | unchanged |
| Expense total | BDT 2,275,875.00 | unchanged |

The replacement assets are original deterministic vector-like illustrations
generated locally from approximately 20 product families, with four palette
variations. They contain no external URLs or marketplace photographs and are
labelled as synthetic representative imagery in `alt_text`. Existing user media
was excluded by MIME, dimensions and exact `RUP-SYN-P-*` scope checks. The
private rollback manifest is written under ignored `backend/var/catalogue-correction/`
and is not committed.

The idempotent command is:

```text
python manage.py correct_synthetic_catalogue --dry-run
python manage.py correct_synthetic_catalogue --apply --confirm-local
```

The first command now reports `category_changes=0` and
`generated_media_replacements=0`. Focused Django tests passed 9/9, and the
authenticated localhost Playwright run passed all 11 routes with decoded
catalogue/detail media and no unexpected responses. Updated sanitized evidence
is recorded in `docs/testing/review-03-products-1440.png` and
`docs/testing/review-03-product-detail-1440.png`.

## Reusable verification

The authenticated Playwright evidence run now waits for every catalogue/detail thumbnail to leave the loading state, verifies decoded image elements, and captures sanitized account headers. Evidence is recorded in `docs/testing/review-03-*.png`.
