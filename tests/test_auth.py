import unittest
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import app, db, User, EmailVerification, Product, CartItem, AffiliateClick, verification_digest


class AuthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)

    def setUp(self):
        self.client = app.test_client()
        self.email = "auth-test-{}@example.invalid".format(id(self))
        with app.app_context():
            self.user = User(name="Test Account", email=self.email, password=generate_password_hash("test-password-123"))
            db.session.add(self.user)
            db.session.commit()
            self.user_id = self.user.id
            direct = Product(name="Direct test item", price=120.0, sale_type="direct", currency="INR")
            affiliate = Product(name="Affiliate test item", price=25.0, sale_type="affiliate", currency="USD", affiliate_link="https://retailer.example/item", merchant_name="Example Retailer")
            db.session.add_all([direct, affiliate])
            db.session.commit()
            self.direct_product_id = direct.id
            self.affiliate_product_id = affiliate.id
        with self.client.session_transaction() as session:
            session["_user_id"] = str(self.user_id)
            session["_fresh"] = True

    def tearDown(self):
        with app.app_context():
            EmailVerification.query.filter_by(user_id=self.user_id).delete()
            CartItem.query.filter_by(user_id=self.user_id).delete()
            for product_id in [self.direct_product_id, self.affiliate_product_id]:
                AffiliateClick.query.filter_by(product_id=product_id).delete()
            user = db.session.get(User, self.user_id)
            if user:
                db.session.delete(user)
            for product_id in [self.direct_product_id, self.affiliate_product_id]:
                product = db.session.get(Product, product_id)
                if product:
                    db.session.delete(product)
            db.session.commit()
            db.session.remove()

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_unverified_account_cannot_log_in(self):
        with app.app_context():
            db.session.add(EmailVerification(user_id=self.user_id, code_hash=verification_digest("123456"), expires_at=datetime.utcnow() + timedelta(minutes=5)))
            db.session.commit()
        with self.client.session_transaction() as session:
            session.pop("_user_id", None)
            session.pop("_fresh", None)
        response = self.client.post("/login", data={"email": self.email, "password": "test-password-123"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/verify-email", response.headers["Location"])

    def test_correct_code_marks_email_verified(self):
        with app.app_context():
            db.session.add(EmailVerification(user_id=self.user_id, code_hash=verification_digest("123456"), expires_at=datetime.utcnow() + timedelta(minutes=5)))
            db.session.commit()
        with self.client.session_transaction() as session:
            session["pending_verification_email"] = self.email
        response = self.client.post("/verify-email", data={"code": "123456"})
        self.assertEqual(response.status_code, 302)
        with app.app_context():
            record = EmailVerification.query.filter_by(user_id=self.user_id).one()
            self.assertIsNotNone(record.verified_at)

    def test_legacy_account_without_verification_record_can_log_in(self):
        with self.client.session_transaction() as session:
            session.pop("_user_id", None)
            session.pop("_fresh", None)
        response = self.client.post("/login", data={"email": self.email, "password": "test-password-123"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/"))

    def test_direct_product_adds_to_persistent_user_cart(self):
        response = self.client.post("/add-to-cart/{}".format(self.direct_product_id))
        self.assertEqual(response.status_code, 302)
        with app.app_context():
            item = CartItem.query.filter_by(user_id=self.user_id, product_id=self.direct_product_id).one()
            self.assertEqual(item.quantity, 1)

    def test_affiliate_product_redirects_and_is_not_added_to_cart(self):
        response = self.client.get("/affiliate/{}".format(self.affiliate_product_id))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "https://retailer.example/item")
        with app.app_context():
            self.assertEqual(CartItem.query.filter_by(user_id=self.user_id, product_id=self.affiliate_product_id).count(), 0)
            self.assertEqual(AffiliateClick.query.filter_by(product_id=self.affiliate_product_id).count(), 1)


if __name__ == "__main__":
    unittest.main()
