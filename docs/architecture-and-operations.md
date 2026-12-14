# Vellora architecture and operations

## Application overview

Vellora is a Flask monolith using Flask-Login, Flask-SQLAlchemy, Flask-Migrate/Alembic, Flask-WTF CSRF protection, Stripe Checkout and Resend.

- **Presentation:** Jinja templates in `templates/`; shared editorial styling in `static/css/brand.css`; brand SVGs in `static/image/brand/`.
- **Application:** `app.py` owns routes, validation, authentication, checkout, affiliate redirects, support messages and admin operations.
- **Data:** SQLAlchemy models in `app.py`; Alembic migrations in `migrations/versions/`.
- **Static assets:** CSS, JavaScript and product images under `static/`.
- **Tests:** automated tests live in `tests/`; run with the repository's configured test command after installing dependencies.

## Important data entities

- `User`: account, contact details, theme and role flags.
- `EmailVerification`: hashed one-time verification code and expiry.
- `Product`: direct or affiliate sale type, currency, merchant, stock and visibility.
- `CartItem`: persistent user/product quantity.
- `Order` and `OrderItem`: immutable purchase snapshot and delivery details.
- `PaymentEvent`: idempotent payment-provider webhook event record.
- `AffiliateClick`: outbound affiliate click record.
- `ContactMessage`: support inbox item and resolution state.

## Local development

Use Python 3.12, install `requirements.txt`, set a local `SECRET_KEY`, then run:

```bash
flask --app app db upgrade
flask --app app run
```

Do not commit database files, environment files, API keys or production customer data.

## Deployment sequence

1. Confirm Render's service points at the intended GitHub repository and production branch.
2. Confirm a managed PostgreSQL database is attached and `DATABASE_URL` is set.
3. Configure a stable random `SECRET_KEY`; do not allow production to use a per-process key.
4. Run `flask --app app db upgrade` before the new application code receives traffic.
5. Confirm the admin Production Readiness panel reports PostgreSQL.
6. Configure and test the Resend sender, Stripe webhook and any other provider integrations before enabling their production features.

## Database backup and restore

Database backups are provider-side operations, not application routes. In Render, inspect the selected Postgres plan and its available backup / recovery features. Enable the appropriate automated backup or point-in-time recovery option and record the retention period.

For a restore drill, restore a recent backup to a separate database, temporarily point a staging deployment at that restored database, apply no destructive migration, and verify that representative users, products and orders can be read. Do not overwrite production during a drill. Mark `DATABASE_BACKUP_CONFIRMED=true` only after the restore has actually succeeded. Revisit the drill periodically and after major schema changes.

## External services and operational boundaries

- **Exchange rates:** `/api/exchange-rates` uses a public USD reference-rate endpoint, cached in-process for six hours. This is for indicative storefront display only. It is not an accounting, settlement or guaranteed quote source.
- **Email:** verification mail uses the configured Resend API key and existing verification sender. Order status notifications additionally require `TRANSACTIONAL_EMAIL_FROM` to be a sender verified by the provider. Provider failures are logged; they do not reverse a committed order.
- **Payments:** Stripe Checkout and webhook configuration must be tested with provider test mode before live use. Premium activation remains intentionally disabled until a verified Premium payment flow exists.
- **Affiliate products:** the retailer controls the final price, availability, checkout, shipping and returns. Keep the required affiliate disclosure visible and use only eligible, compliant links and product assets.
- **Domain and SEO:** set `PUBLIC_SITE_URL` to the final canonical HTTPS origin after domain/DNS setup. Then verify canonical URLs, `/robots.txt` and `/sitemap.xml`, and submit the sitemap to search engines.

## Production checklist still requiring owner/provider action

- Connect managed PostgreSQL and verify the live environment uses it.
- Enable automated backups and complete a restore drill.
- Configure canonical domain and HTTPS.
- Verify the email sender domain and set `TRANSACTIONAL_EMAIL_FROM`.
- Confirm real fulfilment, shipping, returns and refund terms before accepting public direct-sale orders.
- Obtain legal review of the privacy and commerce terms for the jurisdictions served.
- Confirm live payment credentials and webhook configuration before enabling live transactions.
