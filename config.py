import os

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "vellora-dev-key-change-in-production")[cite: 2]

    database_url = os.environ.get("DATABASE_URL", "sqlite:///database.db")[cite: 2]
    if database_url and database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)

    SQLALCHEMY_DATABASE_URI = database_url[cite: 2]
    SQLALCHEMY_TRACK_MODIFICATIONS = False[cite: 2]

    # Stripe Configuration
    STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "sk_test_your_test_key_here")
    STRIPE_PUBLISHABLE_KEY = os.environ.get("STRIPE_PUBLISHABLE_KEY", "pk_test_your_test_key_here")
    