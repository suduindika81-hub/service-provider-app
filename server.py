import os
import json
import uuid
import random
import hashlib
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
import jwt

app = Flask(__name__, static_folder='frontend', static_url_path='')
app.secret_key = os.environ.get('SECRET_KEY', 'super_secret_key_change_in_production')
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
CORS(app, supports_credentials=True)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ---------- Admin Credentials ----------
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD_HASH = hashlib.sha256("Admin@123".encode()).hexdigest()

# ---------- JWT Helper Functions ----------
def generate_admin_token():
    return jwt.encode({
        'admin': True,
        'exp': datetime.utcnow() + timedelta(hours=24)
    }, app.secret_key, algorithm='HS256')

def verify_admin_token(token):
    try:
        data = jwt.decode(token, app.secret_key, algorithms=['HS256'])
        return data.get('admin', False)
    except:
        return False

def generate_customer_token(customer_id, email):
    return jwt.encode({
        'customer_id': customer_id,
        'email': email,
        'exp': datetime.utcnow() + timedelta(days=7)
    }, app.secret_key, algorithm='HS256')

def verify_customer_token(token):
    try:
        data = jwt.decode(token, app.secret_key, algorithms=['HS256'])
        return data.get('customer_id')
    except:
        return None

# ---------- JSON Database (Sync version) ----------
def load_data():
    try:
        with open('data.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {
            "customers": [],
            "providers": [],
            "service_requests": [],
            "complaints": [],
            "ratings": [],
            "otps": {},
            "annual_awards": [],
            "blocked_phones": [],
            "suspicious_attempts": [],
            "security_incidents": [],
            "phone_attempts": {},
            "settings": {}
        }

def save_data(data):
    with open('data.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# ---------- OTP Store (in-memory) ----------
_otp_store = {}
_sms_warnings = {}

def generate_otp():
    return str(random.randint(100000, 999999))

# ---------- Customer Routes ----------
@app.route('/api/customer/register', methods=['POST'])
def customer_register():
    data = request.get_json()
    db = load_data()
    
    email = data.get('email')
    password = data.get('password')
    name = data.get('name')
    
    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400
    
    existing = next((c for c in db['customers'] if c['email'] == email), None)
    if existing:
        return jsonify({"error": "Email already registered"}), 400
    
    customer = {
        "id": str(uuid.uuid4()),
        "name": name,
        "email": email,
        "password": hashlib.sha256(password.encode()).hexdigest(),
        "phone": data.get('phone', ''),
        "created_at": datetime.now().isoformat()
    }
    db['customers'].append(customer)
    save_data(db)
    
    token = generate_customer_token(customer['id'], email)
    
    return jsonify({
        "message": "Registration successful", 
        "token": token, 
        "user": {"name": name, "email": email}
    })

@app.route('/api/customer/login', methods=['POST'])
def customer_login():
    data = request.get_json()
    db = load_data()
    
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400
    
    hashed = hashlib.sha256(password.encode()).hexdigest()
    customer = next((c for c in db['customers'] if c['email'] == email and c['password'] == hashed), None)
    
    if not customer:
        return jsonify({"error": "Invalid email or password"}), 401
    
    token = generate_customer_token(customer['id'], email)
    
    return jsonify({
        "message": "Login successful", 
        "token": token, 
        "user": {"name": customer.get('name', email), "email": email}
    })

# ---------- OTP Routes ----------
@app.route('/api/otp/send', methods=['POST'])
def send_otp_login():
    data = request.get_json()
    phone = data.get('phone')
    
    if not phone:
        return jsonify({"error": "Phone number required"}), 400
    
    # Check if phone is blocked
    db = load_data()
    blocked = any(b['phone'] == phone for b in db.get('blocked_phones', []))
    if blocked:
        return jsonify({"error": "This phone number has been blocked"}), 403
    
    otp = generate_otp()
    warning_code = generate_otp()
    
    _otp_store[phone] = {
        "otp": otp,
        "expires": datetime.now() + timedelta(minutes=5)
    }
    _sms_warnings[phone] = {
        "warning_code": warning_code,
        "sent_at": datetime.now().isoformat(),
        "user_confirmed_fraud": False
    }
    
    print(f"\n📱 === SMS to {phone} ===")
    print(f"Your login OTP: {otp}")
    print(f"⚠️ If you did NOT request this, visit: /fraud-warning and use code: {warning_code}")
    print(f"========================\n")
    
    return jsonify({
        "message": "OTP sent to your phone",
        "simulated_otp": otp
    })

@app.route('/api/otp/verify', methods=['POST'])
def verify_otp_login():
    data = request.get_json()
    phone = data.get('phone')
    otp = data.get('otp')
    
    stored = _otp_store.get(phone)
    
    if not stored:
        return jsonify({"error": "No OTP request found"}), 400
    
    if datetime.now() > stored['expires']:
        return jsonify({"error": "OTP expired"}), 400
    
    if stored['otp'] != otp:
        return jsonify({"error": "Invalid OTP"}), 400
    
    db = load_data()
    customer = next((c for c in db['customers'] if c.get('phone') == phone), None)
    
    if not customer:
        customer = {
            "id": str(uuid.uuid4()),
            "name": f"User_{phone[-4:]}",
            "email": f"{phone}@temp.user",
            "phone": phone,
            "password": "",
            "created_at": datetime.now().isoformat()
        }
        db['customers'].append(customer)
        save_data(db)
    
    _otp_store.pop(phone, None)
    
    token = generate_customer_token(customer['id'], customer['email'])
    
    return jsonify({
        "message": "Login successful",
        "token": token,
        "user": {"name": customer.get('name'), "email": customer.get('email'), "phone": phone}
    })

# ---------- Fraud Warning ----------
@app.route('/api/fraud/report', methods=['POST'])
def report_fraud():
    data = request.get_json()
    phone = data.get('phone')
    warning_code = data.get('warning_code')
    
    warning_data = _sms_warnings.get(phone)
    
    if not warning_data:
        return jsonify({"error": "No active warning for this number"}), 400
    
    if warning_data.get("warning_code") != warning_code:
        return jsonify({"error": "Invalid warning code"}), 400
    
    db = load_data()
    db.setdefault("blocked_phones", []).append({
        "phone": phone,
        "reason": "User confirmed fraud",
        "blocked_at": datetime.now().isoformat()
    })
    save_data(db)
    
    _sms_warnings.pop(phone, None)
    _otp_store.pop(phone, None)
    
    return jsonify({
        "message": "Phone number has been blocked. Thank you for reporting.",
        "blocked": True
    })

@app.route('/api/phone/check-blocked', methods=['POST'])
def check_phone_blocked():
    data = request.get_json()
    phone = data.get('phone')
    
    db = load_data()
    blocked = any(b['phone'] == phone for b in db.get('blocked_phones', []))
    
    return jsonify({"blocked": blocked})

# ---------- Admin Login ----------
@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if username == ADMIN_USERNAME and hashlib.sha256(password.encode()).hexdigest() == ADMIN_PASSWORD_HASH:
        token = generate_admin_token()
        return jsonify({"message": "Admin login successful", "token": token})
    
    return jsonify({"error": "Invalid credentials"}), 401

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({"error": "Admin token required"}), 401
        token = auth_header.replace('Bearer ', '')
        if not verify_admin_token(token):
            return jsonify({"error": "Invalid or expired token"}), 401
        return f(*args, **kwargs)
    return decorated_function

# ---------- Admin APIs ----------
@app.route('/api/admin/providers', methods=['GET'])
@admin_required
def admin_get_providers():
    db = load_data()
    return jsonify(db['providers'])

@app.route('/api/admin/provider/<provider_id>/status', methods=['PUT'])
@admin_required
def admin_update_provider_status(provider_id):
    data = request.get_json()
    new_status = data.get('status')
    db = load_data()
    provider = next((p for p in db['providers'] if p['id'] == provider_id), None)
    if not provider:
        return jsonify({"error": "Provider not found"}), 404
    provider['status'] = new_status
    if new_status == 'active':
        provider['verified'] = True
        provider['subscription_expiry'] = (datetime.now() + timedelta(days=30)).isoformat()
    save_data(db)
    return jsonify({"message": f"Status updated to {new_status}"})

@app.route('/api/admin/complaints', methods=['GET'])
@admin_required
def admin_get_complaints():
    db = load_data()
    return jsonify(db['complaints'])

@app.route('/api/admin/provider/<provider_id>/documents', methods=['GET'])
@admin_required
def admin_get_provider_documents(provider_id):
    db = load_data()
    provider = next((p for p in db['providers'] if p['id'] == provider_id), None)
    if not provider:
        return jsonify({"error": "Provider not found"}), 404
    return jsonify({
        "id_photo_front": provider.get('id_photo_front'),
        "id_photo_back": provider.get('id_photo_back'),
        "police_report": provider.get('police_report'),
        "id_number": provider.get('id_number'),
        "certificates": provider.get('certificates', [])
    })

@app.route('/api/admin/security', methods=['GET'])
@admin_required
def admin_security_view():
    db = load_data()
    return jsonify({
        "blocked_phones": db.get('blocked_phones', []),
        "suspicious_attempts": db.get('suspicious_attempts', []),
        "security_incidents": db.get('security_incidents', []),
        "phone_attempts": db.get('phone_attempts', {})
    })

@app.route('/api/admin/annual-awards', methods=['POST'])
@admin_required
def generate_annual_awards():
    db = load_data()
    year = datetime.now().year - 1
    
    sorted_providers = sorted(
        [p for p in db['providers'] if p.get('status') == 'active' and p.get('total_stars', 0) > 0],
        key=lambda x: x.get('total_stars', 0), reverse=True
    )
    
    awards = []
    for i, provider in enumerate(sorted_providers[:3]):
        award = {
            "year": year,
            "rank": i + 1,
            "provider_id": provider['id'],
            "provider_name": provider['name'],
            "total_stars_earned": provider.get('total_stars', 0),
            "award_type": "🏆 Champion" if i == 0 else "🥈 Runner Up" if i == 1 else "🥉 Second Runner Up",
            "generated_on": datetime.now().isoformat()
        }
        awards.append(award)
    
    db['annual_awards'] = awards
    save_data(db)
    return jsonify({"message": f"Annual awards generated for {year}", "awards": awards})

@app.route('/api/annual-awards', methods=['GET'])
def get_annual_awards():
    db = load_data()
    return jsonify(db.get('annual_awards', []))

# ---------- File Upload ----------
@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_name = f"{uuid.uuid4().hex}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
        file.save(filepath)
        return jsonify({"filepath": f"/uploads/{unique_name}"})
    return jsonify({"error": "File type not allowed"}), 400

# ---------- Badge System ----------
BADGE_LEVELS = {
    "silver": {"min_stars": 5, "max_stars": 9, "name": "රිදී", "icon": "🥈", "color": "#95a5a6"},
    "gold": {"min_stars": 10, "max_stars": 24, "name": "රන්", "icon": "🥇", "color": "#f1c40f"},
    "platinum": {"min_stars": 25, "max_stars": 49, "name": "ප්ලැටිනම්", "icon": "💎", "color": "#9b59b6"},
    "diamond": {"min_stars": 50, "max_stars": float('inf'), "name": "ඩයමන්ඩ්", "icon": "🔷", "color": "#3498db"}
}

def get_badge_info(total_stars):
    for level, info in BADGE_LEVELS.items():
        if info["min_stars"] <= total_stars <= info["max_stars"]:
            return {"current": info, "current_key": level}
    return {"current": None, "current_key": None}

# ---------- Provider Registration ----------
@app.route('/api/provider/register', methods=['POST'])
def register_provider():
    form_data = request.form
    files = request.files
    
    db = load_data()
    phone = form_data.get('phone')
    
    existing = next((p for p in db['providers'] if p['phone'] == phone), None)
    if existing:
        return jsonify({"error": "Phone already registered"}), 400
    
    def save_file(file):
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique_name = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
            file.save(filepath)
            return f"/uploads/{unique_name}"
        return None
    
    provider = {
        "id": str(uuid.uuid4()),
        "name": form_data.get('name'),
        "phone": phone,
        "id_number": form_data.get('id_number'),
        "address": form_data.get('address'),
        "gps_location": form_data.get('gps_location'),
        "job_experience": form_data.get('job_experience'),
        "experience_years": form_data.get('experience_years'),
        "id_photo_front": save_file(files.get('id_photo_front')),
        "id_photo_back": save_file(files.get('id_photo_back')),
        "police_report": save_file(files.get('police_report')),
        "certificates": [],
        "status": "pending",
        "verified": False,
        "total_stars": 0,
        "total_ratings": 0,
        "average_rating": 0,
        "badge_level": None,
        "registered_on": datetime.now().isoformat()
    }
    
    for i in range(1, 4):
        cert = files.get(f'certificate_{i}')
        if cert:
            path = save_file(cert)
            if path:
                provider['certificates'].append(path)
    
    db['providers'].append(provider)
    save_data(db)
    return jsonify({"message": "Registration successful! Waiting for admin approval.", "provider_id": provider['id']})

# ---------- Rate Provider ----------
@app.route('/api/rate-provider', methods=['POST'])
def rate_provider():
    data = request.get_json()
    provider_id = data.get('provider_id')
    rating = data.get('rating')
    customer_name = data.get('customer_name')
    
    db = load_data()
    provider = next((p for p in db['providers'] if p['id'] == provider_id), None)
    if not provider:
        return jsonify({"error": "Provider not found"}), 404
    
    provider['total_stars'] = provider.get('total_stars', 0) + rating
    provider['total_ratings'] = provider.get('total_ratings', 0) + 1
    provider['average_rating'] = round(provider['total_stars'] / provider['total_ratings'], 1)
    
    badge_info = get_badge_info(provider['total_stars'])
    provider['badge_level'] = badge_info['current_key']
    
    save_data(db)
    return jsonify({"message": "Rating submitted", "provider": provider})

# ---------- Public: Get Active Providers ----------
_providers_cache = None
_cache_time = None

@app.route('/api/providers', methods=['GET'])
def get_providers():
    global _providers_cache, _cache_time
    if _providers_cache and _cache_time and (datetime.now() - _cache_time).seconds < 10:
        return jsonify(_providers_cache)
    
    db = load_data()
    active_providers = [p for p in db['providers'] if p.get('status') == 'active']
    
    public_data = []
    for p in active_providers:
        public_data.append({
            "id": p['id'],
            "name": p['name'],
            "address": p.get('address', ''),
            "phone": p['phone'],
            "job_experience": p.get('job_experience', ''),
            "experience_years": p.get('experience_years', ''),
            "total_stars": p.get('total_stars', 0),
            "total_ratings": p.get('total_ratings', 0),
            "average_rating": p.get('average_rating', 0),
            "badge_level": p.get('badge_level')
        })
    
    _providers_cache = public_data
    _cache_time = datetime.now()
    return jsonify(public_data)

# ---------- Service Request ----------
@app.route('/api/request-service', methods=['POST'])
def request_service():
    data = request.get_json()
    db = load_data()
    
    request_obj = {
        "id": str(uuid.uuid4()),
        "customer_name": data.get('customer_name'),
        "customer_phone": data.get('customer_phone'),
        "provider_id": data.get('provider_id'),
        "message": data.get('message', ''),
        "status": "pending",
        "created_at": datetime.now().isoformat()
    }
    db['service_requests'].append(request_obj)
    save_data(db)
    return jsonify({"message": "Service request sent!"})

# ---------- Complaint ----------
@app.route('/api/complaint', methods=['POST'])
def submit_complaint():
    data = request.get_json()
    db = load_data()
    
    complaint = {
        "id": str(uuid.uuid4()),
        "customer_name": data.get('customer_name'),
        "customer_phone": data.get('customer_phone'),
        "provider_name": data.get('provider_name'),
        "complaint_text": data.get('complaint_text'),
        "status": "pending",
        "created_at": datetime.now().isoformat()
    }
    db['complaints'].append(complaint)
    save_data(db)
    return jsonify({"message": "Complaint submitted successfully"})

# ---------- Verify Provider ----------
@app.route('/api/verify-provider', methods=['POST'])
def verify_provider():
    data = request.get_json()
    id_number = data.get('id_number')
    phone = data.get('phone')
    
    db = load_data()
    provider = None
    if id_number:
        provider = next((p for p in db['providers'] if p.get('id_number') == id_number), None)
    elif phone:
        provider = next((p for p in db['providers'] if p.get('phone') == phone), None)
    
    if not provider:
        return jsonify({"error": "Provider not found"}), 404
    
    return jsonify({
        "name": provider['name'],
        "phone": provider['phone'],
        "address": provider.get('address', ''),
        "job_experience": provider.get('job_experience', ''),
        "experience_years": provider.get('experience_years', ''),
        "total_stars": provider.get('total_stars', 0),
        "total_ratings": provider.get('total_ratings', 0),
        "average_rating": provider.get('average_rating', 0),
        "status": provider.get('status')
    })

# ---------- Static Routes ----------
@app.route('/')
def serve_index():
    return app.send_static_file('index.html')

@app.route('/dashboard')
def serve_dashboard():
    return app.send_static_file('provider-dashboard.html')

@app.route('/admin')
def serve_admin():
    return app.send_static_file('admin.html')

@app.route('/complaints')
def serve_complaints():
    return app.send_static_file('complaints.html')

@app.route('/verify')
def serve_verify():
    return app.send_static_file('provider-verify.html')

@app.route('/otp-demo')
def serve_otp_demo():
    return app.send_static_file('otp-demo.html')

@app.route('/fraud-warning')
def serve_fraud_warning():
    return app.send_static_file('fraud-warning.html')

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/health')
def health_check():
    return jsonify({"status": "healthy"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)