# SellerOS benchmark dataset registry

SML-03 registers possible **offline research** sources. Neither source is approved for download, redistribution, training, import into SellerOS, or use as seller performance evidence. Raw benchmark bytes, checksums, credentials, and receipts remain outside Git under ignored local storage.

## Approval state

| Registry ID | Source and version | Licence or terms evidence | Current approval | Allowed now |
| --- | --- | --- | --- | --- |
| `uci-online-retail-ii-502` | [UCI Online Retail II dataset 502](https://archive.ics.uci.edu/dataset/502/online+retail+ii), `UCI-502 DOI-10.24432/C5CG6D` | UCI states CC BY 4.0; citation: Chen, D. (2012), *Online Retail II*, DOI 10.24432/C5CG6D | `pending_owner_approval` | Registry/test validation only |
| `kaggle-m5-forecasting-accuracy` | [Kaggle M5 Forecasting - Accuracy data](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data), `competition-data-package` | Kaggle lists the package as subject to competition rules; access requires sign-in and rule acceptance | `terms_review_blocked` | Registry/test validation only |

## Source fit and limitations

UCI Online Retail II contains UK online-retail transactions from December 2009 through December 2011. Its expected workbook is `online_retail_II.xlsx`, with transaction fields `InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`, and `Country`. It can support offline RFM, purchase-history, and fixed-horizon research only. Missing customer IDs, cancellation invoices, transaction-time semantics, and a different retail domain require explicit later adapters and label rules. It has no SellerOS tenant mapping, delivered-order certainty, true cost, stock history, or lead-time facts.

M5 supplies Walmart US product/store daily sales, calendar, and price information. The registered minimum files are `calendar.csv`, `sell_prices.csv`, and `sales_train_validation.csv`; the official package also lists evaluation/submission files. It is useful for demand-forecast research and chronological baseline comparison, but not for proving SellerOS seller accuracy, inventory outcomes, causal effects, or Bangladesh social-commerce behavior. Its competition terms are not approved for this project.

## Manual acquisition gate

Only after explicit owner approval for a specific registry entry:

1. Download manually from its registered official source; never use a scraper, shared credential, or automatic downloader.
2. Keep the package outside Git, under ignored `data/raw/` or an approved local research location.
3. Record the exact acquisition date, source URL, version, reviewer, and one lowercase SHA-256 value per expected file in a local receipt.
4. Run the registry verifier against the received directory before an adapter/training task. It rejects missing files, altered checksums, mismatched receipt metadata, and missing CSV columns.
5. Preserve public benchmark data as research-only. Do not import it into a SellerOS database or show it as live business data.

The UCI workbook requires a later adapter for spreadsheet-column parsing; SML-03 intentionally adds no spreadsheet/ML dependency. M5 cannot progress beyond registry status until its competition rules and owner approval are reviewed.
