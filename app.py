import os
import json
import time
import html
import urllib.request
import stripe
import secrets
import hashlib
import hmac
import resend
from datetime import datetime, timedelta
from urllib.parse import urlparse
from functools import wraps
from flask import Flask, render_template, redirect, url_for, request, flash, session, jsonify, Response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect
from flask_migrate import Migrate
from config import Config

app = Flask(__name__)
app.config.from_object(Config)
if app.config["STRIPE_SECRET_KEY"]:
    stripe.api_key = app.config["STRIPE_SECRET_KEY"]

db = SQLAlchemy(app)
migrate = Migrate(app, db)
login_manager = LoginManager(app)
login_manager.login_view = "login"
csrf = CSRFProtect(app)

# =======================
# DATABASE MODELS
# =======================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    contact = db.Column(db.String(20))
    theme = db.Column(db.String(20), default="dark")
    is_premium = db.Column(db.Boolean, default=False)
    is_admin = db.Column(db.Boolean, default=False)


class EmailVerification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), unique=True, nullable=False)
    code_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    sent_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    resend_count = db.Column(db.Integer, nullable=False, default=0)
    verified_at = db.Column(db.DateTime)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    price = db.Column(db.Float, nullable=False)
    image = db.Column(db.String(300))
    affiliate_link = db.Column(db.String(500))
    description = db.Column(db.Text)
    sale_type = db.Column(db.String(20), nullable=False, default="direct", server_default="direct")
    currency = db.Column(db.String(3), nullable=False, default="USD", server_default="USD")
    sku = db.Column(db.String(80), unique=True)
    category = db.Column(db.String(80), nullable=False, default="general", server_default="general")
    merchant_name = db.Column(db.String(120))
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default="1")
    stock_quantity = db.Column(db.Integer)
    rating = db.Column(db.Float)
    rating_count = db.Column(db.Integer)


class AffiliateClick(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id", ondelete="SET NULL"))
    clicked_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    referrer_user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))


class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id", ondelete="CASCADE"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    user = db.relationship("User", backref=db.backref("cart_items", cascade="all, delete-orphan"))
    product = db.relationship("Product")
    __table_args__ = (db.UniqueConstraint("user_id", "product_id", name="uq_cart_user_product"),)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="RESTRICT"), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    currency = db.Column(db.String(3), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    stripe_checkout_session_id = db.Column(db.String(255), unique=True)
    stripe_payment_intent_id = db.Column(db.String(255), unique=True)
    buyer_name = db.Column(db.String(120), nullable=False, default="")
    phone = db.Column(db.String(25), nullable=False, default="")
    address_line1 = db.Column(db.String(200), nullable=False, default="")
    address_line2 = db.Column(db.String(200))
    city = db.Column(db.String(100), nullable=False, default="")
    state = db.Column(db.String(100), nullable=False, default="")
    postal_code = db.Column(db.String(20), nullable=False, default="")
    country = db.Column(db.String(2), nullable=False, default="IN")
    payment_method = db.Column(db.String(20), nullable=False, default="card")
    cod_fee = db.Column(db.Float, nullable=False, default=0.0)
    checkout_token = db.Column(db.String(64), unique=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    items = db.relationship("OrderItem", backref="order", cascade="all, delete-orphan")


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id", ondelete="SET NULL"))
    product_name = db.Column(db.String(200), nullable=False)
    sku = db.Column(db.String(80))
    unit_price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(3), nullable=False)


class PaymentEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    provider_event_id = db.Column(db.String(255), unique=True, nullable=False)
    event_type = db.Column(db.String(120), nullable=False)
    received_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id", ondelete="SET NULL"))


class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_resolved = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# =======================
# HELPERS & DECORATORS
# =======================

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("Admin privileges required.", "error")
            return redirect(url_for("home"))
        return f(*args, **kwargs)
    return decorated_function

def get_cart():
    if current_user.is_authenticated:
        rows = CartItem.query.filter_by(user_id=current_user.id).all()
        return {str(row.product_id): row.quantity for row in rows}
    cart = session.get("cart")
    if not isinstance(cart, dict):
        cart = {}
        session["cart"] = cart
    return cart


def save_cart(cart):
    if current_user.is_authenticated:
        existing_rows = {
            str(item.product_id): item
            for item in CartItem.query.filter_by(user_id=current_user.id).all()
        }
        for product_id, item in existing_rows.items():
            if product_id not in cart:
                db.session.delete(item)
        for product_id, quantity in cart.items():
            try:
                pid, qty = int(product_id), max(1, min(int(quantity), 99))
            except (TypeError, ValueError):
                continue
            product = db.session.get(Product, pid)
            if not product or not product.is_active or product.sale_type != "direct":
                continue
            if product_id in existing_rows:
                existing_rows[product_id].quantity = qty
            else:
                db.session.add(CartItem(user_id=current_user.id, product_id=pid, quantity=qty))
        db.session.commit()
    else:
        session["cart"] = cart
        session.modified = True


def send_transactional_email(recipient, subject, text_body, html_body):
    sender = app.config.get("TRANSACTIONAL_EMAIL_FROM")
    if not app.config.get("RESEND_API_KEY") or not sender:
        app.logger.info("Transactional email skipped: configure RESEND_API_KEY and TRANSACTIONAL_EMAIL_FROM.")
        return False
    try:
        resend.api_key = app.config["RESEND_API_KEY"]
        result = resend.Emails.send({"from": sender, "to": [recipient], "subject": subject,
                                     "text": text_body, "html": html_body})
        email_id = result.get("id") if isinstance(result, dict) else getattr(result, "id", None)
        if not email_id:
            raise RuntimeError("Email provider did not return an ID.")
        return True
    except Exception:
        app.logger.exception("Transactional email delivery failed")
        return False


def notify_order_status(order, status_label):
    user = db.session.get(User, order.user_id)
    if not user:
        return
    greeting = html.escape(order.buyer_name or user.name)
    subject = f"Vellora order #{order.id}: {status_label}"
    body = (f"Hello {order.buyer_name or user.name}, your Vellora order #{order.id} is now "
            f"{status_label.lower()}. Order total: {order.currency} {order.total_amount:.2f}.")
    markup = (f"<p>Hello {greeting},</p><p>Your Vellora order <strong>#{order.id}</strong> is now "
              f"<strong>{html.escape(status_label.lower())}</strong>.</p>"
              f"<p>Order total: {html.escape(order.currency)} {order.total_amount:.2f}</p>"
              "<p>Thank you for choosing Vellora.</p>")
    send_transactional_email(user.email, subject, body, markup)


def send_verification_email(recipient, code):
    # Use Resend's official SDK rather than a raw urllib request.
    api_key = app.config.get("RESEND_API_KEY") or app.config.get("MAIL_PASSWORD")
    sender = app.config.get("MAIL_DEFAULT_SENDER") or "onboarding@resend.dev"
    if not api_key:
        raise RuntimeError("Resend API key is not configured.")

    resend.api_key = api_key
    payload = {
        "from": sender,
        "to": [recipient],
        "subject": "Your Vellora verification code",
        "text": (
            f"Your Vellora verification code is {code}. "
            "It expires in 10 minutes. If you did not request this, ignore this email."
        ),
        "html": (
            "<div style='font-family:Arial,sans-serif;max-width:480px;margin:auto'>"
            "<h2>Your Vellora verification code</h2>"
            f"<p style='font-size:28px;font-weight:700;letter-spacing:6px'>{code}</p>"
            "<p>This code expires in 10 minutes. If you did not request it, ignore this email.</p>"
            "</div>"
        ),
    }
    try:
        result = resend.Emails.send(payload)
        email_id = result.get("id") if isinstance(result, dict) else getattr(result, "id", None)
        if not email_id:
            raise RuntimeError("Resend did not return an email ID.")
        app.logger.info("Verification email accepted by Resend (id=%s)", email_id)
    except Exception:
        app.logger.exception("Resend SDK failed to send the verification email")
        raise RuntimeError("Resend could not accept the verification email.") from None


def verification_digest(code):
    return hmac.new(
        app.config["SECRET_KEY"].encode("utf-8"),
        code.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


def user_email_is_verified(user):
    record = EmailVerification.query.filter_by(user_id=user.id).first()
    # Accounts created before verification was introduced remain usable.
    return record is None or record.verified_at is not None


def issue_verification_code(user, is_resend=False):
    now = datetime.utcnow()
    record = EmailVerification.query.filter_by(user_id=user.id).first()
    if record and record.verified_at:
        return "verified"
    if record and (now - record.sent_at).total_seconds() < 60:
        return "cooldown"
    if record and record.sent_at <= now - timedelta(hours=24):
        record.resend_count = 0
    if record and record.sent_at > now - timedelta(hours=24) and record.resend_count >= 5:
        return "limit"

    code = f"{secrets.randbelow(1_000_000):06d}"
    if record is None:
        record = EmailVerification(user_id=user.id, code_hash=verification_digest(code),
                                   expires_at=now + timedelta(minutes=app.config["EMAIL_VERIFICATION_TTL_MINUTES"]),
                                   sent_at=now, attempts=0, resend_count=0)
        db.session.add(record)
    else:
        record.code_hash = verification_digest(code)
        record.expires_at = now + timedelta(minutes=app.config["EMAIL_VERIFICATION_TTL_MINUTES"])
        record.sent_at = now
        record.attempts = 0
        record.resend_count = record.resend_count + 1 if is_resend else record.resend_count
    db.session.commit()
    try:
        send_verification_email(user.email, code)
    except Exception:
        app.logger.exception("Verification email delivery failed")
        return "delivery_error"
    return "sent"


# =======================
# ROUTES
# =======================

@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "vellora"})

@app.route("/")
def home():
    return render_template("home.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()
        if (len(name) < 2 or len(name) > 120 or "@" not in email or len(email) > 120
                or len(subject) < 3 or len(subject) > 160 or len(message) < 10 or len(message) > 5000):
            flash("Please check the details and write a message between 10 and 5,000 characters.", "error")
            return redirect(url_for("contact"))
        db.session.add(ContactMessage(name=name, email=email, subject=subject, message=message))
        db.session.commit()
        flash("Your message has been received. The Vellora team will review it.", "success")
        return redirect(url_for("contact"))
    return render_template("contact.html")


@app.route("/policies/<slug>")
def policy_page(slug):
    if slug not in {"privacy", "terms", "shipping", "returns"}:
        return "Page not found", 404
    return render_template("policy.html", policy=slug)


@app.route("/sitemap.xml")
def sitemap():
    pages = ["home", "about", "contact", "shopping"]
    root = (app.config.get("PUBLIC_SITE_URL") or request.url_root).rstrip("/")
    urls = [root + url_for(page) for page in pages]
    urls += [root + url_for("product_detail", product_id=p.id)
             for p in Product.query.filter_by(is_active=True).all()]
    return Response(render_template("sitemap.xml", urls=urls), mimetype="application/xml")


@app.route("/robots.txt")
def robots():
    root = (app.config.get("PUBLIC_SITE_URL") or request.url_root).rstrip("/")
    body = ("User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /settings\n"
            "Disallow: /cart\nDisallow: /checkout\nSitemap: " + root + "/sitemap.xml\n")
    return Response(body, mimetype="text/plain")


_exchange_rate_cache = {"rates": None, "fetched_at": None, "expires_at": 0}


@app.route("/api/exchange-rates")
def exchange_rates():
    now = time.time()
    if _exchange_rate_cache["rates"] and now < _exchange_rate_cache["expires_at"]:
        return jsonify({"base": "USD", "rates": _exchange_rate_cache["rates"],
                        "fetched_at": _exchange_rate_cache["fetched_at"], "source": "open.er-api.com"})
    try:
        req = urllib.request.Request("https://open.er-api.com/v6/latest/USD",
                                     headers={"User-Agent": "Vellora/1.0 currency-display"})
        with urllib.request.urlopen(req, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if payload.get("result") != "success" or not isinstance(payload.get("rates"), dict):
            raise ValueError("Invalid exchange-rate response.")
        allowed = {"USD", "INR", "EUR", "GBP"}
        rates = {key: float(value) for key, value in payload["rates"].items()
                 if key in allowed and float(value) > 0}
        if not allowed.issubset(rates):
            raise ValueError("A supported currency is missing.")
        _exchange_rate_cache.update({"rates": rates, "fetched_at": payload.get("time_last_update_utc"),
                                     "expires_at": now + 21600})
        return jsonify({"base": "USD", "rates": rates,
                        "fetched_at": _exchange_rate_cache["fetched_at"], "source": "open.er-api.com"})
    except Exception:
        app.logger.exception("Live exchange-rate lookup failed")
        if _exchange_rate_cache["rates"]:
            return jsonify({"base": "USD", "rates": _exchange_rate_cache["rates"],
                            "fetched_at": _exchange_rate_cache["fetched_at"], "source": "cached", "stale": True})
        return jsonify({"error": "rates_unavailable"}), 503

@app.route("/shopping")
def shopping():
    products = Product.query.filter_by(is_active=True).order_by(Product.id.desc()).all()
    click_rows = (db.session.query(AffiliateClick.product_id, db.func.count(AffiliateClick.id))
                  .filter(AffiliateClick.product_id.isnot(None))
                  .group_by(AffiliateClick.product_id).all())
    sales_rows = (db.session.query(OrderItem.product_id, db.func.coalesce(db.func.sum(OrderItem.quantity), 0))
                  .join(Order, Order.id == OrderItem.order_id)
                  .filter(Order.status.in_(("paid", "shipped", "delivered", "cod_delivered")), OrderItem.product_id.isnot(None))
                  .group_by(OrderItem.product_id).all())
    popularity = {product.id: 0 for product in products}
    for product_id, clicks in click_rows:
        if product_id in popularity:
            popularity[product_id] += int(clicks or 0)
    for product_id, units in sales_rows:
        if product_id in popularity:
            popularity[product_id] += int(units or 0)
    return render_template("shopping.html", products=products, popularity=popularity)

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = Product.query.filter_by(id=product_id, is_active=True).first_or_404()
    related_products = Product.query.filter(Product.id != product.id, Product.is_active.is_(True)).limit(4).all()
    return render_template("product_detail.html", product=product, related_products=related_products)

@app.route("/premium")
@login_required
def premium():
    return render_template("premium.html", locked=not current_user.is_premium)

@app.route("/upgrade", methods=["POST"])
@login_required
def upgrade():
    flash("Premium activation is temporarily unavailable while secure payment verification is being implemented.", "info")
    return redirect(url_for("premium"))

# Cart Management
@app.route("/cart")
@login_required
def cart():
    cart_dict = get_cart()
    cart_items = []
    total = 0.0

    for product_id_str, quantity in list(cart_dict.items()):
        product = db.session.get(Product, int(product_id_str))
        if product and product.is_active and product.sale_type == "direct":
            quantity = max(1, min(int(quantity), 99))
            subtotal = product.price * quantity
            total += subtotal
            cart_items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": round(subtotal, 2)
            })
        else:
            cart_dict.pop(product_id_str, None)
            save_cart(cart_dict)

    return render_template("cart.html", cart=cart_items, total=round(total, 2))

@app.route("/add-to-cart/<int:product_id>", methods=["POST"])
@login_required
def add_to_cart(product_id):
    product = Product.query.filter_by(id=product_id, is_active=True).first_or_404()
    if product.sale_type != "direct":
        flash("Affiliate products are purchased on the retailer's website.", "info")
        return redirect(url_for("product_detail", product_id=product.id))
    cart_dict = get_cart()
    for existing_id in cart_dict:
        existing = db.session.get(Product, int(existing_id))
        if existing and existing.currency != product.currency:
            flash("Your cart can contain products in one currency at a time.", "error")
            return redirect(url_for("cart"))
    if product.stock_quantity is not None and cart_dict.get(str(product_id), 0) >= product.stock_quantity:
        flash("The available stock limit has been reached.", "error")
        return redirect(url_for("product_detail", product_id=product.id))
    pid = str(product_id)
    cart_dict[pid] = min(int(cart_dict.get(pid, 0)) + 1, 99)
    save_cart(cart_dict)
    flash("Item added to cart", "success")
    return redirect(url_for("cart"))

@app.route("/increase-cart/<int:product_id>", methods=["POST"])
@login_required
def increase_cart(product_id):
    Product.query.filter_by(id=product_id, is_active=True, sale_type="direct").first_or_404()
    cart_dict = get_cart()
    pid = str(product_id)
    if pid in cart_dict:
        product = db.session.get(Product, product_id)
        if product.stock_quantity is not None and cart_dict[pid] >= product.stock_quantity:
            flash("The available stock limit has been reached.", "error")
        else:
            cart_dict[pid] = min(int(cart_dict[pid]) + 1, 99)
            save_cart(cart_dict)
    return redirect(url_for("cart"))

@app.route("/decrease-cart/<int:product_id>", methods=["POST"])
@login_required
def decrease_cart(product_id):
    Product.query.filter_by(id=product_id, sale_type="direct").first_or_404()
    cart_dict = get_cart()
    pid = str(product_id)
    if pid in cart_dict:
        cart_dict[pid] -= 1
        if cart_dict[pid] <= 0:
            cart_dict.pop(pid, None)
        save_cart(cart_dict)
    return redirect(url_for("cart"))

@app.route("/remove-from-cart/<int:product_id>", methods=["POST"])
@login_required
def remove_from_cart(product_id):
    Product.query.filter_by(id=product_id, sale_type="direct").first_or_404()
    cart_dict = get_cart()
    cart_dict.pop(str(product_id), None)
    save_cart(cart_dict)
    flash("Item removed from cart", "info")
    return redirect(url_for("cart"))

@app.route("/affiliate/<int:product_id>")
def affiliate_redirect(product_id):
    product = Product.query.filter_by(id=product_id, is_active=True, sale_type="affiliate").first_or_404()
    target = (product.affiliate_link or "").strip()
    parsed = urlparse(target)
    if parsed.scheme != "https" or not parsed.netloc:
        flash("This retailer link is not available right now.", "error")
        return redirect(url_for("product_detail", product_id=product.id))
    db.session.add(AffiliateClick(product_id=product.id,
                                  referrer_user_id=current_user.id if current_user.is_authenticated else None))
    db.session.commit()
    return redirect(target)


@app.route("/checkout", methods=["GET"])
@login_required
def checkout():
    cart_dict = get_cart()
    products = []
    currency = None
    total = 0
    for product_id, quantity in cart_dict.items():
        product = db.session.get(Product, int(product_id))
        if not product or not product.is_active or product.sale_type != "direct":
            continue
        if currency and currency != product.currency:
            flash("Your cart contains more than one currency. Remove items until one currency remains.", "error")
            return redirect(url_for("cart"))
        currency = product.currency
        quantity = max(1, min(int(quantity), 99))
        if product.stock_quantity is not None and quantity > product.stock_quantity:
            flash(f"Only {product.stock_quantity} units of {product.name} are currently available.", "error")
            return redirect(url_for("cart"))
        products.append((product, quantity))
        total += product.price * quantity
    if not products:
        flash("Your cart is empty.", "info")
        return redirect(url_for("cart"))
    session.setdefault("checkout_token", secrets.token_urlsafe(32))
    cod_fee = 14.0 if currency == "INR" else 0.0
    return render_template("checkout.html", items=products, total=round(total, 2), currency=currency, cod_fee=cod_fee, checkout_token=session["checkout_token"])


@app.route("/create-checkout-session", methods=["POST"])
@login_required
def create_checkout_session():
    cart_dict = get_cart()
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    address1 = request.form.get("address_line1", "").strip()
    address2 = request.form.get("address_line2", "").strip()
    city = request.form.get("city", "").strip()
    state = request.form.get("state", "").strip()
    postal = request.form.get("postal_code", "").strip()
    country = request.form.get("country", "IN").strip().upper()
    payment_method = request.form.get("payment_method", "card").strip().lower()
    checkout_token = request.form.get("checkout_token", "").strip()
    if checkout_token:
        previous_order = Order.query.filter_by(user_id=current_user.id, checkout_token=checkout_token).first()
        if previous_order:
            if previous_order.payment_method == "cod" and previous_order.status == "cod_pending":
                return redirect(url_for("order_confirmation", order_id=previous_order.id))
            return redirect(url_for("orders"))
    if not checkout_token or checkout_token != session.get("checkout_token"):
        flash("This checkout form has expired. Please review your cart and try again.", "error")
        return redirect(url_for("checkout"))
    if not all([name, phone, address1, city, state, postal]) or not phone.replace("+", "").replace("-", "").replace(" ", "").isdigit():
        flash("Enter your name, valid phone number and complete delivery address.", "error")
        return redirect(url_for("checkout"))
    if len(phone) < 10 or len(phone) > 16 or len(postal) > 20 or len(country) != 2:
        flash("Check your phone number, postal code and country.", "error")
        return redirect(url_for("checkout"))
    if payment_method not in {"card", "upi", "cod"}:
        flash("Choose a supported payment option.", "error")
        return redirect(url_for("checkout"))

    products = []
    currency = None
    subtotal_minor = 0
    for product_id, quantity in cart_dict.items():
        product = db.session.get(Product, int(product_id))
        if not product or not product.is_active or product.sale_type != "direct":
            flash("Your cart contains an unavailable item. Please review it.", "error")
            return redirect(url_for("cart"))
        quantity = max(1, min(int(quantity), 99))
        if product.stock_quantity is not None and quantity > product.stock_quantity:
            flash(f"Only {product.stock_quantity} units of {product.name} are available.", "error")
            return redirect(url_for("cart"))
        if currency and currency != product.currency:
            flash("All items in one order must use the same currency.", "error")
            return redirect(url_for("cart"))
        currency = product.currency
        unit_minor = int(round(float(product.price) * 100))
        if unit_minor <= 0:
            flash("One of the product prices is invalid. Please contact support.", "error")
            return redirect(url_for("cart"))
        subtotal_minor += unit_minor * quantity
        products.append((product, quantity, unit_minor))
    if not products or subtotal_minor <= 0:
        flash("Your cart is empty or its total is invalid.", "error")
        return redirect(url_for("cart"))

    if payment_method in {"upi", "cod"} and currency != "INR":
        flash("UPI and Cash on Delivery are available only for INR orders.", "error")
        return redirect(url_for("checkout"))
    cod_fee_minor = 1400 if payment_method == "cod" else 0
    total_minor = subtotal_minor + cod_fee_minor

    order = Order(
        user_id=current_user.id, status="cod_pending" if payment_method == "cod" else "pending",
        currency=currency, total_amount=total_minor / 100, buyer_name=name, phone=phone,
        address_line1=address1, address_line2=address2 or None,
        city=city, state=state, postal_code=postal, country=country,
        payment_method=payment_method, cod_fee=cod_fee_minor / 100,
        checkout_token=checkout_token
    )
    for product, quantity, _ in products:
        order.items.append(OrderItem(
            product_id=product.id, product_name=product.name, sku=product.sku,
            unit_price=product.price, quantity=quantity, currency=currency
        ))
    db.session.add(order)
    db.session.flush()

    if payment_method == "cod":
        # Reserve finite stock when the COD order is accepted to avoid overselling.
        for product, quantity, _ in products:
            if product.stock_quantity is not None:
                if product.stock_quantity < quantity:
                    db.session.rollback()
                    flash("Stock changed while placing your order. Please review your cart.", "error")
                    return redirect(url_for("cart"))
                product.stock_quantity -= quantity
        CartItem.query.filter_by(user_id=current_user.id).delete(synchronize_session=False)
        db.session.commit()
        session.pop("checkout_token", None)
        notify_order_status(order, "Order received")
        return redirect(url_for("order_confirmation", order_id=order.id))

    if not app.config.get("STRIPE_SECRET_KEY") or not app.config.get("STRIPE_WEBHOOK_SECRET"):
        db.session.rollback()
        flash("Online payment is not configured yet. Your cart is saved.", "error")
        return redirect(url_for("checkout"))

    try:
        methods = ["upi"] if payment_method == "upi" else ["card"]
        checkout_session = stripe.checkout.Session.create(
            mode="payment",
            payment_method_types=methods,
            customer_email=current_user.email,
            line_items=[{
                "quantity": quantity,
                "price_data": {
                    "currency": currency.lower(),
                    "unit_amount": unit_minor,
                    "product_data": {"name": product.name}
                }
            } for product, quantity, unit_minor in products],
            metadata={"order_id": str(order.id), "user_id": str(current_user.id)},
            success_url=url_for("payment_success", _external=True, _scheme=app.config["PREFERRED_URL_SCHEME"]) + "?session_id={CHECKOUT_SESSION_ID}",
            cancel_url=url_for("payment_cancel", _external=True, _scheme=app.config["PREFERRED_URL_SCHEME"]),
            idempotency_key="vellora-checkout-{}-{}".format(current_user.id, checkout_token)
        )
        order.stripe_checkout_session_id = checkout_session.id
        db.session.commit()
        session.pop("checkout_token", None)
        return redirect(checkout_session.url, code=303)
    except Exception:
        db.session.rollback()
        app.logger.exception("Unable to create Stripe checkout session")
        flash("Payment setup failed. Your cart has been kept; please try again later.", "error")
        return redirect(url_for("checkout"))


@app.route("/orders")
@login_required
def orders():
    customer_orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).limit(50).all()
    return render_template("orders.html", orders=customer_orders)


@app.route("/order-confirmation/<int:order_id>")
@login_required
def order_confirmation(order_id):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    if order.payment_method != "cod" or order.status != "cod_pending":
        return redirect(url_for("cart"))
    return render_template("payment_success.html", order=order, is_cod=True)


@app.route("/payment-webhook", methods=["POST"])
@csrf.exempt
def payment_webhook():
    webhook_secret = app.config.get("STRIPE_WEBHOOK_SECRET")
    if not webhook_secret:
        return jsonify({"error": "webhook_not_configured"}), 503
    payload = request.get_data()
    signature = request.headers.get("Stripe-Signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, signature, webhook_secret)
    except (ValueError, stripe.error.SignatureVerificationError):
        return jsonify({"error": "invalid_signature"}), 400
    event_id = event.get("id")
    event_type = event.get("type")
    if not event_id:
        return jsonify({"error": "invalid_event"}), 400
    if PaymentEvent.query.filter_by(provider_event_id=event_id).first():
        return jsonify({"received": True, "duplicate": True}), 200
    payment_event = PaymentEvent(provider_event_id=event_id, event_type=event_type)
    db.session.add(payment_event)
    if event_type in {"checkout.session.completed", "checkout.session.async_payment_succeeded",
                      "checkout.session.async_payment_failed", "checkout.session.expired"}:
        checkout = event["data"]["object"]
        metadata = checkout.get("metadata") or {}
        order_id = metadata.get("order_id")
        order = db.session.get(Order, int(order_id)) if order_id and str(order_id).isdigit() else None
        if (not order or checkout.get("id") != order.stripe_checkout_session_id
                or str(metadata.get("user_id", "")) != str(order.user_id)):
            db.session.rollback()
            return jsonify({"error": "order_not_found"}), 400
        expected_total = int(round(order.total_amount * 100))
        if (checkout.get("currency", "").upper() != order.currency
                or checkout.get("amount_total") != expected_total):
            db.session.rollback()
            return jsonify({"error": "payment_mismatch"}), 400
        payment_event.order_id = order.id
        if event_type == "checkout.session.expired" and order.status == "pending":
            order.status = "expired"
        elif event_type == "checkout.session.async_payment_failed" and order.status == "pending":
            order.status = "payment_failed"
        elif checkout.get("payment_status") == "paid" and order.status != "paid":
            for item in order.items:
                product = db.session.get(Product, item.product_id) if item.product_id else None
                if product and product.stock_quantity is not None:
                    if product.stock_quantity < item.quantity:
                        db.session.rollback()
                        return jsonify({"error": "stock_changed"}), 409
                    product.stock_quantity -= item.quantity
            order.status = "paid"
            order.stripe_payment_intent_id = checkout.get("payment_intent")
            CartItem.query.filter_by(user_id=order.user_id).delete(synchronize_session=False)
    payment_event.processed_at = datetime.utcnow()
    db.session.commit()
    if payment_event.order_id:
        updated_order = db.session.get(Order, payment_event.order_id)
        if updated_order and updated_order.status == "paid":
            notify_order_status(updated_order, "Payment confirmed")
    return jsonify({"received": True}), 200


@app.route("/payment-success")
@login_required
def payment_success():
    checkout_id = request.args.get("session_id", "")
    order = Order.query.filter_by(
        stripe_checkout_session_id=checkout_id, user_id=current_user.id
    ).first() if checkout_id else None
    if not order:
        flash("We could not find that order.", "error")
        return redirect(url_for("cart"))
    if order.status == "paid":
        return render_template("payment_success.html", order=order)
    flash("Your payment is still being confirmed. This page will update after the provider notifies Vellora.", "info")
    return redirect(url_for("cart"))


@app.route("/payment-cancel")
@login_required
def payment_cancel():
    flash("Payment was canceled or not completed. Your cart is saved.", "info")
    return redirect(url_for("cart"))

# Authentication & Settings
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password") or ""
        if len(name) < 2 or len(name) > 120 or "@" not in email or len(email) > 120:
            flash("Enter a valid name and email address.", "error")
            return redirect(url_for("signup"))
        if len(password) < 10:
            flash("Use a password with at least 10 characters.", "error")
            return redirect(url_for("signup"))
        existing = User.query.filter_by(email=email).first()
        if existing:
            if user_email_is_verified(existing):
                flash("That email is already registered. Please log in.", "error")
                return redirect(url_for("login"))
            session["pending_verification_email"] = existing.email
            result = issue_verification_code(existing, is_resend=True)
            if result == "sent":
                flash("A new verification code has been sent.", "success")
            elif result == "cooldown":
                flash("Please wait one minute before requesting another code.", "error")
            elif result == "limit":
                flash("The resend limit has been reached. Try again later.", "error")
            else:
                flash("Email delivery is not configured. Please try again later.", "error")
            return redirect(url_for("verify_email"))

        bootstrap_email = (app.config.get("INITIAL_ADMIN_EMAIL") or "").strip().lower()
        user = User(name=name, email=email, password=generate_password_hash(password),
                    is_admin=(email == bootstrap_email and bool(bootstrap_email)))
        db.session.add(user)
        db.session.commit()
        result = issue_verification_code(user)
        if result != "sent":
            db.session.delete(user)
            db.session.commit()
            flash("We could not send a verification email right now. Please try again later.", "error")
            return redirect(url_for("signup"))
        session["pending_verification_email"] = user.email
        flash("Check your inbox for your six-digit verification code.", "success")
        return redirect(url_for("verify_email"))
    return render_template("signup.html")


@app.route("/verify-email", methods=["GET", "POST"])
def verify_email():
    email = session.get("pending_verification_email")
    if not email:
        flash("Start by creating an account or requesting a new code.", "info")
        return redirect(url_for("signup"))
    user = User.query.filter_by(email=email).first()
    if not user:
        session.pop("pending_verification_email", None)
        return redirect(url_for("signup"))
    record = EmailVerification.query.filter_by(user_id=user.id).first()
    if record and record.verified_at:
        session.pop("pending_verification_email", None)
        return redirect(url_for("login"))
    if request.method == "POST":
        code = request.form.get("code", "").strip()
        if not record or datetime.utcnow() > record.expires_at:
            flash("That code has expired. Request a new one.", "error")
        elif record.attempts >= 5:
            flash("Too many incorrect attempts. Request a new code later.", "error")
        else:
            record.attempts += 1
            if hmac.compare_digest(record.code_hash, verification_digest(code)):
                record.verified_at = datetime.utcnow()
                db.session.commit()
                session.pop("pending_verification_email", None)
                flash("Email verified. You can now log in.", "success")
                return redirect(url_for("login"))
            db.session.commit()
            flash("That code is incorrect. Please try again.", "error")
    return render_template("verify_email.html", email=email)


@app.route("/resend-verification", methods=["POST"])
def resend_verification():
    email = session.get("pending_verification_email")
    user = User.query.filter_by(email=email).first() if email else None
    if not user:
        return redirect(url_for("signup"))
    result = issue_verification_code(user, is_resend=True)
    messages = {
        "sent": ("A fresh verification code has been sent.", "success"),
        "cooldown": ("Please wait one minute before requesting another code.", "error"),
        "limit": ("The daily resend limit has been reached. Try again later.", "error"),
        "verified": ("This email is already verified. Please log in.", "info"),
        "delivery_error": ("Email delivery is temporarily unavailable.", "error"),
    }
    message, category = messages[result]
    flash(message, category)
    return redirect(url_for("verify_email"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            if not user_email_is_verified(user):
                session["pending_verification_email"] = user.email
                flash("Please verify your email before logging in.", "error")
                return redirect(url_for("verify_email"))
            # Promote only the explicitly allow-listed initial owner account.
            # Set INITIAL_ADMIN_EMAIL in Render to the owner's verified account email.
            bootstrap_email = (app.config.get("INITIAL_ADMIN_EMAIL") or "").strip().lower()
            if bootstrap_email and user.email.lower() == bootstrap_email and not user.is_admin:
                user.is_admin = True
                db.session.commit()

            guest_cart = session.pop("cart", {})
            login_user(user)
            if isinstance(guest_cart, dict) and guest_cart:
                existing_cart = get_cart()
                for product_id, quantity in guest_cart.items():
                    existing_cart[product_id] = min(int(existing_cart.get(product_id, 0)) + int(quantity), 99)
                save_cart(existing_cart)
            return redirect(url_for("home"))
        flash("Invalid email or password", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        current_user.name = request.form.get("name", current_user.name).strip()
        current_user.contact = request.form.get("contact", "").strip()
        current_user.theme = request.form.get("theme", "dark") if request.form.get("theme") in {"dark", "light"} else current_user.theme
        db.session.commit()
        flash("Settings saved successfully", "success")
        return redirect(url_for("settings"))

    return render_template("settings.html")

# Admin Dashboard
@app.route("/admin")
@login_required
@admin_required
def admin_dashboard():
    users = User.query.all()
    products = Product.query.all()
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(100).all()
    return render_template(
        "admin.html",
        users=users,
        products=products,
        orders=recent_orders,
        total_users=len(users),
        premium_users=User.query.filter_by(is_premium=True).count(),
        admin_users=User.query.filter_by(is_admin=True).count(),
        total_products=len(products),
        contact_messages=ContactMessage.query.order_by(ContactMessage.created_at.desc()).limit(30).all(),
        unread_messages=ContactMessage.query.filter_by(is_resolved=False).count(),
        database_engine=db.engine.dialect.name,
        backup_confirmed=os.environ.get("DATABASE_BACKUP_CONFIRMED", "").lower() == "true",
        config_sender_ready=bool(app.config.get("RESEND_API_KEY") and app.config.get("TRANSACTIONAL_EMAIL_FROM"))
    )

@app.route("/admin/order/<int:order_id>/<action>", methods=["POST"])
@login_required
@admin_required
def admin_update_order(order_id, action):
    order = db.session.get(Order, order_id)
    if not order:
        return redirect(url_for("admin_dashboard"))
    if order.payment_method == "cod" and order.status == "cod_pending":
        if action == "delivered":
            order.status = "cod_delivered"
            status_label = "Delivered"
            flash("COD order marked as delivered.", "success")
        elif action == "cancel":
            for item in order.items:
                product = db.session.get(Product, item.product_id) if item.product_id else None
                if product and product.stock_quantity is not None:
                    product.stock_quantity += item.quantity
            order.status = "cod_cancelled"
            status_label = "Cancelled"
            flash("COD order cancelled and reserved stock returned where possible.", "info")
        else:
            flash("Unsupported COD order action.", "error")
            return redirect(url_for("admin_dashboard"))
    elif order.payment_method != "cod" and order.status in {"paid", "shipped"}:
        if action == "shipped" and order.status == "paid":
            order.status = "shipped"
            status_label = "Shipped"
            flash("Order marked as shipped.", "success")
        elif action == "delivered":
            order.status = "delivered"
            status_label = "Delivered"
            flash("Order marked as delivered.", "success")
        else:
            flash("Unsupported order status change.", "error")
            return redirect(url_for("admin_dashboard"))
    else:
        flash("This order is not eligible for that status change.", "error")
        return redirect(url_for("admin_dashboard"))
    db.session.commit()
    notify_order_status(order, status_label)
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/contact-message/<int:message_id>/resolve", methods=["POST"])
@login_required
@admin_required
def resolve_contact_message(message_id):
    item = db.session.get(ContactMessage, message_id)
    if item:
        item.is_resolved = not item.is_resolved
        db.session.commit()
        flash("Contact message status updated.", "success")
    return redirect(url_for("admin_dashboard") + "#messages")


@app.route("/edit-product/<int:product_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        try:
            price = float(request.form.get("price", "0"))
            stock_text = request.form.get("stock_quantity", "").strip()
            rating_text = request.form.get("rating", "").strip()
            rating_count_text = request.form.get("rating_count", "").strip()
            rating = float(rating_text) if rating_text else None
            rating_count = int(rating_count_text) if rating_count_text else None
            sale_type = request.form.get("sale_type", "direct").strip().lower()
            currency = request.form.get("currency", "INR").strip().upper()
            affiliate_link = request.form.get("affiliate_link", "").strip()
            parsed = urlparse(affiliate_link) if affiliate_link else None
            if (not request.form.get("name", "").strip() or price <= 0
                    or sale_type not in {"direct", "affiliate"}
                    or currency not in {"INR", "USD", "EUR", "GBP"}
                    or (stock_text and not stock_text.isdigit())
                    or (sale_type == "affiliate" and (not parsed or parsed.scheme != "https" or not parsed.netloc))
                    or (rating is not None and not 0 <= rating <= 5)
                    or (rating_count is not None and rating_count < 0)
                    or ((rating is None) != (rating_count is None))
                    or (rating is not None and rating_count < 1)):
                raise ValueError
        except (TypeError, ValueError):
            flash("Check product details, stock, rating (0–5), rating count and HTTPS retailer link.", "error")
            return redirect(url_for("edit_product", product_id=product.id))
        sku = request.form.get("sku", "").strip() or None
        if sku and Product.query.filter(Product.sku == sku, Product.id != product.id).first():
            flash("That SKU is already assigned to another product.", "error")
            return redirect(url_for("edit_product", product_id=product.id))
        product.name = request.form.get("name", "").strip()
        product.price = price
        product.currency = currency
        product.category = request.form.get("category", "general").strip().lower()[:80] or "general"
        product.sku = sku
        product.description = request.form.get("description", "").strip()
        product.sale_type = sale_type
        product.merchant_name = request.form.get("merchant_name", "").strip() or None
        product.image = request.form.get("image", "").strip() or None
        product.affiliate_link = affiliate_link if sale_type == "affiliate" else None
        product.stock_quantity = int(stock_text) if sale_type == "direct" and stock_text else None
        product.rating = rating
        product.rating_count = rating_count
        db.session.commit()
        flash("Product details updated.", "success")
        return redirect(url_for("admin_dashboard") + "#catalogue")
    return render_template("add_product.html", product=product, is_edit=True)


@app.route("/toggle-product/<int:product_id>", methods=["POST"])
@login_required
@admin_required
def toggle_product(product_id):
    product = db.session.get(Product, product_id)
    if product:
        product.is_active = not product.is_active
        db.session.commit()
        flash("Product visibility updated.", "success")
    return redirect(url_for("admin_dashboard") + "#catalogue")


@app.route("/add-product", methods=["GET", "POST"])
@login_required
@admin_required
def add_product():
    if request.method == "POST":
        try:
            price_val = float(request.form.get("price", 0))
        except ValueError:
            price_val = 0.0

        sale_type = request.form.get("sale_type", "direct").strip().lower()
        currency = request.form.get("currency", "INR").strip().upper()
        affiliate_link = request.form.get("affiliate_link", "").strip()
        parsed_link = urlparse(affiliate_link) if affiliate_link else None
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "general").strip().lower() or "general"
        if sale_type not in {"affiliate", "direct"} or currency not in {"INR", "USD", "EUR", "GBP"}:
            flash("Choose a supported sales type and currency.", "error")
            return redirect(url_for("add_product"))
        if not name or price_val <= 0:
            flash("Enter a product name and a price greater than zero.", "error")
            return redirect(url_for("add_product"))
        if sale_type == "affiliate" and (not parsed_link or parsed_link.scheme != "https" or not parsed_link.netloc):
            flash("Affiliate products need a valid HTTPS retailer URL.", "error")
            return redirect(url_for("add_product"))
        sku = request.form.get("sku", "").strip() or None
        if sku and Product.query.filter_by(sku=sku).first():
            flash("That SKU is already in use.", "error")
            return redirect(url_for("add_product"))
        stock_text = request.form.get("stock_quantity", "").strip()
        rating_text = request.form.get("rating", "").strip()
        rating_count_text = request.form.get("rating_count", "").strip()
        try:
            rating = float(rating_text) if rating_text else None
            rating_count = int(rating_count_text) if rating_count_text else None
        except ValueError:
            flash("Enter a valid rating and rating count.", "error")
            return redirect(url_for("add_product"))
        if (stock_text and not stock_text.isdigit()) or (rating is not None and not 0 <= rating <= 5) or (rating_count is not None and rating_count < 0) or ((rating is None) != (rating_count is None)) or (rating is not None and rating_count < 1):
            flash("Stock must be zero or greater. Ratings must be between 0 and 5 with a matching positive rating count.", "error")
            return redirect(url_for("add_product"))
        new_product = Product(
            name=name,
            price=price_val,
            image=request.form.get("image", "").strip(),
            affiliate_link=affiliate_link if sale_type == "affiliate" else None,
            description=request.form.get("description", "").strip(),
            sale_type=sale_type,
            currency=currency,
            sku=sku,
            category=category[:80],
            merchant_name=request.form.get("merchant_name", "").strip() or None,
            stock_quantity=(int(stock_text) if sale_type == "direct" and stock_text else None),
            rating=rating,
            rating_count=rating_count
        )
        db.session.add(new_product)
        db.session.commit()
        flash("Product published successfully", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("add_product.html")

@app.route("/delete-product/<int:product_id>", methods=["POST"])
@login_required
@admin_required
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if product:
        db.session.delete(product)
        db.session.commit()
        flash("Product removed", "info")
    return redirect(url_for("admin_dashboard"))

@app.route("/make-premium/<int:user_id>", methods=["POST"])
@login_required
@admin_required
def make_premium(user_id):
    user = db.session.get(User, user_id)
    if user:
        user.is_premium = not user.is_premium
        db.session.commit()
    return redirect(url_for("admin_dashboard"))

@app.route("/make-admin/<int:user_id>", methods=["POST"])
@login_required
@admin_required
def make_admin(user_id):
    user = db.session.get(User, user_id)
    if user:
        user.is_admin = not user.is_admin
        db.session.commit()
    return redirect(url_for("admin_dashboard"))

@app.route("/delete-user/<int:user_id>", methods=["POST"])
@login_required
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if user and user.id != current_user.id:
        db.session.delete(user)
        db.session.commit()
        flash("User deleted", "info")
    return redirect(url_for("admin_dashboard"))

if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])