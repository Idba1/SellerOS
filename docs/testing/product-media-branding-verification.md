# Product media, store branding, and profile verification

Date: 2026-12-05

## Scope

This verification covers the local academic SellerOS environment only. No Render service, hosted PostgreSQL database, or production seed flag was changed. Existing account and store records were preserved.

## Implemented

- `ProductImage` stores normalized WebP bytes, dimensions, hash, alt text, primary state, and display order under the owning product.
- Authenticated product image list/upload/update/delete/content endpoints enforce the authorized store and a five-image limit. The first image is primary; deleting it promotes the next image.
- Uploads accept JPEG, PNG, and WebP, decode with Pillow, apply EXIF orientation, enforce a 2 MB/2048px limit, normalize to WebP, and never trust a client MIME header alone.
- A reusable frontend `ImageUploader` provides accessible file selection, previews, size/type validation, and busy states. Product details expose a gallery with upload/remove controls; account/store branding workflows remain available.
- `populate_product_images --confirm-local` creates one original illustrative PNG per existing Rupkotha product without reseeding products, orders, customers, inventory, or expenses. It refuses hosted-like database hosts and non-Rupkotha targets.

## Local population evidence

Target verified by exact owner email and store name: `moniraislam793@gmail.com` / `Rupkotha`.

- Products: 80
- Product images: 80
- Primary images: 80
- Second execution: `created=0, skipped=80` (idempotent)
- Images are original deterministic illustrative demo assets generated locally; no external or personal imagery was used.

## Verification commands

- `backend/.venv/Scripts/python.exe backend/manage.py migrate --noinput` — applied catalog `0003_productimage` locally.
- `backend/.venv/Scripts/python.exe backend/manage.py check` — passed.
- `backend/.venv/Scripts/python.exe backend/manage.py test apps.catalog --keepdb` — 33 passed.
- `backend/.venv/Scripts/python.exe backend/manage.py test apps.catalog.tests.test_product_image_api apps.catalog.tests.test_product_api --keepdb` — 8 passed.
- `frontend: npm run build` — TypeScript and Vite build passed.

## Limitations

The local PostgreSQL instance was used for population and verification. Hosted deployment was intentionally not triggered. Product media content requests require the existing authenticated token and are private by design. Browser-level verification of the hosted service is outside this no-deployment task.
