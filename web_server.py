import json
import os
import sqlite3
import uuid
import base64
import hashlib
import hmac
import time
import urllib.request
from functools import wraps
from flask import Flask, request, jsonify, send_file, make_response

app = Flask(__name__)
SECRET = os.environ.get('SECRET_KEY', 'kaoyan-tracker-' + str(uuid.uuid4()))
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kaoyan_web.db')

DEFAULT_DATA = {
    "subjects": [
        {"id": "s1", "name": "数学二", "color": "#f59e0b", "phase": "foundation", "phaseNote": "",
         "categories": [{"id": "watch", "name": "看课", "countLabel": None}, {"id": "practice", "name": "做题", "countLabel": None}, {"id": "review", "name": "复习", "countLabel": None}]},
        {"id": "s2", "name": "英语二", "color": "#60a5fa", "phase": "foundation", "phaseNote": "",
         "categories": [{"id": "vocab_new", "name": "背单词(新词)", "countLabel": "个"}, {"id": "vocab_review", "name": "背单词(复习)", "countLabel": "个"}, {"id": "reading", "name": "阅读", "countLabel": "篇"}, {"id": "writing", "name": "作文", "countLabel": None}]},
        {"id": "s3", "name": "政治", "color": "#34d399", "phase": "not_started", "phaseNote": "",
         "categories": [{"id": "watch", "name": "看课", "countLabel": None}, {"id": "practice", "name": "刷题", "countLabel": None}, {"id": "memorize", "name": "背诵", "countLabel": None}]},
        {"id": "s4", "name": "专业课", "color": "#fb7185", "phase": "not_started", "phaseNote": "",
         "categories": [{"id": "watch", "name": "看课", "countLabel": None}, {"id": "practice", "name": "做题", "countLabel": None}, {"id": "memorize", "name": "背诵", "countLabel": None}]},
    ],
    "sessions": [], "logs": [], "routines": [],
    "dailyGoal": {"targetHours": 2},
    "pomodoro": {"workMin": 25, "breakMin": 5, "longMin": 15, "sessionsBeforeLong": 4},
    "exam": {"date": "2026-12-26", "title": "2027年全国硕士研究生招生考试"},
    "activeTimer": None, "pomodoroState": None,
    "theme": "dark", "followSubjectColor": True, "accentPreset": "warm_gold", "accentCustom": "#f59e0b",
    "background": "gradient_b", "bgImage": None, "solidColor": "#1a1a2e", "zoom": 100,
    "bgColors": {"gradient_a": "#1a1a2e", "gradient_b": "#f59e0b", "blur_layer": "#a78bfa"},
    "showQuote": True, "customQuotes": [], "lastQuoteTime": 0, "quoteText": "",
}


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''CREATE TABLE IF NOT EXISTS accounts (
        username TEXT PRIMARY KEY,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    conn.execute('''CREATE TABLE IF NOT EXISTS user_data (
        username TEXT PRIMARY KEY,
        data TEXT NOT NULL,
        bg_image BLOB,
        FOREIGN KEY (username) REFERENCES accounts(username)
    )''')
    conn.commit()
    conn.close()


def hash_password(pw):
    salt = uuid.uuid4().hex
    h = hashlib.sha256((salt + pw).encode()).hexdigest()
    return salt + ':' + h


def check_password(pw, stored):
    salt, h = stored.split(':')
    return hashlib.sha256((salt + pw).encode()).hexdigest() == h


def make_token(username):
    payload = username + ':' + str(int(time.time()))
    sig = hmac.new(SECRET.encode(), payload.encode(), 'sha256').hexdigest()
    return payload + ':' + sig


def verify_token(token):
    try:
        parts = token.rsplit(':', 2)
        username, ts, sig = parts[0], parts[1], parts[2]
        payload = username + ':' + ts
        expected = hmac.new(SECRET.encode(), payload.encode(), 'sha256').hexdigest()
        if hmac.compare_digest(sig, expected):
            return username
    except Exception:
        pass
    return None


def get_current_user():
    token = request.cookies.get('auth_token')
    if not token:
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
    if token:
        return verify_token(token)
    return None


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        request.username = user
        return f(*args, **kwargs)
    return decorated


def get_user_data(username):
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute('SELECT data FROM user_data WHERE username = ?', (username,)).fetchone()
    conn.close()
    if row:
        data = json.loads(row[0])
        for k, v in DEFAULT_DATA.items():
            if k not in data:
                data[k] = v
        return data
    return None


def save_user_data(username, data):
    conn = sqlite3.connect(DB_PATH)
    conn.execute('INSERT OR REPLACE INTO user_data (username, data) VALUES (?, ?)',
                 (username, json.dumps(data, ensure_ascii=False)))
    conn.commit()
    conn.close()


@app.route('/')
def index():
    return send_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app.html'))


@app.route('/<path:filename>')
def static_files(filename):
    filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
    if os.path.isfile(filepath):
        return send_file(filepath)
    return send_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app.html'))


@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    if not username or len(username) < 2:
        return jsonify({"error": "用户名至少2个字符"}), 400
    if len(password) < 4:
        return jsonify({"error": "密码至少4个字符"}), 400
    if not username.isalnum():
        return jsonify({"error": "用户名只能用字母和数字"}), 400
    conn = sqlite3.connect(DB_PATH)
    existing = conn.execute('SELECT 1 FROM accounts WHERE username = ?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({"error": "用户名已存在"}), 400
    conn.execute('INSERT INTO accounts (username, password_hash) VALUES (?, ?)',
                 (username, hash_password(password)))
    conn.execute('INSERT INTO user_data (username, data) VALUES (?, ?)',
                 (username, json.dumps(DEFAULT_DATA, ensure_ascii=False)))
    conn.commit()
    conn.close()
    token = make_token(username)
    resp = jsonify({"ok": True, "username": username})
    resp.set_cookie('auth_token', token, max_age=365*24*3600, httponly=True, samesite='Lax')
    return resp


@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute('SELECT password_hash FROM accounts WHERE username = ?', (username,)).fetchone()
    conn.close()
    if not row or not check_password(password, row[0]):
        return jsonify({"error": "用户名或密码错误"}), 401
    token = make_token(username)
    resp = jsonify({"ok": True, "username": username})
    resp.set_cookie('auth_token', token, max_age=365*24*3600, httponly=True, samesite='Lax')
    return resp


@app.route('/api/me')
def api_me():
    user = get_current_user()
    if user:
        return jsonify({"username": user})
    return jsonify({"username": None})


@app.route('/api/logout', methods=['POST'])
def api_logout():
    resp = jsonify({"ok": True})
    resp.delete_cookie('auth_token')
    return resp


@app.route('/api/data', methods=['GET'])
@require_auth
def api_load_data():
    data = get_user_data(request.username)
    if data is None:
        data = DEFAULT_DATA.copy()
        save_user_data(request.username, data)
    return jsonify(data)


@app.route('/api/data', methods=['POST'])
@require_auth
def api_save_data():
    data = request.get_json()
    save_user_data(request.username, data)
    return jsonify({"ok": True})


@app.route('/api/quote')
def api_quote():
    try:
        url = "https://v1.hitokoto.cn/?c=d&c=h&c=i&encode=json"
        req = urllib.request.Request(url, headers={"User-Agent": "kaoyan-tracker/3.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            return jsonify({"hitokoto": json.loads(resp.read().decode("utf-8")).get("hitokoto", "")})
    except Exception:
        return jsonify({"hitokoto": ""})


@app.route('/api/bg-image', methods=['POST'])
@require_auth
def api_bg_image():
    data = request.get_json()
    b64 = data.get('image')
    conn = sqlite3.connect(DB_PATH)
    if b64:
        img_data = base64.b64decode(b64)
        conn.execute('UPDATE user_data SET bg_image = ? WHERE username = ?',
                     (img_data, request.username))
        user_data = get_user_data(request.username)
        if user_data:
            user_data['bgImage'] = '_has_bg_'
            save_user_data(request.username, user_data)
    else:
        conn.execute('UPDATE user_data SET bg_image = NULL WHERE username = ?', (request.username,))
        user_data = get_user_data(request.username)
        if user_data:
            user_data['bgImage'] = None
            save_user_data(request.username, user_data)
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route('/api/bg-image')
def api_get_bg_image():
    user = get_current_user()
    if not user:
        return '', 401
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute('SELECT bg_image FROM user_data WHERE username = ?', (user,)).fetchone()
    conn.close()
    if row and row[0]:
        resp = make_response(row[0])
        resp.headers['Content-Type'] = 'image/jpeg'
        resp.headers['Cache-Control'] = 'max-age=86400'
        return resp
    return '', 404


if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', 5000))
    print(f"考研追踪器 Web 版启动: http://localhost:{port}")
    app.run(host='0.0.0.0', port=port, debug=True)
