from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    plan = db.Column(db.String(20), default='free')  # free or pro
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    requests_today = db.Column(db.Integer, default=0)
    last_request_date = db.Column(db.Date, nullable=True)

    def __repr__(self):
        return f'<User {self.username}>'

    def is_pro(self):
        return self.plan == 'pro'

    def reset_daily_requests(self):
        """Reset daily requests if it's a new day"""
        today = datetime.utcnow().date()
        if self.last_request_date != today:
            self.requests_today = 0
            self.last_request_date = today

    def can_make_request(self, limit):
        """Check if user can make a request"""
        self.reset_daily_requests()
        return self.requests_today < limit

    def increment_requests(self):
        """Increment request count"""
        self.requests_today += 1
        self.last_request_date = datetime.utcnow().date()

class RequestHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    feature = db.Column(db.String(50), nullable=False)
    input_text = db.Column(db.Text, nullable=False)
    output_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('history', lazy=True))