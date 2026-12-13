import unittest
from types import SimpleNamespace
from unittest.mock import patch

import app as app_module
from app import app, db, User, Product, CartItem, Order, OrderItem, PaymentEvent
from werkzeug.security import generate_password_hash


class CheckoutFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)

    def setUp(self):
        self.client = app.test_client()
        self.old_secret = app.config.get("STRIPE_SECRET_KEY")
        self.old_webhook = app.config.get("STRIPE_WEBHOOK_SECRET")
        app.config.update(STRIPE_SECRET_KEY="sk_test_placeholder", STRIPE_WEBHOOK_SECRET="whsec_test_placeholder")
        with app.app_context():
            self.user = User(
                name="Checkout Test", email="checkout-{}@example.invalid".format(id(self)),
                password=generate_password_hash("test-password-123")
            )
            self.product = Product(
                name="INR Test Product", price=125.50, sale_type="direct",
                currency="INR", stock_quantity=8, is_active=True
            )
            db.session.add_all([self.user, self.product])
            db.session.commit()
            self.user_id = self.user.id
            self.product_id = self.product.id
            db.session.add(CartItem(user_id=self.user_id, product_id=self.product_id, quantity=2))
            db.session.commit()
        with self.client.session_transaction() as session:
            session["_user_id"] = str(self.user_id)
            session["_fresh"] = True
        self.client.get("/checkout")

    def tearDown(self):
        with app.app_context():
            orders = Order.query.filter_by(user_id=self.user_id).all()
            order_ids = [order.id for order in orders]
            if order_ids:
                PaymentEvent.query.filter(PaymentEvent.order_id.in_(order_ids)).delete(synchronize_session=False)
                OrderItem.query.filter(OrderItem.order_id.in_(order_ids)).delete(synchronize_session=False)
                Order.query.filter(Order.id.in_(order_ids)).delete(synchronize_session=False)
            CartItem.query.filter_by(user_id=self.user_id).delete(synchronize_session=False)
            user = db.session.get(User, self.user_id)
            product = db.session.get(Product, self.product_id)
            if user:
                db.session.delete(user)
            if product:
                db.session.delete(product)
            db.session.commit()
            db.session.remove()
        app.config.update(STRIPE_SECRET_KEY=self.old_secret, STRIPE_WEBHOOK_SECRET=self.old_webhook)

    def delivery_form(self, **extra):
        data = {
            "name": "Checkout Test",
            "phone": "+919876543210",
            "address_line1": "12 Example Road",
            "address_line2": "Near Park",
            "city": "Mangaluru",
            "state": "Karnataka",
            "postal_code": "575001",
            "country": "IN",
            "payment_method": "upi",
        }
        with self.client.session_transaction() as session:
            data["checkout_token"] = session.get("checkout_token", "")
        data.update(extra)
        return data

    def test_checkout_page_collects_delivery_and_payment_details(self):
        response = self.client.get("/checkout")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="phone"', response.data)
        self.assertIn(b'name="address_line1"', response.data)
        self.assertIn(b'value="upi"', response.data)
        self.assertIn(b'251.00', response.data)

    def test_checkout_creates_upi_session_using_database_total(self):
        fake_session = SimpleNamespace(id="cs_test_checkout", url="https://checkout.stripe.com/test")
        with patch.object(app_module.stripe.checkout.Session, "create", return_value=fake_session) as create:
            response = self.client.post("/create-checkout-session", data=self.delivery_form())
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["Location"], fake_session.url)
        args = create.call_args.kwargs
        self.assertEqual(args["payment_method_types"], ["upi"])
        self.assertEqual(args["line_items"][0]["price_data"]["unit_amount"], 12550)
        self.assertEqual(args["line_items"][0]["quantity"], 2)
        with app.app_context():
            order = Order.query.filter_by(user_id=self.user_id).one()
            self.assertEqual(order.total_amount, 251.0)
            self.assertEqual(order.payment_method, "upi")
            self.assertEqual(order.phone, "+919876543210")
            self.assertEqual(order.city, "Mangaluru")
            self.assertEqual(order.status, "pending")
            self.assertEqual(CartItem.query.filter_by(user_id=self.user_id).count(), 1)

    def test_cod_order_adds_fourteen_rupees_and_does_not_require_stripe(self):
        app.config.update(STRIPE_SECRET_KEY=None, STRIPE_WEBHOOK_SECRET=None)
        response = self.client.post("/create-checkout-session", data=self.delivery_form(payment_method="cod"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/order-confirmation/", response.headers["Location"])
        with app.app_context():
            order = Order.query.filter_by(user_id=self.user_id).one()
            product = db.session.get(Product, self.product_id)
            self.assertEqual(order.payment_method, "cod")
            self.assertEqual(order.status, "cod_pending")
            self.assertEqual(order.cod_fee, 14.0)
            self.assertEqual(order.total_amount, 265.0)
            self.assertEqual(product.stock_quantity, 6)
            self.assertEqual(CartItem.query.filter_by(user_id=self.user_id).count(), 0)
        confirmation = self.client.get(response.headers["Location"])
        self.assertEqual(confirmation.status_code, 200)
        self.assertIn(b"Cash on Delivery order", confirmation.data)
        self.assertIn(b"265.00", confirmation.data)

    def test_repeated_cod_submission_returns_existing_order_without_reserving_stock_twice(self):
        app.config.update(STRIPE_SECRET_KEY=None, STRIPE_WEBHOOK_SECRET=None)
        form = self.delivery_form(payment_method="cod")
        first = self.client.post("/create-checkout-session", data=form)
        second = self.client.post("/create-checkout-session", data=form)
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        self.assertEqual(first.headers["Location"], second.headers["Location"])
        with app.app_context():
            self.assertEqual(Order.query.filter_by(user_id=self.user_id).count(), 1)
            product = db.session.get(Product, self.product_id)
            self.assertEqual(product.stock_quantity, 6)

    def test_customer_can_view_order_history(self):
        with app.app_context():
            order = Order(
                user_id=self.user_id, status="cod_pending", currency="INR", total_amount=265.0,
                buyer_name="Checkout Test", phone="+919876543210",
                address_line1="12 Example Road", city="Mangaluru", state="Karnataka",
                postal_code="575001", country="IN", payment_method="cod", cod_fee=14.0
            )
            db.session.add(order)
            db.session.commit()
        response = self.client.get("/orders")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Order history", response.data)
        self.assertIn(b"Cod Pending", response.data)

    def test_admin_can_cancel_cod_order_and_restore_stock_only_once(self):
        with app.app_context():
            admin_user = db.session.get(User, self.user_id)
            admin_user.is_admin = True
            product = db.session.get(Product, self.product_id)
            product.stock_quantity = 6
            order = Order(
                user_id=self.user_id, status="cod_pending", currency="INR", total_amount=265.0,
                buyer_name="Checkout Test", phone="+919876543210",
                address_line1="12 Example Road", city="Mangaluru", state="Karnataka",
                postal_code="575001", country="IN", payment_method="cod", cod_fee=14.0
            )
            order.items.append(OrderItem(
                product_id=self.product_id, product_name=product.name,
                unit_price=125.50, quantity=2, currency="INR"
            ))
            db.session.add(order)
            db.session.commit()
            order_id = order.id
        first = self.client.post("/admin/order/{}/cancel".format(order_id))
        second = self.client.post("/admin/order/{}/cancel".format(order_id))
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        with app.app_context():
            product = db.session.get(Product, self.product_id)
            order = db.session.get(Order, order_id)
            self.assertEqual(order.status, "cod_cancelled")
            self.assertEqual(product.stock_quantity, 8)

    def test_admin_can_mark_cod_order_delivered(self):
        with app.app_context():
            admin_user = db.session.get(User, self.user_id)
            admin_user.is_admin = True
            order = Order(
                user_id=self.user_id, status="cod_pending", currency="INR", total_amount=265.0,
                buyer_name="Checkout Test", phone="+919876543210",
                address_line1="12 Example Road", city="Mangaluru", state="Karnataka",
                postal_code="575001", country="IN", payment_method="cod", cod_fee=14.0
            )
            db.session.add(order)
            db.session.commit()
            order_id = order.id
        response = self.client.post("/admin/order/{}/delivered".format(order_id))
        self.assertEqual(response.status_code, 302)
        with app.app_context():
            order = db.session.get(Order, order_id)
            self.assertEqual(order.status, "cod_delivered")

    def test_cod_is_rejected_for_non_inr_orders(self):
        with app.app_context():
            product = db.session.get(Product, self.product_id)
            product.currency = "USD"
            db.session.commit()
        response = self.client.post("/create-checkout-session", data=self.delivery_form(payment_method="cod"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/checkout"))
        with app.app_context():
            self.assertEqual(Order.query.filter_by(user_id=self.user_id).count(), 0)
            self.assertEqual(CartItem.query.filter_by(user_id=self.user_id).count(), 1)

    def test_non_inr_order_cannot_select_upi(self):
        with app.app_context():
            product = db.session.get(Product, self.product_id)
            product.currency = "USD"
            db.session.commit()
        response = self.client.post("/create-checkout-session", data=self.delivery_form())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/checkout"))
        with app.app_context():
            self.assertEqual(Order.query.filter_by(user_id=self.user_id).count(), 0)

    def test_success_page_does_not_mark_pending_order_paid_or_clear_cart(self):
        with app.app_context():
            order = Order(
                user_id=self.user_id, status="pending", currency="INR", total_amount=251.0,
                stripe_checkout_session_id="cs_test_pending", buyer_name="Checkout Test",
                phone="+919876543210", address_line1="12 Example Road", city="Mangaluru",
                state="Karnataka", postal_code="575001", country="IN", payment_method="upi"
            )
            db.session.add(order)
            db.session.commit()
        response = self.client.get("/payment-success?session_id=cs_test_pending")
        self.assertEqual(response.status_code, 302)
        with app.app_context():
            order = Order.query.filter_by(stripe_checkout_session_id="cs_test_pending").one()
            self.assertEqual(order.status, "pending")
            self.assertEqual(CartItem.query.filter_by(user_id=self.user_id).count(), 1)

    def test_verified_webhook_marks_paid_decrements_stock_and_clears_cart(self):
        with app.app_context():
            order = Order(
                user_id=self.user_id, status="pending", currency="INR", total_amount=251.0,
                stripe_checkout_session_id="cs_test_paid", buyer_name="Checkout Test",
                phone="+919876543210", address_line1="12 Example Road", city="Mangaluru",
                state="Karnataka", postal_code="575001", country="IN", payment_method="upi"
            )
            order.items.append(OrderItem(
                product_id=self.product_id, product_name="INR Test Product",
                unit_price=125.50, quantity=2, currency="INR"
            ))
            db.session.add(order)
            db.session.commit()
            order_id = order.id
        event = {
            "id": "evt_test_paid_once",
            "type": "checkout.session.completed",
            "data": {"object": {
                "id": "cs_test_paid",
                "metadata": {"order_id": str(order_id), "user_id": str(self.user_id)},
                "payment_status": "paid", "currency": "inr",
                "amount_total": 25100, "payment_intent": "pi_test_paid"
            }}
        }
        with patch.object(app_module.stripe.Webhook, "construct_event", return_value=event):
            response = self.client.post("/payment-webhook", data=b"{}", headers={"Stripe-Signature": "test-signature"})
        self.assertEqual(response.status_code, 200)
        with app.app_context():
            order = db.session.get(Order, order_id)
            product = db.session.get(Product, self.product_id)
            self.assertEqual(order.status, "paid")
            self.assertEqual(product.stock_quantity, 6)
            self.assertEqual(CartItem.query.filter_by(user_id=self.user_id).count(), 0)
            self.assertEqual(PaymentEvent.query.filter_by(provider_event_id="evt_test_paid_once").count(), 1)
        with patch.object(app_module.stripe.Webhook, "construct_event", return_value=event):
            duplicate = self.client.post("/payment-webhook", data=b"{}", headers={"Stripe-Signature": "test-signature"})
        self.assertEqual(duplicate.status_code, 200)
        self.assertTrue(duplicate.get_json()["duplicate"])
        with app.app_context():
            product = db.session.get(Product, self.product_id)
            self.assertEqual(product.stock_quantity, 6)


if __name__ == "__main__":
    unittest.main()
