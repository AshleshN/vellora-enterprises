# Vellora

Vellora is a Flask-based hybrid commerce platform for affiliate products and products sold directly by Vellora.

## Local setup

For Windows development with PostgreSQL installed on your laptop, follow [LOCAL_POSTGRES.md](LOCAL_POSTGRES.md). It covers PostgreSQL installation, a dedicated local database role, Python environment setup, a PowerShell launcher, and backup/restore scripts.

The app intentionally does not run `db.create_all()` on every startup. Schema changes are applied through Flask-Migrate/Alembic so existing records are not silently replaced.

The local launcher stores a stable development-only Flask secret under the current Windows user profile and asks for the local PostgreSQL password at startup. It does not write credentials into the repository.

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

The public deployment must use a database with persistent storage. Set `DATABASE_URL` and a long random `SECRET_KEY` in the hosting environment. Never store production database files or secrets in Git.

Deployments must run `flask --app app db upgrade` against the existing database before serving traffic. Configure automated database backups with the database provider, retain multiple restore points, and periodically test restoring a backup into a separate database. A backup is not proven until a restore has been tested.

The laptop PostgreSQL setup described in [LOCAL_POSTGRES.md](LOCAL_POSTGRES.md) is for local development only. It is not a public production database: it is unavailable whenever the laptop or PostgreSQL service is off, and Render cannot connect to the laptop's `localhost`.

The application uses separate database rows for each user; one user's registration does not replace another user's record. Shopping carts are stored as database rows linked to the signed-in user, so they persist across sessions and devices. Each cart item has a unique user/product pair.

## Product and commerce data model

Products now have an explicit sales type (`direct` or `affiliate`), currency, SKU, category, merchant, active status and optional stock quantity. Existing products with a retailer URL are migrated as affiliate products; other existing products remain direct-sale products. Existing prices retain their prior USD interpretation.

Affiliate products link to an HTTPS retailer destination and are tracked as outbound clicks; they never enter Vellora's cart. Direct-sale products use the Vellora cart. Checkout collects the buyer's name, phone number and delivery address before payment. For INR orders, buyers can select UPI, card or Cash on Delivery (COD); COD adds a fixed ₹14 handling fee. Non-INR orders use card. The server rebuilds line items and totals from current product records, and a signed payment webhook confirms orders and clears the buyer's persistent cart. The browser success page never marks an order paid. UPI availability depends on the Stripe account's India eligibility and the live payment configuration.

## Current implementation notes

- New signup and email verification are implemented.
- Customers can view their recent orders in an account order-history page.
- Admins can mark pending COD orders delivered or cancel them; cancellation returns reserved finite stock once.
- Checkout submissions use a per-form idempotency token, and Stripe session creation uses a matching idempotency key to reduce duplicate orders on retries.
- Existing accounts without a verification record remain recognized as legacy verified accounts.
- CSRF protection is enabled for POST forms.
- Admin and cart mutations use POST rather than GET.
- Premium activation remains disabled until its own verified payment flow is built.
- Checkout requires `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET`; configure a Stripe webhook endpoint at `/payment-webhook` for `checkout.session.completed` before enabling live payments.
- UPI and COD are offered only for INR orders. COD orders are saved as awaiting collection and reserve finite stock when placed. COD adds ₹14 to the order total. Admins must mark the COD order delivered or cancel it; cancellation restores reserved stock. Stripe must have UPI enabled and be eligible for the merchant account. Use Stripe test mode and webhook testing before any live transaction.
- Checkout captures delivery details and saves them with the order. Card and UPI credentials are collected only by the payment provider.
- Never commit SMTP, Stripe, database, or application secrets.

## Brand, content and customer support

- Public pages: About, Contact, Privacy, Terms, Shipping and Returns.
- Contact form submissions are stored in the database and appear in the admin dashboard inbox. Resolve or reopen them from the inbox.
- Product management supports editing product details, hiding/publishing listings, and deletion from the admin catalogue.
- The shared site footer links to the public information pages. The SVG wordmark and favicon live under `static/image/brand/`.
- Search metadata is set in the shared layout. `/robots.txt` and `/sitemap.xml` are generated by the application; the sitemap includes active product pages.

## Live currency display

The currency selector requests `/api/exchange-rates`, which retrieves USD reference rates from the public open.er-api.com endpoint and caches them in-process for six hours. This is an indicative display conversion only; checkout continues to charge the product's stored currency and amount. The rate endpoint may be unavailable, and the UI then leaves prices in their original currency. Do not use these indicative rates for accounting, settlement or guaranteed quotes.

## Transactional order emails

Set `RESEND_API_KEY` and `TRANSACTIONAL_EMAIL_FROM` in the hosting environment. The sender must be verified with the email provider before production sending. The application attempts order-received, payment-confirmed, delivered and cancelled notifications; an email-provider failure is logged and does not reverse an order. Keep email verification sender configuration separate until the production sending domain is verified.

## Production operations checklist

1. Connect a production PostgreSQL database with persistent storage and confirm the deployed service reports PostgreSQL in the admin Production Readiness section.
2. Run `flask --app app db upgrade` on deploy before serving the updated app.
3. Enable automated backups or point-in-time recovery in the database provider according to the selected plan. Keep a retention window appropriate for the store.
4. Perform a restore drill into a separate database and verify that users, products and orders are present. Only then set `DATABASE_BACKUP_CONFIRMED=true`.
5. Configure a stable `SECRET_KEY`, `PUBLIC_SITE_URL`, Resend sender and other production secrets in the hosting environment; never commit secrets.
6. For a custom domain, add it in the hosting provider, configure DNS as instructed, enforce HTTPS, then set `PUBLIC_SITE_URL` to the canonical HTTPS origin and verify the sender domain with Resend.
7. Submit the final sitemap URL to search engine webmaster tools after the custom domain is live.

The repository cannot create or verify database backups, restore points, DNS records, domain ownership or sender authentication on its own. Those provider-side steps must be completed in the relevant dashboards.
