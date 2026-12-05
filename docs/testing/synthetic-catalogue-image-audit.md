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

## Category correction manifest (owner approval required)

The deterministic seed cycles categories independently of names. The 20-name pattern is repeated four times; 68/80 rows are semantically mismatched. The two currently aligned names are Jamdani Saree → Women’s Fashion and Printed Three Piece → Traditional Clothing.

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

The category list above is a proposed manifest only. Applying it to persistent Rupkotha records requires explicit owner approval and a separate data-change task. Any future image replacement must preserve the existing user-uploaded Aloe Vera WebP unless the owner explicitly authorizes replacement. No correction is silently applied here.

## Reusable verification

The authenticated Playwright evidence run now waits for every catalogue/detail thumbnail to leave the loading state, verifies decoded image elements, and captures sanitized account headers. Evidence is recorded in `docs/testing/review-03-*.png`.
