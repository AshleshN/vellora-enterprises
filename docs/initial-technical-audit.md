# Vellora — Initial Technical Audit

Date: 2026-12-13
Repository baseline: `main` at `df45345fe40cbd9a02edac319d3af7aeea1e6ec7`
Working branch: `audit/initial-review`

## Scope and status

This is a preliminary source inspection, not a completed security review or runtime test. The existing application is a Flask project with SQLAlchemy, Flask-Login, Jinja templates, static CSS/JS, and a Stripe integration. Existing pages include home, shopping, product detail, cart, signup/login, settings, premium, and an admin dashboard.

No production code has been changed in this audit commit.

## High-priority findings from the inspected backend

1. **Application initialization order:** `stripe.api_key = app.config["STRIPE_SECRET_KEY"]` appears before `app = Flask(__name__)` and before configuration is loaded. This references `app` before it exists and prevents startup.
2. **Possible syntax corruption in checkout handlers:** the inspected `app.py` response contains literal `[cite: 1]` fragments embedded in Python statements. If those fragments are present in the repository file (rather than introduced by the retrieval layer), the file will not parse. Verify against the raw file and compile it.
3. **Premium entitlement bypass:** `/upgrade` directly sets `is_premium = True` for any logged-in user without verifying a completed payment. This must not be used for real paid access.
4. **Payment confirmation is not trustworthy:** `/payment-success` clears the cart and reports success based on a browser redirect. Payment fulfillment must be based on verified provider events (e.g. signed Stripe webhook) and an idempotent order record.
5. **State-changing GET routes:** cart changes and admin actions are exposed through GET routes. Mutations should use POST/DELETE with CSRF protection and authorization checks.
6. **Secret configuration:** `config.py` contains a development fallback secret key and placeholder Stripe keys. Production must fail safely when required secrets are missing; real secrets must remain in the hosting provider's secret store.
7. **Checkout currency and pricing:** checkout currently hardcodes USD and derives charge amounts from a floating-point product price. Currency, price representation, tax/shipping rules, and whether Vellora is an affiliate storefront or merchant-of-record need an explicit product/business decision before enabling live payments.
8. **Cart validation:** quantities and product availability need server-side validation; prices must be re-read and validated server-side when creating an order.

## Architecture observations

- Flask can remain a reasonable foundation for the current scale; a framework rewrite is not justified by this initial inspection.
- The current data model is minimal: users and products only. A production commerce flow would need explicit order/payment records if Vellora sells directly.
- The repository contains an `instance/database.db` placeholder reported as zero bytes. Production persistence needs a managed database and migrations; do not rely on a local SQLite file for hosted production.
- Product images and affiliate links need validation and a clear content-management workflow.

## Next audit steps

- Fetch and inspect all templates, CSS, JavaScript, and deployment/configuration files.
- Verify the exact raw contents of `app.py` and run syntax/import checks in an isolated environment.
- Map every route to its template and user role; test authentication, authorization, CSRF, and session behavior.
- Review responsive UI, accessibility, input validation, error handling, logging, and dependency health.
- Confirm Vellora's intended commercial model: affiliate referrals, direct sales, or a hybrid. This decision determines whether cart, checkout, payments, orders, and premium subscriptions should exist at all.
- Produce a prioritized implementation plan with acceptance criteria before changing application behavior.

## Safety and release policy

Keep `main` untouched during development. Work on feature branches, add tests, and use pull requests for review. Do not add real credentials, customer data, or payment secrets to the repository. Do not enable live payments or deploy a production release until payment, security, privacy, and legal requirements have been reviewed.
