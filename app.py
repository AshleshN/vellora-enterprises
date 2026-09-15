import os
import stripe
from functools import wraps
from flask import Flask, render_template, redirect, url_for, request, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config
from flask import request, redirect, url_for, flash, session, render_template
from flask_login import login_required, current_user

stripe.api_key = app.config["STRIPE_SECRET_KEY"]

app = Flask(__name__)
app.config.from_object(Config)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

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

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    price = db.Column(db.Float, nullable=False)
    image = db.Column(db.String(300))
    affiliate_link = db.Column(db.String(500))
    description = db.Column(db.Text)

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
    cart = session.get("cart")
    if not isinstance(cart, dict):
        cart = {}
        session["cart"] = cart
    return cart

# =======================
# ROUTES
# =======================

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/shopping")
def shopping():
    products = Product.query.all()
    return render_template("shopping.html", products=products)

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    related_products = Product.query.filter(Product.id != product.id).limit(4).all()
    return render_template("product_detail.html", product=product, related_products=related_products)

@app.route("/premium")
@login_required
def premium():
    return render_template("premium.html", locked=not current_user.is_premium)

@app.route("/upgrade")
@login_required
def upgrade():
    current_user.is_premium = True
    db.session.commit()
    flash("Account upgraded to Premium!", "success")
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
        if product:
            subtotal = product.price * quantity
            total += subtotal
            cart_items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": round(subtotal, 2)
            })
        else:
            cart_dict.pop(product_id_str, None)
            session.modified = True

    return render_template("cart.html", cart=cart_items, total=round(total, 2))

@app.route("/add-to-cart/<int:product_id>")
@login_required
def add_to_cart(product_id):
    cart_dict = get_cart()
    pid = str(product_id)
    cart_dict[pid] = cart_dict.get(pid, 0) + 1
    session["cart"] = cart_dict
    session.modified = True
    flash("Item added to cart", "success")
    return redirect(url_for("cart"))

@app.route("/increase-cart/<int:product_id>")
@login_required
def increase_cart(product_id):
    cart_dict = get_cart()
    pid = str(product_id)
    if pid in cart_dict:
        cart_dict[pid] += 1
        session.modified = True
    return redirect(url_for("cart"))

@app.route("/decrease-cart/<int:product_id>")
@login_required
def decrease_cart(product_id):
    cart_dict = get_cart()
    pid = str(product_id)
    if pid in cart_dict:
        cart_dict[pid] -= 1
        if cart_dict[pid] <= 0:
            cart_dict.pop(pid, None)
        session.modified = True
    return redirect(url_for("cart"))

@app.route("/remove-from-cart/<int:product_id>")
@login_required
def remove_from_cart(product_id):
    cart_dict = get_cart()
    cart_dict.pop(str(product_id), None)
    session.modified = True
    flash("Item removed from cart", "info")
    return redirect(url_for("cart"))

@app.route("/create-checkout-session", methods=["POST"])
@login_required
def create_checkout_session():
    cart_dict = get_cart()

    if not cart_dict:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart"))[cite: 1]

    line_items = []

    for product_id_str, quantity in cart_dict.items():
        product = db.session.get(Product, int(product_id_str))
        if product:
            line_items.append({
                "price_data": {
                    "currency": "usd",
                    "product_data": {
                        "name": product.name,[cite: 1]
                        "description": product.description or "Luxury Item",[cite: 1]
                        # Optional: pass product images if URLs are public HTTPS
                        # "images": [product.image] if product.image and product.image.startswith("https://") else []
                    },
                    # Stripe requires price in smallest currency unit (cents for USD)
                    "unit_amount": int(product.price * 100),
                },
                "quantity": quantity,
            })

    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=line_items,
            mode="payment",
            customer_email=current_user.email,[cite: 1]
            success_url=url_for("payment_success", _external=True) + "?session_id={CHECKOUT_SESSION_ID}",
            cancel_url=url_for("payment_cancel", _external=True),
        )
        return redirect(checkout_session.url, code=303)
    except Exception as e:
        flash(f"Payment initiation failed: {str(e)}", "error")
        return redirect(url_for("cart"))[cite: 1]


@app.route("/payment-success")
@login_required
def payment_success():
    # Empty the user's cart upon confirmed checkout
    session.pop("cart", None)
    session.modified = True
    flash("Payment successful! Your order has been placed.", "success")
    return render_template("home.html")[cite: 1]


@app.route("/payment-cancel")
@login_required
def payment_cancel():
    flash("Payment was canceled. Your cart is saved.", "info")
    return redirect(url_for("cart"))[cite: 1]

# Authentication & Settings
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password")

        if User.query.filter_by(email=email).first():
            flash("Email already registered", "error")
            return redirect(url_for("signup"))

        # First registered user is set as Admin automatically
        is_first_user = (User.query.count() == 0)

        new_user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            is_admin=is_first_user
        )

        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        flash(f"Welcome to Vellora, {new_user.name}!", "success")
        return redirect(url_for("home"))

    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for("home"))
        flash("Invalid email or password", "error")

    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    session.pop("cart", None)
    return redirect(url_for("home"))

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        current_user.name = request.form.get("name", current_user.name).strip()
        current_user.contact = request.form.get("contact", "").strip()
        current_user.theme = request.form.get("theme", "dark")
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

        new_product = Product(
            name=request.form.get("name", "").strip(),
            price=price_val,
            image=request.form.get("image", "").strip(),
            affiliate_link=request.form.get("affiliate_link", "").strip(),
            description=request.form.get("description", "").strip()
        )
        db.session.add(new_product)
        db.session.commit()
        flash("Product published successfully", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("add_product.html")

@app.route("/delete-product/<int:product_id>")
@login_required
@admin_required
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if product:
        db.session.delete(product)
        db.session.commit()
        flash("Product removed", "info")
    return redirect(url_for("admin_dashboard"))

@app.route("/make-premium/<int:user_id>")
@login_required
@admin_required
def make_premium(user_id):
    user = db.session.get(User, user_id)
    if user:
        user.is_premium = not user.is_premium
        db.session.commit()
    return redirect(url_for("admin_dashboard"))

@app.route("/make-admin/<int:user_id>")
@login_required
@admin_required
def make_admin(user_id):
    user = db.session.get(User, user_id)
    if user:
        user.is_admin = not user.is_admin
        db.session.commit()
    return redirect(url_for("admin_dashboard"))

@app.route("/delete-user/<int:user_id>")
@login_required
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if user and user.id != current_user.id:
        db.session.delete(user)
        db.session.commit()
        flash("User deleted", "info")
    return redirect(url_for("admin_dashboard"))

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)