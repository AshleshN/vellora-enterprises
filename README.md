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

The application uses separate database rows for each user; one user's registration does not replace another user's record. Shopping carts are currently session-based and will be moved into user-linked database records during the commerce/data-model phase.

## Current implementation notes

- New signup and email verification are implemented.
- Existing accounts without a verification record remain recognized as legacy verified accounts.
- CSRF protection is enabled for POST forms.
- Admin and cart mutations use POST rather than GET.
- Premium activation and checkout are temporarily disabled until payment/order verification is complete.
- Never commit SMTP, Stripe, database, or application secrets.
