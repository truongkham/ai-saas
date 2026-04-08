import os

class Config:
    # App secret key
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-change-in-production'
    
    # Database
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///aisamples.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Stripe keys (test mode)
    STRIPE_PUBLIC_KEY = os.environ.get('STRIPE_PUBLIC_KEY') or 'pk_test_your_key'
    STRIPE_SECRET_KEY = os.environ.get('STRIPE_SECRET_KEY') or 'sk_test_your_key'
    
    # Plan limits (requests per day)
    FREE_DAILY_LIMIT = 5
    PRO_DAILY_LIMIT = 999999