from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from datetime import datetime
import json
import os

# --- 1. Basic Flask Setup ---
app = Flask(__name__)
# Ayawg kalimti i-set ang SECRET_KEY sa environment variable sa production
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'imong_super_secret_key_nga_dili_dapat_makita_sa_uban')

# --- 2. Database Configuration ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- 3. Flask-Login Setup ---
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'index'
login_manager.login_message_category = 'info'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# --- 4. Database Models (Tables) ---

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        return str(self.id)

    def __repr__(self):
        return f"User('{self.username}', '{self.email}')"


class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    # Gi-dugang ang subject aron parehas sa HTML form
    subject = db.Column(db.String(150), nullable=True)
    message = db.Column(db.Text, nullable=False)
    date_submitted = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"ContactMessage('{self.name}', '{self.email}')"


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    contact = db.Column(db.String(20), nullable=False)
    address = db.Column(db.Text, nullable=False)
    payment_method = db.Column(db.String(50), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    items_json = db.Column(db.Text, nullable=False)  # JSON string sa Cart items
    date_ordered = db.Column(db.DateTime, default=datetime.utcnow)
    # Gi-update aron ma-save ang user ID
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    def __repr__(self):
        return f"Order('{self.customer_name}', '{self.total_amount}')"


# --- 5. Route Definitions ---

@app.route('/')
def index():
    # Pass current_user status to the template
    return render_template('index.html', current_user=current_user)


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/services')
def services():
    return render_template('services.html')


# 🚩 KINI ANG GI-AYO NGA CHECKOUT ROUTE
@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if request.method == 'POST':
        # 1. Kumuha ng Order Details gikan sa form
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        address = request.form.get('address')
        contact = request.form.get('contact')
        payment_method = request.form.get('payment_method')

        # 2. KUHAON ANG DATA GIKAN SA HIDDEN FIELDS (Gikan sa JS sa checkout.html)
        try:
            total_amount = float(request.form.get('total_amount'))
            items_data = request.form.get('items_data')
        except Exception:
            flash('Error: Walay nakitang Total o Cart Data. Palihug sulayi og usab.', 'danger')
            return redirect(url_for('index'))

        # Simple Validation
        if total_amount <= 0 or not items_data:
            flash('Sayop nga Cart Data. Ang total kinahanglang mas dako pa sa zero.', 'danger')
            return redirect(url_for('index'))

        # Optional: Check if items_data is valid JSON
        try:
            json.loads(items_data)
        except json.JSONDecodeError:
            flash('Error: Invalid cart data format.', 'danger')
            return redirect(url_for('index'))

        # Get User ID
        user_id = current_user.id if current_user.is_authenticated else None

        new_order = Order(
            customer_name=full_name,
            email=email,
            contact=contact,
            address=address,
            payment_method=payment_method,
            total_amount=total_amount,
            items_json=items_data,
            user_id=user_id
        )

        try:
            db.session.add(new_order)
            db.session.commit()

            # I-redirect sa order_success route (nga mo-clear sa Local Storage)
            flash('Malampuson nga naproseso ang imong order! Salamat sa imong pagpalit.', 'success')
            return redirect(url_for('order_success'))
        except Exception as e:
            flash(f'Adunay problema sa pag-save sa order: {e}', 'danger')
            print(f"Order error: {e}")
            return redirect(url_for('checkout'))

    # GET request: DISPLAY ang checkout form
    return render_template('checkout.html')


# 🚩 BAG-ONG ROUTE PARA SA SUCCESS PAGE
@app.route('/order_success')
def order_success():
    # Kini ang mo-render sa HTML nga mo-clear sa Local Storage cart
    return render_template('order_success.html')


# --- AUTH ROUTES ---

@app.route('/signup', methods=['POST'])
def signup():
    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')

    if not username or not email or not password:
        flash('Palihug pun-i ang tanang fields.', 'danger')
        return redirect(url_for('index'))

    user_exists = User.query.filter_by(username=username).first() or User.query.filter_by(email=email).first()
    if user_exists:
        flash('Ang user name o email gigamit na. Palihug gamita ang Login.', 'danger')
        return redirect(url_for('index'))

    new_user = User(username=username, email=email)
    new_user.set_password(password)

    try:
        db.session.add(new_user)
        db.session.commit()
        flash('Malampuson ka nga naka-register! Palihug sulayi og Login.', 'success')
    except Exception as e:
        flash('Adunay error sa pag-register. Palihug sulayi og usab.', 'danger')
        print(f"Signup error: {e}")

    return redirect(url_for('index'))


@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username')
    password = request.form.get('password')

    user = User.query.filter_by(username=username).first()

    if user and user.check_password(password):
        login_user(user)
        flash(f'Malampuson nga naka-login, {user.username}!', 'success')
        return redirect(url_for('index'))
    else:
        flash('Sayop nga Username o Password.', 'danger')
        return redirect(url_for('index'))


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Naka-logout na ka.', 'info')
    return redirect(url_for('index'))


# --- CONTACT ROUTE ---

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        sender_name = request.form.get('name')
        sender_email = request.form.get('email')
        sender_subject = request.form.get('subject')  # Gi-add ang subject
        sender_message = request.form.get('message')

        new_message = ContactMessage(
            name=sender_name,
            email=sender_email,
            subject=sender_subject,
            message=sender_message
        )

        try:
            db.session.add(new_message)
            db.session.commit()
            flash('Salamat sa imong mensahe! Amo kining tubagon dayon.', 'success')
            return redirect(url_for('contact'))
        except Exception as e:
            flash('Adunay error sa pag-save sa imong mensahe. Palihug sulayi og usab.', 'danger')
            print(f"Database error: {e}")

    return render_template('contact.html')


# --- 6. Initial Run Block ---

if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    app.run(debug=True)