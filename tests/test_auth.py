import unittest
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import app, db, User, EmailVerification, verification_digest


class AuthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)

    def setUp(self):
        self.client = app.test_client()
        self.email = f"auth-test-{id(self)}@example.invalid"
        with app.app_context():
            self.user = User(
                name="Test Account",
                email=self.email,
                password=generate_password_hash("test-password-123"),
            )
            db.session.add(self.user)
            db.session.commit()
            self.user_id = self.user.id

    def tearDown(self):
        with app.app_context():
            user = db.session.get(User, self.user_id)
            if user:
                verification = EmailVerification.query.filter_by(user_id=user.id).first()
                if verification:
                    db.session.delete(verification)
                db.session.delete(user)
                db.session.commit()
            db.session.remove()

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_unverified_account_cannot_log_in(self):
        with app.app_context():
            db.session.add(EmailVerification(
                user_id=self.user_id,
                code_hash=verification_digest("123456"),
                expires_at=datetime.utcnow() + timedelta(minutes=5),
            ))
            db.session.commit()

        response = self.client.post("/login", data={
            "email": self.email,
            "password": "test-password-123",
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn("/verify-email", response.headers["Location"])

    def test_correct_code_marks_email_verified(self):
        with app.app_context():
            db.session.add(EmailVerification(
                user_id=self.user_id,
                code_hash=verification_digest("123456"),
                expires_at=datetime.utcnow() + timedelta(minutes=5),
            ))
            db.session.commit()

        with self.client.session_transaction() as session:
            session["pending_verification_email"] = self.email

        response = self.client.post("/verify-email", data={"code": "123456"})
        self.assertEqual(response.status_code, 302)
        with app.app_context():
            record = EmailVerification.query.filter_by(user_id=self.user_id).one()
            self.assertIsNotNone(record.verified_at)

    def test_legacy_account_without_verification_record_can_log_in(self):
        response = self.client.post("/login", data={
            "email": self.email,
            "password": "test-password-123",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"].rstrip("/"), "/")


if __name__ == "__main__":
    unittest.main()
