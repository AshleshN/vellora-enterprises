# Vellora

Vellora is a Flask-based hybrid commerce platform for affiliate products and products sold directly by Vellora.

## Local setup

1. Use Python 3.12.
2. Install dependencies: `python -m pip install -r requirements.txt`.
3. Set a stable local `SECRET_KEY` and your database URL in environment variables.
4. Apply database migrations: `flask --app app db upgrade`.
5. Start the development server: `flask --app app run`.

The app intentionally does not run `db.create_all()` on every startup. Schema changes are applied through Flask-Migrate/Alembic so existing records are not silently replaced.

## Email verification

New accounts require a six-digit email code. Configure SMTP using environment variables; do not commit credentials:

- `MAIL_SERVER`
- `MAIL_PORT` (587 for STARTTLS, commonly 465 for SSL)
- `MAIL_USE_TLS` (`true` for STARTTLS)
- `MAIL_USE_SSL` (`true` for implicit SSL; do not enable both modes)
- `MAIL_USERNAME`
- `MAIL_PASSWORD`
- `MAIL_DEFAULT_SENDER` (optional; defaults to the username)
- `EMAIL_VERIFICATION_TTL_MINUTES` (defaults to 10)

Gmail, Outlook, Yahoo and transactional providers can be used if SMTP access is enabled for the sending account. Use a provider-issued app password or SMTP credential where required. Store it only in the hosting provider's secret/environment settings.

To designate the initial administrator, set `INITIAL_ADMIN_EMAIL` to the exact email address before that person signs up. That account receives admin privileges only after its email verification succeeds. Do not use an address that is not controlled by the site owner.

## Production data durability

Use a managed PostgreSQL database with persistent storage. Set `DATABASE_URL` and a long random `SECRET_KEY` in the hosting environment. Never store production database files or secrets in Git.

Deployments must run `flask --app app db upgrade` against the existing database before serving traffic. Configure automated database backups with the database provider, retain multiple restore points, and periodically test restoring a backup into a separate database. A backup is not proven until a restore has been tested.

The application uses separate database rows for each user; one user's registration does not replace another user's record. Shopping carts are stored as database rows linked to the signed-in user, so they persist across sessions and devices. Each cart item has a unique user/product pair.

## Product and commerce data model

Products now have an explicit sales type (`direct` or `affiliate`), currency, SKU, category, merchant, active status and optional stock quantity. Existing products with a retailer URL are migrated as affiliate products; other existing products remain direct-sale products. Existing prices retain their prior USD interpretation.

Affiliate products link to an HTTPS retailer destination and are tracked as outbound clicks; they never enter Vellora's cart. Direct-sale products use the Vellora cart. The schema now includes order, order-item and payment-event records so future payment handling can be verified and made idempotent. Checkout remains disabled until that payment flow is implemented and tested.

The currency selector currently uses static indicative exchange rates for display only; those rates are not live and must be replaced with a reliable rate source before relying on converted display prices.

## Current implementation notes

- New signup and email verification are implemented.
- Existing accounts without a verification record remain recognized as legacy verified accounts.
- CSRF protection is enabled for POST forms.
- Admin and cart mutations use POST rather than GET.
- Premium activation and checkout are temporarily disabled until payment/order verification is complete.
- Never commit SMTP, Stripe, database, or application secrets.
