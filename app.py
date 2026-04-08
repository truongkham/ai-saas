from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from models import db, User, RequestHistory
from config import Config
import stripe
from datetime import datetime

app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# Stripe
stripe.api_key = app.config['STRIPE_SECRET_KEY']

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Create database tables
with app.app_context():
    db.create_all()

# ========== ROUTES ==========

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        # Check if user exists
        if User.query.filter_by(email=email).first():
            flash('Email already registered!', 'error')
            return redirect(url_for('register'))

        if User.query.filter_by(username=username).first():
            flash('Username already taken!', 'error')
            return redirect(url_for('register'))

        # Create user
        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
        user = User(username=username, email=email, password=hashed_pw)
        db.session.add(user)
        db.session.commit()

        flash('Account created! Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password!', 'error')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Get usage stats
    limit = app.config['PRO_DAILY_LIMIT'] if current_user.is_pro() \
        else app.config['FREE_DAILY_LIMIT']
    current_user.reset_daily_requests()
    remaining = max(0, limit - current_user.requests_today)

    # Get recent history
    history = RequestHistory.query.filter_by(
        user_id=current_user.id
    ).order_by(RequestHistory.created_at.desc()).limit(5).all()

    return render_template('dashboard.html',
                           limit=limit,
                           remaining=remaining,
                           history=history)

# ========== AI FEATURES ==========

def check_limit():
    """Check if user can make request"""
    limit = app.config['PRO_DAILY_LIMIT'] if current_user.is_pro() \
        else app.config['FREE_DAILY_LIMIT']
    current_user.reset_daily_requests()

    if not current_user.can_make_request(limit):
        return False, limit
    return True, limit

def save_history(feature, input_text, output_text):
    """Save request to history"""
    history = RequestHistory(
        user_id=current_user.id,
        feature=feature,
        input_text=input_text[:500],
        output_text=output_text[:500]
    )
    db.session.add(history)
    current_user.increment_requests()
    db.session.commit()

@app.route('/api/generate', methods=['POST'])
@login_required
def api_generate():
    can_request, limit = check_limit()
    if not can_request:
        return jsonify({
            'error': f'Daily limit reached ({limit}/day). Upgrade to Pro!',
            'upgrade': True
        }), 429

    from ai_features import generate_text
    data = request.get_json()
    prompt = data.get('prompt', '').strip()

    if not prompt:
        return jsonify({'error': 'No prompt provided'}), 400

    result, error = generate_text(prompt)
    if error:
        return jsonify({'error': error}), 500

    save_history('Text Generation', prompt, result)
    return jsonify({'success': True, 'result': result})

@app.route('/api/summarize', methods=['POST'])
@login_required
def api_summarize():
    can_request, limit = check_limit()
    if not can_request:
        return jsonify({
            'error': f'Daily limit reached ({limit}/day). Upgrade to Pro!',
            'upgrade': True
        }), 429

    from ai_features import summarize_text
    data = request.get_json()
    text = data.get('text', '').strip()

    if not text:
        return jsonify({'error': 'No text provided'}), 400

    result, error = summarize_text(text)
    if error:
        return jsonify({'error': error}), 500

    save_history('Summarization', text, result)
    return jsonify({'success': True, 'result': result})

@app.route('/api/sentiment', methods=['POST'])
@login_required
def api_sentiment():
    can_request, limit = check_limit()
    if not can_request:
        return jsonify({
            'error': f'Daily limit reached ({limit}/day). Upgrade to Pro!',
            'upgrade': True
        }), 429

    from ai_features import analyze_sentiment
    data = request.get_json()
    text = data.get('text', '').strip()

    if not text:
        return jsonify({'error': 'No text provided'}), 400

    result, error = analyze_sentiment(text)
    if error:
        return jsonify({'error': error}), 500

    save_history('Sentiment Analysis', text, str(result))
    return jsonify({'success': True, 'result': result})

@app.route('/api/grammar', methods=['POST'])
@login_required
def api_grammar():
    can_request, limit = check_limit()
    if not can_request:
        return jsonify({
            'error': f'Daily limit reached ({limit}/day). Upgrade to Pro!',
            'upgrade': True
        }), 429

    from ai_features import check_grammar
    data = request.get_json()
    text = data.get('text', '').strip()

    if not text:
        return jsonify({'error': 'No text provided'}), 400

    result, error = check_grammar(text)
    if error:
        return jsonify({'error': error}), 500

    save_history('Grammar Check', text, str(result))
    return jsonify({'success': True, 'result': result})

# ========== PRICING & STRIPE ==========

@app.route('/pricing')
def pricing():
    return render_template('pricing.html',
        stripe_public_key=app.config['STRIPE_PUBLIC_KEY'])

@app.route('/create-checkout-session', methods=['POST'])
@login_required
def create_checkout_session():
    try:
        session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': 'usd',
                    'product_data': {
                        'name': 'AI SaaS Pro Plan',
                        'description': 'Unlimited AI requests per day'
                    },
                    'unit_amount': 900,  # \$9.00
                    'recurring': {'interval': 'month'}
                },
                'quantity': 1,
            }],
            mode='subscription',
            success_url=request.host_url + 'payment-success',
            cancel_url=request.host_url + 'pricing',
        )
        return jsonify({'id': session.id})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/payment-success')
@login_required
def payment_success():
    # Upgrade user to pro
    current_user.plan = 'pro'
    db.session.commit()
    flash('🎉 Welcome to Pro! Enjoy unlimited AI requests!', 'success')
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)