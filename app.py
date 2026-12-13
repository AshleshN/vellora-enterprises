import os
import stripe
import smtplib
import secrets
import hashlib
import hmac
from datetime import datetime, timedelta
from urllib.parse import urlparse
from email.message import EmailMessage
from functools import wraps
from flask import Flask, render_template, redirect, url_for, request, flash, session, jsonify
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


def send_verification_email(recipient, code):
    server = app.config.get("MAIL_SERVER")
    username = app.config.get("MAIL_USERNAME")
    password = app.config.get("MAIL_PASSWORD")
    sender = app.config.get("MAIL_DEFAULT_SENDER") or username
    if not all([server, username, password, sender]):
        raise RuntimeError("Email delivery is not configured yet.")

    message = EmailMessage()
    message["Subject"] = "Your Vellora verification code"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        f"Your Vellora verification code is {code}. "
        "It expires in 10 minutes. If you did not request this, ignore this email."
    )
    timeout = 15
    if app.config.get("MAIL_USE_SSL"):
        with smtplib.SMTP_SSL(server, app.config.get("MAIL_PORT", 465), timeout=timeout) as smtp:
            smtp.login(username, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(server, app.config.get("MAIL_PORT", 587), timeout=timeout) as smtp:
            smtp.ehlo()
            if app.config.get("MAIL_USE_TLS", True):
                smtp.starttls()
                smtp.ehlo()
            smtp.login(username, password)
            smtp.send_message(message)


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

@app.route("/shopping")
def shopping():
    products = Product.query.filter_by(is_active=True).order_by(Product.id.desc()).all()
    return render_template("shopping.html", products=products)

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


@app.route("/create-checkout-session", methods=["POST"])
@login_required
def create_checkout_session():
    # Checkout stays disabled until direct-sale products, orders, and verified
    # payment webhooks are implemented in the commerce phase.
    flash("Secure checkout is being prepared. Your cart has not been changed.", "info")
    return redirect(url_for("cart"))


@app.route("/payment-success")
@login_required
def payment_success():
    checkout_id = request.args.get("session_id", "")
    if not checkout_id or not app.config.get("STRIPE_SECRET_KEY"):
        flash("Payment could not be verified. Your cart has been kept.", "error")
        return redirect(url_for("cart"))
    try:
        checkout = stripe.checkout.Session.retrieve(checkout_id)
        if checkout.payment_status != "paid" or checkout.customer_email != current_user.email:
            flash("Payment is not confirmed. Your cart has been kept.", "error")
            return redirect(url_for("cart"))
    except Exception:
        app.logger.exception("Stripe checkout verification failed")
        flash("Payment verification is temporarily unavailable. Your cart has been kept.", "error")
        return redirect(url_for("cart"))
    session.pop("cart", None)
    session.modified = True
    flash("Payment confirmed by the payment provider.", "success")
    return redirect(url_for("home"))


@app.route("/payment-cancel")
@login_required
def payment_cancel():
    flash("Payment was canceled. Your cart is saved.", "info")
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
    return render_template(
        "admin.html",
        users=users,
        products=products,
        total_users=len(users),
        premium_users=User.query.filter_by(is_premium=True).count(),
        admin_users=User.query.filter_by(is_admin=True).count(),
        total_products=len(products)
    )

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
        if sale_type == "affiliate" and (not parsed_link or parsed_link.scheme not in {"https", "http"} or not parsed_link.netloc):
            flash("Affiliate products need a valid HTTPS retailer URL.", "error")
            return redirect(url_for("add_product"))
        sku = request.form.get("sku", "").strip() or None
        if sku and Product.query.filter_by(sku=sku).first():
            flash("That SKU is already in use.", "error")
            return redirect(url_for("add_product"))
        stock_text = request.form.get("stock_quantity", "").strip()
        if stock_text and not stock_text.isdigit():
            flash("Stock quantity must be zero or greater.", "error")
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
            stock_quantity=(int(stock_text) if sale_type == "direct" and stock_text else None)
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