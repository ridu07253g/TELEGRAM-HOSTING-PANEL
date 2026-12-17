#!/usr/bin/env python3
import os
import sys
import socket
import subprocess
import threading
import time
import shutil
import zipfile
import tarfile
import sqlite3
import signal
import ast
import importlib
import importlib.util
import html as html_lib
import logging
import secrets
from datetime import datetime
from flask import Flask


# Auto install required packages
def install_requirements():
    requirements = [
        "pyTelegramBotAPI",
        "requests",
        "psutil",
        "flask"
    ]

    for package in requirements:
        try:
            if package == "pyTelegramBotAPI":
                import telebot
            elif package == "psutil":
                import psutil
            elif package == "requests":
                import requests
            elif package == "flask":
                import flask
            print(f"✅ {package} already installed")
        except ImportError:
            print(f"📦 Installing {package}...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package])
                print(f"✅ {package} installed successfully")
            except Exception as e:
                print(f"❌ Failed to install {package}: {e}")


# Install requirements before importing
install_requirements()

# Now import the packages
import psutil
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton

# ========== SMALL CAPS & STANDARD EMOJI HELPERS ==========
SMALL_CAPS_MAP = {
    'a': 'ᴀ', 'b': 'ʙ', 'c': 'ᴄ', 'd': 'ᴅ', 'e': 'ᴇ', 'f': 'ꜰ', 'g': 'ɢ',
    'h': 'ʜ', 'i': 'ɪ', 'j': 'ᴊ', 'k': 'ᴋ', 'l': 'ʟ', 'm': 'ᴍ', 'n': 'ɴ',
    'o': 'ᴏ', 'p': 'ᴘ', 'q': 'ǫ', 'r': 'ʀ', 's': 'ꜱ', 't': 'ᴛ', 'u': 'ᴜ',
    'v': 'ᴠ', 'w': 'ᴡ', 'x': 'x', 'y': 'ʏ', 'z': 'ᴢ',
    'A': 'ᴀ', 'B': 'ʙ', 'C': 'ᴄ', 'D': 'ᴅ', 'E': 'ᴇ', 'F': 'ꜰ', 'G': 'ɢ',
    'H': 'ʜ', 'I': 'ɪ', 'J': 'ᴊ', 'K': 'ᴋ', 'L': 'ʟ', 'M': 'ᴍ', 'N': 'ɴ',
    'O': 'ᴏ', 'P': 'ᴘ', 'Q': 'ǫ', 'R': 'ʀ', 'S': 'ꜱ', 'T': 'ᴛ', 'U': 'ᴜ',
    'V': 'ᴠ', 'W': 'ᴡ', 'X': 'x', 'Y': 'ʏ', 'Z': 'ᴢ'
}


def sc(text: str) -> str:
    if not text:
        return ""
    return "".join(SMALL_CAPS_MAP.get(ch, ch) for ch in str(text))


# Telegram button colors/styles (Bot API): primary=blue, success=green, danger=red.
_TGInlineKeyboardButton = InlineKeyboardButton
_TGKeyboardButton = KeyboardButton

_SHUFFLE_STYLES = ["danger", "primary", "success"]
_shuffle_counter = 0


def _button_style(text):
    global _shuffle_counter
    style = _SHUFFLE_STYLES[_shuffle_counter % len(_SHUFFLE_STYLES)]
    _shuffle_counter += 1
    return style


def InlineKeyboardButton(text, **kwargs):
    kwargs.setdefault("style", _button_style(text))
    return _TGInlineKeyboardButton(text, **kwargs)


def KeyboardButton(text, **kwargs):
    kwargs.setdefault("style", _button_style(text))
    return _TGKeyboardButton(text, **kwargs)


# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TELEGRAM_ORG = int(os.environ.get("OWNER_ID", "7386811413"))
BOT_TOKEN = '9217874705:AAFjW6QUaGhEBkg_-AuvrpXDupUlsNBxyps'
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is required")

REQUIRED_CHANNEL = "@fury_bytes"
REQUIRED_GROUP = "@furybytes_zone"
BUY_NOW_URL = "https://t.me/riduu69x"

DEFAULT_FILE_LIMIT = 2
COINS_PER_EXTRA_SLOT = 5
REFERRAL_COINS = 5

# Additional admins: comma-separated Telegram numeric IDs.
ADMIN_IDS = {TELEGRAM_ORG}
for _raw_admin in os.environ.get("ADMIN_IDS", "").split(","):
    _raw_admin = _raw_admin.strip()
    if _raw_admin.isdigit():
        ADMIN_IDS.add(int(_raw_admin))

BOT_LOCKED = False

# Load thresholds
CPU_THRESHOLD = float(os.environ.get("CPU_THRESHOLD", "95.0"))
MEMORY_THRESHOLD = float(os.environ.get("MEMORY_THRESHOLD", "95.0"))
MAX_RUNNING_PROCESSES = int(os.environ.get("MAX_RUNNING_PROCESSES", "30"))

# Application directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "riduu-metadata.db")
UPLOADS_DIR = os.path.join(DATA_DIR, "uploads")
LOGS_DIR = os.path.join(DATA_DIR, "logs")
TEMP_DIR = os.path.join(DATA_DIR, "temp")
BACKUPS_DIR = os.path.join(DATA_DIR, "backups")

for directory in [DATA_DIR, UPLOADS_DIR, LOGS_DIR, TEMP_DIR, BACKUPS_DIR]:
    os.makedirs(directory, exist_ok=True)

START_TIME = datetime.utcnow()


# ========== FREE PORT & NO-PORT-CONFLICT HELPERS ==========
def find_free_port(host="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def is_port_free(port, host="0.0.0.0"):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((host, int(port)))
            return True
    except OSError:
        return False


def ensure_event_loop_bootstrap(working_dir):
    try:
        sitecustomize_path = os.path.join(working_dir, "sitecustomize.py")
        bootstrap_code = (
            "import asyncio\n"
            "import threading\n\n"
            "if threading.current_thread() is threading.main_thread():\n"
            "    try:\n"
            "        asyncio.get_running_loop()\n"
            "    except RuntimeError:\n"
            "        try:\n"
            "            asyncio.get_event_loop()\n"
            "        except Exception:\n"
            "            asyncio.set_event_loop(asyncio.new_event_loop())\n"
        )
        if not os.path.exists(sitecustomize_path):
            with open(sitecustomize_path, "w", encoding="utf-8") as f:
                f.write(bootstrap_code)
    except Exception as e:
        logger.error(f"Failed to write event loop bootstrap in {working_dir}: {e}")


# ========== BACKGROUND FLASK SERVER (RENDER & VPS) ==========
app = Flask(__name__)


@app.route("/")
def home_route():
    return sc("ʙᴏᴛ ᴀɴᴅ ꜰʟᴀꜱᴋ ꜱᴇʀᴠᴇʀ ʀᴜɴɴɪɴɢ"), 200


@app.route("/health")
def health_route():
    return {"status": "ok"}, 200


def run_flask():
    preferred_port = int(os.environ.get("PORT", "8080"))
    port = preferred_port if is_port_free(preferred_port, "0.0.0.0") else find_free_port("0.0.0.0")
    try:
        app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)
    except Exception as e:
        logger.error(f"Flask server error on port {port}: {e}")


# Database setup
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.row_factory = sqlite3.Row
db_lock = threading.Lock()


def init_db():
    with db_lock:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                filename TEXT,
                orig_name TEXT,
                path TEXT,
                uploaded_at TEXT,
                file_type TEXT,
                pid INTEGER,
                status TEXT DEFAULT 'Stopped'
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id INTEGER,
                started_at TEXT,
                finished_at TEXT,
                pid INTEGER,
                log_path TEXT,
                exit_code INTEGER
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                joined_at TEXT,
                last_seen TEXT,
                coins INTEGER DEFAULT 0,
                file_limit INTEGER DEFAULT 2,
                referred_by INTEGER
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS banned_users (
                user_id INTEGER PRIMARY KEY,
                banned_at TEXT,
                banned_by INTEGER,
                reason TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS redeem_codes (
                code TEXT PRIMARY KEY,
                coins INTEGER DEFAULT 0,
                bonus_limit INTEGER DEFAULT 0,
                max_uses INTEGER DEFAULT 1,
                used_count INTEGER DEFAULT 0,
                created_by INTEGER,
                created_at TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS redeemed_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT,
                user_id INTEGER,
                redeemed_at TEXT,
                UNIQUE(code, user_id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS shared_items (
                token TEXT PRIMARY KEY,
                owner_id INTEGER,
                content_type TEXT,
                text_content TEXT,
                file_id TEXT,
                caption TEXT,
                created_at TEXT
            )
        """)
        conn.commit()

        cur.execute("PRAGMA table_info(users)")
        cols = {row[1] for row in cur.fetchall()}
        if "coins" not in cols:
            cur.execute("ALTER TABLE users ADD COLUMN coins INTEGER DEFAULT 0")
        if "file_limit" not in cols:
            cur.execute(f"ALTER TABLE users ADD COLUMN file_limit INTEGER DEFAULT {DEFAULT_FILE_LIMIT}")
        if "referred_by" not in cols:
            cur.execute("ALTER TABLE users ADD COLUMN referred_by INTEGER")
        conn.commit()


init_db()


# Database helpers
def ensure_user(user, referred_by=None):
    user_id = user.id
    username = user.username or ""
    now = datetime.utcnow().isoformat()
    reward_to = None
    with db_lock:
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
        exists = cur.fetchone()
        if not exists:
            valid_ref = None
            if referred_by and referred_by != user_id:
                cur.execute("SELECT user_id FROM users WHERE user_id=?", (referred_by,))
                if cur.fetchone():
                    valid_ref = referred_by
            cur.execute(
                "INSERT INTO users (user_id, username, joined_at, last_seen, coins, file_limit, referred_by) VALUES (?, ?, ?, ?, 0, ?, ?)",
                (user_id, username, now, now, DEFAULT_FILE_LIMIT, valid_ref)
            )
            if valid_ref:
                cur.execute(
                    "UPDATE users SET coins = COALESCE(coins, 0) + ? WHERE user_id=?",
                    (REFERRAL_COINS, valid_ref)
                )
                reward_to = valid_ref
        else:
            cur.execute(
                "UPDATE users SET username=?, last_seen=? WHERE user_id=?",
                (username, now, user_id)
            )
        conn.commit()
    return reward_to


def get_user_coins_and_limit(user_id):
    with db_lock:
        cur = conn.cursor()
        cur.execute("SELECT coins, file_limit FROM users WHERE user_id=?", (user_id,))
        row = cur.fetchone()
        if not row:
            return 0, DEFAULT_FILE_LIMIT
        return int(row["coins"] or 0), int(row["file_limit"] or DEFAULT_FILE_LIMIT)


def create_redeem_code(code, coins, bonus_limit, max_uses, created_by):
    with db_lock:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO redeem_codes (code, coins, bonus_limit, max_uses, used_count, created_by, created_at) VALUES (?, ?, ?, ?, 0, ?, ?)",
            (code.upper(), int(coins), int(bonus_limit), int(max_uses), created_by, datetime.utcnow().isoformat())
        )
        conn.commit()


def use_redeem_code(code_str, user_id):
    code = (code_str or "").strip().upper()
    with db_lock:
        cur = conn.cursor()
        cur.execute("SELECT * FROM redeem_codes WHERE code=?", (code,))
        row = cur.fetchone()
        if not row:
            return False, sc("ɪɴᴠᴀʟɪᴅ ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇ")
        if row["used_count"] >= row["max_uses"]:
            return False, sc("ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇ ᴇxᴘɪʀᴇᴅ")
        cur.execute("SELECT id FROM redeemed_users WHERE code=? AND user_id=?", (code, user_id))
        if cur.fetchone():
            return False, sc("ᴀʟʀᴇᴀᴅʏ ʀᴇᴅᴇᴇᴍᴇᴅ")

        c_add = int(row["coins"] or 0)
        l_add = int(row["bonus_limit"] or 0)
        cur.execute(
            "INSERT OR IGNORE INTO users (user_id, username, joined_at, last_seen, coins, file_limit) VALUES (?, '', ?, ?, 0, ?)",
            (user_id, datetime.utcnow().isoformat(), datetime.utcnow().isoformat(), DEFAULT_FILE_LIMIT)
        )
        cur.execute(
            "UPDATE users SET coins = COALESCE(coins, 0) + ?, file_limit = COALESCE(file_limit, ?) + ? WHERE user_id=?",
            (c_add, DEFAULT_FILE_LIMIT, l_add, user_id)
        )
        cur.execute("UPDATE redeem_codes SET used_count = used_count + 1 WHERE code=?", (code,))
        cur.execute(
            "INSERT INTO redeemed_users (code, user_id, redeemed_at) VALUES (?, ?, ?)",
            (code, user_id, datetime.utcnow().isoformat())
        )
        conn.commit()
        return True, (code, c_add, l_add)


def create_share_token(owner_id, content_type, text_content=None, file_id=None, caption=None):
    token = secrets.token_urlsafe(8)
    with db_lock:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO shared_items (token, owner_id, content_type, text_content, file_id, caption, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (token, owner_id, content_type, text_content, file_id, caption, datetime.utcnow().isoformat())
        )
        conn.commit()
    return token


def get_share_token(token):
    with db_lock:
        cur = conn.cursor()
        cur.execute("SELECT * FROM shared_items WHERE token=?", (token,))
        return cur.fetchone()


def backup_database():
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    b_path = os.path.join(BACKUPS_DIR, f"backup_{ts}.db")
    with db_lock:
        dst = sqlite3.connect(b_path)
        conn.backup(dst)
        dst.close()
    return b_path


def recover_database(src_path):
    with db_lock:
        src = sqlite3.connect(src_path)
        src.backup(conn)
        src.close()
        conn.commit()


def add_file_record(user_id, username, filename, orig_name, path, file_type):
    with db_lock:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO files (user_id, username, filename, orig_name, path, uploaded_at, file_type) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, username, filename, orig_name, path, datetime.utcnow().isoformat(), file_type)
        )
        conn.commit()
        return cur.lastrowid


def list_user_files(user_id):
    cur = conn.cursor()
    cur.execute(
        "SELECT id, filename, orig_name, uploaded_at, file_type, status, pid FROM files WHERE user_id=? ORDER BY id DESC",
        (user_id,)
    )
    return cur.fetchall()


def get_file_record(file_id):
    cur = conn.cursor()
    cur.execute("SELECT * FROM files WHERE id=?", (file_id,))
    return cur.fetchone()


def remove_file_record(file_id):
    with db_lock:
        cur = conn.cursor()
        cur.execute("DELETE FROM files WHERE id=?", (file_id,))
        conn.commit()


def record_run_start(file_id, pid, log_path):
    with db_lock:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO runs (file_id, started_at, pid, log_path) VALUES (?, ?, ?, ?)",
            (file_id, datetime.utcnow().isoformat(), pid, log_path)
        )
        conn.commit()
        return cur.lastrowid


def record_run_finish(run_id, exit_code):
    with db_lock:
        cur = conn.cursor()
        cur.execute(
            "UPDATE runs SET finished_at=?, exit_code=? WHERE id=?",
            (datetime.utcnow().isoformat(), exit_code, run_id)
        )
        conn.commit()


def update_file_status(file_id, pid, status):
    with db_lock:
        cur = conn.cursor()
        cur.execute(
            "UPDATE files SET pid=?, status=? WHERE id=?",
            (pid, status, file_id)
        )
        conn.commit()


def is_user_banned(user_id):
    with db_lock:
        cur = conn.cursor()
        cur.execute("SELECT * FROM banned_users WHERE user_id=?", (user_id,))
        return cur.fetchone() is not None


def ban_user(user_id, banned_by, reason=None):
    with db_lock:
        cur = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO banned_users (user_id, banned_at, banned_by, reason) VALUES (?, ?, ?, ?)",
                (user_id, datetime.utcnow().isoformat(), banned_by, reason or "No reason provided")
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False


def unban_user(user_id):
    with db_lock:
        cur = conn.cursor()
        cur.execute("DELETE FROM banned_users WHERE user_id=?", (user_id,))
        conn.commit()
        return cur.rowcount > 0


def get_banned_users():
    with db_lock:
        cur = conn.cursor()
        cur.execute("SELECT user_id, banned_at, reason FROM banned_users ORDER BY banned_at DESC")
        return cur.fetchall()


# Process management
processes = {}
proc_lock = threading.Lock()


# System monitoring (non-blocking CPU)
def get_system_load():
    try:
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory().percent
        proc_count = len(processes)
        return float(cpu), float(mem), int(proc_count)
    except Exception as e:
        logger.error(f"Error getting system load: {e}")
        return 0.0, 0.0, 0


def should_stop_due_to_load():
    load, memory, process_count = get_system_load()
    if process_count >= MAX_RUNNING_PROCESSES:
        return True, sc(f"ᴛᴏᴏ ᴍᴀɴʏ ʀᴜɴɴɪɴɢ ᴘʀᴏᴄᴇꜱꜱᴇꜱ ({process_count}/{MAX_RUNNING_PROCESSES})")
    if load >= CPU_THRESHOLD:
        return True, sc(f"ʜɪɢʜ ᴄᴘᴜ ʟᴏᴀᴅ ({load}%)")
    if memory >= MEMORY_THRESHOLD:
        return True, sc(f"ʜɪɢʜ ᴍᴇᴍᴏʀʏ ᴜꜱᴀɢᴇ ({memory}%)")
    return False, None


# File utilities
def get_file_type(filename):
    if not filename:
        return "unknown"
    name = filename.lower()
    if name.endswith(".py"):
        return "python"
    if name.endswith(".js"):
        return "javascript"
    if name.endswith(".zip"):
        return "zip"
    if any(name.endswith(ext) for ext in [".tar", ".tar.gz", ".tgz"]):
        return "archive"
    return "unknown"


def extract_archive(file_path, extract_dir):
    try:
        if file_path.lower().endswith(".zip"):
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
        elif file_path.lower().endswith(".tar.gz") or file_path.lower().endswith(".tgz"):
            with tarfile.open(file_path, 'r:gz') as tar_ref:
                tar_ref.extractall(extract_dir)
        elif file_path.lower().endswith(".tar"):
            with tarfile.open(file_path, 'r') as tar_ref:
                tar_ref.extractall(extract_dir)
        else:
            return False, sc("ᴜɴꜱᴜᴘᴘᴏʀᴛᴇᴅ ᴀʀᴄʜɪᴠᴇ ꜰᴏʀᴍᴀᴛ")
        return True, None
    except Exception as e:
        return False, str(e)


def find_main_file(directory):
    priority_files = [
        "main.py", "bot.py", "app.py", "server.py", "index.py", "script.py",
        "main.js", "bot.js", "app.js", "server.js", "index.js", "script.js"
    ]
    for file_name in priority_files:
        file_path = os.path.join(directory, file_name)
        if os.path.isfile(file_path):
            return file_path
    for root, dirs, files in os.walk(directory):
        for file_name in priority_files:
            if file_name in files:
                return os.path.join(root, file_name)
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith(".py") or file.endswith(".js"):
                return os.path.join(root, file)
    return None


def install_requirements_from_file(requirements_path):
    try:
        if not os.path.exists(requirements_path):
            return False, sc("ʀᴇǫᴜɪʀᴇᴍᴇɴᴛꜱ.ᴛxᴛ ɴᴏᴛ ꜰᴏᴜɴᴅ")
        with open(requirements_path, 'r') as f:
            requirements = [line.strip() for line in f if line.strip() and not line.startswith('#')]
        if not requirements:
            return True, sc("ɴᴏ ʀᴇǫᴜɪʀᴇᴍᴇɴᴛꜱ")
        success_count = 0
        failed_packages = []
        for package in requirements:
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "pip", "install", package],
                    capture_output=True, text=True, timeout=120
                )
                if result.returncode == 0:
                    success_count += 1
                else:
                    failed_packages.append(package)
            except Exception:
                failed_packages.append(package)
        msg = sc(f"ɪɴꜱᴛᴀʟʟᴇᴅ {success_count} ᴘᴀᴄᴋᴀɢᴇꜱ")
        if failed_packages:
            msg += ", " + sc(f"ꜰᴀɪʟᴇᴅ: {', '.join(failed_packages[:5])}")
        return len(failed_packages) == 0, msg
    except Exception as e:
        return False, str(e)


def extract_imports(file_path):
    imports = set()
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        tree = ast.parse(content)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name.split('.')[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.level == 0:
                    imports.add(node.module.split('.')[0])
    except Exception as e:
        logger.error(f"Error parsing imports: {e}")
    return imports


def install_missing_imports(imports):
    missing = []
    for module in imports:
        try:
            importlib.import_module(module)
        except ImportError:
            missing.append(module)
    if not missing:
        return True, sc("ᴀʟʟ ɪᴍᴘᴏʀᴛꜱ ᴏᴋ")
    success_count = 0
    failed_modules = []
    pip_name_map = {
        'telebot': 'pyTelegramBotAPI',
        'PIL': 'Pillow',
        'cv2': 'opencv-python',
        'Crypto': 'pycryptodome',
        'bs4': 'beautifulsoup4'
    }
    for module in missing:
        pip_name = pip_name_map.get(module, module)
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", pip_name],
                capture_output=True, text=True, timeout=120
            )
            if result.returncode == 0:
                success_count += 1
            else:
                failed_modules.append(module)
        except Exception:
            failed_modules.append(module)
    msg = sc(f"ɪɴꜱᴛᴀʟʟᴇᴅ {success_count} ᴍᴏᴅᴜʟᴇꜱ")
    if failed_modules:
        msg += ", " + sc(f"ꜰᴀɪʟᴇᴅ: {', '.join(failed_modules)}")
    return len(failed_modules) == 0, msg


def install_python_package(package_name, chat_id, user_id):
    def _worker():
        process = None
        status_msg = None
        try:
            bot.send_chat_action(chat_id, "typing")
            status_msg = bot.send_message(chat_id, f"🪫 {sc(f'ɪɴꜱᴛᴀʟʟɪɴɢ {package_name}...')}")
            time.sleep(0.4)
            bot.send_chat_action(chat_id, "typing")
            try:
                bot.edit_message_text(f"🔋 {sc(f'ɪɴꜱᴛᴀʟʟɪɴɢ {package_name}...')}", chat_id, status_msg.message_id)
            except Exception:
                pass

            process = subprocess.Popen(
                [sys.executable, "-m", "pip", "install", package_name],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1
            )
            stdout, stderr = process.communicate(timeout=300)
            bot.send_chat_action(chat_id, "typing")
            if process.returncode == 0:
                bot.send_message(chat_id, f"⚡✅ {sc(f'ɪɴꜱᴛᴀʟʟᴇᴅ {package_name}')}!\n<pre>{html_lib.escape(sc(stdout[:500]))}</pre>")
                notify_admins(f"📦 {sc(f'ᴘᴀᴄᴋᴀɢᴇ ɪɴꜱᴛᴀʟʟᴇᴅ ʙʏ {user_id}: {package_name}')}")
            else:
                bot.send_message(chat_id, f"❌ {sc(f'ꜰᴀɪʟᴇᴅ: {package_name}')}\n<pre>{html_lib.escape(sc(stderr[:500]))}</pre>")
        except subprocess.TimeoutExpired:
            if process:
                process.kill()
            bot.send_message(chat_id, f"❌ {sc('ᴛɪᴍᴇᴏᴜᴛ')}")
        except Exception as e:
            bot.send_message(chat_id, f"❌ {sc('ᴇʀʀᴏʀ')}: {html_lib.escape(str(e))}")

    threading.Thread(target=_worker, daemon=True).start()


def list_installed_packages(chat_id):
    def _worker():
        try:
            bot.send_chat_action(chat_id, "typing")
            m = bot.send_message(chat_id, f"🪫 {sc('ʟᴏᴀᴅɪɴɢ ᴘᴀᴄᴋᴀɢᴇꜱ...')}")
            result = subprocess.run([sys.executable, "-m", "pip", "list"], capture_output=True, text=True, timeout=30)
            bot.send_chat_action(chat_id, "typing")
            try:
                bot.edit_message_text(f"🔋 {sc('ʟᴏᴀᴅɪɴɢ ᴘᴀᴄᴋᴀɢᴇꜱ...')}", chat_id, m.message_id)
            except Exception:
                pass
            if result.returncode == 0:
                packages = "\n".join(result.stdout.split('\n')[:50])
                bot.send_message(chat_id, f"⚡📋 <b>{sc('ɪɴꜱᴛᴀʟʟᴇᴅ ᴘᴀᴄᴋᴀɢᴇꜱ')}</b>\n<pre>{html_lib.escape(sc(packages))}</pre>")
            else:
                bot.send_message(chat_id, f"❌ {sc('ꜰᴀɪʟᴇᴅ')}")
        except Exception as e:
            bot.send_message(chat_id, f"❌ {sc('ᴇʀʀᴏʀ')}: {html_lib.escape(str(e))}")

    threading.Thread(target=_worker, daemon=True).start()


# ========== TELEGRAM BOT HANDLERS ==========
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
_BOT_USERNAME = None
_fsub_cache = {}
_fsub_lock = threading.Lock()
FSUB_CACHE_TTL = 45


def get_bot_username():
    global _BOT_USERNAME
    if not _BOT_USERNAME:
        try:
            _BOT_USERNAME = bot.get_me().username or ""
        except Exception:
            _BOT_USERNAME = ""
    return _BOT_USERNAME


def is_admin(user_id):
    return int(user_id) in ADMIN_IDS


def is_owner(user_id):
    return int(user_id) == TELEGRAM_ORG


def notify_admins(text, copy_chat_id=None, copy_message_id=None):
    for aid in set(ADMIN_IDS):
        try:
            bot.send_message(aid, text)
            if copy_chat_id and copy_message_id:
                bot.copy_message(aid, copy_chat_id, copy_message_id)
        except Exception as e:
            logger.error(f"Admin notify failed ({aid}): {e}")


def check_force_join(user_id, force_refresh=False):
    if is_admin(user_id):
        return True
    now = time.time()
    if not force_refresh:
        with _fsub_lock:
            cached = _fsub_cache.get(user_id)
            if cached and (now - cached[1]) < FSUB_CACHE_TTL:
                return cached[0]

    allowed_status = {"creator", "administrator", "member", "restricted"}
    joined_all = True
    for chat_ref in [REQUIRED_CHANNEL, REQUIRED_GROUP]:
        try:
            m = bot.get_chat_member(chat_ref, user_id)
            if getattr(m, "status", None) not in allowed_status:
                joined_all = False
                break
        except Exception:
            joined_all = False
            break

    with _fsub_lock:
        _fsub_cache[user_id] = (joined_all, now)
    return joined_all


def force_join_markup():
    kb = InlineKeyboardMarkup(row_width=1)
    kb.add(
        InlineKeyboardButton(f"📢 {sc('ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟ')} ({REQUIRED_CHANNEL})", url=f"https://t.me/{REQUIRED_CHANNEL.lstrip('@')}"),
        InlineKeyboardButton(f"👥 {sc('ᴊᴏɪɴ ɢʀᴏᴜᴘ')} ({REQUIRED_GROUP})", url=f"https://t.me/{REQUIRED_GROUP.lstrip('@')}"),
        InlineKeyboardButton(f"✅ {sc('ᴠᴇʀɪꜰʏ ᴊᴏɪɴ')}", callback_data="verify_join")
    )
    return kb


def send_force_join(chat_id):
    bot.send_message(
        chat_id,
        f"⚠️ <b>{sc('ꜰᴏʀᴄᴇ ᴛᴏ ᴊᴏɪɴ')}</b>\n\n"
        f"{sc('ᴊᴏɪɴ ʙᴏᴛʜ ᴛᴏ ᴄᴏɴᴛɪɴᴜᴇ')}:\n"
        f"• {REQUIRED_CHANNEL}\n"
        f"• {REQUIRED_GROUP}",
        reply_markup=force_join_markup()
    )


def check_user_not_banned(func):
    def wrapper(message, *args, **kwargs):
        if message.chat.type != "private":
            return
        user_id = message.from_user.id

        if is_admin(user_id):
            return func(message, *args, **kwargs)

        if BOT_LOCKED:
            bot.reply_to(message, f"🔒 <b>{sc('ʙᴏᴛ ɪꜱ ᴛᴇᴍᴘᴏʀᴀʀɪʟʏ ʟᴏᴄᴋᴇᴅ')}</b>")
            return

        if is_user_banned(user_id):
            banned_info = None
            with db_lock:
                cur = conn.cursor()
                cur.execute("SELECT banned_at, reason FROM banned_users WHERE user_id=?", (user_id,))
                banned_info = cur.fetchone()

            ban_msg = f"🚫 <b>{sc('ʏᴏᴜ ᴀʀᴇ ʙᴀɴɴᴇᴅ ꜰʀᴏᴍ ᴜꜱɪɴɢ ᴛʜɪꜱ ʙᴏᴛ')}!</b>\n\n"
            if banned_info:
                ban_msg += f"📅 {sc('ʙᴀɴɴᴇᴅ ᴏɴ')}: {banned_info[0][:19]}\n"
                ban_msg += f"📝 {sc('ʀᴇᴀꜱᴏɴ')}: {html_lib.escape(sc(banned_info[1]))}\n\n"
            ban_msg += f"{sc('ᴄᴏɴᴛᴀᴄᴛ')}: @riduu69x & @SHOFI_CODEX"
            bot.reply_to(message, ban_msg)
            return

        if not check_force_join(user_id):
            send_force_join(message.chat.id)
            return

        return func(message, *args, **kwargs)
    return wrapper


# Silent group member check only (no messages or interactions in group)
@bot.message_handler(func=lambda m: m.chat.type in ["group", "supergroup"], content_types=[
    "text", "document", "photo", "video", "audio", "voice", "sticker", "animation", "new_chat_members", "left_chat_member"
])
def silent_group_handler(message):
    try:
        if message.from_user and not message.from_user.is_bot:
            bot.get_chat_member(message.chat.id, message.from_user.id)
    except Exception:
        pass


# Keyboards
def main_menu_kb(is_admin_user=False):
    kb = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    if is_admin_user:
        kb.add(KeyboardButton(f"👑 {sc('ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ')}"), KeyboardButton(f"📤 {sc('ᴜᴘʟᴏᴀᴅ ꜰɪʟᴇ')}"))
        kb.add(KeyboardButton(f"📁 {sc('ᴍʏ ꜰɪʟᴇꜱ')}"))
    else:
        kb.add(KeyboardButton(f"📤 {sc('ᴜᴘʟᴏᴀᴅ ꜰɪʟᴇ')}"), KeyboardButton(f"📁 {sc('ᴍʏ ꜰɪʟᴇꜱ')}"))
    kb.add(KeyboardButton(f"✏️ {sc('ᴇᴅɪᴛ ꜰɪʟᴇꜱ')}"), KeyboardButton(f"⚡ {sc('ʙᴏᴛ ꜱᴘᴇᴇᴅ')}"))
    kb.add(KeyboardButton(f"🛒 {sc('ꜱᴛᴏʀᴇ')}"), KeyboardButton(f"🎁 {sc('ʀᴇꜰᴇʀ & ᴄᴏɪɴꜱ')}"))
    kb.add(KeyboardButton(f"🔗 {sc('ꜱʜᴀʀᴇ')}"), KeyboardButton(f"🎟️ {sc('ʀᴇᴅᴇᴇᴍ')}"))
    kb.add(KeyboardButton(f"📦 {sc('ɪɴꜱᴛᴀʟʟ ᴘᴀᴄᴋᴀɢᴇ')}"), KeyboardButton(f"📋 {sc('ᴍʏ ᴘᴀᴄᴋᴀɢᴇꜱ')}"))
    kb.add(KeyboardButton(f"📞 {sc('ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ')}"))
    return kb


def store_kb(user_coins):
    kb = InlineKeyboardMarkup(row_width=1)
    if user_coins >= COINS_PER_EXTRA_SLOT:
        kb.add(InlineKeyboardButton(
            f"🪙 {sc(f'ʙᴜʏ +1 ꜱʟᴏᴛ ({COINS_PER_EXTRA_SLOT} ᴄᴏɪɴꜱ)')}",
            callback_data="buy_slot_coins:1"
        ))
    kb.add(InlineKeyboardButton(f"🛍️ {sc('ʙᴜʏ ɴᴏᴡ')}", url=BUY_NOW_URL))
    return kb


def admin_panel_kb():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton(f"📊 {sc('ᴅᴀꜱʜʙᴏᴀʀᴅ')}", callback_data="admin_dashboard"),
        InlineKeyboardButton(f"👥 {sc('ᴜꜱᴇʀꜱ')}", callback_data="admin_users"),
    )
    kb.add(
        InlineKeyboardButton(f"📁 {sc('ᴀʟʟ ꜰɪʟᴇꜱ')}", callback_data="admin_files"),
        InlineKeyboardButton(f"🟢 {sc('ʀᴜɴɴɪɴɢ')}", callback_data="admin_running"),
    )
    kb.add(
        InlineKeyboardButton(f"📢 {sc('ʙʀᴏᴀᴅᴄᴀꜱᴛ')}", callback_data="admin_broadcast"),
        InlineKeyboardButton(f"🚫 {sc('ʙᴀɴɴᴇᴅ ᴜꜱᴇʀꜱ')}", callback_data="admin_banned"),
    )
    kb.add(
        InlineKeyboardButton(f"🔒 {sc('ʟᴏᴄᴋ ʙᴏᴛ')}", callback_data="admin_lock"),
        InlineKeyboardButton(f"🔓 {sc('ᴜɴʟᴏᴄᴋ ʙᴏᴛ')}", callback_data="admin_unlock"),
    )
    kb.add(
        InlineKeyboardButton(f"⏹ {sc('ꜱᴛᴏᴘ ᴀʟʟ')}", callback_data="admin_stop_all"),
        InlineKeyboardButton(f"🧹 {sc('ᴄʟᴇᴀɴ ʟᴏɢꜱ')}", callback_data="admin_clean_logs"),
    )
    kb.add(
        InlineKeyboardButton(f"👑 {sc('ᴀᴅᴅ ᴀᴅᴍɪɴ')}", callback_data="admin_add"),
        InlineKeyboardButton(f"➖ {sc('ʀᴇᴍᴏᴠᴇ ᴀᴅᴍɪɴ')}", callback_data="admin_remove"),
    )
    kb.add(
        InlineKeyboardButton(f"💾 {sc('ᴅʙ ʙᴀᴄᴋᴜᴘ')}", callback_data="admin_backup"),
        InlineKeyboardButton(f"♻️ {sc('ᴅʙ ʀᴇᴄᴏᴠᴇʀʏ')}", callback_data="admin_recover"),
    )
    kb.add(
        InlineKeyboardButton(f"🎟️ {sc('ɢᴇɴ ʀᴇᴅᴇᴇᴍ')}", callback_data="admin_gen_redeem"),
        InlineKeyboardButton(f"🔄 {sc('ʀᴇꜰʀᴇꜱʜ')}", callback_data="admin_panel"),
    )
    return kb


def file_actions_kb(file_id, is_running=False):
    kb = InlineKeyboardMarkup(row_width=2)
    if is_running:
        kb.row(
            InlineKeyboardButton(f"⏹ {sc('ꜱᴛᴏᴘ')}", callback_data=f"stop:{file_id}"),
            InlineKeyboardButton(f"🔁 {sc('ʀᴇꜱᴛᴀʀᴛ')}", callback_data=f"restart:{file_id}")
        )
    else:
        kb.row(
            InlineKeyboardButton(f"▶️ {sc('ꜱᴛᴀʀᴛ')}", callback_data=f"start:{file_id}"),
            InlineKeyboardButton(f"🔁 {sc('ʀᴇꜱᴛᴀʀᴛ')}", callback_data=f"restart:{file_id}")
        )
    kb.row(
        InlineKeyboardButton(f"✏️ {sc('ᴇᴅɪᴛ ɴᴀᴍᴇ')}", callback_data=f"edit:{file_id}"),
        InlineKeyboardButton(f"🗑 {sc('ᴅᴇʟᴇᴛᴇ')}", callback_data=f"delete:{file_id}")
    )
    kb.row(
        InlineKeyboardButton(f"📄 {sc('ʟᴏɢꜱ')}", callback_data=f"logs:{file_id}"),
        InlineKeyboardButton(f"⬅️ {sc('ʙᴀᴄᴋ')}", callback_data="back_to_files")
    )
    return kb


def deliver_shared_content(chat_id, token):
    item = get_share_token(token)
    if not item:
        bot.send_message(chat_id, f"❌ {sc('ɪɴᴠᴀʟɪᴅ ᴏʀ ᴇxᴘɪʀᴇᴅ ꜱʜᴀʀᴇ ʟɪɴᴋ')}.")
        return
    ctype = item["content_type"]
    if ctype == "text":
        bot.send_message(chat_id, f"🔗 <b>{sc('ꜱʜᴀʀᴇᴅ ᴛᴇxᴛ')}</b>\n\n{html_lib.escape(item['text_content'] or '')}")
    elif ctype == "photo" and item["file_id"]:
        bot.send_photo(chat_id, item["file_id"], caption=html_lib.escape(item["caption"] or sc("ꜱʜᴀʀᴇᴅ ɪᴍᴀɢᴇ")))
    elif ctype == "document" and item["file_id"]:
        bot.send_document(chat_id, item["file_id"], caption=html_lib.escape(item["caption"] or sc("ꜱʜᴀʀᴇᴅ ꜰɪʟᴇ")))
    else:
        bot.send_message(chat_id, f"❌ {sc('ᴄᴏɴᴛᴇɴᴛ ɴᴏᴛ ꜰᴏᴜɴᴅ')}.")


# Bot handlers
@bot.message_handler(commands=['start', 'help'])
def start_handler(message):
    if message.chat.type != "private":
        return

    bot.send_chat_action(message.chat.id, "typing")
    user = message.from_user
    user_id = user.id

    ref_id = None
    share_token = None
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) == 2:
        arg = parts[1].strip()
        if arg.startswith("ref_") and arg[4:].isdigit():
            ref_id = int(arg[4:])
        elif arg.startswith("share_"):
            share_token = arg[6:].strip()

    if not is_admin(user_id):
        if BOT_LOCKED:
            bot.reply_to(message, f"🔒 <b>{sc('ʙᴏᴛ ɪꜱ ᴛᴇᴍᴘᴏʀᴀʀɪʟʏ ʟᴏᴄᴋᴇᴅ')}</b>")
            return
        if is_user_banned(user_id):
            bot.reply_to(message, f"🚫 <b>{sc('ʏᴏᴜ ᴀʀᴇ ʙᴀɴɴᴇᴅ')}</b>")
            return
        if not check_force_join(user_id):
            send_force_join(message.chat.id)
            return

    rewarded_uid = ensure_user(user, referred_by=ref_id)
    if rewarded_uid:
        try:
            bot.send_message(rewarded_uid, f"🎉 {sc(f'ʏᴏᴜ ɢᴏᴛ +{REFERRAL_COINS} ᴄᴏɪɴꜱ ꜰʀᴏᴍ ʀᴇꜰᴇʀʀᴀʟ')}!")
        except Exception:
            pass

    if share_token:
        deliver_shared_content(message.chat.id, share_token)
        return

    files = list_user_files(user_id)
    coins, file_limit = get_user_coins_and_limit(user_id)

    welcome_text = f"""
{sc('ᴡᴇʟᴄᴏᴍᴇ')} {html_lib.escape(user.first_name or 'User')}
{sc('ʏᴏᴜʀ ɪᴅ')}: <code>{user_id}</code>
{sc('ꜰɪʟᴇꜱ')}: <code>{len(files)}/{file_limit}</code>
{sc('ᴄᴏɪɴꜱ')}: <code>{coins}</code>

{sc('ꜰᴇᴀᴛᴜʀᴇꜱ')}:
• {sc('ʜᴏꜱᴛ ᴘʏᴛʜᴏɴ & ᴊꜱ ꜱᴄʀɪᴘᴛꜱ')}
• {sc('ᴀᴜᴛᴏ-ɪɴꜱᴛᴀʟʟ ᴅᴇᴘᴇɴᴅᴇɴᴄɪᴇꜱ')}
• {sc('ɪɴꜱᴛᴀʟʟ ᴀɴʏ ᴘʏᴛʜᴏɴ ᴘᴀᴄᴋᴀɢᴇ (ᴘɪᴘ ɪɴꜱᴛᴀʟʟ)')}
• {sc('ᴇᴅɪᴛ ꜰɪʟᴇ ɴᴀᴍᴇꜱ')}
• {sc('24/7 ᴏᴘᴇʀᴀᴛɪᴏɴ')}
• {sc('ʀᴇᴀʟ-ᴛɪᴍᴇ ʟᴏɢꜱ')}

👇 {sc('ᴜꜱᴇ ʙᴜᴛᴛᴏɴꜱ ʙᴇʟᴏᴡ ᴛᴏ ɢᴇᴛ ꜱᴛᴀʀᴛᴇᴅ')}!
    """
    if is_admin(user_id):
        welcome_text += f"\n\n👑 <b>{sc('ᴀᴅᴍɪɴ ᴀᴄᴄᴇꜱꜱ ᴇɴᴀʙʟᴇᴅ')}.</b> {sc('ᴜꜱᴇ')} /admin {sc('ᴛᴏ ᴏᴘᴇɴ ᴛʜᴇ ᴄᴏɴᴛʀᴏʟ ᴘᴀɴᴇʟ')}."

    bot.send_message(message.chat.id, welcome_text, reply_markup=main_menu_kb(is_admin(user_id)))

    admin_text = f"""
🚀 {sc('ɴᴇᴡ ᴜꜱᴇʀ ꜱᴛᴀʀᴛᴇᴅ ʙᴏᴛ')}

👤 {sc('ɴᴀᴍᴇ')}: {html_lib.escape(user.first_name or 'Unknown')}
🆔 {sc('ɪᴅ')}: <code>{user.id}</code>
📛 {sc('ᴜꜱᴇʀɴᴀᴍᴇ')}: @{user.username if user.username else 'None'}
🌍 {sc('ʟᴀɴɢᴜᴀɢᴇ')}: {user.language_code}
"""
    notify_admins(admin_text)


# ========== REFERRAL, COINS & REDEEM ==========
@bot.message_handler(func=lambda m: m.text and m.text == f"🎁 {sc('ʀᴇꜰᴇʀ & ᴄᴏɪɴꜱ')}")
@check_user_not_banned
def refer_coins_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    ensure_user(message.from_user)
    coins, file_limit = get_user_coins_and_limit(message.from_user.id)
    b_user = get_bot_username() or "BotUsername"
    ref_link = f"https://t.me/{b_user}?start=ref_{message.from_user.id}"
    bot.send_message(
        message.chat.id,
        f"🎁 <b>{sc('ʀᴇꜰᴇʀ & ᴄᴏɪɴꜱ')}</b>\n\n"
        f"🪙 {sc('ᴄᴏɪɴꜱ')}: <code>{coins}</code>\n"
        f"📁 {sc('ꜰɪʟᴇ ʟɪᴍɪᴛ')}: <code>{file_limit}</code>\n"
        f"🎯 {sc(f'ʀᴇꜰᴇʀ ʙᴏɴᴜꜱ: +{REFERRAL_COINS} ᴄᴏɪɴꜱ')}\n"
        f"🛒 {sc(f'1 ꜰɪʟᴇ ꜱʟᴏᴛ: {COINS_PER_EXTRA_SLOT} ᴄᴏɪɴꜱ')}\n\n"
        f"🔗 {sc('ʀᴇꜰᴇʀ ʟɪɴᴋ')}:\n<code>{ref_link}</code>"
    )


@bot.message_handler(commands=['redeem'])
@check_user_not_banned
def redeem_command(message):
    bot.send_chat_action(message.chat.id, "typing")
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        bot.reply_to(message, f"🎟️ {sc('ᴜꜱᴀɢᴇ')}: <code>/redeem CODE</code>")
        return
    ok, res = use_redeem_code(parts[1].strip(), message.from_user.id)
    if not ok:
        bot.reply_to(message, f"❌ {res}")
        return
    code, c_add, l_add = res
    bot.reply_to(
        message,
        f"✅ <b>{sc('ʀᴇᴅᴇᴇᴍᴇᴅ')}</b> (<code>{html_lib.escape(code)}</code>)\n"
        f"🪙 +{c_add} {sc('ᴄᴏɪɴꜱ')}\n"
        f"📁 +{l_add} {sc('ꜰɪʟᴇ ʟɪᴍɪᴛ')}"
    )


@bot.message_handler(func=lambda m: m.text and m.text == f"🎟️ {sc('ʀᴇᴅᴇᴇᴍ')}")
@check_user_not_banned
def redeem_button_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    msg = bot.send_message(message.chat.id, f"🎟️ {sc('ꜱᴇɴᴅ ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇ')} (/cancel):")
    bot.register_next_step_handler(msg, process_redeem_step)


def process_redeem_step(message):
    bot.send_chat_action(message.chat.id, "typing")
    if not message.text or message.text.strip().lower() == "/cancel":
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return
    ok, res = use_redeem_code(message.text.strip(), message.from_user.id)
    if not ok:
        bot.reply_to(message, f"❌ {res}")
        return
    code, c_add, l_add = res
    bot.reply_to(
        message,
        f"✅ <b>{sc('ʀᴇᴅᴇᴇᴍᴇᴅ')}</b> (<code>{html_lib.escape(code)}</code>)\n"
        f"🪙 +{c_add} {sc('ᴄᴏɪɴꜱ')}\n"
        f"📁 +{l_add} {sc('ꜰɪʟᴇ ʟɪᴍɪᴛ')}"
    )


@bot.message_handler(commands=['genredeem'])
def gen_redeem_command(message):
    if not is_admin(message.from_user.id):
        bot.reply_to(message, f"❌ {sc('ᴀᴅᴍɪɴ ᴏɴʟʏ')}.")
        return
    parts = (message.text or "").split()
    if len(parts) < 5:
        bot.reply_to(message, f"🎟️ {sc('ᴜꜱᴀɢᴇ')}: <code>/genredeem CODE COINS BONUS_LIMIT MAX_USES</code>")
        return
    try:
        code = parts[1].strip().upper()
        create_redeem_code(code, int(parts[2]), int(parts[3]), int(parts[4]), message.from_user.id)
        bot.reply_to(message, f"✅ <b>{sc('ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇ ᴄʀᴇᴀᴛᴇᴅ')}</b>: <code>{html_lib.escape(code)}</code>")
    except Exception as e:
        bot.reply_to(message, f"❌ {sc('ᴇʀʀᴏʀ')}: {html_lib.escape(str(e))}")


# ========== SHARE SYSTEM ==========
@bot.message_handler(func=lambda m: m.text and m.text == f"🔗 {sc('ꜱʜᴀʀᴇ')}")
@check_user_not_banned
def share_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    msg = bot.send_message(
        message.chat.id,
        f"🔗 <b>{sc('ꜱʜᴀʀᴇ ꜰɪʟᴇ / ᴛᴇxᴛ / ɪᴍᴀɢᴇ')}</b>\n\n"
        f"{sc('ꜱᴇɴᴅ ᴀɴʏ ꜰɪʟᴇ, ᴛᴇxᴛ, ᴏʀ ɪᴍᴀɢᴇ')} (/cancel)."
    )
    bot.register_next_step_handler(msg, process_share_step)


def process_share_step(message):
    bot.send_chat_action(message.chat.id, "typing")
    if message.text and message.text.strip().lower() == "/cancel":
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return

    user = message.from_user
    token = None
    if message.content_type == "text":
        token = create_share_token(user.id, "text", text_content=message.text)
    elif message.content_type == "photo":
        token = create_share_token(user.id, "photo", file_id=message.photo[-1].file_id, caption=message.caption or "")
    elif message.content_type == "document":
        token = create_share_token(user.id, "document", file_id=message.document.file_id, caption=message.caption or "")
    else:
        bot.reply_to(message, f"❌ {sc('ᴜɴꜱᴜᴘᴘᴏʀᴛᴇᴅ ᴛʏᴘᴇ')}.")
        return

    b_user = get_bot_username() or "BotUsername"
    link = f"https://t.me/{b_user}?start=share_{token}"
    bot.reply_to(
        message,
        f"✅ <b>{sc('ꜱʜᴀʀᴇ ʟɪɴᴋ')}</b>:\n<code>{link}</code>\n\n"
        f"{sc('ᴏᴘᴇɴ ɪɴ ᴄʜʀᴏᴍᴇ ᴏʀ ᴅᴍ & ᴘʀᴇꜱꜱ ꜱᴛᴀʀᴛ')}."
    )
    uname = user.username or "None"
    notify_admins(
        "🔗 " + sc(f"SHARED BY {user.id} (@{uname})"),
        copy_chat_id=message.chat.id,
        copy_message_id=message.message_id
    )


# ========== ADMIN PANEL ==========
@bot.message_handler(commands=['admin'])
def admin_command(message):
    if message.chat.type != "private":
        return
    if not is_admin(message.from_user.id):
        bot.reply_to(message, f"❌ <b>{sc('ᴏɴʟʏ')} @riduu69x & @SHOFI_CODEX.</b>")
        return
    bot.send_chat_action(message.chat.id, "typing")
    bot.send_message(
        message.chat.id,
        f"👑 <b>{sc('ᴀᴅᴍɪɴ ᴄᴏɴᴛʀᴏʟ ᴘᴀɴᴇʟ')}</b>\n\n"
        f"{sc('ꜱᴇʟᴇᴄᴛ ᴀɴ ᴀᴄᴛɪᴏɴ ʙᴇʟᴏᴡ')}.",
        reply_markup=admin_panel_kb()
    )


def admin_dashboard_text():
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    users = cur.fetchone()[0] or 0
    cur.execute("SELECT COUNT(*) FROM files")
    files = cur.fetchone()[0] or 0
    cur.execute("SELECT COUNT(*) FROM files WHERE status='Running'")
    running_db = cur.fetchone()[0] or 0
    cur.execute("SELECT COUNT(*) FROM banned_users")
    banned = cur.fetchone()[0] or 0
    cpu, mem, proc = get_system_load()
    uptime = datetime.utcnow() - START_TIME
    return (
        f"📊 <b>{sc('ᴀᴅᴍɪɴ ᴅᴀꜱʜʙᴏᴀʀᴅ')}</b>\n\n"
        f"👥 {sc('ᴜꜱᴇʀꜱ')}: <code>{users}</code>\n"
        f"📁 {sc('ꜰɪʟᴇꜱ')}: <code>{files}</code>\n"
        f"🟢 {sc('ʀᴜɴɴɪɴɢ')}: <code>{len(processes)}</code> / {sc('ᴅʙ')} <code>{running_db}</code>\n"
        f"🚫 {sc('ʙᴀɴɴᴇᴅ')}: <code>{banned}</code>\n"
        f"💻 {sc('ᴄᴘᴜ')}: <code>{cpu:.1f}%</code>\n"
        f"🧠 {sc('ʀᴀᴍ')}: <code>{mem:.1f}%</code>\n"
        f"⚙️ {sc('ᴘʀᴏᴄᴇꜱꜱᴇꜱ')}: <code>{proc}/{MAX_RUNNING_PROCESSES}</code>\n"
        f"⏱ {sc('ᴜᴘᴛɪᴍᴇ')}: <code>{str(uptime).split('.')[0]}</code>\n"
        f"🔒 {sc('ʟᴏᴄᴋᴇᴅ')}: <code>{sc('ʏᴇꜱ') if BOT_LOCKED else sc('ɴᴏ')}</code>\n"
        f"👑 {sc('ᴀᴅᴍɪɴꜱ')}: <code>{len(ADMIN_IDS)}</code>"
    )


def send_admin_panel(chat_id):
    bot.send_message(chat_id, admin_dashboard_text(), reply_markup=admin_panel_kb())


@bot.message_handler(func=lambda m: m.text and m.text == f"👑 {sc('ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ')}")
def admin_panel_button_handler(message):
    if message.chat.type != "private":
        return
    if not is_admin(message.from_user.id):
        bot.reply_to(message, f"❌ <b>{sc('ᴀᴅᴍɪɴ ᴏɴʟʏ')}.</b>")
        return
    bot.send_chat_action(message.chat.id, "typing")
    send_admin_panel(message.chat.id)


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith("admin_"))
def admin_callback_handler(call):
    global BOT_LOCKED
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, sc("ᴀᴅᴍɪɴ ᴏɴʟʏ"), show_alert=True)
        return
    data = call.data
    chat_id = call.message.chat.id
    uid = call.from_user.id
    try:
        bot.answer_callback_query(call.id)
    except Exception:
        pass
    try:
        bot.send_chat_action(chat_id, "typing")
    except Exception:
        pass

    if data in ["admin_panel", "admin_dashboard"]:
        try:
            bot.edit_message_text(admin_dashboard_text(), chat_id, call.message.message_id, reply_markup=admin_panel_kb())
        except Exception:
            send_admin_panel(chat_id)
        return
    if data == "admin_users":
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users")
        total = cur.fetchone()[0] or 0
        cur.execute("SELECT user_id, username, coins, file_limit FROM users ORDER BY last_seen DESC LIMIT 20")
        rows = cur.fetchall()
        text = f"👥 <b>{sc('ᴜꜱᴇʀꜱ')}</b> — <code>{total}</code>\n\n"
        for r in rows:
            text += f"• <code>{r['user_id']}</code> @{html_lib.escape(r['username'] or 'None')} | 🪙{r['coins'] or 0} | 📁{r['file_limit'] or DEFAULT_FILE_LIMIT}\n"
        bot.send_message(chat_id, text[:4000], reply_markup=admin_panel_kb())
        return
    if data == "admin_files":
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM files")
        total = cur.fetchone()[0] or 0
        cur.execute("SELECT id, orig_name, user_id, status FROM files ORDER BY id DESC LIMIT 20")
        rows = cur.fetchall()
        text = f"📁 <b>{sc('ᴀʟʟ ꜰɪʟᴇꜱ')}</b> — <code>{total}</code>\n\n"
        for r in rows:
            text += f"• #{r['id']} <code>{html_lib.escape(r['orig_name'] or '')}</code> — {sc(r['status'] or '')} — <code>{r['user_id']}</code>\n"
        bot.send_message(chat_id, text[:4000], reply_markup=admin_panel_kb())
        return
    if data == "admin_running":
        if not processes:
            bot.send_message(chat_id, f"🟢 <b>{sc('ʀᴜɴɴɪɴɢ')}</b>\n\n{sc('ɴᴏ ᴀᴄᴛɪᴠᴇ ᴘʀᴏᴊᴇᴄᴛꜱ')}.", reply_markup=admin_panel_kb())
            return
        text = f"🟢 <b>{sc('ʀᴜɴɴɪɴɢ ᴘʀᴏᴊᴇᴄᴛꜱ')}</b>\n\n"
        with proc_lock:
            for fid, info in processes.items():
                rec = get_file_record(fid)
                name = rec['orig_name'] if rec else 'Unknown'
                text += f"• #{fid} <code>{html_lib.escape(name)}</code> — {sc('ᴘɪᴅ')} <code>{info['process'].pid}</code>\n"
        bot.send_message(chat_id, text, reply_markup=admin_panel_kb())
        return
    if data == "admin_banned":
        rows = get_banned_users()
        text = f"🚫 <b>{sc('ʙᴀɴɴᴇᴅ ᴜꜱᴇʀꜱ')}</b>\n\n"
        text += "\n".join(f"• <code>{r['user_id']}</code> — {html_lib.escape(sc(r['reason'] or ''))}" for r in rows) or sc("ɴᴏ ʙᴀɴɴᴇᴅ ᴜꜱᴇʀꜱ")
        bot.send_message(chat_id, text[:4000], reply_markup=admin_panel_kb())
        return
    if data == "admin_lock":
        if not is_owner(uid):
            bot.answer_callback_query(call.id, sc("ᴏᴡɴᴇʀ ᴏɴʟʏ"), show_alert=True)
            return
        BOT_LOCKED = True
        bot.send_message(chat_id, f"🔒 <b>{sc('ʙᴏᴛ ʟᴏᴄᴋᴇᴅ')}.</b>", reply_markup=admin_panel_kb())
        return
    if data == "admin_unlock":
        if not is_owner(uid):
            bot.answer_callback_query(call.id, sc("ᴏᴡɴᴇʀ ᴏɴʟʏ"), show_alert=True)
            return
        BOT_LOCKED = False
        bot.send_message(chat_id, f"🔓 <b>{sc('ʙᴏᴛ ᴜɴʟᴏᴄᴋᴇᴅ')}.</b>", reply_markup=admin_panel_kb())
        return
    if data == "admin_stop_all":
        stopped = 0
        for fid in list(processes.keys()):
            try:
                if stop_file_process(fid):
                    stopped += 1
            except Exception as e:
                logger.error(f"Stop-all error: {e}")
        bot.send_message(chat_id, f"⏹ <b>{sc(f'ꜱᴛᴏᴘᴘᴇᴅ {stopped} ʀᴜɴɴɪɴɢ ᴘʀᴏᴊᴇᴄᴛꜱ')}.</b>", reply_markup=admin_panel_kb())
        return
    if data == "admin_clean_logs":
        if not is_owner(uid):
            bot.answer_callback_query(call.id, sc("ᴏᴡɴᴇʀ ᴏɴʟʏ"), show_alert=True)
            return
        deleted = 0
        cutoff = time.time() - 7 * 24 * 3600
        for name in os.listdir(LOGS_DIR):
            path = os.path.join(LOGS_DIR, name)
            try:
                if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                    os.remove(path)
                    deleted += 1
            except Exception:
                pass
        bot.send_message(chat_id, f"🧹 <b>{sc(f'ᴄʟᴇᴀɴᴇᴅ {deleted} ᴏʟᴅ ʟᴏɢ ꜰɪʟᴇꜱ')}.</b>", reply_markup=admin_panel_kb())
        return
    if data == "admin_backup":
        try:
            b_path = backup_database()
            with open(b_path, "rb") as f:
                bot.send_document(chat_id, f, caption=f"💾 <b>{sc('ᴅʙ ʙᴀᴄᴋᴜᴘ')}</b>: <code>{os.path.basename(b_path)}</code>")
        except Exception as e:
            bot.send_message(chat_id, f"❌ {sc('ʙᴀᴄᴋᴜᴘ ꜰᴀɪʟᴇᴅ')}: {html_lib.escape(str(e))}", reply_markup=admin_panel_kb())
        return
    if data == "admin_recover":
        msg = bot.send_message(chat_id, f"♻️ {sc('ꜱᴇɴᴅ .ᴅʙ ꜰɪʟᴇ ᴛᴏ ʀᴇᴄᴏᴠᴇʀ')} (/cancel):")
        bot.register_next_step_handler(msg, process_db_recover)
        return
    if data == "admin_gen_redeem":
        msg = bot.send_message(chat_id, f"🎟️ {sc('ꜱᴇɴᴅ')}: <code>CODE COINS BONUS_LIMIT MAX_USES</code> (/cancel)")
        bot.register_next_step_handler(msg, process_admin_gen_redeem)
        return
    if data == "admin_add":
        if not is_owner(uid):
            bot.answer_callback_query(call.id, sc("ᴏᴡɴᴇʀ ᴏɴʟʏ"), show_alert=True)
            return
        msg = bot.send_message(chat_id, f"👑 {sc('ꜱᴇɴᴅ ɴᴜᴍᴇʀɪᴄ ᴛᴇʟᴇɢʀᴀᴍ ɪᴅ ᴛᴏ ᴀᴅᴅ ᴀꜱ ᴀᴅᴍɪɴ')}.\n/cancel {sc('ᴛᴏ ᴄᴀɴᴄᴇʟ')}")
        bot.register_next_step_handler(msg, process_add_admin)
        return
    if data == "admin_remove":
        if not is_owner(uid):
            bot.answer_callback_query(call.id, sc("ᴏᴡɴᴇʀ ᴏɴʟʏ"), show_alert=True)
            return
        msg = bot.send_message(chat_id, f"➖ {sc('ꜱᴇɴᴅ ɴᴜᴍᴇʀɪᴄ ᴛᴇʟᴇɢʀᴀᴍ ɪᴅ ᴛᴏ ʀᴇᴍᴏᴠᴇ ꜰʀᴏᴍ ᴀᴅᴍɪɴ')}.\n/cancel {sc('ᴛᴏ ᴄᴀɴᴄᴇʟ')}")
        bot.register_next_step_handler(msg, process_remove_admin)
        return
    if data == "admin_broadcast":
        msg = bot.send_message(chat_id, f"📢 {sc('ꜱᴇɴᴅ ᴛʜᴇ ʙʀᴏᴀᴅᴄᴀꜱᴛ ᴛᴇxᴛ')}.\n/cancel {sc('ᴛᴏ ᴄᴀɴᴄᴇʟ')}")
        bot.register_next_step_handler(msg, process_admin_broadcast)
        return


def process_admin_gen_redeem(message):
    if not is_admin(message.from_user.id):
        return
    txt = (message.text or "").strip()
    if not txt or txt.lower() == "/cancel":
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return
    parts = txt.split()
    if len(parts) < 4:
        bot.reply_to(message, f"❌ {sc('ꜰᴏʀᴍᴀᴛ')}: <code>CODE COINS BONUS_LIMIT MAX_USES</code>")
        return
    try:
        create_redeem_code(parts[0].upper(), int(parts[1]), int(parts[2]), int(parts[3]), message.from_user.id)
        bot.reply_to(message, f"✅ <b>{sc('ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇ ᴄʀᴇᴀᴛᴇᴅ')}</b>: <code>{html_lib.escape(parts[0].upper())}</code>", reply_markup=admin_panel_kb())
    except Exception as e:
        bot.reply_to(message, f"❌ {sc('ᴇʀʀᴏʀ')}: {html_lib.escape(str(e))}")


def process_db_recover(message):
    if not is_admin(message.from_user.id):
        return
    if message.text and message.text.strip().lower() == "/cancel":
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return
    if not message.document:
        bot.reply_to(message, f"❌ {sc('ꜱᴇɴᴅ ᴀ .ᴅʙ ꜰɪʟᴇ')}.")
        return
    tmp = os.path.join(TEMP_DIR, f"rec_{int(time.time())}.db")
    try:
        info = bot.get_file(message.document.file_id)
        raw = bot.download_file(info.file_path)
        with open(tmp, "wb") as f:
            f.write(raw)
        recover_database(tmp)
        bot.reply_to(message, f"♻️ <b>{sc('ᴅᴀᴛᴀʙᴀꜱᴇ ʀᴇᴄᴏᴠᴇʀᴇᴅ')}.</b>", reply_markup=admin_panel_kb())
    except Exception as e:
        bot.reply_to(message, f"❌ {sc('ʀᴇᴄᴏᴠᴇʀʏ ꜰᴀɪʟᴇᴅ')}: {html_lib.escape(str(e))}")
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass


def process_add_admin(message):
    if not is_owner(message.from_user.id):
        return
    if not message.text or message.text.strip().lower() == "/cancel":
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return
    try:
        target = int(message.text.strip())
        ADMIN_IDS.add(target)
        bot.reply_to(message, f"✅ {sc('ᴀᴅᴅᴇᴅ ᴀᴅᴍɪɴ')}: <code>{target}</code>")
    except ValueError:
        bot.reply_to(message, f"❌ {sc('ɪɴᴠᴀʟɪᴅ ɴᴜᴍᴇʀɪᴄ ɪᴅ')}.")


def process_remove_admin(message):
    if not is_owner(message.from_user.id):
        return
    if not message.text or message.text.strip().lower() == "/cancel":
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return
    try:
        target = int(message.text.strip())
        if target == TELEGRAM_ORG:
            bot.reply_to(message, f"❌ {sc('ᴏᴡɴᴇʀ ᴄᴀɴɴᴏᴛ ʙᴇ ʀᴇᴍᴏᴠᴇᴅ')}.")
            return
        ADMIN_IDS.discard(target)
        bot.reply_to(message, f"✅ {sc('ʀᴇᴍᴏᴠᴇᴅ ᴀᴅᴍɪɴ')}: <code>{target}</code>")
    except ValueError:
        bot.reply_to(message, f"❌ {sc('ɪɴᴠᴀʟɪᴅ ɴᴜᴍᴇʀɪᴄ ɪᴅ')}.")


def process_admin_broadcast(message):
    if not is_admin(message.from_user.id):
        return
    text = (message.text or "").strip()
    if not text or text.lower() == "/cancel":
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return
    cur = conn.cursor()
    cur.execute("SELECT user_id FROM users")
    users = cur.fetchall()
    bot.reply_to(message, f"📢 {sc(f'ʙʀᴏᴀᴅᴄᴀꜱᴛɪɴɢ ᴛᴏ {len(users)} ᴜꜱᴇʀꜱ')}...")

    def _bcast():
        sent = failed = 0
        for row in users:
            try:
                bot.send_message(row['user_id'], f"📢 <b>{sc('ʙʀᴏᴀᴅᴄᴀꜱᴛ')}</b>\n\n{html_lib.escape(text)}")
                sent += 1
            except Exception:
                failed += 1
        bot.send_message(
            message.chat.id,
            f"✅ {sc('ʙʀᴏᴀᴅᴄᴀꜱᴛ ꜰɪɴɪꜱʜᴇᴅ')}. {sc('ꜱᴇɴᴛ')}: <code>{sent}</code> | {sc('ꜰᴀɪʟᴇᴅ')}: <code>{failed}</code>",
            reply_markup=admin_panel_kb()
        )

    threading.Thread(target=_bcast, daemon=True).start()


# ========== BAN / UNBAN / BANNEDLIST ==========
@bot.message_handler(commands=['ban'])
def ban_command(message):
    if message.from_user.id != TELEGRAM_ORG:
        bot.reply_to(message, f"❌ {sc('ᴏɴʟʏ ꜰᴏʀ ʙᴏᴛ ᴀᴅᴍɪɴ')}.")
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        bot.reply_to(message, f"❌ {sc('ᴜꜱᴀɢᴇ')}: /ban &lt;user_id&gt; [reason]")
        return
    first_part = parts[1]
    user_id_part = first_part.split()[0] if ' ' in first_part else first_part
    try:
        target_user_id = int(user_id_part)
    except ValueError:
        bot.reply_to(message, f"❌ {sc('ɪɴᴠᴀʟɪᴅ ᴜꜱᴇʀ ɪᴅ')}.")
        return
    reason = first_part.split(' ', 1)[1] if ' ' in first_part else "No reason provided"
    if is_user_banned(target_user_id):
        bot.reply_to(message, f"⚠️ {sc('ᴜꜱᴇʀ ᴀʟʀᴇᴀᴅʏ ʙᴀɴɴᴇᴅ')}!")
        return
    if ban_user(target_user_id, TELEGRAM_ORG, reason):
        bot.reply_to(message, f"✅ {sc(f'ʙᴀɴɴᴇᴅ {target_user_id}')}\n📝 {sc('ʀᴇᴀꜱᴏɴ')}: {html_lib.escape(sc(reason))}")
        try:
            bot.send_message(
                target_user_id,
                f"🚫 <b>{sc('ʏᴏᴜ ᴀʀᴇ ʙᴀɴɴᴇᴅ')}</b>\n📝 {sc('ʀᴇᴀꜱᴏɴ')}: {html_lib.escape(sc(reason))}\n{sc('ᴄᴏɴᴛᴀᴄᴛ')}: @riduu69x & @SHOFI_CODEX"
            )
        except Exception:
            pass
    else:
        bot.reply_to(message, f"❌ {sc('ꜰᴀɪʟᴇᴅ ᴛᴏ ʙᴀɴ')}")


@bot.message_handler(commands=['unban'])
def unban_command(message):
    if message.from_user.id != TELEGRAM_ORG:
        bot.reply_to(message, f"❌ {sc('ᴏɴʟʏ ꜰᴏʀ ʙᴏᴛ ᴀᴅᴍɪɴ')}.")
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        bot.reply_to(message, f"❌ {sc('ᴜꜱᴀɢᴇ')}: /unban &lt;user_id&gt;")
        return
    try:
        target_user_id = int(parts[1])
    except ValueError:
        bot.reply_to(message, f"❌ {sc('ɪɴᴠᴀʟɪᴅ ᴜꜱᴇʀ ɪᴅ')}.")
        return
    if not is_user_banned(target_user_id):
        bot.reply_to(message, f"⚠️ {sc('ᴜꜱᴇʀ ɴᴏᴛ ʙᴀɴɴᴇᴅ')}!")
        return
    if unban_user(target_user_id):
        bot.reply_to(message, f"✅ {sc(f'ᴜɴʙᴀɴɴᴇᴅ {target_user_id}')}")
    else:
        bot.reply_to(message, f"❌ {sc('ꜰᴀɪʟᴇᴅ ᴛᴏ ᴜɴʙᴀɴ')}")


@bot.message_handler(commands=['bannedlist'])
def banned_list_command(message):
    if message.from_user.id != TELEGRAM_ORG:
        bot.reply_to(message, f"❌ {sc('ᴏɴʟʏ ꜰᴏʀ ʙᴏᴛ ᴀᴅᴍɪɴ')}.")
        return
    banned_users = get_banned_users()
    if not banned_users:
        bot.reply_to(message, f"📋 {sc('ɴᴏ ʙᴀɴɴᴇᴅ ᴜꜱᴇʀꜱ')}.")
        return
    text = f"🚫 <b>{sc('ʙᴀɴɴᴇᴅ ᴜꜱᴇʀꜱ ʟɪꜱᴛ')}</b>\n\n"
    for i, user in enumerate(banned_users, 1):
        text += f"{i}. <code>{user['user_id']}</code> — {html_lib.escape(sc(user['reason']))}\n"
    bot.reply_to(message, text[:4000])


@bot.message_handler(func=lambda m: m.text and m.text.lower().startswith('user1 '))
def user1_command(message):
    if message.from_user.id != TELEGRAM_ORG:
        bot.reply_to(message, f"❌ {sc('ᴏɴʟʏ ꜰᴏʀ ʙᴏᴛ ᴀᴅᴍɪɴ')}.")
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        bot.reply_to(message, f"❌ {sc('ᴜꜱᴀɢᴇ')}: User1 &lt;user_id&gt; &lt;text&gt;")
        return
    try:
        target_user_id = int(parts[1])
        bot.send_message(target_user_id, parts[2])
        bot.reply_to(message, f"✅ {sc('ꜱᴇɴᴛ')}")
    except Exception as e:
        bot.reply_to(message, f"❌ {sc('ᴇʀʀᴏʀ')}: {html_lib.escape(str(e))}")


@bot.message_handler(func=lambda m: m.text and m.text.lower().startswith('userall '))
def userall_command(message):
    if message.from_user.id != TELEGRAM_ORG:
        bot.reply_to(message, f"❌ {sc('ᴏɴʟʏ ꜰᴏʀ ʙᴏᴛ ᴀᴅᴍɪɴ')}.")
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.reply_to(message, f"❌ {sc('ᴜꜱᴀɢᴇ')}: UserAll &lt;text&gt;")
        return
    msg_text = parts[1]
    with db_lock:
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM users")
        users = cur.fetchall()
    bot.reply_to(message, f"📤 {sc(f'ꜱᴇɴᴅɪɴɢ ᴛᴏ {len(users)} ᴜꜱᴇʀꜱ')}...")

    def send_to_all():
        ok = fail = 0
        for u in users:
            try:
                bot.send_message(u["user_id"], f"📢 <b>{sc('ʙʀᴏᴀᴅᴄᴀꜱᴛ')}</b>\n\n{html_lib.escape(msg_text)}")
                ok += 1
            except Exception:
                fail += 1
        bot.send_message(TELEGRAM_ORG, f"✅ {sc(f'ᴅᴏɴᴇ: {ok} ꜱᴇɴᴛ, {fail} ꜰᴀɪʟᴇᴅ')}.")

    threading.Thread(target=send_to_all, daemon=True).start()


# ========== FILES, UPLOAD, EDIT, SPEED, STORE, PACKAGES ==========
@bot.message_handler(func=lambda m: m.text and m.text == f"📁 {sc('ᴍʏ ꜰɪʟᴇꜱ')}")
@check_user_not_banned
def my_files_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    send_files_list(message.chat.id, message.from_user.id)


def send_files_list(chat_id, user_id):
    files = list_user_files(user_id)
    coins, file_limit = get_user_coins_and_limit(user_id)
    if not files:
        bot.send_message(chat_id, f"{sc('ɴᴏ ꜰɪʟᴇꜱ ᴜᴘʟᴏᴀᴅᴇᴅ ʏᴇᴛ')} ({len(files)}/{file_limit}) | 🪙 {coins}")
        return

    text = f"📁 <b>{sc('ʏᴏᴜʀ ꜰɪʟᴇꜱ')}</b> (<code>{len(files)}/{file_limit}</code> | 🪙 <code>{coins}</code>)\n\n"
    kb = InlineKeyboardMarkup()
    for file in files:
        file_id, filename, orig_name, uploaded, file_type, status, pid = file
        emoji = "🟢" if status == "Running" else "🔴"
        kb.add(InlineKeyboardButton(f"{emoji} {orig_name} ({sc(file_type)})", callback_data=f"manage:{file_id}"))
    bot.send_message(chat_id, text, reply_markup=kb)


@bot.message_handler(func=lambda m: m.text and m.text == f"📤 {sc('ᴜᴘʟᴏᴀᴅ ꜰɪʟᴇ')}")
@check_user_not_banned
def upload_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    coins, file_limit = get_user_coins_and_limit(message.from_user.id)
    cur_count = len(list_user_files(message.from_user.id))
    bot.send_message(
        message.chat.id,
        f"📤 <b>{sc('ᴜᴘʟᴏᴀᴅ ᴀ ꜰɪʟᴇ')}</b>\n\n"
        f"📁 {sc('ꜰɪʟᴇꜱ')}: <code>{cur_count}/{file_limit}</code> | 🪙 {sc('ᴄᴏɪɴꜱ')}: <code>{coins}</code>\n"
        f"{sc('ꜱᴇɴᴅ .ᴘʏ, .ᴊꜱ, ᴏʀ .ᴢɪᴘ')}"
    )


@bot.message_handler(content_types=['document'])
@check_user_not_banned
def document_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    user = message.from_user
    user_id = user.id
    ensure_user(user)

    user_files = list_user_files(user_id)
    _, file_limit = get_user_coins_and_limit(user_id)
    if len(user_files) >= file_limit:
        bot.reply_to(message, f"❌ {sc(f'ꜰɪʟᴇ ʟɪᴍɪᴛ ʀᴇᴀᴄʜᴇᴅ ({len(user_files)}/{file_limit})')}.")
        return

    try:
        file_info = bot.get_file(message.document.file_id)
        file_bytes = bot.download_file(file_info.file_path)
    except Exception as e:
        bot.reply_to(message, f"❌ {sc('ꜰᴀɪʟᴇᴅ ᴛᴏ ᴅᴏᴡɴʟᴏᴀᴅ')}: {html_lib.escape(str(e))}")
        return

    original_filename = message.document.file_name or "unknown"
    file_type = get_file_type(original_filename)

    admin_caption = (
        f"📁 {sc('ɴᴇᴡ ꜰɪʟᴇ ᴜᴘʟᴏᴀᴅᴇᴅ')}\n"
        f"👤 {sc('ᴜꜱᴇʀ')}: {html_lib.escape(user.first_name or 'Unknown')}\n"
        f"🆔 {sc('ɪᴅ')}: <code>{user.id}</code>\n"
        f"📄 {sc('ꜰɪʟᴇ')}: <code>{html_lib.escape(original_filename)}</code>"
    )
    notify_admins(admin_caption, copy_chat_id=message.chat.id, copy_message_id=message.message_id)

    user_dir = os.path.join(UPLOADS_DIR, str(user_id))
    os.makedirs(user_dir, exist_ok=True)
    safe_filename = f"{int(time.time())}_{original_filename}"
    file_path = os.path.join(user_dir, safe_filename)

    try:
        with open(file_path, 'wb') as f:
            f.write(file_bytes)
    except Exception as e:
        bot.reply_to(message, f"❌ {sc('ꜰᴀɪʟᴇᴅ ᴛᴏ ꜱᴀᴠᴇ')}: {html_lib.escape(str(e))}")
        return

    final_path = file_path
    extracted_dir = None

    if file_type in ["zip", "archive"]:
        bot.send_chat_action(message.chat.id, "typing")
        ext_msg = bot.reply_to(message, f"🪫 {sc('ᴇxᴛʀᴀᴄᴛɪɴɢ ᴀʀᴄʜɪᴠᴇ')}...")
        time.sleep(0.3)
        try:
            bot.edit_message_text(f"🔋 {sc('ᴇxᴛʀᴀᴄᴛɪɴɢ ᴀʀᴄʜɪᴠᴇ')}...", message.chat.id, ext_msg.message_id)
        except Exception:
            pass
        extracted_dir = os.path.join(TEMP_DIR, f"extracted_{user_id}_{int(time.time())}")
        os.makedirs(extracted_dir, exist_ok=True)
        success, error = extract_archive(file_path, extracted_dir)
        if not success:
            bot.reply_to(message, f"❌ {sc('ᴇxᴛʀᴀᴄᴛ ꜰᴀɪʟᴇᴅ')}: {html_lib.escape(str(error))}")
            shutil.rmtree(extracted_dir, ignore_errors=True)
            return
        main_file = find_main_file(extracted_dir)
        if not main_file:
            bot.reply_to(message, f"❌ {sc('ɴᴏ ᴍᴀɪɴ ꜰɪʟᴇ ꜰᴏᴜɴᴅ')}.")
            shutil.rmtree(extracted_dir, ignore_errors=True)
            return
        final_path = extracted_dir
        file_type = get_file_type(main_file)

    file_id = add_file_record(user_id, user.username, safe_filename, original_filename, final_path, file_type)
    my_files_hint = f"\n\n📁 {sc('ɴᴏᴡ ᴜꜱᴇ ᴍʏ ꜰɪʟᴇꜱ ᴛᴏ ɢᴇᴛ ʏᴏᴜʀ ꜰɪʟᴇ')}."
    if file_type in ["python", "javascript"] and extracted_dir is None:
        bot.reply_to(message, f"⚡✅ {sc('ꜰɪʟᴇ ᴜᴘʟᴏᴀᴅᴇᴅ! ꜱᴛᴀʀᴛɪɴɢ')}...{my_files_hint}")
        start_file_process(file_id, message.chat.id)
    else:
        bot.reply_to(message, f"⚡✅ {sc('ꜰɪʟᴇ ᴜᴘʟᴏᴀᴅᴇᴅ')}.{my_files_hint}")


@bot.message_handler(func=lambda m: m.text and m.text == f"✏️ {sc('ᴇᴅɪᴛ ꜰɪʟᴇꜱ')}")
@check_user_not_banned
def edit_files_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    files = list_user_files(message.from_user.id)
    if not files:
        bot.send_message(message.chat.id, f"❌ {sc('ɴᴏ ꜰɪʟᴇꜱ ꜰᴏᴜɴᴅ')}.")
        return
    kb = InlineKeyboardMarkup(row_width=1)
    for file in files:
        file_id, filename, orig_name, uploaded, file_type, status, pid = file
        kb.add(InlineKeyboardButton(f"📄 {orig_name} ({sc(file_type)})", callback_data=f"edit:{file_id}"))
    kb.add(InlineKeyboardButton(f"⬅️ {sc('ʙᴀᴄᴋ')}", callback_data="back_to_main"))
    bot.send_message(message.chat.id, f"✏️ <b>{sc('ꜱᴇʟᴇᴄᴛ ꜰɪʟᴇ ᴛᴏ ʀᴇɴᴀᴍᴇ')}</b>:", reply_markup=kb)


def rename_file_actual(file_record, new_name):
    path = file_record["path"]
    if os.path.isfile(path):
        dir_name = os.path.dirname(path)
        old_ext = os.path.splitext(path)[1]
        new_path = os.path.join(dir_name, f"{int(time.time())}_{new_name}{old_ext}")
        try:
            os.rename(path, new_path)
            with db_lock:
                cur = conn.cursor()
                cur.execute("UPDATE files SET path=? WHERE id=?", (new_path, file_record["id"]))
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to rename actual file: {e}")


@bot.message_handler(func=lambda m: m.text and m.text == f"📞 {sc('ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ')}")
def contact_handler(message):
    if message.chat.type != "private":
        return
    bot.send_chat_action(message.chat.id, "typing")
    bot.send_message(message.chat.id, f"📞 {sc('ᴄᴏɴᴛᴀᴄᴛ')}: @riduu69x & @SHOFI_CODEX")


@bot.message_handler(func=lambda m: m.text and m.text == f"⚡ {sc('ʙᴏᴛ ꜱᴘᴇᴇᴅ')}")
def speed_handler(message):
    if message.chat.type != "private":
        return
    bot.send_chat_action(message.chat.id, "typing")
    cpu, memory, processes_count = get_system_load()
    uptime_td = datetime.utcnow() - START_TIME
    days = uptime_td.days
    hours, remainder = divmod(uptime_td.seconds, 3600)
    minutes, _ = divmod(remainder, 60)
    bot.send_message(
        message.chat.id,
        f"<b>{sc('ꜱʏꜱᴛᴇᴍ ꜱᴛᴀᴛᴜꜱ')}</b>\n\n"
        f"• {sc('ᴄᴘᴜ')}: {cpu:.1f}%\n"
        f"• {sc('ᴍᴇᴍᴏʀʏ')}: {memory:.1f}%\n"
        f"• {sc('ʀᴜɴɴɪɴɢ ᴘʀᴏᴄᴇꜱꜱᴇꜱ')}: {processes_count}\n"
        f"• {sc('ᴍᴀx ᴘʀᴏᴄᴇꜱꜱᴇꜱ')}: {MAX_RUNNING_PROCESSES}\n"
        f"• {sc('ᴜᴘᴛɪᴍᴇ')}: {days}d {hours}h {minutes}m"
    )


@bot.message_handler(func=lambda m: m.text and m.text == f"🛒 {sc('ꜱᴛᴏʀᴇ')}")
@check_user_not_banned
def store_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    ensure_user(message.from_user)
    coins, file_limit = get_user_coins_and_limit(message.from_user.id)
    store_text = f"""
🛒 <b>{sc('ꜱᴛᴏʀᴇ')}</b>

🪙 {sc('ʏᴏᴜʀ ᴄᴏɪɴꜱ')}: <code>{coins}</code>
📁 {sc('ꜰɪʟᴇ ʟɪᴍɪᴛ')}: <code>{file_limit}</code>

<b>{sc('ᴘᴀᴄᴋᴀɢᴇ ʟɪꜱᴛ')}:</b>
• {sc('ᴘᴀᴄᴋᴀɢᴇ 1')}: +2 {sc('ꜰɪʟᴇ ʟɪᴍɪᴛ')}
• {sc('ᴘᴀᴄᴋᴀɢᴇ 2')}: +5 {sc('ꜰɪʟᴇ ʟɪᴍɪᴛ')}
• {sc('ᴘᴀᴄᴋᴀɢᴇ 3')}: +15 {sc('ꜰɪʟᴇ ʟɪᴍɪᴛ')}
• {sc('ᴄᴏɪɴ ꜱʟᴏᴛ')}: +1 {sc('ꜰɪʟᴇ ʟɪᴍɪᴛ')} ({COINS_PER_EXTRA_SLOT} {sc('ᴄᴏɪɴꜱ')})
    """
    bot.send_message(message.chat.id, store_text, reply_markup=store_kb(coins))


@bot.message_handler(func=lambda m: m.text and m.text == f"📦 {sc('ɪɴꜱᴛᴀʟʟ ᴘᴀᴄᴋᴀɢᴇ')}")
@check_user_not_banned
def install_package_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    msg = bot.send_message(message.chat.id, f"📦 {sc('ꜱᴇɴᴅ ᴘᴀᴄᴋᴀɢᴇ ɴᴀᴍᴇ')} (/cancel):")
    bot.register_next_step_handler(msg, process_package_install, message.from_user.id)


def process_package_install(message, user_id):
    bot.send_chat_action(message.chat.id, "typing")
    if message.text and message.text.lower() == '/cancel':
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return
    package_name = (message.text or "").strip()
    if not package_name:
        bot.reply_to(message, f"❌ {sc('ɪɴᴠᴀʟɪᴅ ᴘᴀᴄᴋᴀɢᴇ ɴᴀᴍᴇ')}.")
        return
    install_python_package(package_name, message.chat.id, user_id)


@bot.message_handler(func=lambda m: m.text and m.text == f"📋 {sc('ᴍʏ ᴘᴀᴄᴋᴀɢᴇꜱ')}")
@check_user_not_banned
def my_packages_handler(message):
    bot.send_chat_action(message.chat.id, "typing")
    list_installed_packages(message.chat.id)


# Process management functions
def start_file_process(file_id, chat_id):
    def _runner():
        anim_msg = None
        try:
            bot.send_chat_action(chat_id, "typing")
            anim_msg = bot.send_message(chat_id, f"🪫 {sc('ꜱᴛᴀʀᴛɪɴɢ...')}")
        except Exception:
            pass

        def _update_anim(emoji, label):
            try:
                bot.send_chat_action(chat_id, "typing")
            except Exception:
                pass
            if anim_msg:
                try:
                    bot.edit_message_text(f"{emoji} {sc(label)}", chat_id, anim_msg.message_id)
                except Exception:
                    pass

        should_stop, reason = should_stop_due_to_load()
        if should_stop:
            bot.send_message(chat_id, f"⚠️ {reason}")
            return

        file_record = get_file_record(file_id)
        if not file_record:
            bot.send_message(chat_id, f"❌ {sc('ꜰɪʟᴇ ɴᴏᴛ ꜰᴏᴜɴᴅ')}")
            return

        file_path = file_record["path"]
        original_name = file_record["orig_name"]

        _update_anim("🔋", "ᴘʀᴇᴘᴀʀɪɴɢ ꜰɪʟᴇ...")

        if os.path.isdir(file_path):
            main_file = find_main_file(file_path)
            if not main_file:
                bot.send_message(chat_id, f"❌ {sc('ɴᴏ ᴍᴀɪɴ ꜰɪʟᴇ ꜰᴏᴜɴᴅ')}")
                return
            target_file = main_file
            working_dir = os.path.dirname(main_file)
        else:
            if not os.path.exists(file_path):
                bot.send_message(chat_id, f"❌ {sc('ꜰɪʟᴇ ɴᴏᴛ ꜰᴏᴜɴᴅ')}")
                return
            target_file = file_path
            working_dir = os.path.dirname(file_path)

        ext = os.path.splitext(target_file)[1].lower()
        if ext == ".py":
            req_path = os.path.join(working_dir, "requirements.txt")
            if os.path.exists(req_path):
                _update_anim("🪫", "ɪɴꜱᴛᴀʟʟɪɴɢ ʀᴇǫᴜɪʀᴇᴍᴇɴᴛꜱ...")
                _, r_msg = install_requirements_from_file(req_path)
                bot.send_message(chat_id, f"📦 {r_msg}")
            imports = extract_imports(target_file)
            if imports:
                _update_anim("🔋", "ᴄʜᴇᴄᴋɪɴɢ ɪᴍᴘᴏʀᴛꜱ...")
                _, i_msg = install_missing_imports(imports)
                bot.send_message(chat_id, f"🔍 {i_msg}")
            ensure_event_loop_bootstrap(working_dir)
            cmd = [sys.executable, target_file]
        elif ext == ".js":
            cmd = ["node", target_file]
        else:
            bot.send_message(chat_id, f"❌ {sc('ᴜɴꜱᴜᴘᴘᴏʀᴛᴇᴅ ᴛʏᴘᴇ')}: {ext}")
            return

        _update_anim("⚡", "ᴀꜱꜱɪɢɴɪɴɢ ꜰʀᴇᴇ ᴘᴏʀᴛ...")
        free_port = find_free_port("127.0.0.1")
        child_env = os.environ.copy()
        child_env["PORT"] = str(free_port)
        child_env["CHILD_PORT"] = str(free_port)
        existing_py_path = child_env.get("PYTHONPATH", "")
        py_paths = [p for p in [working_dir, existing_py_path] if p]
        child_env["PYTHONPATH"] = os.pathsep.join(py_paths)

        log_filename = f"file_{file_id}_{int(time.time())}.log"
        log_path = os.path.join(LOGS_DIR, log_filename)

        try:
            with open(log_path, 'w') as log_file:
                process = subprocess.Popen(
                    cmd,
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                    cwd=working_dir,
                    env=child_env,
                    text=True
                )

            run_id = record_run_start(file_id, process.pid, log_path)
            update_file_status(file_id, process.pid, "Running")

            with proc_lock:
                processes[file_id] = {
                    'process': process,
                    'run_id': run_id,
                    'log_path': log_path,
                    'port': free_port,
                    'started_at': datetime.utcnow().isoformat()
                }

            bot.send_chat_action(chat_id, "typing")
            bot.send_message(
                chat_id,
                f"⚡✅ <b>{html_lib.escape(original_name)}</b> {sc('ꜱᴛᴀʀᴛᴇᴅ')}!\n"
                f"📝 {sc('ᴘɪᴅ')}: <code>{process.pid}</code>\n"
                f"🔌 {sc('ᴘᴏʀᴛ')}: <code>{free_port}</code>\n"
                f"📁 {sc('ʟᴏɢꜱ')}: <code>{log_filename}</code>"
            )

            def monitor_process():
                try:
                    exit_code = process.wait()
                except Exception:
                    exit_code = -1
                finally:
                    update_file_status(file_id, None, "Stopped")
                    record_run_finish(run_id, exit_code)
                    with proc_lock:
                        processes.pop(file_id, None)
                    if exit_code != 0:
                        try:
                            bot.send_message(chat_id, f"⚠️ <b>{html_lib.escape(original_name)}</b> {sc('ꜱᴛᴏᴘᴘᴇᴅ')} ({exit_code})")
                        except Exception:
                            pass

            threading.Thread(target=monitor_process, daemon=True).start()
        except Exception as e:
            bot.send_message(chat_id, f"❌ {sc('ꜰᴀɪʟᴇᴅ ᴛᴏ ꜱᴛᴀʀᴛ')}: {html_lib.escape(str(e))}")

    threading.Thread(target=_runner, daemon=True).start()


def stop_file_process(file_id):
    stopped = False
    with proc_lock:
        if file_id in processes:
            process_info = processes[file_id]
            process = process_info['process']
            try:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    stopped = True
            except Exception as e:
                logger.error(f"Error stopping process {file_id}: {e}")
            processes.pop(file_id, None)
    update_file_status(file_id, None, "Stopped")
    return stopped


def get_file_logs(file_id, lines=50):
    try:
        with proc_lock:
            if file_id in processes and os.path.exists(processes[file_id]['log_path']):
                with open(processes[file_id]['log_path'], 'r') as f:
                    return ''.join(f.readlines()[-lines:]) or sc("ɴᴏ ʟᴏɢꜱ ʏᴇᴛ")
        cur = conn.cursor()
        cur.execute("SELECT log_path FROM runs WHERE file_id=? ORDER BY started_at DESC LIMIT 1", (file_id,))
        row = cur.fetchone()
        if row and row[0] and os.path.exists(row[0]):
            with open(row[0], 'r') as f:
                return ''.join(f.readlines()[-lines:]) or sc("ɴᴏ ʟᴏɢꜱ ꜰᴏᴜɴᴅ")
        return sc("ɴᴏ ʟᴏɢ ꜰɪʟᴇ ꜰᴏᴜɴᴅ")
    except Exception as e:
        return str(e)


# Callback handlers
@bot.callback_query_handler(func=lambda call: call.data and not call.data.startswith("admin_"))
def callback_handler(call):
    data = call.data
    chat_id = call.message.chat.id
    user_id = call.from_user.id

    try:
        bot.send_chat_action(chat_id, "typing")
    except Exception:
        pass

    if data == "verify_join":
        joined = check_force_join(user_id, force_refresh=True)
        if joined:
            bot.answer_callback_query(call.id, sc("ᴠᴇʀɪꜰɪᴇᴅ!"))
            try:
                bot.delete_message(chat_id, call.message.message_id)
            except Exception:
                pass
            ensure_user(call.from_user)
            bot.send_message(chat_id, f"✅ <b>{sc('ᴠᴇʀɪꜰɪᴇᴅ')}!</b>", reply_markup=main_menu_kb(is_admin(user_id)))
        else:
            bot.answer_callback_query(call.id, sc("ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟ & ɢʀᴏᴜᴘ ꜰɪʀꜱᴛ"), show_alert=True)
        return

    if not is_admin(user_id):
        if BOT_LOCKED:
            bot.answer_callback_query(call.id, sc("ʙᴏᴛ ʟᴏᴄᴋᴇᴅ"), show_alert=True)
            return
        if is_user_banned(user_id):
            bot.answer_callback_query(call.id, sc("ʏᴏᴜ ᴀʀᴇ ʙᴀɴɴᴇᴅ"), show_alert=True)
            return
        if not check_force_join(user_id):
            bot.answer_callback_query(call.id, sc("ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟ & ɢʀᴏᴜᴘ ꜰɪʀꜱᴛ"), show_alert=True)
            send_force_join(chat_id)
            return

    if data.startswith("buy_slot_coins:"):
        slots = int(data.split(":")[1])
        cost = slots * COINS_PER_EXTRA_SLOT
        with db_lock:
            cur = conn.cursor()
            cur.execute("SELECT coins, file_limit FROM users WHERE user_id=?", (user_id,))
            row = cur.fetchone()
            coins = int(row["coins"] or 0) if row else 0
            if coins < cost:
                bot.answer_callback_query(call.id, sc("ɴᴏᴛ ᴇɴᴏᴜɢʜ ᴄᴏɪɴꜱ"), show_alert=True)
                return
            new_coins = coins - cost
            new_limit = int(row["file_limit"] or DEFAULT_FILE_LIMIT) + slots
            cur.execute("UPDATE users SET coins=?, file_limit=? WHERE user_id=?", (new_coins, new_limit, user_id))
            conn.commit()
        bot.answer_callback_query(call.id, sc("ʙᴏᴜɢʜᴛ +1 ꜱʟᴏᴛ"), show_alert=True)
        bot.send_message(chat_id, f"✅ <b>{sc('ɴᴇᴡ ꜰɪʟᴇ ʟɪᴍɪᴛ')}</b>: <code>{new_limit}</code> | 🪙 <code>{new_coins}</code>")
        return

    if data == "back_to_main":
        try:
            bot.delete_message(chat_id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(chat_id, f"🏠 {sc('ᴍᴀɪɴ ᴍᴇɴᴜ')}", reply_markup=main_menu_kb(is_admin(user_id)))
        return

    if data == "back_to_files":
        try:
            bot.delete_message(chat_id, call.message.message_id)
        except Exception:
            pass
        send_files_list(chat_id, user_id)
        return

    try:
        if data.startswith("manage:"):
            file_id = int(data.split(":")[1])
            show_file_management(chat_id, file_id, user_id, call.message.message_id)
        elif data.startswith("edit:"):
            file_id = int(data.split(":")[1])
            file_record = get_file_record(file_id)
            if not file_record or file_record["user_id"] != user_id:
                bot.answer_callback_query(call.id, sc("ᴀᴄᴄᴇꜱꜱ ᴅᴇɴɪᴇᴅ"))
                return
            bot.answer_callback_query(call.id, sc("ꜱᴇɴᴅ ɴᴇᴡ ɴᴀᴍᴇ"))
            msg = bot.send_message(chat_id, f"📝 {sc('ꜱᴇɴᴅ ɴᴇᴡ ɴᴀᴍᴇ')} (/cancel):")
            bot.register_next_step_handler(msg, process_file_rename, file_id, user_id, call.message.message_id)
        elif data.startswith("start:"):
            file_id = int(data.split(":")[1])
            bot.answer_callback_query(call.id, sc("🪫 ꜱᴛᴀʀᴛɪɴɢ..."))
            start_file_process(file_id, chat_id)
            show_file_management(chat_id, file_id, user_id, call.message.message_id)
        elif data.startswith("stop:"):
            file_id = int(data.split(":")[1])
            bot.answer_callback_query(call.id, sc("🪫 ꜱᴛᴏᴘᴘɪɴɢ..."))
            stop_file_process(file_id)
            show_file_management(chat_id, file_id, user_id, call.message.message_id)
        elif data.startswith("restart:"):
            file_id = int(data.split(":")[1])
            bot.answer_callback_query(call.id, sc("🔋 ʀᴇꜱᴛᴀʀᴛɪɴɢ..."))
            stop_file_process(file_id)
            start_file_process(file_id, chat_id)
            show_file_management(chat_id, file_id, user_id, call.message.message_id)
        elif data.startswith("delete:"):
            file_id = int(data.split(":")[1])
            bot.answer_callback_query(call.id, sc("🪫 ᴅᴇʟᴇᴛɪɴɢ..."))
            file_record = get_file_record(file_id)
            if file_record and file_record["user_id"] == user_id:
                stop_file_process(file_id)
                file_path = file_record["path"]
                if os.path.isdir(file_path):
                    shutil.rmtree(file_path, ignore_errors=True)
                elif os.path.exists(file_path):
                    os.remove(file_path)
                remove_file_record(file_id)
            send_files_list(chat_id, user_id)
        elif data.startswith("logs:"):
            file_id = int(data.split(":")[1])
            bot.answer_callback_query(call.id, sc("🔋 ʟᴏɢꜱ..."))
            logs = get_file_logs(file_id)[-4000:]
            bot.send_message(chat_id, f"📄 <b>{sc('ʟᴏɢꜱ')}</b>\n\n<pre>{html_lib.escape(sc(logs))}</pre>")
    except Exception as e:
        bot.answer_callback_query(call.id, sc("ᴇʀʀᴏʀ"))
        logger.error(f"Callback error: {e}")


def process_file_rename(message, file_id, user_id, original_msg_id=None):
    bot.send_chat_action(message.chat.id, "typing")
    if message.text and message.text.lower() == '/cancel':
        bot.reply_to(message, f"❌ {sc('ᴄᴀɴᴄᴇʟʟᴇᴅ')}.")
        return
    new_name = (message.text or "").strip()
    if not new_name:
        bot.reply_to(message, f"❌ {sc('ɪɴᴠᴀʟɪᴅ ɴᴀᴍᴇ')}.")
        return
    file_record = get_file_record(file_id)
    if not file_record or file_record["user_id"] != user_id:
        bot.reply_to(message, f"❌ {sc('ᴀᴄᴄᴇꜱꜱ ᴅᴇɴɪᴇᴅ')}.")
        return
    with db_lock:
        cur = conn.cursor()
        cur.execute("UPDATE files SET orig_name=? WHERE id=? AND user_id=?", (new_name, file_id, user_id))
        conn.commit()
    rename_file_actual(file_record, new_name)
    bot.reply_to(message, f"✅ {sc('ʀᴇɴᴀᴍᴇᴅ')}: <code>{html_lib.escape(new_name)}</code>")
    if original_msg_id:
        try:
            show_file_management(message.chat.id, file_id, user_id, original_msg_id)
        except Exception:
            pass


def show_file_management(chat_id, file_id, user_id, message_id=None):
    file_record = get_file_record(file_id)
    if not file_record or file_record["user_id"] != user_id:
        bot.send_message(chat_id, f"❌ {sc('ꜰɪʟᴇ ɴᴏᴛ ꜰᴏᴜɴᴅ')}")
        return
    with proc_lock:
        is_running = file_id in processes
    status_text = f"🟢 {sc('ʀᴜɴɴɪɴɢ')}" if is_running else f"🔴 {sc('ꜱᴛᴏᴘᴘᴇᴅ')}"
    text = f"""
⚙️ <b>{sc('ꜰɪʟᴇ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ')}</b>

📁 {sc('ꜰɪʟᴇ')}: {html_lib.escape(file_record['orig_name'])}
📊 {sc('ᴛʏᴘᴇ')}: {sc(file_record['file_type'])}
📈 {sc('ꜱᴛᴀᴛᴜꜱ')}: {status_text}
⏰ {sc('ᴜᴘʟᴏᴀᴅᴇᴅ')}: {file_record['uploaded_at'][:16]}
    """
    kb = file_actions_kb(file_id, is_running)
    if message_id:
        try:
            bot.edit_message_text(text, chat_id, message_id, reply_markup=kb)
            return
        except Exception:
            pass
    bot.send_message(chat_id, text, reply_markup=kb)


def start_bot():
    get_bot_username()
    logger.info("Starting Telegram bot...")
    while True:
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=50)
        except Exception as e:
            logger.error(f"Bot polling error: {e}")
            time.sleep(5)


if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    start_bot()
