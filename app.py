from flask import Flask, jsonify, request, render_template, session, Response, send_from_directory
from flask_cors import CORS
import requests
import sqlite3
import os
import json
import random
import secrets
import threading
import time
import base64
import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from werkzeug.security import generate_password_hash, check_password_hash
import joblib
import re
import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

# Load environment variables from .env file if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as _f:
            for _line in _f:
                _line = _line.strip()
                if _line and not _line.startswith('#') and '=' in _line:
                    _k, _v = _line.split('=', 1)
                    os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

# Initialize NLTK NLP components
if os.environ.get("VERCEL"):
    _nltk_dir = "/tmp/nltk_data"
    os.makedirs(_nltk_dir, exist_ok=True)
    if _nltk_dir not in nltk.data.path:
        nltk.data.path.insert(0, _nltk_dir)
else:
    _nltk_dir = None

try:
    lemmatizer = WordNetLemmatizer()
    stop_words = set(stopwords.words('english'))
except Exception:
    try:
        nltk.download('stopwords', download_dir=_nltk_dir, quiet=True)
        nltk.download('wordnet', download_dir=_nltk_dir, quiet=True)
        nltk.download('omw-1.4', download_dir=_nltk_dir, quiet=True)
        lemmatizer = WordNetLemmatizer()
        stop_words = set(stopwords.words('english'))
    except Exception:
        lemmatizer = None
        stop_words = set()

def preprocess_text(text):
    text = re.sub(r'<.*?>', ' ', str(text))
    text = re.sub(r'[^a-zA-Z\s]', '', text.lower())
    tokens = text.split()
    if lemmatizer is not None:
        cleaned = [lemmatizer.lemmatize(w) for w in tokens if w not in stop_words and len(w) > 2]
    else:
        cleaned = [w for w in tokens if w not in stop_words and len(w) > 2]
    return ' '.join(cleaned)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["PERMANENT_SESSION_LIFETIME"] = datetime.timedelta(days=30)
CORS(app, supports_credentials=True)


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def require_auth_user(expected_username=None):
    """Return the authenticated session username, or None if missing/mismatched."""
    sess_user = session.get("username")
    if not sess_user:
        return None
    if expected_username and sess_user != expected_username:
        return None
    return sess_user

_default_db_path = "/tmp/database.db" if os.environ.get("VERCEL") else "database.db"
DB_PATH = os.environ.get("DB_PATH", _default_db_path)
DATABASE_URL = (os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

try:
    import psycopg2
    DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError, psycopg2.IntegrityError)
except ImportError:
    psycopg2 = None
    DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError,)


class _PgCursorWrapper:
    def __init__(self, cur):
        self._cur = cur
        self.lastrowid = None
        self.rowcount = 0

    def _translate(self, sql):
        q = sql.replace("?", "%s")
        if "COLLATE NOCASE" in q:
            q = q.replace(" LIKE %s COLLATE NOCASE", " ILIKE %s")
            q = q.replace("= %s COLLATE NOCASE", "ILIKE %s")
            q = q.replace(" COLLATE NOCASE", "")
        if "INSERT OR IGNORE INTO follows" in q:
            q = q.replace("INSERT OR IGNORE INTO follows", "INSERT INTO follows") + " ON CONFLICT DO NOTHING"
        return q

    def execute(self, sql, params=None):
        q = self._translate(sql)
        is_review_insert = (
            q.lstrip().upper().startswith(("INSERT INTO REVIEWS", "INSERT INTO MESSAGES"))
            and "RETURNING" not in q.upper()
        )
        if is_review_insert:
            q = q.rstrip().rstrip(";") + " RETURNING id"
        self._cur.execute(q, params or ())
        self.rowcount = self._cur.rowcount
        if is_review_insert:
            row = self._cur.fetchone()
            self.lastrowid = row[0] if row else None
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()


class _PgConnWrapper:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return _PgCursorWrapper(self._conn.cursor())

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()


def get_user_db():
    """Return PostgreSQL connection if DATABASE_URL is set, otherwise SQLite."""
    if DATABASE_URL and psycopg2 is not None:
        return _PgConnWrapper(psycopg2.connect(DATABASE_URL))
    db_dir = os.path.dirname(os.path.abspath(DB_PATH))
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
    return sqlite3.connect(DB_PATH, timeout=15)


def get_db():
    db_dir = os.path.dirname(os.path.abspath(DB_PATH))
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
    return sqlite3.connect(DB_PATH, timeout=15)

# Efficiency: Session reuse and Caching
tmdb_session = requests.Session()
tmdb_cache = {}
CACHE_TTL = 3600 # 1 hour

def get_cached_tmdb(key):
    if key in tmdb_cache:
        data, expiry = tmdb_cache[key]
        if time.time() < expiry:
            return data
    return None

def set_cached_tmdb(key, data):
    tmdb_cache[key] = (data, time.time() + CACHE_TTL)

TMDB_API_KEY = os.environ.get("TMDB_API_KEY", "")
TMDB_BASE_URL = "https://api.themoviedb.org/3"

# Gmail SMTP Configuration for Password Resets
GMAIL_ADDRESS = os.environ.get("GMAIL_ADDRESS", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

# ML Models
sentiment_model = None
tfidf_vectorizer = None

def load_ml_models():
    global sentiment_model, tfidf_vectorizer
    try:
        if os.path.exists('sentiment_model.pkl') and os.path.exists('tfidf_vectorizer.pkl'):
            sentiment_model = joblib.load('sentiment_model.pkl')
            tfidf_vectorizer = joblib.load('tfidf_vectorizer.pkl')
            print("Successfully loaded trained ML Sentiment Analysis models!")
    except Exception as e:
        print("ML Model Load Error:", e)

# Database setup
def init_db():
    if DATABASE_URL and psycopg2 is not None:
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                reset_code TEXT,
                reset_expiry DOUBLE PRECISION
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reviews (
                id SERIAL PRIMARY KEY,
                username TEXT NOT NULL,
                movie_id TEXT NOT NULL,
                movie_title TEXT NOT NULL,
                poster_url TEXT,
                rating DOUBLE PRECISION,
                sentiment_score DOUBLE PRECISION,
                review_text TEXT,
                sentiment_label TEXT,
                language TEXT DEFAULT 'English',
                year TEXT DEFAULT '',
                logged_date TEXT DEFAULT '',
                media_type TEXT DEFAULT 'movie',
                review_scope TEXT DEFAULT 'whole',
                season_num INTEGER DEFAULT NULL,
                episode_num INTEGER DEFAULT NULL,
                episode_title TEXT DEFAULT ''
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_profiles (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                avatar_data TEXT DEFAULT '',
                top_movies TEXT DEFAULT '[]',
                top_series TEXT DEFAULT '[]',
                top_directors TEXT DEFAULT '[]'
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS follows (
                follower TEXT NOT NULL,
                following TEXT NOT NULL,
                created_at DOUBLE PRECISION DEFAULT EXTRACT(EPOCH FROM NOW()),
                PRIMARY KEY (follower, following)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id SERIAL PRIMARY KEY,
                sender TEXT NOT NULL,
                recipient TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at DOUBLE PRECISION DEFAULT EXTRACT(EPOCH FROM NOW()),
                is_read INTEGER DEFAULT 0
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS push_subscriptions (
                id SERIAL PRIMARY KEY,
                username TEXT NOT NULL,
                endpoint TEXT UNIQUE NOT NULL,
                subscription_json TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        ''')
        conn.commit()
        conn.close()
        return

    conn = get_user_db()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            reset_code TEXT,
            reset_expiry REAL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            movie_id TEXT NOT NULL,
            movie_title TEXT NOT NULL,
            poster_url TEXT,
            rating REAL,
            sentiment_score REAL,
            review_text TEXT,
            sentiment_label TEXT,
            language TEXT DEFAULT 'English',
            year TEXT DEFAULT '',
            logged_date TEXT DEFAULT '',
            media_type TEXT DEFAULT 'movie',
            review_scope TEXT DEFAULT 'whole',
            season_num INTEGER DEFAULT NULL,
            episode_num INTEGER DEFAULT NULL,
            episode_title TEXT DEFAULT ''
        )
    ''')
    # Safely migrate existing reviews table if columns are missing
    existing_cols = {r[1] for r in cursor.execute("PRAGMA table_info(reviews)").fetchall()}
    migrations = [
        ("media_type", "TEXT DEFAULT 'movie'"),
        ("review_scope", "TEXT DEFAULT 'whole'"),
        ("season_num", "INTEGER DEFAULT NULL"),
        ("episode_num", "INTEGER DEFAULT NULL"),
        ("episode_title", "TEXT DEFAULT ''"),
    ]
    for col_name, col_def in migrations:
        if col_name not in existing_cols:
            cursor.execute(f"ALTER TABLE reviews ADD COLUMN {col_name} {col_def}")
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            avatar_data TEXT DEFAULT '',
            top_movies TEXT DEFAULT '[]',
            top_series TEXT DEFAULT '[]',
            top_directors TEXT DEFAULT '[]'
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS follows (
            follower TEXT NOT NULL,
            following TEXT NOT NULL,
            created_at REAL DEFAULT (strftime('%s', 'now')),
            PRIMARY KEY (follower, following)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT NOT NULL,
            recipient TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at REAL DEFAULT (strftime('%s', 'now')),
            is_read INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS push_subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            endpoint TEXT UNIQUE NOT NULL,
            subscription_json TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

# Initialize
init_db()
load_ml_models()

def fetch_from_tmdb(endpoint, params=None):
    if not TMDB_API_KEY:
        return None
    if params is None:
        params = {}
    params['api_key'] = TMDB_API_KEY
    
    # Check cache first
    cache_key = f"{endpoint}_{str(sorted(params.items()))}"
    cached_res = get_cached_tmdb(cache_key)
    if cached_res:
        return cached_res
    
    for attempt in range(3):
        try:
            # Use session for connection pooling
            response = tmdb_session.get(f"{TMDB_BASE_URL}{endpoint}", params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                set_cached_tmdb(cache_key, data)
                return data
        except Exception as e:
            print(f"TMDB Fetch Attempt {attempt+1} failed: {e}")
            time.sleep(0.5)
            
    return None

# Genre Mapping for TMDB
GENRE_MAP = {
    28: "Action", 12: "Adventure", 16: "Animation", 35: "Comedy",
    80: "Crime", 99: "Documentary", 18: "Drama", 10751: "Family",
    14: "Fantasy", 36: "History", 27: "Horror", 10402: "Music",
    9648: "Mystery", 10749: "Romance", 878: "Sci-Fi", 53: "Thriller",
    10752: "War", 37: "Western"
}

# Complete ISO 639-1 (+ common TMDB) Original Language Mapping
LANG_MAP = {
    "aa": "Afar", "ab": "Abkhazian", "af": "Afrikaans", "ak": "Akan", "am": "Amharic",
    "an": "Aragonese", "ar": "Arabic", "as": "Assamese", "av": "Avaric", "ay": "Aymara",
    "az": "Azerbaijani", "ba": "Bashkir", "be": "Belarusian", "bg": "Bulgarian", "bh": "Bihari",
    "bi": "Bislama", "bm": "Bambara", "bn": "Bengali", "bo": "Tibetan", "br": "Breton",
    "bs": "Bosnian", "ca": "Catalan", "ce": "Chechen", "ch": "Chamorro", "cn": "Cantonese",
    "co": "Corsican", "cr": "Cree", "cs": "Czech", "cu": "Church Slavic", "cv": "Chuvash",
    "cy": "Welsh", "da": "Danish", "de": "German", "dv": "Divehi", "dz": "Dzongkha",
    "ee": "Ewe", "el": "Greek", "en": "English", "eo": "Esperanto", "es": "Spanish",
    "et": "Estonian", "eu": "Basque", "fa": "Persian", "ff": "Fulah", "fi": "Finnish",
    "fj": "Fijian", "fo": "Faroese", "fr": "French", "fy": "Western Frisian", "ga": "Irish",
    "gd": "Scottish Gaelic", "gl": "Galician", "gn": "Guarani", "gu": "Gujarati", "gv": "Manx",
    "ha": "Hausa", "he": "Hebrew", "hi": "Hindi", "ho": "Hiri Motu", "hr": "Croatian",
    "ht": "Haitian", "hu": "Hungarian", "hy": "Armenian", "hz": "Herero", "ia": "Interlingua",
    "id": "Indonesian", "ie": "Interlingue", "ig": "Igbo", "ii": "Sichuan Yi", "ik": "Inupiaq",
    "io": "Ido", "is": "Icelandic", "it": "Italian", "iu": "Inuktitut", "ja": "Japanese",
    "jv": "Javanese", "ka": "Georgian", "kg": "Kongo", "ki": "Kikuyu", "kj": "Kuanyama",
    "kk": "Kazakh", "kl": "Kalaallisut", "km": "Khmer", "kn": "Kannada", "ko": "Korean",
    "kr": "Kanuri", "ks": "Kashmiri", "ku": "Kurdish", "kv": "Komi", "kw": "Cornish",
    "ky": "Kirghiz", "la": "Latin", "lb": "Luxembourgish", "lg": "Ganda", "li": "Limburgish",
    "ln": "Lingala", "lo": "Lao", "lt": "Lithuanian", "lu": "Luba-Katanga", "lv": "Latvian",
    "mg": "Malagasy", "mh": "Marshallese", "mi": "Maori", "mk": "Macedonian", "ml": "Malayalam",
    "mn": "Mongolian", "mo": "Moldavian", "mr": "Marathi", "ms": "Malay", "mt": "Maltese",
    "my": "Burmese", "na": "Nauru", "nb": "Norwegian Bokmål", "nd": "North Ndebele", "ne": "Nepali",
    "ng": "Ndonga", "nl": "Dutch", "nn": "Norwegian Nynorsk", "no": "Norwegian", "nr": "South Ndebele",
    "nv": "Navajo", "ny": "Chichewa", "oc": "Occitan", "oj": "Ojibwa", "om": "Oromo",
    "or": "Odia", "os": "Ossetian", "pa": "Punjabi", "pi": "Pali", "pl": "Polish",
    "ps": "Pashto", "pt": "Portuguese", "qu": "Quechua", "rm": "Romansh", "rn": "Rundi",
    "ro": "Romanian", "ru": "Russian", "rw": "Kinyarwanda", "sa": "Sanskrit", "sc": "Sardinian",
    "sd": "Sindhi", "se": "Northern Sami", "sg": "Sango", "sh": "Serbo-Croatian", "si": "Sinhala",
    "sk": "Slovak", "sl": "Slovenian", "sm": "Samoan", "sn": "Shona", "so": "Somali",
    "sq": "Albanian", "sr": "Serbian", "ss": "Swati", "st": "Southern Sotho", "su": "Sundanese",
    "sv": "Swedish", "sw": "Swahili", "ta": "Tamil", "te": "Telugu", "tg": "Tajik",
    "th": "Thai", "ti": "Tigrinya", "tk": "Turkmen", "tl": "Tagalog", "tn": "Tswana",
    "to": "Tonga", "tr": "Turkish", "ts": "Tsonga", "tt": "Tatar", "tw": "Twi",
    "ty": "Tahitian", "ug": "Uyghur", "uk": "Ukrainian", "ur": "Urdu", "uz": "Uzbek",
    "ve": "Venda", "vi": "Vietnamese", "vo": "Volapük", "wa": "Walloon", "wo": "Wolof",
    "xh": "Xhosa", "xx": "No Language", "yi": "Yiddish", "yo": "Yoruba", "za": "Zhuang",
    "zh": "Chinese", "zu": "Zulu", "fil": "Filipino", "yue": "Cantonese"
}

def get_language_name(code):
    if not code:
        return ""
    return LANG_MAP.get(code.lower(), code.upper())

def format_tmdb_movie(m):
    poster = f"https://image.tmdb.org/t/p/w500{m['poster_path']}" if m.get('poster_path') else "https://images.unsplash.com/photo-1542204165-65bf26472b9b?auto=format&fit=crop&q=80&w=500"
    year = m.get('release_date', '2020')[:4] if m.get('release_date') else 'N/A'
    
    # Extract genre name if available
    genre_name = "Movie"
    if m.get('genre_ids'):
        for gid in m['genre_ids']:
            if gid in GENRE_MAP:
                genre_name = GENRE_MAP[gid]
                break
    elif m.get('genres'):
        genre_name = m['genres'][0]['name']

    language = get_language_name(m.get('original_language')) or "Unknown"

    return {
        "id": m.get('id'),
        "title": m.get('title', 'Unknown'),
        "genre": genre_name,
        "language": language,
        "year": year,
        "release_date": m.get('release_date', ''),
        "poster_url": poster,
        "synopsis": m.get('overview', ''),
        "rating": m.get('vote_average', 0.0)
    }

# ── IMDb Local DB helpers ────────────────────────────────────────────────────
PLACEHOLDER_POSTER = "https://images.unsplash.com/photo-1542204165-65bf26472b9b?auto=format&fit=crop&q=80&w=500"

def format_imdb_movie(row):
    """Convert an imdb_movies DB row to the standard movie dict."""
    imdb_id, title, original_title, year, genre, rating, votes, poster_url = row
    # Try to fetch a real poster & original language from TMDB by title+year (uses cache)
    poster = poster_url or ''
    language = ''
    if not poster:
        tmdb_res = fetch_from_tmdb('/search/movie', {'query': title, 'year': year})
        if tmdb_res and tmdb_res.get('results'):
            for r in tmdb_res['results']:
                if not language and r.get('original_language'):
                    language = get_language_name(r.get('original_language'))
                if r.get('poster_path'):
                    poster = f"https://image.tmdb.org/t/p/w500{r['poster_path']}"
                    if r.get('original_language'):
                        language = get_language_name(r.get('original_language'))
                    break
    if not poster:
        poster = PLACEHOLDER_POSTER
    # Tidy genre string (IMDb uses comma-separated)
    genre_display = (genre or 'Movie').split(',')[0].strip()
    return {
        'id': imdb_id,
        'title': title,
        'original_title': original_title or title,
        'genre': genre_display,
        'language': language,
        'year': str(year) if year else 'N/A',
        'poster_url': poster,
        'synopsis': '',
        'rating': float(rating) if rating else 0.0,
        'votes': int.from_bytes(votes, 'little') if isinstance(votes, (bytes, bytearray)) else (int(votes) if votes else 0),
        'source': 'imdb'
    }

def search_imdb_local(query, limit=12):
    """Prefix-search the local imdb_movies table. Returns formatted list."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=15)
        cursor = conn.cursor()
        like_q = f"{query}%"
        # Primary: starts-with match on title
        cursor.execute('''
            SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
            FROM imdb_movies
            WHERE title LIKE ? COLLATE NOCASE
            ORDER BY votes DESC
            LIMIT ?
        ''', (like_q, limit))
        rows = cursor.fetchall()
        # Fallback: contains match
        if len(rows) < limit:
            cursor.execute('''
                SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
                FROM imdb_movies
                WHERE title LIKE ? COLLATE NOCASE
                  AND title NOT LIKE ? COLLATE NOCASE
                ORDER BY votes DESC
                LIMIT ?
            ''', (f'%{query}%', like_q, limit - len(rows)))
            rows += cursor.fetchall()
        conn.close()
        return [format_imdb_movie(r) for r in rows]
    except Exception as e:
        print('IMDb local search error:', e)
        return []

def recommend_imdb_local(genre, year=None, limit=12, exclude_imdb_id=None):
    """Return top-rated films of the same genre from local IMDb DB."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=15)
        cursor = conn.cursor()
        params = [f'%{genre}%']
        year_clause = ''
        if year:
            try:
                yr = int(year)
                year_clause = 'AND CAST(year AS INTEGER) BETWEEN ? AND ?'
                params += [yr - 5, yr + 5]
            except:
                pass
        exclude_clause = ''
        if exclude_imdb_id:
            exclude_clause = 'AND imdb_id != ?'
            params.append(exclude_imdb_id)
        cursor.execute(f'''
            SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
            FROM imdb_movies
            WHERE genre LIKE ? COLLATE NOCASE
              {year_clause}
              {exclude_clause}
              AND CAST(votes AS INTEGER) > 500
              AND rating >= 6.0
            ORDER BY rating DESC, votes DESC
            LIMIT ?
        ''', params + [limit])
        rows = cursor.fetchall()
        conn.close()
        return [format_imdb_movie(r) for r in rows]
    except Exception as e:
        print('IMDb local recommend error:', e)
        return []

@app.route("/")
@app.route("/u/<username>")
def index(username=None):
    og_title = f"@{username} on CineMatch" if username else "CineMatch — Your Film Diary & AI Recommendations"
    og_desc = (
        f"Check out @{username}'s Top 5 Movies, Web Series, Directors & film reviews on CineMatch."
        if username
        else "CineMatch — Your personal AI-powered film diary. Log reviews, get sentiment analysis, and discover films tailored to your taste."
    )
    og_url = request.url
    og_image = f"{request.url_root.rstrip('/')}/static/icon.svg"
    return render_template("index.html", og_title=og_title, og_desc=og_desc, og_url=og_url, og_image=og_image)


@app.route("/sw.js")
def service_worker():
    return app.send_static_file("sw.js")


@app.route("/download/CineMatch.apk")
def download_android_apk():
    return send_from_directory(
        "static",
        "CineMatch.apk",
        as_attachment=True,
        download_name="CineMatch.apk",
        mimetype="application/vnd.android.package-archive",
    )

@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "ml_loaded": sentiment_model is not None,
        "db": "postgresql" if (DATABASE_URL and psycopg2 is not None) else "sqlite"
    })

# --- AUTH ENDPOINTS ---
@app.route("/api/user/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    email = (data.get('email') or '').strip()
    password = data.get('password') or ''
    if not username or not email or not password:
        return jsonify({"error": "Missing fields"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
        
    hashed = generate_password_hash(password)
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (username, email, password) VALUES (?, ?, ?)", (username, email, hashed))
        conn.commit()
        conn.close()
        session.permanent = True
        session['username'] = username
        # Smooth auto-login
        return jsonify({"message": "User registered and logged in successfully", "username": username})
    except DB_INTEGRITY_ERRORS:
        return jsonify({"error": "Username or Email already exists"}), 400

@app.route("/api/user/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username_or_email = (data.get('username') or '').strip()
    password = data.get('password') or ''
    
    conn = get_user_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, password, username FROM users WHERE username = ? OR email = ?", (username_or_email, username_or_email))
    user = cursor.fetchone()
    conn.close()
    
    if user and check_password_hash(user[1], password):
        session.permanent = True
        session['username'] = user[2]
        return jsonify({"message": "Login successful", "username": user[2]})
    return jsonify({"error": "Invalid credentials"}), 401

@app.route("/api/user/me", methods=["GET"])
def get_current_user():
    return jsonify({"username": session.get("username")})

@app.route("/api/user/logout", methods=["POST"])
def logout():
    session.pop('username', None)
    return jsonify({"message": "Logged out"})

def send_reset_email(to_email, code):
    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        if os.environ.get("FLASK_DEBUG", "false").lower() == "true":
            print(f"\n[DEV RESET CODE] To: {to_email} | Code: {code}\n")
        return True
        
    msg = MIMEMultipart()
    msg['From'] = GMAIL_ADDRESS
    msg['To'] = to_email
    msg['Subject'] = "CineMatch Password Reset Code"
    body = f"Your CineMatch password reset code is: {code}\nIt will expire in 10 minutes."
    msg.attach(MIMEText(body, 'plain'))
    
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        text = msg.as_string()
        server.sendmail(GMAIL_ADDRESS, to_email, text)
        server.quit()
        return True
    except Exception as e:
        print("Email Send Error:", e)
        return False

@app.route("/api/user/forgot_password", methods=["POST"])
def forgot_password():
    email = request.json.get('email')
    if not email:
        return jsonify({"error": "Email required"}), 400
        
    conn = get_user_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
    user = cursor.fetchone()
    
    if user:
        code = str(secrets.randbelow(900000) + 100000)
        hashed_code = generate_password_hash(code)
        expiry = time.time() + 600 # 10 minutes
        cursor.execute("UPDATE users SET reset_code = ?, reset_expiry = ? WHERE id = ?", (hashed_code, expiry, user[0]))
        conn.commit()
        
        if send_reset_email(email, code):
            conn.close()
            return jsonify({"message": "Reset code sent to email"})
        else:
            conn.close()
            return jsonify({"error": "Failed to send email. Check SMTP setup."}), 500
            
    conn.close()
    # Always return success to prevent email enumeration
    return jsonify({"message": "If that email is registered, a code was sent."})

@app.route("/api/user/reset_password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip()
    code = (data.get('code') or '').strip()
    new_password = data.get('new_password') or ''
    if len(new_password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    
    conn = get_user_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, reset_code, reset_expiry FROM users WHERE email = ?", (email,))
    user = cursor.fetchone()
    
    if user and user[1] and check_password_hash(user[1], code):
        if time.time() > user[2]:
            conn.close()
            return jsonify({"error": "Reset code expired"}), 400
            
        hashed = generate_password_hash(new_password)
        cursor.execute("UPDATE users SET password = ?, reset_code = NULL, reset_expiry = NULL WHERE id = ?", (hashed, user[0]))
        conn.commit()
        conn.close()
        session['username'] = new_username
        return jsonify({"message": "Password reset successful"})
        
    conn.close()
    return jsonify({"error": "Invalid reset code"}), 400

# --- MOVIE ENDPOINTS ---
@app.route("/api/search", methods=["GET"])
def search_movies():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"results": []})

    # 1. Try TMDB first (has posters + overviews)
    data = fetch_from_tmdb("/search/movie", {"query": query, "region": "IN"})
    if data and data.get('results'):
        results = [format_tmdb_movie(m) for m in data['results'] if m.get('poster_path')][:12]
        if results:
            return jsonify({"results": results, "source": "tmdb"})

    # 2. Fall back to local IMDb DB (191K films, always available)
    local_results = search_imdb_local(query, limit=12)
    return jsonify({"results": local_results, "source": "imdb_local"})


@app.route("/api/imdb/search", methods=["GET"])
def imdb_search():
    """Direct search against the local 191K-film IMDb SQLite database."""
    query = request.args.get("q", "").strip()
    limit = min(int(request.args.get("limit", 20)), 50)
    if not query or len(query) < 2:
        return jsonify({"results": [], "total": 0})
    results = search_imdb_local(query, limit=limit)
    return jsonify({"results": results, "total": len(results)})


@app.route("/api/imdb/recommend", methods=["GET"])
def imdb_recommend():
    """Genre-based recommendations from local IMDb DB."""
    genre   = request.args.get("genre", "Drama")
    year    = request.args.get("year")
    limit   = min(int(request.args.get("limit", 12)), 30)
    exclude = request.args.get("exclude")
    results = recommend_imdb_local(genre, year=year, limit=limit, exclude_imdb_id=exclude)
    return jsonify({"results": results, "total": len(results)})

def get_ml_recommendations(movie_id, limit=4, mood_filter=None, source_meta=None):
    """
    Recommend truly connected movies using:
      1. Synopsis + review text TF-IDF cosine similarity
      2. Genre overlap
      3. Release time-period proximity (year ± 7 years)
      4. Original language match
    """
    source_meta = source_meta or {}
    source_title = (source_meta.get('title') or '').strip().lower()
    source_synopsis = source_meta.get('synopsis') or ''
    source_genre = source_meta.get('genre') or ''
    source_lang = source_meta.get('language') or ''
    review_text = source_meta.get('review_text') or ''
    try:
        source_year = int(str(source_meta.get('year') or '')[:4])
    except Exception:
        source_year = None

    source_genre_ids = set()
    source_lang_code = None

    # Fetch full TMDB details for source movie if numeric ID
    if str(movie_id).isdigit():
        details = fetch_from_tmdb(f"/movie/{movie_id}")
        if details:
            source_title = (details.get('title') or source_title).lower()
            source_synopsis = details.get('overview') or source_synopsis
            source_lang_code = details.get('original_language')
            if not source_lang and source_lang_code:
                source_lang = get_language_name(source_lang_code)
            if details.get('genres'):
                source_genre_ids = {g['id'] for g in details['genres']}
                source_genre = ', '.join(g['name'] for g in details['genres'])
            if not source_year and details.get('release_date'):
                try:
                    source_year = int(details['release_date'][:4])
                except Exception:
                    pass

    # Reverse-map language code if needed
    if not source_lang_code and source_lang:
        for code, name in LANG_MAP.items():
            if name.lower() == source_lang.lower():
                source_lang_code = code
                break

    # Reverse-map genre IDs if needed
    if not source_genre_ids and source_genre:
        for gid, gname in GENRE_MAP.items():
            if gname.lower() in source_genre.lower():
                source_genre_ids.add(gid)

    candidates_by_id = {}

    def add_tmdb_candidates(items):
        for m in (items or []):
            mid = m.get('id')
            if not mid or str(mid) == str(movie_id):
                continue
            if not m.get('poster_path'):
                continue
            if (m.get('title') or '').strip().lower() == source_title:
                continue
            candidates_by_id[str(mid)] = m

    # 1. Gather TMDB similar + recommendations
    if str(movie_id).isdigit():
        rec_res = fetch_from_tmdb(f"/movie/{movie_id}/recommendations")
        sim_res = fetch_from_tmdb(f"/movie/{movie_id}/similar")
        add_tmdb_candidates((rec_res or {}).get('results'))
        add_tmdb_candidates((sim_res or {}).get('results'))

    # 2. Gather era + genre + language matched candidates via TMDB Discover
    discover_params = {"sort_by": "vote_count.desc", "vote_count.gte": 20}
    if source_genre_ids:
        discover_params["with_genres"] = ",".join(str(g) for g in list(source_genre_ids)[:2])
    if source_year:
        discover_params["primary_release_date.gte"] = f"{max(1920, source_year - 7)}-01-01"
        discover_params["primary_release_date.lte"] = f"{source_year + 7}-12-31"
    if source_lang_code:
        discover_params["with_original_language"] = source_lang_code

    disc_res = fetch_from_tmdb("/discover/movie", discover_params)
    add_tmdb_candidates((disc_res or {}).get('results'))

    # If same-language + era pool was small, broaden to same genre + same era (any language)
    if len(candidates_by_id) < 6 and source_lang_code:
        broad_params = {k: v for k, v in discover_params.items() if k != "with_original_language"}
        disc_broad = fetch_from_tmdb("/discover/movie", broad_params)
        add_tmdb_candidates((disc_broad or {}).get('results'))

    candidates = list(candidates_by_id.values())

    if candidates:
        # Score candidates by: TF-IDF(synopsis + review) + Genre overlap + Era proximity + Language match
        query_text = f"{source_synopsis} {source_genre} {review_text}".strip()
        cand_texts = [
            f"{m.get('overview', '')} {' '.join(GENRE_MAP.get(g, '') for g in (m.get('genre_ids') or []))}".strip()
            for m in candidates
        ]

        tfidf_sims = [0.0] * len(candidates)
        if query_text and any(cand_texts):
            try:
                tfidf = TfidfVectorizer(stop_words='english')
                matrix = tfidf.fit_transform([query_text] + cand_texts)
                tfidf_sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten().tolist()
            except Exception:
                pass

        scored = []
        for idx, m in enumerate(candidates):
            score = float(tfidf_sims[idx]) * 0.45

            # Genre overlap
            c_genres = set(m.get('genre_ids') or [])
            if source_genre_ids and c_genres:
                overlap = len(source_genre_ids & c_genres) / max(1, len(source_genre_ids | c_genres))
                score += overlap * 0.35

            # Time-period proximity
            c_year_str = (m.get('release_date') or '')[:4]
            if source_year and c_year_str.isdigit():
                diff = abs(source_year - int(c_year_str))
                if diff <= 5:
                    score += 0.25
                elif diff <= 10:
                    score += 0.15
                elif diff <= 15:
                    score += 0.05

            # Original language match
            if source_lang_code and m.get('original_language') == source_lang_code:
                score += 0.20

            # Mood keyword boost
            if mood_filter == 'romantic' and 10749 in c_genres:
                score += 0.15
            elif mood_filter == 'sad' and 18 in c_genres:
                score += 0.15

            scored.append((score, m))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [format_tmdb_movie(m) for _, m in scored[:limit]]

    # 3. Local IMDb fallback strictly matching genre + release time period
    genre_hint = (source_genre or 'Drama').split(',')[0].strip()
    return recommend_imdb_local(genre_hint, year=source_year, limit=limit, exclude_imdb_id=str(movie_id))


# ── Smart Personalized Recommendation Engine ──────────────────────────────────

def _get_user_saved_profile(username):
    """Fetch top_movies, top_series, top_directors JSON lists from user_profiles."""
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT top_movies, top_series, top_directors FROM user_profiles WHERE username = ?",
            (username,)
        )
        row = cursor.fetchone()
        conn.close()
        if not row:
            return [], [], []
        return (
            json.loads(row[0]) if row[0] else [],
            json.loads(row[1]) if row[1] else [],
            json.loads(row[2]) if row[2] else [],
        )
    except Exception:
        return [], [], []


def build_user_taste_profile(username):
    """
    Analyse a user's review history + saved Top 5 Movies, Web Series & Directors
    to build a unified taste profile.
    """
    rows = []
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT movie_title, movie_id, rating, sentiment_score
            FROM reviews WHERE username = ?
            ORDER BY id DESC
        ''', (username,))
        rows = cursor.fetchall()
        conn.close()
    except Exception as e:
        print('Taste profile error:', e)

    top_movies, top_series, top_directors = _get_user_saved_profile(username)

    if not rows and not top_movies and not top_series and not top_directors:
        return None

    genre_weights = {}
    watched_titles = set()
    watched_series = set()
    total_rating = 0

    def add_genre_weight(genre_str, weight):
        if not genre_str:
            return
        for g in str(genre_str).split(','):
            g = g.strip()
            if g and g not in ('Movie', 'Series', 'Unknown'):
                genre_weights[g] = genre_weights.get(g, 0) + weight

    # 1. Signals from watched & reviewed movies
    for movie_title, movie_id, rating, sentiment_score in rows:
        watched_titles.add((movie_title or '').lower())
        total_rating += (rating or 0)
        star_norm = (rating or 0) / 5.0
        sent_norm = float(sentiment_score or 0.5)
        weight = (star_norm * 0.6) + (sent_norm * 0.4)

        matched = False
        try:
            conn = sqlite3.connect(DB_PATH, timeout=15)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT genre FROM imdb_movies WHERE title LIKE ? COLLATE NOCASE LIMIT 1",
                (f'%{movie_title}%',)
            )
            row = cursor.fetchone()
            conn.close()
            if row and row[0]:
                add_genre_weight(row[0], weight)
                matched = True
        except Exception:
            pass

        if not matched and movie_id and str(movie_id).isdigit():
            details = fetch_from_tmdb(f'/movie/{movie_id}')
            if details and details.get('genres'):
                for g in details['genres']:
                    add_genre_weight(g['name'], weight)

    # 2. Signals from Top 5 Favourite Movies
    for m in top_movies:
        t = (m.get('title') or '').lower()
        if t:
            watched_titles.add(t)
        add_genre_weight(m.get('genre'), 1.2)

    # 3. Signals from Top 5 Favourite Web Series
    for s in top_series:
        t = (s.get('title') or '').lower()
        if t:
            watched_series.add(t)
        add_genre_weight(s.get('genre'), 1.1)

    if genre_weights:
        max_w = max(genre_weights.values())
        genre_weights = {g: round(w / max_w, 3) for g, w in genre_weights.items()}

    top_genres = sorted(genre_weights, key=genre_weights.get, reverse=True)[:5]
    avg_rating = round(total_rating / len(rows), 2) if rows else 0

    return {
        'genre_weights': genre_weights,
        'watched_titles': watched_titles,
        'watched_series': watched_series,
        'avg_rating': avg_rating,
        'top_genres': top_genres,
        'review_count': len(rows),
        'top_movies': top_movies,
        'top_series': top_series,
        'top_directors': top_directors,
    }


def get_smart_recommendations(username, limit=12):
    """
    Return personalised MOVIE recommendations blending:
      1. Saved Top 5 Directors' filmographies
      2. Similar films to Saved Top 5 Movies
      3. Weighted genres from watched/reviewed movies + Top 5 Movies + Top 5 Series
      4. Trending/IMDb fallback if no signals exist
    """
    profile = build_user_taste_profile(username)

    if not profile:
        trending = fetch_from_tmdb('/trending/movie/week')
        indian   = fetch_from_tmdb('/discover/movie',
                                   {'with_origin_country': 'IN', 'sort_by': 'popularity.desc'})
        combined = []
        if indian and indian.get('results'):
            combined += [format_tmdb_movie(m) for m in indian['results'][:8] if m.get('poster_path')]
        if trending and trending.get('results'):
            combined += [format_tmdb_movie(m) for m in trending['results'][:6] if m.get('poster_path')]
        return combined[:limit], None

    watched = profile['watched_titles']
    seen_titles = set(watched)
    results = []

    # 1. Picks from Saved Top 5 Directors
    for d in profile.get('top_directors', [])[:5]:
        d_id = str(d.get('id', ''))
        d_name = d.get('name', 'Director')
        if d_id.startswith('dir_'):
            person_id = d_id.replace('dir_', '', 1)
            credits = fetch_from_tmdb(f'/person/{person_id}/movie_credits')
            if credits and credits.get('crew'):
                directed = [
                    m for m in credits['crew']
                    if m.get('job') == 'Director' and m.get('poster_path')
                ]
                directed.sort(key=lambda m: (m.get('vote_count') or 0, m.get('popularity') or 0), reverse=True)
                added = 0
                for m in directed:
                    t = (m.get('title') or '').lower()
                    if not t or t in seen_titles:
                        continue
                    seen_titles.add(t)
                    fm = format_tmdb_movie(m)
                    fm['match_score'] = 0.96
                    fm['reason'] = f"Directed by {d_name}"
                    results.append(fm)
                    added += 1
                    if added >= 2:
                        break

    # 2. Picks similar to Saved Top 5 Movies
    for fav_m in profile.get('top_movies', [])[:5]:
        mid = str(fav_m.get('id', ''))
        mtitle = fav_m.get('title', '')
        if mid.isdigit():
            sim = fetch_from_tmdb(f'/movie/{mid}/recommendations') or fetch_from_tmdb(f'/movie/{mid}/similar')
            if sim and sim.get('results'):
                added = 0
                for m in sim['results']:
                    if not m.get('poster_path'):
                        continue
                    t = (m.get('title') or '').lower()
                    if not t or t in seen_titles:
                        continue
                    seen_titles.add(t)
                    fm = format_tmdb_movie(m)
                    fm['match_score'] = 0.91
                    fm['reason'] = f"Because you love {mtitle}"
                    results.append(fm)
                    added += 1
                    if added >= 2:
                        break

    # 3. Genre-based IMDb picks from Reviews + Top 5 Movies + Top 5 Series
    remaining = limit - len(results)
    if remaining > 0 and profile.get('top_genres'):
        top_genres = profile['top_genres'][:3]
        weights = profile['genre_weights']
        seen_ids = set()
        scored = []
        try:
            conn = sqlite3.connect(DB_PATH, timeout=15)
            cursor = conn.cursor()
            for genre in top_genres:
                genre_weight = weights.get(genre, 0.5)
                cursor.execute('''
                    SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
                    FROM imdb_movies
                    WHERE genre LIKE ? COLLATE NOCASE
                      AND votes > 5000
                      AND rating >= 6.5
                    ORDER BY rating DESC, votes DESC
                    LIMIT 50
                ''', (f'%{genre}%',))
                for row in cursor.fetchall():
                    imdb_id, title = row[0], row[1]
                    if imdb_id in seen_ids or title.lower() in seen_titles:
                        continue
                    seen_ids.add(imdb_id)
                    imdb_rating = float(row[5]) if row[5] else 0.0
                    score = (imdb_rating / 10.0) * genre_weight
                    scored.append((score, genre, row))
            conn.close()
        except Exception as e:
            print('Smart recommend DB error:', e)

        scored.sort(key=lambda x: x[0], reverse=True)
        for score, genre, row in scored[:remaining]:
            movie = format_imdb_movie(row)
            movie['match_score'] = round(score, 3)
            movie['reason'] = f"Matches your {genre} taste"
            seen_titles.add(movie['title'].lower())
            results.append(movie)

    return results[:limit], profile


def get_smart_series_recommendations(username, limit=12):
    """
    Return personalised WEB SERIES recommendations blending:
      1. Similar series to Saved Top 5 Web Series
      2. Weighted genres from Top 5 Series + Top 5 Movies + Reviewed Movies
      3. Trending/IMDb series fallback
    """
    profile = build_user_taste_profile(username)

    if not profile:
        trending = fetch_from_tmdb('/trending/tv/week')
        if trending and trending.get('results'):
            out = []
            for s in trending['results'][:limit]:
                if not s.get('poster_path'):
                    continue
                out.append({
                    'id': f"tv_{s.get('id')}",
                    'title': s.get('name', 'Unknown'),
                    'genre': GENRE_MAP.get((s.get('genre_ids') or [None])[0], 'Series'),
                    'language': get_language_name(s.get('original_language')) or 'Unknown',
                    'year': (s.get('first_air_date') or '')[:4] or 'N/A',
                    'poster_url': f"https://image.tmdb.org/t/p/w500{s['poster_path']}",
                    'synopsis': s.get('overview', ''),
                    'rating': s.get('vote_average', 0.0),
                    'media_type': 'series'
                })
            if out:
                return out
        return []

    seen_titles = set(profile.get('watched_series', set()))
    results = []

    # 1. Similar series to Saved Top 5 Web Series
    for fav_s in profile.get('top_series', [])[:5]:
        sid = str(fav_s.get('id', ''))
        stitle = fav_s.get('title', '')
        if sid.startswith('tv_'):
            tv_id = sid.replace('tv_', '', 1)
            sim = fetch_from_tmdb(f'/tv/{tv_id}/recommendations') or fetch_from_tmdb(f'/tv/{tv_id}/similar')
            if sim and sim.get('results'):
                added = 0
                for s in sim['results']:
                    if not s.get('poster_path'):
                        continue
                    t = (s.get('name') or '').lower()
                    if not t or t in seen_titles:
                        continue
                    seen_titles.add(t)
                    results.append({
                        'id': f"tv_{s.get('id')}",
                        'title': s.get('name', 'Unknown'),
                        'genre': GENRE_MAP.get((s.get('genre_ids') or [None])[0], 'Series'),
                        'language': get_language_name(s.get('original_language')) or 'Unknown',
                        'year': (s.get('first_air_date') or '')[:4] or 'N/A',
                        'poster_url': f"https://image.tmdb.org/t/p/w500{s['poster_path']}",
                        'synopsis': s.get('overview', ''),
                        'rating': s.get('vote_average', 0.0),
                        'match_score': 0.93,
                        'reason': f"Because you love {stitle}",
                        'media_type': 'series'
                    })
                    added += 1
                    if added >= 3:
                        break

    # 2. Genre-based IMDb Web Series picks (from 377K imdb_series table)
    remaining = limit - len(results)
    if remaining > 0 and profile.get('top_genres'):
        top_genres = profile['top_genres'][:3]
        weights = profile['genre_weights']
        seen_ids = set()
        scored = []
        try:
            conn = sqlite3.connect(DB_PATH, timeout=15)
            cursor = conn.cursor()
            for genre in top_genres:
                genre_weight = weights.get(genre, 0.5)
                cursor.execute('''
                    SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
                    FROM imdb_series
                    WHERE genre LIKE ? COLLATE NOCASE
                      AND votes > 5000
                      AND rating >= 7.0
                    ORDER BY rating DESC, votes DESC
                    LIMIT 40
                ''', (f'%{genre}%',))
                for row in cursor.fetchall():
                    imdb_id, title = row[0], row[1]
                    if imdb_id in seen_ids or title.lower() in seen_titles:
                        continue
                    seen_ids.add(imdb_id)
                    imdb_rating = float(row[5]) if row[5] else 0.0
                    score = (imdb_rating / 10.0) * genre_weight
                    scored.append((score, genre, row))
            conn.close()
        except Exception as e:
            print('Smart series recommend DB error:', e)

        scored.sort(key=lambda x: x[0], reverse=True)
        for score, genre, row in scored[:remaining]:
            series_item = format_imdb_movie(row)
            series_item['match_score'] = round(score, 3)
            series_item['reason'] = f"Matches your {genre} taste"
            series_item['media_type'] = 'series'
            seen_titles.add(series_item['title'].lower())
            results.append(series_item)

    return results[:limit]


@app.route('/api/smart_recommend', methods=['GET'])
def smart_recommend():
    """
    Personalised movie + web series recommendations endpoint.
    GET /api/smart_recommend?username=<user>&limit=12
    """
    username = request.args.get('username', '').strip()
    limit    = min(int(request.args.get('limit', 12)), 30)

    if not username:
        return jsonify({'error': 'username required'}), 400

    results, profile = get_smart_recommendations(username, limit=limit)
    series_results = get_smart_series_recommendations(username, limit=limit)

    response = {
        'results': results,
        'series_results': series_results,
        'total': len(results),
        'series_total': len(series_results),
        'profile': {
            'top_genres': profile['top_genres'] if profile else [],
            'top_directors': [d.get('name') for d in profile.get('top_directors', [])] if profile else [],
            'avg_rating': profile['avg_rating'] if profile else 0,
            'review_count': profile['review_count'] if profile else 0,
            'fav_movies_count': len(profile.get('top_movies', [])) if profile else 0,
            'fav_series_count': len(profile.get('top_series', [])) if profile else 0,
        } if profile else None
    }
    return jsonify(response)


@app.route("/api/recommend", methods=["GET"])
def get_recommendations():
    movie_id = request.args.get("movie_id")
    username = request.args.get("username")

    # ── If username given but no movie_id → personalised smart recs ───────────
    if username and not movie_id:
        results, profile = get_smart_recommendations(username, limit=12)
        if results:
            return jsonify({"results": results})

    # ── Fallback: find user's best-rated movie and recommend similar ───────────
    if not movie_id and username:
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT movie_id FROM reviews WHERE username = ? ORDER BY sentiment_score DESC LIMIT 1",
            (username,))
        row = cursor.fetchone()
        conn.close()
        if row:
            movie_id = row[0]

    if not movie_id:
        trending = fetch_from_tmdb("/trending/movie/week")
        indian   = fetch_from_tmdb("/discover/movie",
                                   {"with_origin_country": "IN", "sort_by": "popularity.desc"})
        combined_results = []
        if indian and 'results' in indian:
            combined_results.extend([format_tmdb_movie(m) for m in indian['results'][:8]])
        if trending and 'results' in trending:
            combined_results.extend([format_tmdb_movie(m) for m in trending['results'][:4]])
        if combined_results:
            return jsonify({"results": combined_results})

        # Local IMDb fallback if TMDB is unreachable
        try:
            conn = sqlite3.connect(DB_PATH, timeout=15)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
                FROM imdb_movies
                WHERE votes > 100000 AND rating >= 7.5
                ORDER BY votes DESC
                LIMIT 12
            ''')
            rows = cursor.fetchall()
            conn.close()
            return jsonify({"results": [format_imdb_movie(r) for r in rows]})
        except Exception as e:
            print("Home fallback error:", e)
        return jsonify({"results": []})

    results = get_ml_recommendations(movie_id, limit=12)
    return jsonify({"results": results})


def _ordinal(n):
    n = int(n)
    if 11 <= (n % 100) <= 13:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def _watch_key(movie_id, review_scope, season_num, episode_num):
    return (
        str(movie_id or ""),
        review_scope or "whole",
        season_num if season_num is not None else "",
        episode_num if episode_num is not None else "",
    )


@app.route("/api/review", methods=["POST"])
def submit_review():
    data = request.get_json(silent=True) or {}
    review_text = (data.get("review_text") or "").lower()
    rating = float(data.get("rating", 0))
    username = require_auth_user(data.get("username"))
    if not username:
        return jsonify({"error": "Authentication required. Please sign in again."}), 401
    movie_id = data.get("movie_id")
    movie_title = data.get("movie_title", "Unknown")
    poster_url = data.get("poster_url", "")

    # Block rating/reviewing unreleased movies or series
    today_iso = datetime.date.today().isoformat()
    rel_date = (data.get("release_date") or "").strip()
    yr_str = str(data.get("year") or "").strip()[:4]
    if rel_date and len(rel_date) == 10 and rel_date > today_iso:
        return jsonify({"error": f"Cannot review before release ({rel_date})."}), 400
    if yr_str.isdigit() and int(yr_str) > datetime.date.today().year:
        return jsonify({"error": f"Cannot review an upcoming {yr_str} release."}), 400
    
    # Use real ML model if loaded and review text is provided
    if sentiment_model is not None and tfidf_vectorizer is not None and review_text:
        cleaned_review = preprocess_text(review_text) or review_text
        X = tfidf_vectorizer.transform([cleaned_review])
        probabilities = sentiment_model.predict_proba(X)[0]
        positive_prob = float(probabilities[1])

        if rating > 0:
            star_score = rating / 5.0
            score = (positive_prob * 0.40) + (star_score * 0.60)
            if rating >= 4.5:
                score = max(score, 0.86)
            elif rating >= 4.0:
                score = max(score, 0.76)
            elif rating <= 1.5:
                score = min(score, 0.24)
            elif rating <= 2.0:
                score = min(score, 0.34)
        else:
            score = positive_prob

        if score >= 0.6:
            sentiment = "Positive"
            tags = ["Thrilling", "Exciting"] if score >= 0.8 else ["Good", "Recommended"]
        elif score <= 0.4:
            sentiment = "Negative"
            tags = ["Disappointing", "Boring"] if score <= 0.2 else ["Flawed"]
        else:
            sentiment = "Neutral"
            tags = ["Average", "Mixed Feelings"]
    elif rating > 0:
        # Star-only review (or ML unavailable): derive score accurately from star rating
        score = round(min(1.0, max(0.05, rating / 5.0)), 3)
        if rating >= 4.5:
            sentiment = "Positive"
            tags = ["Masterpiece", "Highly Recommended"]
        elif rating >= 3.5:
            sentiment = "Positive"
            tags = ["Great Watch", "Recommended"]
        elif rating >= 2.5:
            sentiment = "Neutral"
            tags = ["Decent", "Mixed Feelings"]
        else:
            sentiment = "Negative"
            tags = ["Disappointing", "Underwhelming"]
    else:
        sentiment = "Neutral"
        score = 0.5
        tags = ["Average"]
            
    # Save or Update in Database
    saved_review_id = data.get('review_id')
    watch_count = 1
    if username and movie_id:
        try:
            now_str = datetime.datetime.now().strftime("%b %Y")
            movie_lang = data.get('language') or 'English'
            movie_year = data.get('year') or ''
            media_type = data.get('media_type') or ('series' if str(movie_id).startswith('tv_') else 'movie')
            review_scope = data.get('review_scope') or 'whole'
            season_num = data.get('season_num')
            episode_num = data.get('episode_num')
            episode_title = data.get('episode_title') or ''

            conn = get_user_db()
            cursor = conn.cursor()
            if saved_review_id:
                cursor.execute('''
                    UPDATE reviews
                    SET rating = ?, sentiment_score = ?, review_text = ?, sentiment_label = ?,
                        review_scope = ?, season_num = ?, episode_num = ?, episode_title = ?
                    WHERE id = ? AND username = ?
                ''', (
                    rating, score, review_text, sentiment,
                    review_scope, season_num, episode_num, episode_title,
                    saved_review_id, username
                ))
            else:
                cursor.execute('''
                    INSERT INTO reviews (
                        username, movie_id, movie_title, poster_url, rating,
                        sentiment_score, review_text, sentiment_label, language, year, logged_date,
                        media_type, review_scope, season_num, episode_num, episode_title
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    username, str(movie_id), movie_title, poster_url, rating,
                    score, review_text, sentiment, movie_lang, movie_year, now_str,
                    media_type, review_scope, season_num, episode_num, episode_title
                ))
                saved_review_id = cursor.lastrowid

            # Compute chronological watch number for this user + title (+ scope)
            cursor.execute('''
                SELECT id, review_scope, season_num, episode_num
                FROM reviews
                WHERE username = ? AND movie_id = ?
                ORDER BY id ASC
            ''', (username, str(movie_id)))
            target_key = _watch_key(movie_id, review_scope, season_num, episode_num)
            same_key_ids = [
                row[0] for row in cursor.fetchall()
                if _watch_key(movie_id, row[1], row[2], row[3]) == target_key
            ]
            if saved_review_id in same_key_ids:
                watch_count = same_key_ids.index(saved_review_id) + 1
            else:
                watch_count = max(1, len(same_key_ids))

            conn.commit()
            conn.close()
        except Exception as e:
            print("DB Review Save Error:", e)
            
    # Immediate Recommendations for the Modal based on Mood and Genre
    mood = None
    sad_keywords = ["sad", "cried", "heartbreaking", "tragic", "depressing", "emotional", "tears"]
    romantic_keywords = ["romantic", "love", "romance", "sweet", "cute", "couple"]
    
    # 1. Check Keywords
    if any(word in review_text for word in sad_keywords):
        mood = 'sad'
    elif any(word in review_text for word in romantic_keywords):
        mood = 'romantic'
    
    # 2. Check Movie's own Genre (only for numeric TMDB movie IDs)
    req_media_type = data.get('media_type') or ('series' if str(movie_id).startswith('tv_') else 'movie')
    if not mood and movie_id and req_media_type == 'movie' and str(movie_id).isdigit():
        details = fetch_from_tmdb(f"/movie/{movie_id}")
        if details and details.get('genres'):
            genre_ids = [g['id'] for g in details['genres']]
            if 10749 in genre_ids: # Romance
                mood = 'romantic'
            elif 18 in genre_ids and rating <= 3: # Sad Drama
                mood = 'sad'

    suggested_movies = []
    if movie_id:
        if req_media_type == 'series' and str(movie_id).startswith('tv_'):
            tv_id = str(movie_id).replace('tv_', '', 1)
            tv_sim = fetch_from_tmdb(f"/tv/{tv_id}/recommendations") or fetch_from_tmdb(f"/tv/{tv_id}/similar")
            if tv_sim and tv_sim.get('results'):
                for s in tv_sim['results'][:3]:
                    if not s.get('poster_path'):
                        continue
                    suggested_movies.append({
                        'id': f"tv_{s.get('id')}",
                        'title': s.get('name', 'Unknown'),
                        'genre': GENRE_MAP.get((s.get('genre_ids') or [None])[0], 'Series'),
                        'language': get_language_name(s.get('original_language')) or 'Unknown',
                        'year': (s.get('first_air_date') or '')[:4] or 'N/A',
                        'poster_url': f"https://image.tmdb.org/t/p/w500{s['poster_path']}",
                        'synopsis': s.get('overview', ''),
                        'rating': s.get('vote_average', 0.0),
                        'media_type': 'series'
                    })
        elif str(movie_id).isdigit():
            suggested_movies = get_ml_recommendations(
                movie_id,
                limit=3,
                mood_filter=mood,
                source_meta={
                    'title': movie_title,
                    'year': data.get('year'),
                    'genre': data.get('genre'),
                    'language': data.get('language'),
                    'synopsis': data.get('synopsis'),
                    'review_text': review_text
                }
            )

        # Local IMDb fallback if TMDB returned nothing
        if not suggested_movies:
            genre_hint = (data.get('genre') or 'Drama').split(',')[0].strip()
            if req_media_type == 'movie':
                suggested_movies = recommend_imdb_local(genre_hint, limit=3, exclude_imdb_id=str(movie_id))
            else:
                try:
                    conn = sqlite3.connect(DB_PATH, timeout=15)
                    cursor = conn.cursor()
                    cursor.execute('''
                        SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
                        FROM imdb_series
                        WHERE genre LIKE ? COLLATE NOCASE AND votes > 5000 AND rating >= 7.0
                        ORDER BY rating DESC, votes DESC LIMIT 3
                    ''', (f'%{genre_hint}%',))
                    rows = cursor.fetchall()
                    conn.close()
                    for r in rows:
                        item = format_imdb_movie(r)
                        item['media_type'] = 'series'
                        suggested_movies.append(item)
                except Exception:
                    pass
        
    is_rewatch = watch_count >= 2
    rewatch_label = f"Rewatch ({_ordinal(watch_count)} Watch)" if is_rewatch else ""
    return jsonify({
        "review_id": saved_review_id,
        "watch_count": watch_count,
        "is_rewatch": is_rewatch,
        "rewatch_label": rewatch_label,
        "sentiment": sentiment,
        "sentiment_score": score,
        "tone_tags": tags,
        "satisfaction": "Satisfied" if score > 0.6 else "Dissatisfied",
        "recommendations": suggested_movies
    })


@app.route("/api/review/<int:review_id>", methods=["DELETE", "POST"])
def delete_review(review_id):
    body = request.get_json(silent=True) or {}
    req_user = (request.args.get("username") or body.get("username") or "").strip()
    username = require_auth_user(req_user)
    if not username:
        return jsonify({"error": "Authentication required"}), 401
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM reviews WHERE id = ? AND username = ?", (review_id, username))
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        if deleted:
            return jsonify({"message": "Review deleted", "review_id": review_id})
        return jsonify({"error": "Review not found"}), 404
    except Exception as e:
        print("Delete Review Error:", e)
        return jsonify({"error": "Failed to delete review"}), 500

@app.route("/api/user/reviews", methods=["GET"])
def get_user_reviews():
    username = request.args.get('username')
    if not username:
        return jsonify({"results": []})
        
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT movie_id, movie_title, poster_url, rating, sentiment_score, review_text, sentiment_label,
                   language, year, logged_date, media_type, review_scope, season_num, episode_num, episode_title, id
            FROM reviews WHERE username = ? 
            ORDER BY id DESC
        ''', (username,))
        rows = cursor.fetchall()
        conn.close()
        
        # Compute chronological watch_count per (movie_id, scope, season, episode)
        watch_counts = {}
        chrono_items = []
        for r in reversed(rows):
            lang = r[7] if len(r) > 7 and r[7] else "English"
            year = r[8] if len(r) > 8 and r[8] else ""
            logged_date = r[9] if len(r) > 9 and r[9] else "Recent"
            media_type = r[10] if len(r) > 10 and r[10] else ("series" if str(r[0]).startswith("tv_") else "movie")
            review_scope = r[11] if len(r) > 11 and r[11] else "whole"
            season_num = r[12] if len(r) > 12 else None
            episode_num = r[13] if len(r) > 13 else None
            episode_title = r[14] if len(r) > 14 and r[14] else ""

            wk = _watch_key(r[0], review_scope, season_num, episode_num)
            watch_counts[wk] = watch_counts.get(wk, 0) + 1
            wc = watch_counts[wk]
            is_rewatch = wc >= 2
            rewatch_label = f"Rewatch ({_ordinal(wc)} Watch)" if is_rewatch else ""

            chrono_items.append({
                "review_id": r[15] if len(r) > 15 else None,
                "id": r[0],
                "title": r[1],
                "poster_url": r[2],
                "rating": r[3],
                "sentiment_score": r[4],
                "review_text": r[5],
                "sentiment": r[6],
                "language": lang,
                "year": year,
                "logged_date": logged_date,
                "media_type": media_type,
                "review_scope": review_scope,
                "season_num": season_num,
                "episode_num": episode_num,
                "episode_title": episode_title,
                "watch_count": wc,
                "is_rewatch": is_rewatch,
                "rewatch_label": rewatch_label
            })
        results = list(reversed(chrono_items))
        return jsonify({"results": results})
    except Exception as e:
        print("Fetch Reviews Error:", e)
        return jsonify({"results": []})

# ── PROFILE & SEARCH (SERIES / DIRECTORS) ENDPOINTS ──────────────────────────

@app.route("/api/profile", methods=["GET"])
def get_profile():
    req_user = request.args.get("username", "").strip()
    username = require_auth_user(req_user)
    if not username:
        return jsonify({"error": "Authentication required"}), 401

    try:
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute("SELECT username, email FROM users WHERE username = ?", (username,))
        user_row = cursor.fetchone()
        if not user_row:
            conn.close()
            return jsonify({"error": "User not found"}), 404

        cursor.execute(
            "SELECT avatar_data, top_movies, top_series, top_directors FROM user_profiles WHERE username = ?",
            (username,)
        )
        prof_row = cursor.fetchone()
        followers_count = cursor.execute("SELECT COUNT(*) FROM follows WHERE following = ?", (username,)).fetchone()[0]
        following_count = cursor.execute("SELECT COUNT(*) FROM follows WHERE follower = ?", (username,)).fetchone()[0]
        conn.close()

        return jsonify({
            "username": user_row[0],
            "email": user_row[1],
            "avatar_data": prof_row[0] if prof_row else "",
            "top_movies": json.loads(prof_row[1]) if prof_row and prof_row[1] else [],
            "top_series": json.loads(prof_row[2]) if prof_row and prof_row[2] else [],
            "top_directors": json.loads(prof_row[3]) if prof_row and prof_row[3] else [],
            "followers_count": followers_count,
            "following_count": following_count,
        })
    except Exception as e:
        print("Get Profile Error:", e)
        return jsonify({"error": "Failed to load profile"}), 500


@app.route("/api/profile", methods=["POST"])
def update_profile():
    data = request.get_json(silent=True) or {}
    current_username = (data.get("current_username") or "").strip()
    if not require_auth_user(current_username):
        return jsonify({"error": "Authentication required"}), 401
    new_username = (data.get("username") or current_username).strip()
    new_email = (data.get("email") or "").strip()

    if not current_username or not new_username or not new_email:
        return jsonify({"error": "Username and email are required"}), 400

    avatar_data = data.get("avatar_data")
    top_movies = data.get("top_movies")
    top_series = data.get("top_series")
    top_directors = data.get("top_directors")

    try:
        conn = get_user_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id, email FROM users WHERE username = ?", (current_username,))
        user_row = cursor.fetchone()
        if not user_row:
            conn.close()
            return jsonify({"error": "User not found"}), 404

        user_id = user_row[0]

        # Check username/email uniqueness if changed
        if new_username != current_username:
            cursor.execute("SELECT id FROM users WHERE username = ? AND id != ?", (new_username, user_id))
            if cursor.fetchone():
                conn.close()
                return jsonify({"error": "Username is already taken"}), 400

        cursor.execute("SELECT id FROM users WHERE email = ? AND id != ?", (new_email, user_id))
        if cursor.fetchone():
            conn.close()
            return jsonify({"error": "Email is already in use"}), 400

        # Update users table
        cursor.execute("UPDATE users SET username = ?, email = ? WHERE id = ?", (new_username, new_email, user_id))

        # Cascade username change to reviews, profile, follows & messages
        if new_username != current_username:
            cursor.execute("UPDATE reviews SET username = ? WHERE username = ?", (new_username, current_username))
            cursor.execute("UPDATE user_profiles SET username = ? WHERE username = ?", (new_username, current_username))
            cursor.execute("UPDATE follows SET follower = ? WHERE follower = ?", (new_username, current_username))
            cursor.execute("UPDATE follows SET following = ? WHERE following = ?", (new_username, current_username))
            cursor.execute("UPDATE messages SET sender = ? WHERE sender = ?", (new_username, current_username))
            cursor.execute("UPDATE messages SET recipient = ? WHERE recipient = ?", (new_username, current_username))
            cursor.execute("UPDATE push_subscriptions SET username = ? WHERE username = ?", (new_username, current_username))

        # Ensure profile row exists
        cursor.execute("SELECT avatar_data, top_movies, top_series, top_directors FROM user_profiles WHERE username = ?", (new_username,))
        existing = cursor.fetchone()
        if not existing:
            cursor.execute(
                "INSERT INTO user_profiles (username, avatar_data, top_movies, top_series, top_directors) VALUES (?, ?, ?, ?, ?)",
                (
                    new_username,
                    avatar_data if avatar_data is not None else "",
                    json.dumps((top_movies or [])[:5]),
                    json.dumps((top_series or [])[:5]),
                    json.dumps((top_directors or [])[:5]),
                )
            )
        else:
            final_avatar = avatar_data if avatar_data is not None else existing[0]
            final_movies = json.dumps((top_movies or [])[:5]) if top_movies is not None else existing[1]
            final_series = json.dumps((top_series or [])[:5]) if top_series is not None else existing[2]
            final_dirs = json.dumps((top_directors or [])[:5]) if top_directors is not None else existing[3]
            cursor.execute(
                "UPDATE user_profiles SET avatar_data = ?, top_movies = ?, top_series = ?, top_directors = ? WHERE username = ?",
                (final_avatar, final_movies, final_series, final_dirs, new_username)
            )

        conn.commit()
        conn.close()
        session['username'] = new_username
        return jsonify({
            "message": "Profile updated",
            "username": new_username,
            "email": new_email
        })
    except Exception as e:
        print("Update Profile Error:", e)
        return jsonify({"error": "Failed to update profile"}), 500


@app.route("/api/search/series", methods=["GET"])
def search_series():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"results": []})

    # 1. Try TMDB TV search first (has posters + original language)
    data = fetch_from_tmdb("/search/tv", {"query": query})
    if data and data.get("results"):
        results = []
        for s in data["results"][:12]:
            poster = f"https://image.tmdb.org/t/p/w500{s['poster_path']}" if s.get("poster_path") else PLACEHOLDER_POSTER
            year = s.get("first_air_date", "")[:4] if s.get("first_air_date") else "N/A"
            lang = get_language_name(s.get("original_language")) or "Unknown"
            genre_name = "Series"
            if s.get("genre_ids"):
                for gid in s["genre_ids"]:
                    if gid in GENRE_MAP:
                        genre_name = GENRE_MAP[gid]
                        break
            results.append({
                "id": f"tv_{s.get('id')}",
                "title": s.get("name", "Unknown"),
                "genre": genre_name,
                "language": lang,
                "year": year,
                "release_date": s.get("first_air_date", ""),
                "poster_url": poster,
                "synopsis": s.get("overview", ""),
                "rating": s.get("vote_average", 0.0),
                "media_type": "series"
            })
        if results:
            return jsonify({"results": results, "source": "tmdb_tv"})

    # 2. Fall back to local imdb_series table
    try:
        conn = sqlite3.connect(DB_PATH, timeout=15)
        cursor = conn.cursor()
        like_q = f"{query}%"
        cursor.execute('''
            SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
            FROM imdb_series
            WHERE title LIKE ? COLLATE NOCASE
            ORDER BY votes DESC
            LIMIT 12
        ''', (like_q,))
        rows = cursor.fetchall()
        if len(rows) < 12:
            cursor.execute('''
                SELECT imdb_id, title, original_title, year, genre, rating, votes, poster_url
                FROM imdb_series
                WHERE title LIKE ? COLLATE NOCASE AND title NOT LIKE ? COLLATE NOCASE
                ORDER BY votes DESC
                LIMIT ?
            ''', (f"%{query}%", like_q, 12 - len(rows)))
            rows += cursor.fetchall()
        conn.close()
        out = []
        for r in rows:
            item = format_imdb_movie(r)
            item["media_type"] = "series"
            out.append(item)
        return jsonify({"results": out, "source": "imdb_series"})
    except Exception as e:
        print("Series local search error:", e)
        return jsonify({"results": []})


@app.route("/api/series/details", methods=["GET"])
def get_series_details():
    """Fetch accurate season count, episode count, and season list for a web series (TMDB + local IMDb fallback)."""
    series_id = (request.args.get("id") or "").strip()
    title = (request.args.get("title") or "").strip()
    year = (request.args.get("year") or "").strip()

    tv_id = None
    imdb_id = series_id if series_id.startswith("tt") else None

    if series_id.startswith("tv_"):
        tv_id = series_id.replace("tv_", "", 1)
    elif imdb_id:
        found = fetch_from_tmdb(f"/find/{imdb_id}", {"external_source": "imdb_id"})
        if found and found.get("tv_results"):
            tv_id = str(found["tv_results"][0].get("id"))

    if not tv_id and title:
        params = {"query": title}
        if year and year.isdigit():
            params["first_air_date_year"] = year
        search = fetch_from_tmdb("/search/tv", params)
        if search and search.get("results"):
            tv_id = str(search["results"][0].get("id"))

    details = fetch_from_tmdb(f"/tv/{tv_id}") if tv_id else None
    if details and details.get("seasons"):
        seasons = [
            {
                "season_number": s.get("season_number"),
                "name": s.get("name") or f"Season {s.get('season_number')}",
                "episode_count": s.get("episode_count") or 0,
                "air_date": s.get("air_date") or ""
            }
            for s in details["seasons"]
            if (s.get("season_number") or 0) > 0
        ]
        if seasons:
            return jsonify({
                "tmdb_id": tv_id,
                "title": details.get("name") or title,
                "number_of_seasons": details.get("number_of_seasons") or len(seasons),
                "number_of_episodes": details.get("number_of_episodes") or sum(s["episode_count"] for s in seasons),
                "status": details.get("status") or "",
                "overview": details.get("overview") or "",
                "seasons": seasons
            })

    # Local IMDb SQLite fallback (always available offline, 100% accurate counts)
    try:
        conn = sqlite3.connect(DB_PATH, timeout=15)
        cursor = conn.cursor()
        if not imdb_id and title:
            if year and year.isdigit():
                cursor.execute(
                    "SELECT imdb_id FROM imdb_series WHERE title = ? COLLATE NOCASE AND year = ? ORDER BY votes DESC LIMIT 1",
                    (title, year)
                )
                row = cursor.fetchone()
                if row:
                    imdb_id = row[0]
            if not imdb_id:
                cursor.execute(
                    "SELECT imdb_id FROM imdb_series WHERE title LIKE ? COLLATE NOCASE ORDER BY votes DESC LIMIT 1",
                    (title,)
                )
                row = cursor.fetchone()
                if row:
                    imdb_id = row[0]

        if imdb_id:
            cursor.execute(
                "SELECT season_number, episode_count FROM imdb_series_seasons WHERE parent_imdb_id = ? ORDER BY season_number ASC",
                (imdb_id,)
            )
            season_rows = cursor.fetchall()
            conn.close()
            if season_rows:
                seasons = [
                    {
                        "season_number": sn,
                        "name": f"Season {sn}",
                        "episode_count": ec,
                        "air_date": ""
                    }
                    for sn, ec in season_rows
                ]
                return jsonify({
                    "tmdb_id": tv_id or "",
                    "imdb_id": imdb_id,
                    "title": title,
                    "number_of_seasons": len(seasons),
                    "number_of_episodes": sum(s["episode_count"] for s in seasons),
                    "status": "",
                    "overview": "",
                    "seasons": seasons
                })
        else:
            conn.close()
    except Exception as e:
        print("Local series seasons fallback error:", e)

    return jsonify({"error": "Series details unavailable"}), 404


@app.route("/api/series/season", methods=["GET"])
def get_series_season():
    """Fetch exact episode list for a given TMDB TV series and season number."""
    tv_id = (request.args.get("id") or "").strip().replace("tv_", "")
    season_num = request.args.get("season", "1")
    if not tv_id:
        return jsonify({"episodes": []})

    data = fetch_from_tmdb(f"/tv/{tv_id}/season/{season_num}")
    if not data or not data.get("episodes"):
        return jsonify({"episodes": []})

    episodes = [
        {
            "episode_number": ep.get("episode_number"),
            "name": ep.get("name") or f"Episode {ep.get('episode_number')}",
            "air_date": ep.get("air_date") or "",
            "runtime": ep.get("runtime")
        }
        for ep in data["episodes"]
    ]
    return jsonify({"season_number": int(season_num), "episodes": episodes})


@app.route("/api/search/directors", methods=["GET"])
def search_directors():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"results": []})

    results = []
    seen_names = set()

    # 1. Try TMDB person search first (prioritize Directing department, has profile photos)
    data = fetch_from_tmdb("/search/person", {"query": query})
    if data and data.get("results"):
        # Sort so Directing department appears first
        people = sorted(
            data["results"],
            key=lambda p: (0 if p.get("known_for_department") == "Directing" else 1, -(p.get("popularity") or 0))
        )
        for p in people[:10]:
            name = p.get("name", "Unknown")
            if name.lower() in seen_names:
                continue
            seen_names.add(name.lower())
            photo = f"https://image.tmdb.org/t/p/w300{p['profile_path']}" if p.get("profile_path") else ""
            known_titles = [k.get("title") or k.get("name") for k in (p.get("known_for") or [])[:3] if (k.get("title") or k.get("name"))]
            results.append({
                "id": f"dir_{p.get('id')}",
                "name": name,
                "photo_url": photo,
                "known_for": ", ".join(known_titles) if known_titles else (p.get("known_for_department") or "Director")
            })

    # 2. Supplement / fallback from local imdb_directors table
    if len(results) < 8:
        try:
            conn = sqlite3.connect(DB_PATH, timeout=15)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT imdb_id, name, birth_year, known_for, photo_url
                FROM imdb_directors
                WHERE name LIKE ? COLLATE NOCASE
                LIMIT ?
            ''', (f"{query}%", 10 - len(results)))
            rows = cursor.fetchall()
            if len(rows) < (10 - len(results)):
                cursor.execute('''
                    SELECT imdb_id, name, birth_year, known_for, photo_url
                    FROM imdb_directors
                    WHERE name LIKE ? COLLATE NOCASE AND name NOT LIKE ? COLLATE NOCASE
                    LIMIT ?
                ''', (f"%{query}%", f"{query}%", 10 - len(results) - len(rows)))
                rows += cursor.fetchall()
            conn.close()
            for r in rows:
                imdb_id, name, birth_year, known_for, photo_url = r
                if name.lower() in seen_names:
                    continue
                seen_names.add(name.lower())
                results.append({
                    "id": imdb_id,
                    "name": name,
                    "photo_url": photo_url or "",
                    "known_for": f"Born {birth_year}" if birth_year else "Director"
                })
        except Exception as e:
            print("Directors local search error:", e)

    return jsonify({"results": results})


# ── SOCIAL / COMMUNITY / PUBLIC PROFILE ENDPOINTS ────────────────────────────

@app.route("/api/users/search", methods=["GET"])
def search_users():
    query = (request.args.get("q") or "").strip().lstrip("@")
    current_user = (request.args.get("current_user") or "").strip()
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        if query:
            cursor.execute('''
                SELECT u.username, COALESCE(p.avatar_data, ''),
                       (SELECT COUNT(*) FROM reviews r WHERE r.username = u.username) AS review_count,
                       (SELECT COUNT(*) FROM follows f WHERE f.following = u.username) AS followers_count
                FROM users u
                LEFT JOIN user_profiles p ON p.username = u.username
                WHERE u.username LIKE ? COLLATE NOCASE
                ORDER BY review_count DESC, u.username ASC
                LIMIT 20
            ''', (f"%{query}%",))
        else:
            cursor.execute('''
                SELECT u.username, COALESCE(p.avatar_data, ''),
                       (SELECT COUNT(*) FROM reviews r WHERE r.username = u.username) AS review_count,
                       (SELECT COUNT(*) FROM follows f WHERE f.following = u.username) AS followers_count
                FROM users u
                LEFT JOIN user_profiles p ON p.username = u.username
                ORDER BY review_count DESC, u.id DESC
                LIMIT 20
            ''')
        rows = cursor.fetchall()

        following_set = set()
        if current_user:
            following_set = {
                r[0] for r in cursor.execute(
                    "SELECT following FROM follows WHERE follower = ?", (current_user,)
                ).fetchall()
            }
        conn.close()

        results = []
        for uname, avatar, rev_cnt, fol_cnt in rows:
            if current_user and uname == current_user:
                continue
            results.append({
                "username": uname,
                "avatar_data": avatar,
                "review_count": rev_cnt,
                "followers_count": fol_cnt,
                "is_following": uname in following_set
            })
        return jsonify({"results": results})
    except Exception as e:
        print("User search error:", e)
        return jsonify({"results": []})


@app.route("/api/users/follow", methods=["POST"])
def toggle_follow():
    data = request.get_json(silent=True) or {}
    follower = require_auth_user((data.get("follower") or "").strip())
    following = (data.get("following") or "").strip()
    if not follower:
        return jsonify({"error": "Authentication required"}), 401
    if not following or follower == following:
        return jsonify({"error": "Invalid follow request"}), 400
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        exists = cursor.execute(
            "SELECT 1 FROM follows WHERE follower = ? AND following = ?", (follower, following)
        ).fetchone()
        if exists:
            cursor.execute("DELETE FROM follows WHERE follower = ? AND following = ?", (follower, following))
            is_following = False
        else:
            cursor.execute("INSERT OR IGNORE INTO follows (follower, following) VALUES (?, ?)", (follower, following))
            is_following = True
        conn.commit()
        followers_count = cursor.execute("SELECT COUNT(*) FROM follows WHERE following = ?", (following,)).fetchone()[0]
        conn.close()
        return jsonify({"is_following": is_following, "followers_count": followers_count})
    except Exception as e:
        print("Toggle follow error:", e)
        return jsonify({"error": "Failed to update follow"}), 500


@app.route("/api/users/public", methods=["GET"])
def get_public_profile():
    username = (request.args.get("username") or "").strip().lstrip("@")
    viewer = (request.args.get("viewer") or "").strip()
    if not username:
        return jsonify({"error": "username required"}), 400
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        u = cursor.execute("SELECT username FROM users WHERE username = ? COLLATE NOCASE", (username,)).fetchone()
        if not u:
            conn.close()
            return jsonify({"error": "User not found"}), 404
        exact_username = u[0]

        prof = cursor.execute(
            "SELECT avatar_data, top_movies, top_series, top_directors FROM user_profiles WHERE username = ?",
            (exact_username,)
        ).fetchone()
        followers_count = cursor.execute("SELECT COUNT(*) FROM follows WHERE following = ?", (exact_username,)).fetchone()[0]
        following_count = cursor.execute("SELECT COUNT(*) FROM follows WHERE follower = ?", (exact_username,)).fetchone()[0]
        is_following = False
        if viewer and viewer != exact_username:
            is_following = bool(cursor.execute(
                "SELECT 1 FROM follows WHERE follower = ? AND following = ?", (viewer, exact_username)
            ).fetchone())

        rev_rows = cursor.execute('''
            SELECT movie_id, movie_title, poster_url, rating, sentiment_score, review_text, sentiment_label,
                   language, year, logged_date, media_type, review_scope, season_num, episode_num, episode_title
            FROM reviews WHERE username = ?
            ORDER BY id DESC LIMIT 20
        ''', (exact_username,)).fetchall()
        conn.close()

        reviews = [
            {
                "id": r[0], "title": r[1], "poster_url": r[2], "rating": r[3],
                "sentiment_score": r[4], "review_text": r[5], "sentiment": r[6],
                "language": r[7] or "English", "year": r[8] or "", "logged_date": r[9] or "Recent",
                "media_type": r[10] or "movie", "review_scope": r[11] or "whole",
                "season_num": r[12], "episode_num": r[13], "episode_title": r[14] or ""
            }
            for r in rev_rows
        ]
        return jsonify({
            "username": exact_username,
            "avatar_data": prof[0] if prof else "",
            "top_movies": json.loads(prof[1]) if prof and prof[1] else [],
            "top_series": json.loads(prof[2]) if prof and prof[2] else [],
            "top_directors": json.loads(prof[3]) if prof and prof[3] else [],
            "followers_count": followers_count,
            "following_count": following_count,
            "is_following": is_following,
            "reviews": reviews
        })
    except Exception as e:
        print("Public profile error:", e)
        return jsonify({"error": "Failed to load public profile"}), 500


@app.route("/api/feed", methods=["GET"])
def get_following_feed():
    username = (request.args.get("username") or "").strip()
    if not username:
        return jsonify({"results": []})
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        rows = cursor.execute('''
            SELECT r.username, COALESCE(p.avatar_data, ''), r.movie_id, r.movie_title, r.poster_url,
                   r.rating, r.sentiment_score, r.review_text, r.sentiment_label, r.language,
                   r.year, r.logged_date, r.media_type, r.review_scope, r.season_num, r.episode_num, r.episode_title
            FROM reviews r
            INNER JOIN follows f ON f.following = r.username
            LEFT JOIN user_profiles p ON p.username = r.username
            WHERE f.follower = ?
            ORDER BY r.id DESC
            LIMIT 30
        ''', (username,)).fetchall()
        conn.close()

        results = [
            {
                "username": r[0], "avatar_data": r[1], "id": r[2], "title": r[3],
                "poster_url": r[4], "rating": r[5], "sentiment_score": r[6],
                "review_text": r[7], "sentiment": r[8], "language": r[9] or "English",
                "year": r[10] or "", "logged_date": r[11] or "Recent",
                "media_type": r[12] or "movie", "review_scope": r[13] or "whole",
                "season_num": r[14], "episode_num": r[15], "episode_title": r[16] or ""
            }
            for r in rows
        ]
        return jsonify({"results": results})
    except Exception as e:
        print("Feed error:", e)
        return jsonify({"results": []})


@app.route("/api/users/connections", methods=["GET"])
def get_user_connections():
    username = (request.args.get("username") or "").strip()
    if not username:
        return jsonify({"following": [], "followers": []})
    try:
        conn = get_user_db()
        cursor = conn.cursor()

        following_rows = cursor.execute('''
            SELECT f.following, COALESCE(p.avatar_data, ''),
                   (SELECT COUNT(*) FROM reviews r WHERE r.username = f.following) AS rev_cnt
            FROM follows f
            LEFT JOIN user_profiles p ON p.username = f.following
            WHERE f.follower = ?
            ORDER BY f.following ASC
        ''', (username,)).fetchall()

        follower_rows = cursor.execute('''
            SELECT f.follower, COALESCE(p.avatar_data, ''),
                   (SELECT COUNT(*) FROM reviews r WHERE r.username = f.follower) AS rev_cnt
            FROM follows f
            LEFT JOIN user_profiles p ON p.username = f.follower
            WHERE f.following = ?
            ORDER BY f.follower ASC
        ''', (username,)).fetchall()

        following_set = {r[0] for r in following_rows}
        unread_rows = cursor.execute(
            "SELECT sender, COUNT(*) FROM messages WHERE recipient = ? AND is_read = 0 GROUP BY sender",
            (username,)
        ).fetchall()
        unread_map = {r[0]: r[1] for r in unread_rows}
        conn.close()

        return jsonify({
            "following": [
                {
                    "username": r[0], "avatar_data": r[1], "review_count": r[2],
                    "is_following": True, "unread_count": unread_map.get(r[0], 0)
                }
                for r in following_rows
            ],
            "followers": [
                {
                    "username": r[0], "avatar_data": r[1], "review_count": r[2],
                    "is_following": r[0] in following_set, "unread_count": unread_map.get(r[0], 0)
                }
                for r in follower_rows
            ]
        })
    except Exception as e:
        print("Connections error:", e)
        return jsonify({"following": [], "followers": []})


@app.route("/api/messages", methods=["GET"])
def get_messages():
    user1 = require_auth_user((request.args.get("user1") or "").strip())
    user2 = (request.args.get("user2") or "").strip()
    if not user1:
        return jsonify({"error": "Authentication required"}), 401
    if not user2:
        return jsonify({"messages": []})
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        # Mark incoming messages to user1 from user2 as read
        cursor.execute(
            "UPDATE messages SET is_read = 1 WHERE sender = ? AND recipient = ? AND is_read = 0",
            (user2, user1)
        )
        conn.commit()
        rows = cursor.execute('''
            SELECT id, sender, recipient, body, created_at
            FROM messages
            WHERE (sender = ? AND recipient = ?) OR (sender = ? AND recipient = ?)
            ORDER BY id ASC
            LIMIT 100
        ''', (user1, user2, user2, user1)).fetchall()
        conn.close()
        return jsonify({
            "messages": [
                {"id": r[0], "sender": r[1], "recipient": r[2], "body": r[3], "created_at": r[4]}
                for r in rows
            ]
        })
    except Exception as e:
        print("Get messages error:", e)
        return jsonify({"messages": []})


@app.route("/api/messages", methods=["POST"])
def send_message():
    data = request.get_json(silent=True) or {}
    sender = require_auth_user((data.get("sender") or "").strip())
    recipient = (data.get("recipient") or "").strip()
    body = (data.get("body") or "").strip()
    if not sender:
        return jsonify({"error": "Authentication required"}), 401
    if not recipient or not body or sender == recipient:
        return jsonify({"error": "Valid recipient and message body required"}), 400
    try:
        now_ts = time.time()
        conn = get_user_db()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO messages (sender, recipient, body, created_at, is_read) VALUES (?, ?, ?, ?, 0)",
            (sender, recipient, body, now_ts)
        )
        msg_id = cursor.lastrowid
        conn.commit()
        conn.close()
        send_web_push_async(recipient, sender, body)
        return jsonify({
            "message": {"id": msg_id, "sender": sender, "recipient": recipient, "body": body, "created_at": now_ts}
        })
    except Exception as e:
        print("Send message error:", e)
        return jsonify({"error": "Failed to send message"}), 500


@app.route("/api/messages/unread", methods=["GET"])
def get_unread_messages():
    username = require_auth_user()
    if not username:
        return jsonify({"total_unread": 0, "conversations": []})
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        rows = cursor.execute('''
            SELECT m.sender, m.body, m.created_at, m.is_read, COALESCE(p.avatar_data, '')
            FROM messages m
            LEFT JOIN user_profiles p ON p.username = m.sender
            WHERE m.recipient = ?
            ORDER BY m.id DESC
            LIMIT 100
        ''', (username,)).fetchall()
        conn.close()

        by_sender = {}
        total_unread = 0
        for sender, body, created_at, is_read, avatar in rows:
            if is_read == 0:
                total_unread += 1
            if sender not in by_sender:
                by_sender[sender] = {
                    "sender": sender,
                    "avatar_data": avatar,
                    "latest_body": body,
                    "latest_at": created_at,
                    "unread_count": 1 if is_read == 0 else 0
                }
            elif is_read == 0:
                by_sender[sender]["unread_count"] += 1

        convs = sorted(by_sender.values(), key=lambda c: (c["unread_count"] == 0, -(c["latest_at"] or 0)))
        return jsonify({"total_unread": total_unread, "conversations": convs[:20]})
    except Exception as e:
        print("Unread messages error:", e)
        return jsonify({"total_unread": 0, "conversations": []})


@app.route("/api/poster-proxy", methods=["GET"])
def poster_proxy():
    """Proxy TMDB/Unsplash poster images with same-origin headers for HTML5 Canvas story card export."""
    url = (request.args.get("url") or "").strip()
    allowed_prefixes = ("https://image.tmdb.org/", "https://images.unsplash.com/")
    if not url.startswith(allowed_prefixes):
        return jsonify({"error": "Invalid poster URL"}), 400
    try:
        r = tmdb_session.get(url, timeout=10)
        if r.status_code == 200:
            content_type = r.headers.get("Content-Type", "image/jpeg")
            return Response(r.content, mimetype=content_type, headers={"Cache-Control": "public, max-age=86400"})
    except Exception as e:
        print("Poster proxy error:", e)
    return jsonify({"error": "Failed to fetch poster"}), 502


# ── WEB PUSH (BACKGROUND NOTIFICATIONS WHEN BROWSER IS CLOSED) ───────────────

def get_or_create_vapid_keys():
    """Return (public_key_b64, private_pem_str), persisting auto-generated keys in DB."""
    env_pub = os.environ.get("VAPID_PUBLIC_KEY", "").strip()
    env_priv = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
    if env_pub and env_priv:
        return env_pub, env_priv

    try:
        conn = get_user_db()
        cursor = conn.cursor()
        pub_row = cursor.execute("SELECT value FROM app_settings WHERE key = ?", ("vapid_public_key",)).fetchone()
        priv_row = cursor.execute("SELECT value FROM app_settings WHERE key = ?", ("vapid_private_key",)).fetchone()
        if pub_row and priv_row:
            conn.close()
            return pub_row[0], priv_row[0]

        from py_vapid import Vapid
        from cryptography.hazmat.primitives import serialization
        v = Vapid()
        v.generate_keys()
        raw_pub = v.public_key.public_bytes(
            serialization.Encoding.X962,
            serialization.PublicFormat.UncompressedPoint
        )
        pub_b64 = base64.urlsafe_b64encode(raw_pub).rstrip(b"=").decode("ascii")
        priv_pem = v.private_pem().decode("utf-8")

        for k, val in (("vapid_public_key", pub_b64), ("vapid_private_key", priv_pem)):
            exists = cursor.execute("SELECT 1 FROM app_settings WHERE key = ?", (k,)).fetchone()
            if exists:
                cursor.execute("UPDATE app_settings SET value = ? WHERE key = ?", (val, k))
            else:
                cursor.execute("INSERT INTO app_settings (key, value) VALUES (?, ?)", (k, val))
        conn.commit()
        conn.close()
        return pub_b64, priv_pem
    except Exception as e:
        print("VAPID key init error:", e)
        return "", ""


def send_web_push_async(recipient, sender, body):
    def _worker():
        try:
            from pywebpush import webpush, WebPushException
            pub_b64, priv_pem = get_or_create_vapid_keys()
            if not pub_b64 or not priv_pem:
                return
            conn = get_user_db()
            cursor = conn.cursor()
            rows = cursor.execute(
                "SELECT endpoint, subscription_json FROM push_subscriptions WHERE username = ?",
                (recipient,)
            ).fetchall()
            conn.close()
            if not rows:
                return

            payload = json.dumps({
                "title": f"New message from @{sender}",
                "body": body[:120],
                "sender": sender,
                "url": "/"
            })
            for endpoint, sub_json in rows:
                try:
                    webpush(
                        subscription_info=json.loads(sub_json),
                        data=payload,
                        vapid_private_key=priv_pem,
                        vapid_claims={"sub": "mailto:notifications@cinematch.app"},
                        timeout=5
                    )
                except WebPushException as ex:
                    if ex.response is not None and ex.response.status_code in (404, 410):
                        try:
                            c2 = get_user_db()
                            c2.cursor().execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,))
                            c2.commit()
                            c2.close()
                        except Exception:
                            pass
                except Exception as ex:
                    print("WebPush send error:", ex)
        except Exception as e:
            print("WebPush worker error:", e)

    if os.environ.get("VERCEL"):
        _worker()
    else:
        threading.Thread(target=_worker, daemon=True).start()


@app.route("/api/push/vapid-public-key", methods=["GET"])
def push_vapid_public_key():
    pub_b64, _ = get_or_create_vapid_keys()
    return jsonify({"publicKey": pub_b64})


@app.route("/api/push/subscribe", methods=["POST"])
def push_subscribe():
    username = require_auth_user()
    if not username:
        return jsonify({"error": "Authentication required"}), 401
    data = request.get_json(silent=True) or {}
    sub = data.get("subscription")
    if not sub or not sub.get("endpoint"):
        return jsonify({"error": "Invalid push subscription"}), 400
    endpoint = sub["endpoint"]
    sub_json = json.dumps(sub)
    try:
        conn = get_user_db()
        cursor = conn.cursor()
        exists = cursor.execute("SELECT 1 FROM push_subscriptions WHERE endpoint = ?", (endpoint,)).fetchone()
        if exists:
            cursor.execute(
                "UPDATE push_subscriptions SET username = ?, subscription_json = ? WHERE endpoint = ?",
                (username, sub_json, endpoint)
            )
        else:
            cursor.execute(
                "INSERT INTO push_subscriptions (username, endpoint, subscription_json) VALUES (?, ?, ?)",
                (username, endpoint, sub_json)
            )
        conn.commit()
        conn.close()
        return jsonify({"message": "Subscribed to push notifications"})
    except Exception as e:
        print("Push subscribe error:", e)
        return jsonify({"error": "Failed to subscribe"}), 500


@app.route("/api/push/unsubscribe", methods=["POST"])
def push_unsubscribe():
    data = request.get_json(silent=True) or {}
    endpoint = data.get("endpoint")
    if endpoint:
        try:
            conn = get_user_db()
            conn.cursor().execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,))
            conn.commit()
            conn.close()
        except Exception:
            pass
    return jsonify({"message": "Unsubscribed"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    app.run(debug=debug, host="0.0.0.0", port=port)
