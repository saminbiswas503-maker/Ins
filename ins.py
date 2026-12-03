import asyncio
import sqlite3
import logging
import time
import json
import os
import shutil
import hashlib
from datetime import datetime, timedelta
from typing import Optional, List, Tuple, Dict, Any

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F, BaseMiddleware
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, Message, BufferedInputFile
)

# ==============================================================================
# 1. BOT CONFIGURATION & CONSTANTS
# ==============================================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "9157850241:AAG-yWaiVeEabAAHp05E90udRKfBRO-d8sk")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "@pgpanelstore_bot")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8865667140"))
ADMIN_CONTACT = os.environ.get("ADMIN_CONTACT", "@pgsamin")

DB_FILE = "Cuibcc.db"
BACKUP_DIR = "backups"

# --- SGVIP Payment Gateway ---
SGVIP_API_TOKEN = os.environ.get("SGVIP_API_TOKEN", "43b7e8fef57cd363f95bc9a782dc2dcb")
SGVIP_CREATE_ORDER_URL = "https://sgvip.site/api/create-order"
SGVIP_CHECK_STATUS_URL = "https://sgvip.site/api/check-order-status"
SGVIP_ORDER_TIMEOUT_MINUTES = 5
SGVIP_REDIRECT_URL = f"http://t.me/pgpanelstore_bot"

# --- Reseller API (2-Tier Stock Fulfillment: Live Fallback) ---
RESELLER_API_URL = "https://bantibhaiya.to/api/reseller_v1.php"
RESELLER_API_KEY = os.environ.get("RESELLER_API_KEY", "YOUR_RESELLER_API_KEY")
RESELLER_MASTER_KEY = os.environ.get("RESELLER_MASTER_KEY", "a7f3e8b2c9d1f4a6b8c2d5e9f1a3b6c8")
RESELLER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
RESELLER_API_TIMEOUT = 25

DEFAULT_USDT_TO_INR = float(os.environ.get("USDT_TO_INR", "97.0"))
VIP_DISCOUNT_PERCENTAGE = 10.0
VIP_PRICE_INR = 100

WELCOME_STICKER_ID = "CAACAgIAAxkBAAEU-WZmH_..."

FIXED_CATEGORIES = [
    "ANDROID NON ROOT PANEL",
    "ANDROID ROOT PANEL",
    "PC PANEL"
]

DEFAULT_EMOJIS = {
    'product_store': '5312361253610475399',
    'profile': '5258011929993026890',
    'add_balance': '5985630530111020079',
    'history': '6032594876506312598',
    'support': '5967280668885913944',
    'store_title': '5994502837327892086',
    'back': '5877536313623711363',
    'upi': '5807750375033278838',
    'reseller': '5886505193180239900',
    'tutorial': '6005986106703613755',
    'telegram': '5875465628285931233',
    'whatsapp': '5954224165874569584',
    'welcome': '5994502837327892086',
    'vip': '5206607081334906820',
    'language': '5312361253610475399',
    'category_android_non_root': '6161172706856282588',
    'category_android_root': '6161449831031118974',
    'category_pc': '5350554349074391003',
    'grid_id': '5474625972751837256',
    'name': '5215399540814781035',
    'account_level': '6129584162992034014',
    'regular_user': '5904630315946611415',
    'wallet': '6210859306602995217',
    'current_balance': '5316711376876485361',
    'global_stats': '6161437856662298090',
    'total_orders': '6160968017304888311',
    'total_spent': '5197503331215361533',
    'joined_grid': '5433614043006903194',
    'info_icon': '6037421444789440735',
    'check_icon': '6161241250239356403',
    'checkbox_icon': '6161437856662298090',
    'shield_icon': '6086672466132865380',
    'money_icon': '5890848474563352982',
    'redeem_icon': '5377624166436445368',
    'wallet_left': '6210859306602995217',
    'wallet_right': '5305699699204837855',
    'point_down': '6161302621027049305',
}

# ==============================================================================
# 1B. MULTI-LANGUAGE DICTIONARY
# ==============================================================================
SUPPORTED_LANGUAGES: Dict[str, str] = {
    "en": "🇺🇸 English",
    "bn": "🇧🇩 বাংলা",
    "hi": "🇮🇳 हिन्दी",
    "es": "🇪🇸 Español",
    "ar": "🇸🇦 العربية",
    "pt": "🇧🇷 Português",
    "ru": "🇷🇺 Русский",
    "fr": "🇫🇷 Français",
}

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "en": {
        "btn_shop": "Product Store",
        "btn_profile": "My Profile",
        "btn_add_balance": "Add Balance",
        "btn_tutorials": "Tutorials",
        "btn_support": "Support",
        "btn_reseller": "Reseller Panel",
        "btn_vip": "VIP Club",
        "btn_language": "Language",
        "btn_back": "BACK",
        "btn_upi_pay": "UPI PAY (INR)",
        "btn_usd_pay": "USD PAY (Global)",
        "btn_custom_usd": "Custom USD",
        "btn_custom_inr": "Custom Amount",
        "btn_pay_now": "Pay Now",
        "btn_verify_payment": "Verify Payment",
        "btn_cancel_txn": "Cancel Transaction",
        "btn_redeem": "Redeem Promo Code",
        "btn_watch_video": "Watch Video Tutorial",
        "btn_contact_tg": "Contact on Telegram",
        "btn_contact_wa": "Contact on WhatsApp",
        "btn_open_ticket": "Open Ticket",
        "btn_my_tickets": "My Tickets",
        "start_menu": (
            "{store_title}<b>PG PANEL STORE</b>{store_title}\n\n"
            "{product_store} <b>Product Store</b> : Instant keys & delivery\n"
            "{profile} <b>My Profile</b> : Account & balance info\n"
            "{add_balance} <b>Add Balance</b> : UPI & Global USD deposit\n"
            "{tutorial} <b>Tutorials</b> : How to use the bot\n"
            "{support} <b>Support</b> : Get help from admin\n"
            "{language} <b>Language</b> : Change app language"
        ),
        "add_balance_menu": (
            "{add_balance} <b>ADD BALANCE</b> {info_icon}\n\n"
            "{info_icon} Select your preferred payment method. {check_icon}\n\n"
            "┣ {upi} UPI — Fast Indian payments {checkbox_icon}\n"
            "┗ {money_icon} USD — International / All countries {checkbox_icon}\n\n"
            "{shield_icon} Payments are verified before credit. {check_icon}"
        ),
        "usd_menu_title": "<b>USD BALANCE (ALL COUNTRIES)</b>",
        "usd_menu_select": "Select USD amount to submit for verification:",
        "usd_rate_line": "<b>Exchange Rate:</b> 1 USD = ₹{rate:.2f}",
        "usd_added_title": "<b>USD BALANCE APPROVED & ADDED!</b>",
        "select_language_title": "<b>SELECT YOUR LANGUAGE</b>",
        "language_changed": "Language updated!",
    },
    "bn": {
        "btn_shop": "প্রোডাক্ট স্টোর",
        "btn_profile": "আমার প্রোফাইল",
        "btn_add_balance": "ব্যালেন্স যোগ করুন",
        "btn_tutorials": "টিউটোরিয়াল",
        "btn_support": "সাপোর্ট",
        "btn_reseller": "রিসেলার প্যানেল",
        "btn_vip": "ভিআইপি ক্লাব",
        "btn_language": "ভাষা পরিবর্তন",
        "btn_back": "পেছনে যান",
        "btn_upi_pay": "ইউপিআই পে (INR)",
        "btn_usd_pay": "ইউএসডি পে (সব দেশ)",
        "btn_custom_usd": "কাস্টম USD",
        "btn_custom_inr": "কাস্টম টাকা",
        "btn_pay_now": "এখনই পে করুন",
        "btn_verify_payment": "পেমেন্ট যাচাই করুন",
        "btn_cancel_txn": "লেনদেন বাতিল করুন",
        "btn_redeem": "প্রোমো কোড ব্যবহার",
        "btn_watch_video": "ভিডিও টিউটোরিয়াল দেখুন",
        "btn_contact_tg": "টেলিগ্রামে যোগাযোগ",
        "btn_contact_wa": "হোয়াটসঅ্যাপে যোগাযোগ",
        "btn_open_ticket": "টিকেট খুলুন",
        "btn_my_tickets": "আমার টিকেটসমূহ",
        "start_menu": (
            "{store_title}<b>PG PANEL STORE</b>{store_title}\n\n"
            "{product_store} <b>প্রোডাক্ট স্টোর</b> : দ্রুত কী ও ডেলিভারি\n"
            "{profile} <b>আমার প্রোফাইল</b> : অ্যাকাউন্ট ও ব্যালেন্স তথ্য\n"
            "{add_balance} <b>ব্যালেন্স যোগ করুন</b> : UPI ও সব দেশের USD ডিপোজিট\n"
            "{tutorial} <b>টিউটোরিয়াল</b> : বট ব্যবহারের গাইড\n"
            "{support} <b>সাপোর্ট</b> : অ্যাডমিনের সাহায্য নিন\n"
            "{language} <b>ভাষা পরিবর্তন</b> : আপনার দেশের ভাষা বেছে নিন"
        ),
        "add_balance_menu": (
            "{add_balance} <b>ব্যালেন্স যোগ করুন</b> {info_icon}\n\n"
            "{info_icon} আপনার পছন্দের পেমেন্ট মাধ্যম বেছে নিন। {check_icon}\n\n"
            "┣ {upi} UPI — দ্রুত ভারতীয় পেমেন্ট {checkbox_icon}\n"
            "┗ {money_icon} USD — আন্তর্জাতিক / সব দেশের ইউজার {checkbox_icon}\n\n"
            "{shield_icon} অ্যাডমিন পেমেন্ট যাচাই করার পর ব্যালেন্স যোগ হয়। {check_icon}"
        ),
        "usd_menu_title": "<b>USD ব্যালেন্স (সব দেশ)</b>",
        "usd_menu_select": "পেমেন্ট ভেরিফিকেশনের জন্য USD পরিমাণ নির্বাচন করুন:",
        "usd_rate_line": "<b>এক্সচেঞ্জ রেট:</b> 1 USD = ₹{rate:.2f}",
        "usd_added_title": "<b>USD ব্যালেন্স অ্যাপ্রুভ ও যোগ হয়েছে!</b>",
        "select_language_title": "<b>আপনার ভাষা নির্বাচন করুন</b>",
        "language_changed": "ভাষা পরিবর্তন হয়েছে!",
    },
}
for _lang_code, _base_pack in list(TRANSLATIONS.items()):
    for _k in TRANSLATIONS["en"]:
        if _k not in _base_pack:
            _base_pack[_k] = TRANSLATIONS["en"][_k]

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_activity.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

_CB_MAP: Dict[str, str] = {}


def make_cb(prefix: str, value: str) -> str:
    candidate = f"{prefix}{value}"
    if len(candidate.encode("utf-8")) <= 64:
        return candidate
    digest = hashlib.md5(value.encode("utf-8")).hexdigest()[:12]
    token = f"{prefix}h_{digest}"
    _CB_MAP[token] = value
    return token


def resolve_cb(data: str, prefix: str) -> str:
    if data in _CB_MAP:
        return _CB_MAP[data]
    return data.split(prefix, 1)[1] if data.startswith(prefix) else data


def btn(
    text: str,
    callback_data: Optional[str] = None,
    url: Optional[str] = None,
    icon_custom_emoji_id: Optional[str] = None
) -> InlineKeyboardButton:
    kwargs: Dict[str, Any] = {"text": text}
    if callback_data is not None:
        if len(callback_data.encode("utf-8")) > 64:
            digest = hashlib.md5(callback_data.encode("utf-8")).hexdigest()[:16]
            short_cb = f"cb_{digest}"
            _CB_MAP[short_cb] = callback_data
            callback_data = short_cb
        kwargs["callback_data"] = callback_data
    if url is not None:
        kwargs["url"] = url
    if icon_custom_emoji_id and str(icon_custom_emoji_id).isdigit():
        kwargs["icon_custom_emoji_id"] = str(icon_custom_emoji_id)
    try:
        return InlineKeyboardButton(**kwargs)
    except TypeError:
        kwargs.pop("icon_custom_emoji_id", None)
        return InlineKeyboardButton(**kwargs)


def fmt_curr(amount: float) -> str:
    return f"₹{amount:,.2f}"


def fmt_usd(amount: float) -> str:
    return f"${amount:,.2f}"


def safe_float(val, default=0.0):
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def safe_int(val, default=0):
    if val is None or val == "":
        return default
    try:
        return int(val)
    except (ValueError, TypeError):
        return default


# ==============================================================================
# 2. DATABASE, LANGUAGE, USD RATE & EMOJI FUNCTIONS
# ==============================================================================
def db_query(query: str, params: tuple = (), fetchone: bool = False, fetchall: bool = False, commit: bool = True) -> Any:
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    try:
        c.execute(query, params)
        if fetchone:
            res = c.fetchone()
        elif fetchall:
            res = c.fetchall()
        else:
            res = None
        if commit:
            conn.commit()
        return res
    except Exception as e:
        logger.error(f"DB Error: {e} | Query: {query} | Params: {params}")
        if commit:
            conn.rollback()
        return None
    finally:
        conn.close()


def get_setting(key: str, default: str = "") -> str:
    val = db_query("SELECT value FROM settings WHERE key=?", (key,), fetchone=True)
    return val[0] if val and val[0] else default


def set_setting(key: str, value: str) -> None:
    db_query("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))


def get_usd_rate() -> float:
    rate = safe_float(get_setting("usd_rate", str(DEFAULT_USDT_TO_INR)), DEFAULT_USDT_TO_INR)
    return rate if rate > 0 else DEFAULT_USDT_TO_INR


def get_binance_id() -> str:
    val = get_setting("binance_id", "") or get_setting("binance_address", "")
    return val.strip() if val else "Not set yet — contact @pgsamin"


def log_activity(user_id: int, action: str, details: str = "") -> None:
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db_query(
            "INSERT INTO activity_logs (user_id, action, details, timestamp) VALUES (?, ?, ?, ?)",
            (user_id, action, details, timestamp)
        )
    except Exception as e:
        logger.error(f"Failed to log activity: {e}")


def get_user_lang(user_id: Optional[int]) -> str:
    if not user_id:
        return "en"
    row = db_query("SELECT language FROM users WHERE user_id=?", (user_id,), fetchone=True)
    lang = row[0] if row and row[0] else "en"
    return lang if lang in TRANSLATIONS else "en"


def set_user_lang(user_id: int, lang_code: str) -> str:
    code = lang_code if lang_code in TRANSLATIONS else "en"
    db_query("UPDATE users SET language=? WHERE user_id=?", (code, user_id))
    return code


def tr(key: str, lang: str = "en", **kwargs) -> str:
    lang_pack = TRANSLATIONS.get(lang, TRANSLATIONS["en"])
    template = lang_pack.get(key) or TRANSLATIONS["en"].get(key, key)
    if kwargs:
        try:
            return template.format(**kwargs)
        except KeyError:
            return template
    return template


def get_emoji_icon(slot: str, default_id: Optional[str] = None) -> str:
    stored = get_setting(f"emoji_{slot}", "")
    return stored if stored and stored.isdigit() else (default_id or DEFAULT_EMOJIS.get(slot, ""))


def get_emoji(slot: str, default_id: Optional[str] = None) -> str:
    emoji_id = get_emoji_icon(slot, default_id)
    if emoji_id:
        return f'<tg-emoji emoji-id="{emoji_id}">✨</tg-emoji>'
    return "✨"


def sync_product_stock(prod_id: int) -> int:
    row = db_query(
        "SELECT COUNT(*) FROM product_keys WHERE product_id=? AND is_used=0",
        (prod_id,), fetchone=True
    )
    unused_count = int(row[0]) if row else 0
    db_query("UPDATE products SET stock=? WHERE id=?", (unused_count, prod_id))
    return unused_count


def save_all_data_snapshot() -> Tuple[str, str, Dict[str, int]]:
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    db_backup_path = os.path.join(BACKUP_DIR, f"backup_{stamp}.db")
    json_backup_path = os.path.join(BACKUP_DIR, f"all_data_{stamp}.json")
    shutil.copy2(DB_FILE, db_backup_path)

    tables = [
        "users", "products", "product_keys", "orders",
        "tickets", "settings", "coupons", "redeemed",
        "transactions", "crypto_txns", "pending_usd_deposits",
        "spin_rewards", "activity_logs"
    ]
    export_payload: Dict[str, Any] = {
        "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tables": {}
    }
    counts: Dict[str, int] = {}

    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    try:
        c = conn.cursor()
        for t in tables:
            try:
                rows = c.execute(f"SELECT * FROM {t}").fetchall()
                export_payload["tables"][t] = [dict(r) for r in rows]
                counts[t] = len(rows)
            except sqlite3.OperationalError:
                export_payload["tables"][t] = []
                counts[t] = 0
    finally:
        conn.close()

    with open(json_backup_path, "w", encoding="utf-8") as f:
        json.dump(export_payload, f, indent=2, ensure_ascii=False)

    return db_backup_path, json_backup_path, counts


def _merge_payload_into_db(conn: sqlite3.Connection, payload: Dict[str, Any]) -> Dict[str, int]:
    """Merges exported table data into current SQLite database without losing existing data."""
    c = conn.cursor()
    tables_data = payload.get("tables") if isinstance(payload, dict) and isinstance(payload.get("tables"), dict) else payload
    if not isinstance(tables_data, dict):
        raise ValueError("Invalid backup JSON format.")

    stats = {
        "users_added": 0,
        "users_merged": 0,
        "orders_imported": 0,
        "transactions_imported": 0,
        "products_imported": 0,
        "keys_imported": 0,
        "coupons_imported": 0,
        "settings_imported": 0,
    }

    # 1. Users (merge balances/stats safely, preserve VIP/reseller if already active)
    for u in tables_data.get("users", []) or []:
        if not isinstance(u, dict) or u.get("user_id") is None:
            continue
        uid = safe_int(u.get("user_id"))
        if uid <= 0:
            continue
        bal = safe_float(u.get("balance"), 0.0)
        spent = safe_float(u.get("spent"), 0.0)
        orders_cnt = safe_int(u.get("orders_count"), 0)
        saved = safe_float(u.get("total_saved"), 0.0)
        is_res = 1 if safe_int(u.get("is_reseller"), 0) else 0
        is_vip = 1 if safe_int(u.get("is_vip"), 0) else 0
        is_ban = 1 if safe_int(u.get("is_banned"), 0) else 0
        warns = safe_int(u.get("warnings"), 0)
        lang = str(u.get("language") or "en")

        existing = c.execute(
            "SELECT balance, spent, orders_count, total_saved, is_reseller, is_vip, phone, first_name, username FROM users WHERE user_id=?",
            (uid,)
        ).fetchone()

        if existing:
            new_bal = safe_float(existing[0], 0.0) + bal
            new_spent = safe_float(existing[1], 0.0) + spent
            new_orders = safe_int(existing[2], 0) + orders_cnt
            new_saved = safe_float(existing[3], 0.0) + saved
            new_res = 1 if (existing[4] or is_res) else 0
            new_vip = 1 if (existing[5] or is_vip) else 0
            phone = existing[6] or u.get("phone")
            fname = u.get("first_name") or existing[7] or "User"
            uname = u.get("username") or existing[8] or ""
            acc_type = "Reseller" if new_res else (u.get("account_type") or "Regular")

            c.execute(
                "UPDATE users SET phone=?, first_name=?, username=?, balance=?, account_type=?, "
                "orders_count=?, spent=?, is_reseller=?, reseller_since=COALESCE(reseller_since, ?), "
                "total_saved=?, is_banned=?, warnings=?, is_vip=?, vip_since=COALESCE(vip_since, ?), language=? "
                "WHERE user_id=?",
                (
                    phone, fname, uname, new_bal, acc_type, new_orders, new_spent,
                    new_res, u.get("reseller_since"), new_saved, is_ban, warns,
                    new_vip, u.get("vip_since"), lang, uid
                )
            )
            stats["users_merged"] += 1
        else:
            c.execute(
                "INSERT OR IGNORE INTO users (user_id, phone, first_name, username, balance, account_type, "
                "orders_count, spent, last_spin, joined_date, is_reseller, reseller_since, total_saved, "
                "is_banned, warnings, is_vip, vip_since, language) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    uid, u.get("phone"), u.get("first_name") or "User", u.get("username") or "",
                    bal, u.get("account_type") or ("Reseller" if is_res else "Regular"),
                    orders_cnt, spent, u.get("last_spin"),
                    u.get("joined_date") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    is_res, u.get("reseller_since"), saved, is_ban, warns,
                    is_vip, u.get("vip_since"), lang
                )
            )
            stats["users_added"] += 1

    # 2. Products & Product Keys
    old_to_new_prod_id: Dict[int, int] = {}
    for p in tables_data.get("products", []) or []:
        if not isinstance(p, dict) or not p.get("name"):
            continue
        old_pid = safe_int(p.get("id"), 0)
        cat = str(p.get("category") or "ANDROID NON ROOT PANEL")
        panel_name = str(p.get("panel_name") or "")
        name = str(p.get("name") or "")
        price_inr = safe_float(p.get("price_inr"), 0.0)
        reseller_price = safe_float(p.get("reseller_price"), 0.0)
        stock = safe_int(p.get("stock"), 0)
        apk_link = str(p.get("apk_link") or "")
        validity = str(p.get("validity") or "Lifetime")
        device_limit = str(p.get("device_limit") or "1 Device")
        is_active = 1 if safe_int(p.get("is_active"), 1) else 0
        product_pid = str(p.get("product_pid") or "")
        duration_string = str(p.get("duration_string") or "")
        key_type = str(p.get("key_type") or "V2")

        found = c.execute(
            "SELECT id FROM products WHERE category=? AND panel_name=? AND name=?",
            (cat, panel_name, name)
        ).fetchone()
        if found:
            target_pid = safe_int(found[0])
        else:
            c.execute(
                "INSERT INTO products (category, panel_name, name, price_inr, reseller_price, stock, "
                "apk_link, validity, device_limit, is_active, product_pid, duration_string, key_type) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    cat, panel_name, name, price_inr, reseller_price, stock,
                    apk_link, validity, device_limit, is_active, product_pid, duration_string, key_type
                )
            )
            target_pid = safe_int(c.lastrowid)
            stats["products_imported"] += 1
        if old_pid:
            old_to_new_prod_id[old_pid] = target_pid

    for k in tables_data.get("product_keys", []) or []:
        if not isinstance(k, dict) or not k.get("key_text"):
            continue
        raw_pid = safe_int(k.get("product_id"), 0)
        target_pid = old_to_new_prod_id.get(raw_pid, raw_pid)
        if not target_pid:
            continue
        key_text = str(k.get("key_text")).strip()
        is_used = 1 if safe_int(k.get("is_used"), 0) else 0
        exists = c.execute(
            "SELECT id FROM product_keys WHERE product_id=? AND key_text=?",
            (target_pid, key_text)
        ).fetchone()
        if not exists:
            c.execute(
                "INSERT INTO product_keys (product_id, key_text, is_used) VALUES (?, ?, ?)",
                (target_pid, key_text, is_used)
            )
            stats["keys_imported"] += 1

    for target_pid in set(old_to_new_prod_id.values()):
        unused_cnt = c.execute(
            "SELECT COUNT(*) FROM product_keys WHERE product_id=? AND is_used=0",
            (target_pid,)
        ).fetchone()[0]
        c.execute("UPDATE products SET stock=? WHERE id=?", (unused_cnt, target_pid))

    # 3. Orders (avoid exact duplicate order records)
    for o in tables_data.get("orders", []) or []:
        if not isinstance(o, dict) or o.get("user_id") is None:
            continue
        uid = safe_int(o.get("user_id"))
        pname = str(o.get("product_name") or "")
        paid = safe_float(o.get("price_paid"), 0.0)
        dkey = str(o.get("delivered_key") or "")
        pdate = str(o.get("purchase_date") or "")
        src = str(o.get("source") or "LOCAL")
        aoid = str(o.get("api_order_id") or "")

        dup = c.execute(
            "SELECT id FROM orders WHERE user_id=? AND product_name=? AND delivered_key=? AND purchase_date=?",
            (uid, pname, dkey, pdate)
        ).fetchone()
        if not dup:
            c.execute(
                "INSERT INTO orders (user_id, product_name, price_paid, delivered_key, purchase_date, source, api_order_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (uid, pname, paid, dkey, pdate, src, aoid)
            )
            stats["orders_imported"] += 1

    # 4. Transactions
    for t in tables_data.get("transactions", []) or []:
        if not isinstance(t, dict) or not t.get("order_id"):
            continue
        oid = str(t.get("order_id"))
        uid = safe_int(t.get("user_id"))
        amt = safe_float(t.get("amount_inr"), 0.0)
        st = str(t.get("status") or "paid")
        ts = safe_int(t.get("timestamp"), int(time.time()))
        qr = str(t.get("qr_url") or "")
        upi = str(t.get("upi_id") or "")
        exp = safe_int(t.get("expires_at"), ts)

        ex = c.execute("SELECT order_id FROM transactions WHERE order_id=?", (oid,)).fetchone()
        if not ex:
            c.execute(
                "INSERT INTO transactions (order_id, user_id, amount_inr, status, timestamp, qr_url, upi_id, expires_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (oid, uid, amt, st, ts, qr, upi, exp)
            )
            stats["transactions_imported"] += 1

    # 5. Coupons & Redeemed
    for cp in tables_data.get("coupons", []) or []:
        if isinstance(cp, dict) and cp.get("code"):
            c.execute(
                "INSERT OR IGNORE INTO coupons (code, amount, uses_left) VALUES (?, ?, ?)",
                (str(cp["code"]).upper(), safe_float(cp.get("amount"), 0.0), safe_int(cp.get("uses_left"), 0))
            )
            stats["coupons_imported"] += 1

    for rd in tables_data.get("redeemed", []) or []:
        if isinstance(rd, dict) and rd.get("user_id") and rd.get("code"):
            uid = safe_int(rd["user_id"])
            code = str(rd["code"]).upper()
            if not c.execute("SELECT 1 FROM redeemed WHERE user_id=? AND code=?", (uid, code)).fetchone():
                c.execute("INSERT INTO redeemed (user_id, code) VALUES (?, ?)", (uid, code))

    # 6. Settings (do not overwrite active bot_status unless missing)
    for st_row in tables_data.get("settings", []) or []:
        if isinstance(st_row, dict) and st_row.get("key") and st_row.get("value") is not None:
            k = str(st_row["key"])
            if k in ("migration_done",):
                continue
            c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, str(st_row["value"])))
            stats["settings_imported"] += 1

    return stats


def restore_from_uploaded_file(local_path: str, filename: str) -> Dict[str, Any]:
    """Detects JSON snapshot or SQLite .db file and merges/restores data safely."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    pre_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if os.path.exists(DB_FILE):
        shutil.copy2(DB_FILE, os.path.join(BACKUP_DIR, f"pre_restore_{pre_stamp}.db"))

    lower_name = (filename or "").lower()
    if lower_name.endswith(".json"):
        with open(local_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        conn = sqlite3.connect(DB_FILE)
        try:
            stats = _merge_payload_into_db(conn, payload)
            conn.commit()
            return {"mode": "JSON_MERGE", "stats": stats}
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # Check if SQLite DB file
    conn_src = sqlite3.connect(local_path)
    conn_src.row_factory = sqlite3.Row
    try:
        tables = [
            "users", "products", "product_keys", "orders",
            "tickets", "settings", "coupons", "redeemed",
            "transactions", "crypto_txns", "pending_usd_deposits"
        ]
        payload = {"tables": {}}
        for t in tables:
            try:
                rows = conn_src.execute(f"SELECT * FROM {t}").fetchall()
                payload["tables"][t] = [dict(r) for r in rows]
            except sqlite3.OperationalError:
                payload["tables"][t] = []
    finally:
        conn_src.close()

    conn_dst = sqlite3.connect(DB_FILE)
    try:
        stats = _merge_payload_into_db(conn_dst, payload)
        conn_dst.commit()
        return {"mode": "DB_MERGE", "stats": stats}
    except Exception:
        conn_dst.rollback()
        raise
    finally:
        conn_dst.close()


# ==============================================================================
# 3. STRING RESOURCES & EMOJI RENDERER
# ==============================================================================
UI_TEXTS = {
    "start_menu": TRANSLATIONS["en"]["start_menu"],
    "vip_menu": (
        "{vip} <b><u>VIP MEMBERSHIP CLUB</u></b> {vip}\n\n"
        "{check_icon} Unlock premium benefits and permanent discounts!\n\n"
        "<b>VIP Benefits:</b>\n"
        "• Flat 10% off on ALL products\n"
        "• Priority Support\n\n"
        "{money_icon} <b>VIP Price:</b> ₹100.00 (Lifetime)\n"
        "{profile} <b>Your Status:</b> {vip_status}"
    ),
    "add_balance_menu": TRANSLATIONS["en"]["add_balance_menu"],
}


def apply_emojis(template: str) -> str:
    emoji_map = {
        '{store_title}': get_emoji('store_title'),
        '{product_store}': get_emoji('product_store'),
        '{profile}': get_emoji('profile'),
        '{add_balance}': get_emoji('add_balance'),
        '{history}': get_emoji('history'),
        '{tutorial}': get_emoji('tutorial'),
        '{support}': get_emoji('support'),
        '{telegram}': get_emoji('telegram'),
        '{whatsapp}': get_emoji('whatsapp'),
        '{upi}': get_emoji('upi'),
        '{vip}': get_emoji('vip'),
        '{language}': get_emoji('language'),
        '{info_icon}': get_emoji('info_icon'),
        '{check_icon}': get_emoji('check_icon'),
        '{checkbox_icon}': get_emoji('checkbox_icon'),
        '{shield_icon}': get_emoji('shield_icon'),
        '{money_icon}': get_emoji('money_icon'),
        '{redeem_icon}': get_emoji('redeem_icon'),
        '{wallet_left}': get_emoji('wallet_left'),
        '{wallet_right}': get_emoji('wallet_right'),
        '{point_down}': get_emoji('point_down'),
    }
    for placeholder, emoji_tag in emoji_map.items():
        template = template.replace(placeholder, emoji_tag)
    return template


def get_ui_text(key: str, lang: str = "en", **kwargs) -> str:
    custom = db_query("SELECT value FROM settings WHERE key=?", (f"ui_{key}",), fetchone=True)
    if custom and custom[0]:
        template = custom[0]
    elif key in TRANSLATIONS.get(lang, {}):
        template = TRANSLATIONS[lang][key]
    else:
        template = UI_TEXTS.get(key, "")

    template = apply_emojis(template)
    if kwargs:
        try:
            return template.format(**kwargs)
        except KeyError as e:
            logger.warning(f"Missing formatting key for template {key}: {e}")
    return template


# ==============================================================================
# 4. DATABASE INITIALISATION & MIGRATION
# ==============================================================================
def init_db() -> None:
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("PRAGMA journal_mode=WAL;")

    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            phone TEXT,
            first_name TEXT,
            username TEXT,
            balance REAL DEFAULT 0.0,
            account_type TEXT DEFAULT 'Regular',
            orders_count INTEGER DEFAULT 0,
            spent REAL DEFAULT 0.0,
            last_spin TEXT,
            joined_date TEXT,
            is_reseller INTEGER DEFAULT 0,
            reseller_since TEXT,
            total_saved REAL DEFAULT 0.0,
            is_banned INTEGER DEFAULT 0,
            warnings INTEGER DEFAULT 0,
            is_vip INTEGER DEFAULT 0,
            vip_since TEXT,
            language TEXT DEFAULT 'en'
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            panel_name TEXT DEFAULT '',
            name TEXT,
            price_inr REAL,
            reseller_price REAL DEFAULT 0.0,
            stock INTEGER,
            apk_link TEXT,
            validity TEXT DEFAULT 'Lifetime',
            device_limit TEXT DEFAULT '1 Device',
            is_active INTEGER DEFAULT 1,
            product_pid TEXT DEFAULT '',
            duration_string TEXT DEFAULT '',
            key_type TEXT DEFAULT 'V2'
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS product_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER,
            key_text TEXT,
            is_used INTEGER DEFAULT 0
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            product_name TEXT,
            price_paid REAL,
            delivered_key TEXT,
            purchase_date TEXT,
            source TEXT DEFAULT 'LOCAL',
            api_order_id TEXT DEFAULT ''
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message TEXT,
            status TEXT DEFAULT 'Open',
            created_at TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS coupons (
            code TEXT PRIMARY KEY,
            amount REAL,
            uses_left INTEGER
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS redeemed (
            user_id INTEGER,
            code TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            order_id TEXT PRIMARY KEY,
            user_id INTEGER,
            amount_inr REAL,
            status TEXT,
            timestamp INTEGER,
            qr_url TEXT,
            upi_id TEXT,
            expires_at INTEGER
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS crypto_txns (
            txid TEXT PRIMARY KEY,
            user_id INTEGER,
            amount_usdt REAL,
            timestamp INTEGER
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS pending_usd_deposits (
            req_id TEXT PRIMARY KEY,
            user_id INTEGER,
            amount_usd REAL,
            inr_equiv REAL,
            usd_rate REAL,
            photo_file_id TEXT,
            transfer_id TEXT,
            status TEXT DEFAULT 'pending',
            created_at TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS spin_rewards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT,
            details TEXT,
            timestamp TEXT
        )
    ''')

    migrations = [
        "ALTER TABLE users ADD COLUMN is_vip INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN vip_since TEXT",
        "ALTER TABLE users ADD COLUMN language TEXT DEFAULT 'en'",
        "ALTER TABLE products ADD COLUMN is_active INTEGER DEFAULT 1",
        "ALTER TABLE tickets ADD COLUMN created_at TEXT",
        "ALTER TABLE users ADD COLUMN is_banned INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN warnings INTEGER DEFAULT 0",
        "ALTER TABLE products ADD COLUMN panel_name TEXT DEFAULT ''",
        "ALTER TABLE transactions ADD COLUMN qr_url TEXT",
        "ALTER TABLE transactions ADD COLUMN upi_id TEXT",
        "ALTER TABLE transactions ADD COLUMN expires_at INTEGER",
        "ALTER TABLE products ADD COLUMN product_pid TEXT DEFAULT ''",
        "ALTER TABLE products ADD COLUMN duration_string TEXT DEFAULT ''",
        "ALTER TABLE products ADD COLUMN key_type TEXT DEFAULT 'V2'",
        "ALTER TABLE orders ADD COLUMN source TEXT DEFAULT 'LOCAL'",
        "ALTER TABLE orders ADD COLUMN api_order_id TEXT DEFAULT ''"
    ]
    for mig in migrations:
        try:
            c.execute(mig)
        except sqlite3.OperationalError:
            pass

    default_settings = [
        ('reseller_system_status', 'ON'),
        ('bot_status', 'ON'),
        ('how_to_video', 'None'),
        ('sgvip_token', SGVIP_API_TOKEN),
        ('usd_rate', str(DEFAULT_USDT_TO_INR)),
        ('binance_id', ''),
        ('binance_api', ''),
        ('binance_secret', ''),
        ('binance_address', ''),
        ('vip_status', 'OFF'),
        ('reseller_setup_fee', '200.0'),
        ('reseller_min_balance', '500.0'),
        ('migration_done', '0'),
        ('support_telegram', 'https://t.me/YourSupport'),
        ('support_whatsapp', 'https://wa.me/YourNumber'),
        ('ui_vip_menu', UI_TEXTS['vip_menu']),
        ('reseller_api_url', RESELLER_API_URL),
        ('reseller_api_key', RESELLER_API_KEY),
        ('reseller_master_key', RESELLER_MASTER_KEY),
        ('reseller_user_agent', RESELLER_USER_AGENT),
        ('reseller_api_status', 'ON'),
    ]
    for slot, emoji_id in DEFAULT_EMOJIS.items():
        default_settings.append((f"emoji_{slot}", emoji_id))

    for key, val in default_settings:
        c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, val))

    conn.commit()
    conn.close()


def migrate_categories() -> None:
    done = get_setting("migration_done", "0")
    db_query("DELETE FROM settings WHERE key IN ('emoji_ludo_spin', 'emoji_download', 'ui_download_files', 'ui_lucky_dice_result', 'all_files_link', 'spin_status', 'daily_spin_limit', 'emoji_referral')")

    for slot, emoji_id in DEFAULT_EMOJIS.items():
        set_setting(f"emoji_{slot}", emoji_id)

    set_setting("ui_vip_menu", UI_TEXTS['vip_menu'])

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    products = c.execute("SELECT id, price_inr, reseller_price FROM products").fetchall()
    for prod in products:
        pid = prod[0]
        p_val = safe_float(prod[1], 0.0)
        r_val = safe_float(prod[2], 0.0)
        c.execute("UPDATE products SET price_inr=?, reseller_price=? WHERE id=?", (p_val, r_val, pid))
    conn.commit()
    conn.close()

    if done == "1":
        return

    mapping = {
        "android non root panel": "ANDROID NON ROOT PANEL",
        "android root panel": "ANDROID ROOT PANEL",
        "pc panel": "PC PANEL",
    }
    for old, new in mapping.items():
        db_query("UPDATE products SET category = ? WHERE LOWER(category) = ?", (new, old))

    db_query(
        "UPDATE products SET category = 'ANDROID NON ROOT PANEL' WHERE LOWER(category) NOT IN (?, ?, ?)",
        ("android non root panel", "android root panel", "pc panel")
    )
    set_setting("migration_done", "1")


# ==============================================================================
# 5. MIDDLEWARES & SECURITY
# ==============================================================================
class GlobalSecurityMiddleware(BaseMiddleware):
    def __init__(self):
        super().__init__()
        self.last_action_times: Dict[int, float] = {}

    async def __call__(self, handler, event, data):
        user_id = event.from_user.id
        now = time.time()
        if user_id in self.last_action_times and (now - self.last_action_times[user_id]) < 0.25:
            return
        self.last_action_times[user_id] = now

        if user_id != ADMIN_ID:
            user_info = db_query("SELECT is_banned FROM users WHERE user_id=?", (user_id,), fetchone=True)
            if user_info and user_info[0] == 1:
                msg = f"{get_emoji('shield_icon')} <b>ACCESS DENIED</b>\nYou have been banned from using this bot."
                if isinstance(event, Message):
                    await event.answer(msg)
                elif isinstance(event, CallbackQuery):
                    await event.answer("ACCESS DENIED", show_alert=True)
                return

            status_check = db_query("SELECT value FROM settings WHERE key='bot_status'", fetchone=True)
            status = status_check[0] if status_check else 'ON'
            if status == 'OFF':
                msg = f"{get_emoji('info_icon')} <b>Store Maintenance</b>\n\nThe store is currently offline for updates."
                if isinstance(event, Message):
                    await event.answer(msg)
                elif isinstance(event, CallbackQuery):
                    await event.answer("Bot is currently OFF for Maintenance.", show_alert=True)
                return

        return await handler(event, data)


dp.message.middleware(GlobalSecurityMiddleware())
dp.callback_query.middleware(GlobalSecurityMiddleware())


# ==============================================================================
# 6. FSM STATES
# ==============================================================================
class UserStates(StatesGroup):
    wait_for_ticket = State()
    wait_for_redeem = State()
    wait_for_crypto_txid = State()
    custom_amount_input = State()
    custom_usd_input = State()
    wait_for_usd_screenshot = State()
    wait_for_usd_transfer_id = State()
    wait_for_android_id = State()


class AdminStates(StatesGroup):
    add_prod_category = State()
    add_prod_panel_name = State()
    add_prod_name = State()
    add_prod_validity = State()
    add_prod_device_limit = State()
    add_prod_price = State()
    add_prod_reseller_price = State()
    add_prod_apk = State()
    add_prod_pid = State()
    add_prod_duration = State()
    add_prod_key_type = State()
    add_prod_keys = State()

    edit_prod_field = State()
    wait_for_new_value = State()
    wait_for_add_keys = State()
    wait_for_delete_key = State()

    broadcast_msg = State()
    add_coupon_code = State()
    add_coupon_amount = State()
    add_coupon_uses = State()

    wait_for_sgvip_token = State()
    wait_for_usd_rate = State()
    wait_for_binance_id = State()
    wait_for_binance_api = State()
    wait_for_binance_secret = State()
    wait_for_binance_address = State()

    ticket_reply_msg = State()
    reseller_manage_id = State()
    manage_target_user = State()
    wait_for_add_money = State()
    wait_for_minus_money = State()
    wait_for_warning = State()

    wait_for_howto_video = State()
    edit_ui_text = State()
    edit_reseller_price = State()
    wait_for_reseller_setup_fee = State()
    wait_for_reseller_min_balance = State()
    confirm_ban = State()

    wait_for_support_telegram = State()
    wait_for_support_whatsapp = State()
    wait_for_category_emoji = State()
    wait_for_panel_emoji_id = State()
    wait_for_emoji_slot = State()

    wait_for_reseller_url = State()
    wait_for_reseller_api_key = State()
    wait_for_reseller_master_key = State()
    wait_for_reseller_user_agent = State()

    wait_for_restore_file = State()


# ==============================================================================
# 7. KEYBOARDS & PREMIUM EMOJI HELPERS
# ==============================================================================
def get_category_emoji(category: str) -> str:
    custom = get_setting(f"cat_emoji_{category}", "")
    if custom and custom.isdigit():
        return custom
    slot_map = {
        "ANDROID NON ROOT PANEL": "category_android_non_root",
        "ANDROID ROOT PANEL": "category_android_root",
        "PC PANEL": "category_pc",
    }
    slot = slot_map.get(category)
    return get_emoji_icon(slot, DEFAULT_EMOJIS.get(slot, "")) if slot else ""


def get_panel_emoji(panel_name: str) -> str:
    stored = get_setting(f"panel_emoji_{panel_name}", "")
    if stored and stored.isdigit():
        return stored
    return get_emoji_icon("product_store")


def main_menu_kb(user_id: Optional[int] = None, lang: str = "en") -> InlineKeyboardMarkup:
    sys_status = get_setting("reseller_system_status", "ON")
    vip_system = get_setting("vip_status", "OFF")

    is_reseller = False
    if user_id:
        user_check = db_query("SELECT is_reseller FROM users WHERE user_id=?", (user_id,), fetchone=True)
        if user_check:
            is_reseller = bool(user_check[0])

    rows = [
        [btn(tr("btn_shop", lang), callback_data="menu_shop", icon_custom_emoji_id=get_emoji_icon("product_store"))],
        [
            btn(tr("btn_profile", lang), callback_data="menu_profile", icon_custom_emoji_id=get_emoji_icon("profile")),
            btn(tr("btn_add_balance", lang), callback_data="menu_add_balance", icon_custom_emoji_id=get_emoji_icon("add_balance")),
        ],
        [
            btn(tr("btn_tutorials", lang), callback_data="menu_how_to", icon_custom_emoji_id=get_emoji_icon("tutorial")),
            btn(tr("btn_support", lang), callback_data="menu_support", icon_custom_emoji_id=get_emoji_icon("support")),
        ],
        [btn(tr("btn_language", lang), callback_data="menu_language", icon_custom_emoji_id=get_emoji_icon("language"))]
    ]

    extras_row = []
    if sys_status == 'ON' or is_reseller:
        extras_row.append(btn(tr("btn_reseller", lang), callback_data="menu_reseller_dash", icon_custom_emoji_id=get_emoji_icon("reseller")))
    if vip_system == 'ON':
        extras_row.append(btn(tr("btn_vip", lang), callback_data="menu_vip_dash", icon_custom_emoji_id=get_emoji_icon("vip")))
    if extras_row:
        rows.append(extras_row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_kb(callback: str = "back_main", lang: str = "en") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[btn(tr("btn_back", lang), callback_data=callback, icon_custom_emoji_id=get_emoji_icon("back"))]]
    )


def language_kb(current_lang: str = "en") -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    items = list(SUPPORTED_LANGUAGES.items())
    for i in range(0, len(items), 2):
        row = []
        for code, label in items[i:i + 2]:
            active_mark = " ✓" if code == current_lang else ""
            row.append(btn(f"{label}{active_mark}", callback_data=f"set_lang_{code}", icon_custom_emoji_id=get_emoji_icon("language")))
        rows.append(row)
    rows.append([btn(tr("btn_back", current_lang), callback_data="back_main", icon_custom_emoji_id=get_emoji_icon("back"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_kb() -> InlineKeyboardMarkup:
    status_val = get_setting("bot_status", "ON")
    vip_val = get_setting("vip_status", "OFF")
    rate_val = get_usd_rate()
    bin_id = get_binance_id()
    bin_short = bin_id if len(bin_id) <= 14 else (bin_id[:12] + "..")

    rows = [
        [btn("Bot Statistics", callback_data="admin_view_stats", icon_custom_emoji_id=get_emoji_icon("global_stats"))],
        [btn("User Control Panel", callback_data="admin_user_control_start", icon_custom_emoji_id=get_emoji_icon("profile"))],
        [
            btn("Add Product", callback_data="admin_add_prod", icon_custom_emoji_id=get_emoji_icon("product_store")),
            btn("Manage Products", callback_data="admin_manage_prods", icon_custom_emoji_id=get_emoji_icon("history")),
        ],
        [
            btn("Bulk Add Keys", callback_data="admin_bulk_keys", icon_custom_emoji_id=get_emoji_icon("redeem_icon")),
            btn("Save All Data", callback_data="admin_save_all_data", icon_custom_emoji_id=get_emoji_icon("shield_icon")),
        ],
        [
            btn("Restore Data", callback_data="admin_restore_data", icon_custom_emoji_id=get_emoji_icon("check_icon")),
            btn(f"Edit USD Rate (₹{rate_val:.2f})", callback_data="admin_edit_usd_rate", icon_custom_emoji_id=get_emoji_icon("money_icon")),
        ],
        [
            btn(f"Binance ID: {bin_short}", callback_data="admin_set_binance_id", icon_custom_emoji_id=get_emoji_icon("wallet")),
            btn("Reseller API Settings", callback_data="admin_reseller_api", icon_custom_emoji_id=get_emoji_icon("info_icon")),
        ],
        [
            btn("Reseller Mgmt", callback_data="admin_reseller_menu", icon_custom_emoji_id=get_emoji_icon("reseller")),
            btn("Create Coupon", callback_data="admin_create_coupon", icon_custom_emoji_id=get_emoji_icon("redeem_icon")),
        ],
        [
            btn("Broadcast", callback_data="admin_broadcast_btn", icon_custom_emoji_id=get_emoji_icon("telegram")),
            btn("View Tickets", callback_data="admin_view_tickets", icon_custom_emoji_id=get_emoji_icon("support")),
        ],
        [
            btn("Tutorial Video", callback_data="admin_set_video", icon_custom_emoji_id=get_emoji_icon("tutorial")),
            btn("Edit All Emojis", callback_data="admin_edit_emojis", icon_custom_emoji_id=get_emoji_icon("check_icon")),
        ],
        [
            btn("Payment Gateway Setup", callback_data="admin_setup_sgvip", icon_custom_emoji_id=get_emoji_icon("upi")),
            btn("Edit UI Texts", callback_data="admin_edit_ui_menu", icon_custom_emoji_id=get_emoji_icon("name")),
        ],
        [
            btn("Edit Reseller Price", callback_data="admin_edit_reseller_price", icon_custom_emoji_id=get_emoji_icon("money_icon")),
            btn("Reseller Fee", callback_data="admin_set_reseller_fee", icon_custom_emoji_id=get_emoji_icon("wallet_left")),
        ],
        [
            btn("Min Balance", callback_data="admin_set_reseller_min", icon_custom_emoji_id=get_emoji_icon("wallet_right")),
            btn("Set Support Links", callback_data="admin_set_support_links", icon_custom_emoji_id=get_emoji_icon("whatsapp")),
        ],
        [
            btn("Set Category Emojis", callback_data="admin_set_category_emojis", icon_custom_emoji_id=get_emoji_icon("category_android_root")),
            btn("Set Panel Emojis", callback_data="admin_set_panel_emojis", icon_custom_emoji_id=get_emoji_icon("category_pc")),
        ],
        [
            btn(f"Bot Status: {status_val} {'🟢' if status_val == 'ON' else '🔴'}", callback_data="admin_toggle_bot", icon_custom_emoji_id=get_emoji_icon("shield_icon")),
            btn(f"VIP System: {vip_val} {'🟢' if vip_val == 'ON' else '🔴'}", callback_data="admin_toggle_vip_sys", icon_custom_emoji_id=get_emoji_icon("vip")),
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))]]
    )


# ==============================================================================
# 8. NOTIFICATIONS & 2-TIER FULFILLMENT ENGINE
# ==============================================================================
async def send_advanced_notification(
    user_id: int,
    notif_type: str,
    amount: float,
    product: Optional[str] = None,
    key: Optional[str] = None,
    gateway: str = "SGVIP"
) -> None:
    user_info = db_query("SELECT first_name, phone, username, is_reseller, is_vip FROM users WHERE user_id=?", (user_id,), fetchone=True)
    name = user_info[0] if user_info else "Unknown"
    phone = user_info[1] if user_info and user_info[1] else "Not Provided"
    username = f"@{user_info[2]}" if user_info and user_info[2] else "None"

    tags = []
    if user_info and user_info[3]:
        tags.append(f"{get_emoji('reseller')} Reseller")
    if user_info and user_info[4]:
        tags.append(f"{get_emoji('vip')} VIP")
    tag_str = " | ".join(tags) if tags else f"{get_emoji('regular_user')} Regular"
    time_now = datetime.now().strftime("%d-%m-%Y %I:%M %p")

    if notif_type == "ORDER":
        title = f"{get_emoji('product_store')} <b>NEW ORDER PROCESSED!</b> {get_emoji('check_icon')}"
        details = f"{get_emoji('history')} <b>Product:</b> {product}\n{get_emoji('redeem_icon')} <b>Key:</b> <code>{key}</code>\n{get_emoji('money_icon')} <b>Amount Paid:</b> ₹{amount:.2f}\n{get_emoji('joined_grid')} <b>Time:</b> {time_now}"
    else:
        title = f"{get_emoji('wallet')} <b>NEW WALLET DEPOSIT!</b> {get_emoji('check_icon')}"
        details = f"{get_emoji('money_icon')} <b>Amount Added:</b> ₹{amount:.2f}\n{get_emoji('upi')} <b>Gateway:</b> {gateway}\n{get_emoji('grid_id')} <b>Reference:</b> <code>{product}</code>\n{get_emoji('joined_grid')} <b>Time:</b> {time_now}"

    msg = (
        f"{title}\n━━━━━━━━━━━━━━━━━━\n"
        f"{get_emoji('name')} <b>Name:</b> {name}\n"
        f"{get_emoji('grid_id')} <b>User ID:</b> <code>{user_id}</code>\n"
        f"{get_emoji('whatsapp')} <b>Phone:</b> {phone}\n"
        f"{get_emoji('telegram')} <b>Username:</b> {username}\n"
        f"{get_emoji('account_level')} <b>Status:</b> {tag_str}\n"
        f"━━━━━━━━━━━━━━━━━━\n{details}"
    )
    try:
        await bot.send_message(ADMIN_ID, msg, parse_mode='HTML')
    except Exception as e:
        logger.error(f"Failed to send admin notification: {e}")


def get_reseller_config() -> Dict[str, str]:
    return {
        "url": get_setting("reseller_api_url", RESELLER_API_URL),
        "api_key": get_setting("reseller_api_key", RESELLER_API_KEY),
        "master_key": get_setting("reseller_master_key", RESELLER_MASTER_KEY),
        "user_agent": get_setting("reseller_user_agent", RESELLER_USER_AGENT),
        "status": get_setting("reseller_api_status", "ON"),
    }


def is_reseller_api_enabled() -> bool:
    return get_reseller_config().get("status", "ON").upper() == "ON"


def product_api_ready(product_pid: Optional[str], duration_string: Optional[str]) -> bool:
    if not is_reseller_api_enabled():
        return False
    pid = (product_pid or "").strip()
    dur = (duration_string or "").strip()
    return bool(pid) and bool(dur) and pid.lower() not in ("none", "null", "0")


def take_local_keys(prod_id: int, quantity: int) -> List[Tuple[int, str]]:
    if quantity <= 0:
        return []
    conn = sqlite3.connect(DB_FILE)
    try:
        c = conn.cursor()
        rows = c.execute(
            "SELECT id, key_text FROM product_keys WHERE product_id=? AND is_used=0 ORDER BY id LIMIT ?",
            (prod_id, quantity)
        ).fetchall()
        if not rows:
            conn.rollback()
            return []
        ids = [(r[0],) for r in rows]
        c.executemany("UPDATE product_keys SET is_used=1 WHERE id=?", ids)
        c.execute("UPDATE products SET stock = MAX(stock - ?, 0) WHERE id=?", (len(rows), prod_id))
        conn.commit()
        return [(r[0], r[1]) for r in rows]
    except Exception as e:
        logger.error(f"take_local_keys failed: {e}")
        conn.rollback()
        return []
    finally:
        conn.close()


def restore_local_keys(key_ids: List[int]) -> None:
    if not key_ids:
        return
    conn = sqlite3.connect(DB_FILE)
    try:
        c = conn.cursor()
        c.executemany("UPDATE product_keys SET is_used=0 WHERE id=?", [(i,) for i in key_ids])
        conn.commit()
    except Exception as e:
        logger.error(f"restore_local_keys failed: {e}")
        conn.rollback()
    finally:
        conn.close()


def _extract_api_keys(data: Any) -> List[str]:
    if isinstance(data, list):
        data = {"keys": data}
    if not isinstance(data, dict):
        return []
    candidates = [data.get("keys")]
    for wrapper in ("data", "result", "response"):
        node = data.get(wrapper)
        if isinstance(node, dict):
            candidates.append(node.get("keys"))
        elif isinstance(node, list):
            candidates.append(node)
    for cand in candidates:
        if isinstance(cand, list) and cand:
            out = []
            for item in cand:
                if isinstance(item, str) and item.strip():
                    out.append(item.strip())
                elif isinstance(item, dict):
                    for k in ("key", "license", "license_key", "key_text", "value"):
                        if item.get(k):
                            out.append(str(item[k]).strip())
                            break
            if out:
                return out
    return []


async def call_reseller_api(
    product_pid: str,
    duration: str,
    quantity: int,
    android_id: Optional[str] = None
) -> Dict[str, Any]:
    cfg = get_reseller_config()
    if cfg["status"].upper() != "ON":
        return {"success": False, "keys": [], "error": "Reseller API is disabled by admin.", "raw": ""}
    if not product_pid or not duration:
        return {"success": False, "keys": [], "error": "Product PID / duration not configured.", "raw": ""}

    payload = {
        "api_key": cfg["api_key"],
        "action": "buy",
        "product_id": str(product_pid).strip(),
        "duration": str(duration).strip(),
        "quantity": str(max(1, int(quantity))),
    }
    if android_id:
        payload["android_id"] = str(android_id).strip()

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "x-master-key": cfg["master_key"],
        "User-Agent": cfg["user_agent"],
    }

    raw = ""
    try:
        timeout = aiohttp.ClientTimeout(total=RESELLER_API_TIMEOUT)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(cfg["url"], data=payload, headers=headers) as resp:
                raw = await resp.text()
                if resp.status != 200:
                    return {"success": False, "keys": [], "error": f"Reseller API HTTP {resp.status}.", "raw": raw}
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return {"success": False, "keys": [], "error": "Invalid response from reseller API.", "raw": raw}

        keys = _extract_api_keys(data)
        if keys:
            api_order_id = str(data.get("order_id") or data.get("orderId") or "") if isinstance(data, dict) else ""
            return {"success": True, "keys": keys, "error": None, "raw": raw, "api_order_id": api_order_id}

        msg = str(data.get("message") or data.get("error") or data.get("msg") or "").strip() if isinstance(data, dict) else ""
        return {"success": False, "keys": [], "error": msg or "Out of Stock / Please Contact Admin", "raw": raw}
    except asyncio.TimeoutError:
        return {"success": False, "keys": [], "error": "Reseller API timed out.", "raw": raw}
    except Exception as e:
        logger.error(f"Reseller API exception: {e}")
        return {"success": False, "keys": [], "error": "Reseller API connection failed.", "raw": raw}


async def fulfill_keys(prod_id: int, quantity: int = 1, android_id: Optional[str] = None) -> Dict[str, Any]:
    quantity = max(1, int(quantity))
    prod = db_query(
        "SELECT product_pid, duration_string, key_type FROM products WHERE id=?",
        (prod_id,), fetchone=True
    )
    if not prod:
        return {"success": False, "keys": [], "source": None, "error": "Product not found."}
    product_pid, duration_string, key_type = prod[0] or "", prod[1] or "", (prod[2] or "V2")

    local_rows = take_local_keys(prod_id, quantity)
    if len(local_rows) >= quantity:
        return {"success": True, "keys": [r[1] for r in local_rows[:quantity]], "source": "LOCAL", "error": None}

    need = quantity - len(local_rows)
    api_android = android_id if str(key_type).upper() == "V1" else None
    api_res = await call_reseller_api(product_pid, duration_string, need, api_android)

    if api_res.get("success") and len(api_res.get("keys", [])) >= need:
        api_keys = api_res["keys"][:need]
        source = "LOCAL+API" if local_rows else "API"
        return {
            "success": True,
            "keys": [r[1] for r in local_rows] + api_keys,
            "source": source,
            "error": None,
            "api_order_id": api_res.get("api_order_id", "")
        }

    if local_rows:
        restore_local_keys([r[0] for r in local_rows])
        db_query("UPDATE products SET stock = stock + ? WHERE id=?", (len(local_rows), prod_id))
    return {"success": False, "keys": [], "source": None, "error": api_res.get("error") or "Out of Stock / Please Contact Admin"}


# ==============================================================================
# 9. SGVIP & MANUAL USD VERIFICATION FLOW
# ==============================================================================
async def create_sgvip_order(user_id: int, amount: float, order_id: str, mobile: str = "9999999999") -> Dict[str, Any]:
    token = get_setting("sgvip_token", SGVIP_API_TOKEN)
    if not token:
        return {"status": False, "message": "SGVIP API token not configured"}

    payload = {
        "customer_mobile": mobile or "9999999999",
        "user_token": token,
        "amount": str(amount),
        "order_id": order_id,
        "redirect_url": SGVIP_REDIRECT_URL,
        "remark1": f"Deposit for {user_id}",
        "remark2": "Wallet Topup",
    }

    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(SGVIP_CREATE_ORDER_URL, data=payload) as resp:
                try:
                    result = await resp.json(content_type=None)
                except Exception:
                    return {"status": False, "message": "Failed to parse response"}
                if resp.status != 200 and isinstance(result, dict):
                    result.setdefault("status", False)
                return result if isinstance(result, dict) else {"status": False, "message": "Invalid response"}
        except Exception as e:
            logger.error(f"SGVIP Create Order API Error: {e}")
            return {"status": False, "message": str(e)}


async def check_sgvip_order_status(order_id: str, gateway_order_id: Optional[str] = None) -> Dict[str, Any]:
    token = get_setting("sgvip_token", SGVIP_API_TOKEN)
    if not token:
        return {"status": "ERROR", "message": "SGVIP API token not configured"}

    ids_to_try = [order_id]
    if gateway_order_id and gateway_order_id != order_id:
        ids_to_try.append(gateway_order_id)

    last_result: Dict[str, Any] = {"status": "ERROR", "message": "Unknown error"}
    async with aiohttp.ClientSession() as session:
        for oid in ids_to_try:
            payload = {"user_token": token, "order_id": oid}
            try:
                async with session.post(SGVIP_CHECK_STATUS_URL, data=payload) as resp:
                    try:
                        result = await resp.json(content_type=None)
                    except Exception:
                        last_result = {"status": "ERROR", "message": "Failed to parse response"}
                        continue
                    if not isinstance(result, dict):
                        last_result = {"status": "ERROR", "message": "Invalid response"}
                        continue
                    last_result = result
                    if str(result.get("status", "")).upper() in ("COMPLETED", "SUCCESS", "PENDING", "PROCESSING", "FAILED", "EXPIRED"):
                        return result
            except Exception as e:
                logger.error(f"SGVIP Check Status API Error: {e}")
                last_result = {"status": "ERROR", "message": str(e)}
    return last_result


async def run_payment_verification(user_id: int, order_id: str, reply_target: Any) -> None:
    lang = get_user_lang(user_id)
    txn = db_query("SELECT amount_inr, status, timestamp, qr_url, upi_id, expires_at FROM transactions WHERE order_id=?", (order_id,), fetchone=True)
    if not txn:
        err = f"{get_emoji('shield_icon')} Invalid Order ID!"
        if isinstance(reply_target, CallbackQuery):
            await reply_target.answer(err, show_alert=True)
        else:
            await reply_target.answer(err)
        return

    if txn[5] and time.time() > txn[5] and txn[1] == 'pending':
        db_query("UPDATE transactions SET status='expired' WHERE order_id=?", (order_id,))
        err_msg = f"{get_emoji('info_icon')} <b>Order Expired!</b>\nPlease generate a new payment request."
        if isinstance(reply_target, CallbackQuery):
            await reply_target.message.edit_text(err_msg, reply_markup=back_kb("back_main", lang), parse_mode='HTML')
        else:
            await reply_target.answer(err_msg, reply_markup=back_kb("back_main", lang))
        return

    if txn[1] == 'paid':
        msg = f"{get_emoji('check_icon')} Already credited to your wallet."
        if isinstance(reply_target, CallbackQuery):
            await reply_target.answer(msg, show_alert=True)
        else:
            await reply_target.answer(msg)
        return
    elif txn[1] == 'expired':
        msg = f"{get_emoji('info_icon')} This order has expired."
        if isinstance(reply_target, CallbackQuery):
            await reply_target.answer(msg, show_alert=True)
        else:
            await reply_target.answer(msg)
        return

    result = await check_sgvip_order_status(order_id, txn[4])
    status_val = str(result.get("status", "")).upper()

    if status_val in ("COMPLETED", "SUCCESS"):
        txn_data = result.get("result", {}) or {}
        utr = txn_data.get("utr", "N/A")
        amount_received = safe_float(txn_data.get("amount"), txn[0])
        if amount_received <= 0:
            amount_received = txn[0]
        payment_time = txn_data.get("date", "")
        gateway_ref = txn_data.get("orderId", order_id)

        db_query("UPDATE transactions SET status='paid' WHERE order_id=?", (order_id,))
        db_query("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount_received, user_id))

        success_msg = (
            f"{get_emoji('check_icon')} <b>PAYMENT VERIFIED!</b>\n\n"
            f"{get_emoji('wallet')} {fmt_curr(amount_received)} added to your wallet.\n"
            f"{get_emoji('redeem_icon')} UTR: <code>{utr}</code>\n"
            f"{get_emoji('grid_id')} Order: <code>{gateway_ref}</code>\n"
            f"{get_emoji('joined_grid')} Time: {payment_time}"
        )
        if isinstance(reply_target, CallbackQuery):
            await reply_target.message.edit_text(success_msg, reply_markup=back_kb("back_main", lang), parse_mode='HTML')
        else:
            await reply_target.answer(success_msg, reply_markup=back_kb("back_main", lang))

        await send_advanced_notification(user_id, "DEPOSIT", amount_received, product=str(gateway_ref), gateway="SGVIP")
        log_activity(user_id, "DEPOSIT_SUCCESS", f"Amount: {amount_received}, Gateway: SGVIP, Order: {order_id}, UTR: {utr}")

    elif status_val in ("PENDING", "PROCESSING"):
        pending_msg = f"Payment Status: PENDING\n\n{result.get('message', 'Payment not received yet')}"
        if isinstance(reply_target, CallbackQuery):
            await reply_target.answer(pending_msg, show_alert=True)
        else:
            await reply_target.answer(pending_msg)
    elif status_val in ("FAILED", "EXPIRED"):
        fail_msg = f"Payment Failed/Expired\n\n{result.get('message', 'This order was not completed.')}"
        if isinstance(reply_target, CallbackQuery):
            await reply_target.answer(fail_msg, show_alert=True)
        else:
            await reply_target.answer(fail_msg)
    else:
        err = f"Gateway Error: {result.get('message', 'Unknown Error')}"
        if isinstance(reply_target, CallbackQuery):
            await reply_target.answer(err, show_alert=True)
        else:
            await reply_target.answer(err)


async def auto_verify_task() -> None:
    while True:
        await asyncio.sleep(30)
        token = get_setting("sgvip_token", "")
        if not token:
            continue
        pending_txns = db_query("SELECT order_id, user_id, amount_inr, timestamp, expires_at, upi_id FROM transactions WHERE status='pending'", fetchall=True)
        if not pending_txns:
            continue
        for txn in pending_txns:
            order_id, user_id, amount, ts, expires_at, gateway_order_id = txn
            if expires_at and time.time() > expires_at:
                db_query("UPDATE transactions SET status='expired' WHERE order_id=?", (order_id,))
                try:
                    await bot.send_message(user_id, f"{get_emoji('info_icon')} <b>Order Expired!</b>\nOrder <code>{order_id}</code> expired.", parse_mode='HTML')
                except Exception:
                    pass
                continue
            result = await check_sgvip_order_status(order_id, gateway_order_id)
            if str(result.get("status", "")).upper() in ("COMPLETED", "SUCCESS"):
                txn_data = result.get("result", {}) or {}
                amount_received = safe_float(txn_data.get("amount"), amount) or amount
                utr = txn_data.get("utr", "N/A")
                gateway_ref = txn_data.get("orderId", order_id)
                db_query("UPDATE transactions SET status='paid' WHERE order_id=?", (order_id,))
                db_query("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount_received, user_id))
                try:
                    await bot.send_message(
                        user_id,
                        f"{get_emoji('check_icon')} <b>AUTO-VERIFIED!</b>\n\n{get_emoji('wallet')} {fmt_curr(amount_received)} added!\n{get_emoji('redeem_icon')} UTR: <code>{utr}</code>\n{get_emoji('grid_id')} Order: <code>{gateway_ref}</code>",
                        parse_mode='HTML'
                    )
                except Exception:
                    pass
                await send_advanced_notification(user_id, "DEPOSIT", amount_received, product=str(gateway_ref), gateway="SGVIP Auto")


async def start_usd_verification_prompt(user_id: int, usd_amount: float, state: FSMContext, target: Any) -> None:
    lang = get_user_lang(user_id)
    rate = get_usd_rate()
    inr_equiv = round(usd_amount * rate, 2)
    binance_id = get_binance_id()

    await state.set_state(UserStates.wait_for_usd_screenshot)
    await state.update_data(usd_amount=usd_amount, usd_rate=rate, inr_equiv=inr_equiv)

    text = (
        f"{get_emoji('money_icon')} <b>USD PAYMENT VERIFICATION</b> {get_emoji('shield_icon')}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{get_emoji('money_icon')} <b>USD Amount:</b> {fmt_usd(usd_amount)}\n"
        f"{get_emoji('info_icon')} <b>Rate:</b> 1 USD = ₹{rate:.2f}\n"
        f"{get_emoji('wallet')} <b>Wallet Credit (after approval):</b> {fmt_curr(inr_equiv)}\n"
        f"{get_emoji('add_balance')} <b>Binance ID:</b> <code>{binance_id}</code>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{get_emoji('point_down')} <b>Step 1:</b> Send <b>{fmt_usd(usd_amount)}</b> to the Binance ID above, then send your <b>Payment Screenshot (Photo)</b> here.\n"
        f"{get_emoji('info_icon')} <i>Balance will NOT be added until admin approves your proof.</i>"
    )
    kb = back_kb("gateway_usd", lang)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=kb, parse_mode='HTML')
    else:
        await target.answer(text, reply_markup=kb, parse_mode='HTML')


@dp.message(UserStates.wait_for_usd_screenshot, F.photo)
async def usd_receive_screenshot(message: Message, state: FSMContext):
    lang = get_user_lang(message.from_user.id)
    photo_file_id = message.photo[-1].file_id
    await state.update_data(usd_photo_file_id=photo_file_id)
    await state.set_state(UserStates.wait_for_usd_transfer_id)

    await message.answer(
        f"{get_emoji('check_icon')} <b>Screenshot received!</b>\n\n"
        f"{get_emoji('redeem_icon')} <b>Step 2:</b> Now send your <b>Transfer ID / Transaction ID</b> as a text message:",
        reply_markup=back_kb("gateway_usd", lang),
        parse_mode='HTML'
    )


@dp.message(UserStates.wait_for_usd_screenshot)
async def usd_expect_screenshot(message: Message):
    lang = get_user_lang(message.from_user.id)
    await message.answer(
        f"{get_emoji('info_icon')} Please send a valid <b>Screenshot (Photo)</b> of your USD payment.",
        reply_markup=back_kb("gateway_usd", lang),
        parse_mode='HTML'
    )


@dp.message(UserStates.wait_for_usd_transfer_id, F.text)
async def usd_receive_transfer_id(message: Message, state: FSMContext):
    user = message.from_user
    lang = get_user_lang(user.id)
    transfer_id = (message.text or "").strip()
    if len(transfer_id) < 4:
        return await message.answer(
            f"{get_emoji('shield_icon')} Please enter a valid <b>Transfer ID / TxID</b>.",
            reply_markup=back_kb("gateway_usd", lang),
            parse_mode='HTML'
        )

    data = await state.get_data()
    usd_amount = safe_float(data.get("usd_amount"), 0.0)
    rate = safe_float(data.get("usd_rate"), get_usd_rate())
    inr_equiv = round(usd_amount * rate, 2)
    photo_file_id = data.get("usd_photo_file_id", "")
    await state.clear()

    if usd_amount <= 0 or not photo_file_id:
        return await message.answer(
            f"{get_emoji('info_icon')} Session expired. Please start again.",
            reply_markup=main_menu_kb(user.id, lang),
            parse_mode='HTML'
        )

    req_id = f"USDREQ{user.id}{int(time.time())}"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    db_query(
        "INSERT INTO pending_usd_deposits (req_id, user_id, amount_usd, inr_equiv, usd_rate, photo_file_id, transfer_id, status, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
        (req_id, user.id, usd_amount, inr_equiv, rate, photo_file_id, transfer_id, now_str)
    )
    log_activity(user.id, "USD_DEPOSIT_SUBMITTED", f"Req: {req_id}, USD: {usd_amount}, TxID: {transfer_id}")

    await message.answer(
        f"{get_emoji('check_icon')} <b>USD Deposit Request Submitted!</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{get_emoji('grid_id')} <b>Request ID:</b> <code>{req_id}</code>\n"
        f"{get_emoji('money_icon')} <b>USD Amount:</b> {fmt_usd(usd_amount)}\n"
        f"{get_emoji('wallet')} <b>Expected Credit:</b> {fmt_curr(inr_equiv)}\n"
        f"{get_emoji('redeem_icon')} <b>Transfer ID:</b> <code>{transfer_id}</code>\n"
        f"{get_emoji('info_icon')} <b>Status:</b> Pending Admin Approval\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"Your balance will be added once admin approves.",
        reply_markup=main_menu_kb(user.id, lang),
        parse_mode='HTML'
    )

    uname = f"@{user.username}" if user.username else "None"
    admin_caption = (
        f"{get_emoji('money_icon')} <b>NEW USD DEPOSIT REQUEST</b> {get_emoji('shield_icon')}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{get_emoji('grid_id')} <b>Request ID:</b> <code>{req_id}</code>\n"
        f"{get_emoji('name')} <b>User:</b> {user.full_name} (<code>{user.id}</code>)\n"
        f"{get_emoji('telegram')} <b>Username:</b> {uname}\n"
        f"{get_emoji('money_icon')} <b>USD Amount:</b> <b>{fmt_usd(usd_amount)}</b>\n"
        f"{get_emoji('info_icon')} <b>Rate:</b> 1 USD = ₹{rate:.2f}\n"
        f"{get_emoji('wallet')} <b>Credit Amount:</b> <b>{fmt_curr(inr_equiv)}</b>\n"
        f"{get_emoji('redeem_icon')} <b>Transfer ID:</b> <code>{transfer_id}</code>\n"
        f"{get_emoji('joined_grid')} <b>Time:</b> {now_str}\n"
        f"{get_emoji('info_icon')} <b>Status:</b> PENDING"
    )
    admin_review_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            btn("Approve USD", callback_data=f"usd_approve_{req_id}", icon_custom_emoji_id=get_emoji_icon("check_icon")),
            btn("Reject", callback_data=f"usd_reject_{req_id}", icon_custom_emoji_id=get_emoji_icon("shield_icon")),
        ]
    ])
    try:
        await bot.send_photo(
            chat_id=ADMIN_ID,
            photo=photo_file_id,
            caption=admin_caption,
            reply_markup=admin_review_kb,
            parse_mode='HTML'
        )
    except Exception as e:
        logger.error(f"Failed to send USD proof to admin: {e}")


@dp.callback_query(F.data.startswith("usd_approve_"))
async def admin_approve_usd_deposit(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return await call.answer("Admin only.", show_alert=True)

    req_id = call.data.split("usd_approve_", 1)[1]
    row = db_query(
        "SELECT user_id, amount_usd, inr_equiv, usd_rate, transfer_id, status FROM pending_usd_deposits WHERE req_id=?",
        (req_id,), fetchone=True
    )
    if not row:
        return await call.answer("Request not found.", show_alert=True)

    target_uid, usd_amount, inr_equiv, rate, transfer_id, status = row
    if status != "pending":
        return await call.answer(f"Already {status}.", show_alert=True)

    inr_equiv = round(safe_float(inr_equiv, usd_amount * safe_float(rate, get_usd_rate())), 2)
    now_ts = int(time.time())

    db_query("UPDATE pending_usd_deposits SET status='approved' WHERE req_id=?", (req_id,))
    db_query("UPDATE users SET balance = balance + ? WHERE user_id=?", (inr_equiv, target_uid))
    db_query(
        "INSERT OR IGNORE INTO crypto_txns (txid, user_id, amount_usdt, timestamp) VALUES (?, ?, ?, ?)",
        (f"{req_id}:{transfer_id}", target_uid, usd_amount, now_ts)
    )
    db_query(
        "INSERT INTO transactions (order_id, user_id, amount_inr, status, timestamp, qr_url, upi_id, expires_at) VALUES (?, ?, ?, 'paid', ?, '', ?, ?)",
        (req_id, target_uid, inr_equiv, now_ts, f"USD:{transfer_id}", now_ts)
    )
    log_activity(target_uid, "USD_DEPOSIT_APPROVED", f"Req: {req_id}, USD: {usd_amount}, INR: {inr_equiv}, TxID: {transfer_id}")

    await call.answer("USD Balance Approved & Added!", show_alert=True)
    try:
        updated_cap = (call.message.caption or "") + f"\n\n{get_emoji('check_icon')} <b>APPROVED</b> ({fmt_curr(inr_equiv)} added)"
        await call.message.edit_caption(caption=updated_cap, reply_markup=None, parse_mode='HTML')
    except Exception:
        pass

    u_lang = get_user_lang(target_uid)
    try:
        await bot.send_message(
            chat_id=target_uid,
            text=(
                f"{get_emoji('check_icon')} {tr('usd_added_title', u_lang)}\n\n"
                f"{get_emoji('money_icon')} <b>USD Amount:</b> {fmt_usd(usd_amount)}\n"
                f"{get_emoji('info_icon')} {tr('usd_rate_line', u_lang, rate=rate)}\n"
                f"{get_emoji('wallet')} <b>Balance Added:</b> {fmt_curr(inr_equiv)}\n"
                f"{get_emoji('redeem_icon')} <b>Transfer ID:</b> <code>{transfer_id}</code>\n"
                f"{get_emoji('grid_id')} <b>Request ID:</b> <code>{req_id}</code>"
            ),
            parse_mode='HTML'
        )
    except Exception as e:
        logger.error(f"Failed to notify user {target_uid} on USD approval: {e}")

    await send_advanced_notification(
        target_uid,
        "DEPOSIT",
        inr_equiv,
        product=f"{req_id} | TxID: {transfer_id} ({fmt_usd(usd_amount)})",
        gateway="USD Approved"
    )


@dp.callback_query(F.data.startswith("usd_reject_"))
async def admin_reject_usd_deposit(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return await call.answer("Admin only.", show_alert=True)

    req_id = call.data.split("usd_reject_", 1)[1]
    row = db_query(
        "SELECT user_id, amount_usd, transfer_id, status FROM pending_usd_deposits WHERE req_id=?",
        (req_id,), fetchone=True
    )
    if not row:
        return await call.answer("Request not found.", show_alert=True)

    target_uid, usd_amount, transfer_id, status = row
    if status != "pending":
        return await call.answer(f"Already {status}.", show_alert=True)

    db_query("UPDATE pending_usd_deposits SET status='rejected' WHERE req_id=?", (req_id,))
    log_activity(target_uid, "USD_DEPOSIT_REJECTED", f"Req: {req_id}, USD: {usd_amount}, TxID: {transfer_id}")

    await call.answer("USD Request Rejected.", show_alert=True)
    try:
        updated_cap = (call.message.caption or "") + f"\n\n{get_emoji('shield_icon')} <b>REJECTED</b>"
        await call.message.edit_caption(caption=updated_cap, reply_markup=None, parse_mode='HTML')
    except Exception:
        pass

    try:
        await bot.send_message(
            chat_id=target_uid,
            text=(
                f"{get_emoji('shield_icon')} <b>USD Deposit Rejected</b>\n\n"
                f"{get_emoji('money_icon')} <b>USD Amount:</b> {fmt_usd(usd_amount)}\n"
                f"{get_emoji('redeem_icon')} <b>Transfer ID:</b> <code>{transfer_id}</code>\n"
                f"{get_emoji('grid_id')} <b>Request ID:</b> <code>{req_id}</code>\n"
                f"{get_emoji('support')} Support: {ADMIN_CONTACT}"
            ),
            parse_mode='HTML'
        )
    except Exception:
        pass


# ==============================================================================
# 10. ONBOARDING, LANGUAGE & START
# ==============================================================================
@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    if WELCOME_STICKER_ID and not WELCOME_STICKER_ID.endswith("..."):
        try:
            await message.answer_sticker(WELCOME_STICKER_ID)
        except Exception:
            pass

    args = message.text.split()
    if len(args) > 1 and args[1].startswith("v_"):
        order_id = args[1].split("v_")[1]
        msg = await message.answer(f"{get_emoji('info_icon')} <b>Verifying payment...</b>", parse_mode='HTML')
        await run_payment_verification(message.from_user.id, order_id, msg)
        return

    user = db_query("SELECT phone, language FROM users WHERE user_id=?", (message.from_user.id,), fetchone=True)
    current_username = message.from_user.username or ""
    db_query("UPDATE users SET username=? WHERE user_id=?", (current_username, message.from_user.id))

    if not user:
        db_query(
            "INSERT OR IGNORE INTO users (user_id, first_name, username, joined_date, language) VALUES (?, ?, ?, ?, 'en')",
            (message.from_user.id, message.from_user.first_name, current_username, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        log_activity(message.from_user.id, "ACCOUNT_CREATED")

    log_activity(message.from_user.id, "CMD_START")
    await send_main_menu(message)


async def send_main_menu(ctx: Any):
    lang = get_user_lang(ctx.from_user.id)
    text = get_ui_text("start_menu", lang=lang)
    kb = main_menu_kb(ctx.from_user.id, lang=lang)
    if isinstance(ctx, Message):
        await ctx.answer(text, reply_markup=kb, parse_mode='HTML')
    else:
        await ctx.message.edit_text(text, reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "back_main")
async def back_main(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await send_main_menu(call)


@dp.callback_query(F.data == "menu_language")
async def menu_language(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    text = f"{get_emoji('language')} {tr('select_language_title', lang)}"
    await call.message.edit_text(text, reply_markup=language_kb(lang), parse_mode='HTML')


@dp.callback_query(F.data.startswith("set_lang_"))
async def set_language_callback(call: CallbackQuery):
    code = call.data.split("set_lang_", 1)[1]
    new_lang = set_user_lang(call.from_user.id, code)
    await call.answer(f"{get_emoji('check_icon')} {tr('language_changed', new_lang)}", show_alert=False)
    await send_main_menu(call)


# ==============================================================================
# 11–12. ADD BALANCE (UPI + USD) & SGVIP PAYMENT FLOW
# ==============================================================================
@dp.callback_query(F.data == "menu_add_balance")
async def select_gateway_menu(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    text = get_ui_text("add_balance_menu", lang=lang)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn(tr("btn_upi_pay", lang), callback_data="gateway_inr", icon_custom_emoji_id=get_emoji_icon("upi"))],
        [btn(tr("btn_usd_pay", lang), callback_data="gateway_usd", icon_custom_emoji_id=get_emoji_icon("money_icon"))],
        [btn(tr("btn_back", lang), callback_data="back_main", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(text, reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "gateway_usd")
async def add_balance_usd(call: CallbackQuery, state: FSMContext):
    await state.clear()
    lang = get_user_lang(call.from_user.id)
    rate = get_usd_rate()
    binance_id = get_binance_id()
    text = (
        f"{get_emoji('language')} {tr('usd_menu_title', lang)} {get_emoji('money_icon')}\n\n"
        f"{tr('usd_menu_select', lang)}\n"
        f"{get_emoji('info_icon')} {tr('usd_rate_line', lang, rate=rate)}\n"
        f"{get_emoji('add_balance')} <b>Binance ID:</b> <code>{binance_id}</code>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("$5", callback_data="usdpay_5", icon_custom_emoji_id=get_emoji_icon("money_icon")), btn("$10", callback_data="usdpay_10", icon_custom_emoji_id=get_emoji_icon("money_icon"))],
        [btn("$25", callback_data="usdpay_25", icon_custom_emoji_id=get_emoji_icon("money_icon")), btn("$50", callback_data="usdpay_50", icon_custom_emoji_id=get_emoji_icon("money_icon"))],
        [btn("$100", callback_data="usdpay_100", icon_custom_emoji_id=get_emoji_icon("money_icon")), btn(tr("btn_custom_usd", lang), callback_data="custom_usd_keypad", icon_custom_emoji_id=get_emoji_icon("wallet"))],
        [btn(tr("btn_back", lang), callback_data="menu_add_balance", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(text, reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "custom_usd_keypad")
async def show_custom_usd_keypad(call: CallbackQuery, state: FSMContext):
    await state.set_state(UserStates.custom_usd_input)
    await state.update_data(usd_str="0")
    await show_usd_keypad(call.message, "0", get_user_lang(call.from_user.id))


async def show_usd_keypad(message: Message, usd_str: str = "0", lang: str = "en"):
    approx_inr = safe_float(usd_str, 0.0) * get_usd_rate()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("1", callback_data="ukp_1"), btn("2", callback_data="ukp_2"), btn("3", callback_data="ukp_3")],
        [btn("4", callback_data="ukp_4"), btn("5", callback_data="ukp_5"), btn("6", callback_data="ukp_6")],
        [btn("7", callback_data="ukp_7"), btn("8", callback_data="ukp_8"), btn("9", callback_data="ukp_9")],
        [btn("⌫", callback_data="ukp_backspace"), btn("0", callback_data="ukp_0"), btn("C", callback_data="ukp_clear")],
        [btn(f"${usd_str}", callback_data="ukp_confirm", icon_custom_emoji_id=get_emoji_icon("check_icon"))],
        [btn(tr("btn_back", lang), callback_data="gateway_usd", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await message.edit_text(
        f"{get_emoji('money_icon')} <b>USD:</b> <b>${usd_str}</b>\n"
        f"{get_emoji('wallet')} <b>{fmt_curr(approx_inr)}</b>",
        reply_markup=kb,
        parse_mode='HTML'
    )


@dp.callback_query(F.data.startswith("ukp_"), UserStates.custom_usd_input)
async def usd_keypad_handler(call: CallbackQuery, state: FSMContext):
    lang = get_user_lang(call.from_user.id)
    data = await state.get_data()
    usd_str = data.get("usd_str", "0")
    action = call.data.split("_")[1]
    if action == "confirm":
        if usd_str == "0":
            return await call.answer("Amount cannot be zero.", show_alert=True)
        amount = float(usd_str)
        if amount < 1:
            return await call.answer("Minimum USD deposit is $1.", show_alert=True)
        await call.answer()
        await start_usd_verification_prompt(call.from_user.id, amount, state, call)
        return
    if action == "backspace":
        usd_str = usd_str[:-1] if len(usd_str) > 1 else "0"
    elif action == "clear":
        usd_str = "0"
    else:
        usd_str = action if usd_str == "0" else (usd_str + action)[:5]
    await state.update_data(usd_str=usd_str)
    await show_usd_keypad(call.message, usd_str, lang)
    await call.answer()


@dp.callback_query(F.data.startswith("usdpay_"))
async def process_usd_payment_callback(call: CallbackQuery, state: FSMContext):
    usd_amount = float(call.data.split("_")[1])
    await call.answer()
    await start_usd_verification_prompt(call.from_user.id, usd_amount, state, call)


@dp.callback_query(F.data == "gateway_inr")
async def add_balance_inr(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    text = f"{get_emoji('upi')} <b>UPI</b> {get_emoji('money_icon')}"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("₹50", callback_data="pay_50", icon_custom_emoji_id=get_emoji_icon("upi")), btn("₹100", callback_data="pay_100", icon_custom_emoji_id=get_emoji_icon("upi"))],
        [btn("₹200", callback_data="pay_200", icon_custom_emoji_id=get_emoji_icon("upi")), btn("₹500", callback_data="pay_500", icon_custom_emoji_id=get_emoji_icon("upi"))],
        [btn("₹1000", callback_data="pay_1000", icon_custom_emoji_id=get_emoji_icon("upi")), btn("₹2000", callback_data="pay_2000", icon_custom_emoji_id=get_emoji_icon("upi"))],
        [btn(tr("btn_custom_inr", lang), callback_data="custom_deposit_keypad", icon_custom_emoji_id=get_emoji_icon("wallet"))],
        [btn(tr("btn_back", lang), callback_data="menu_add_balance", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(text, reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "custom_deposit_keypad")
async def show_custom_keypad(call: CallbackQuery, state: FSMContext):
    await state.set_state(UserStates.custom_amount_input)
    await state.update_data(amount_str="0")
    await show_keypad(call.message, "0", get_user_lang(call.from_user.id))


async def show_keypad(message: Message, amount_str: str = "0", lang: str = "en"):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("1", callback_data="kp_1"), btn("2", callback_data="kp_2"), btn("3", callback_data="kp_3")],
        [btn("4", callback_data="kp_4"), btn("5", callback_data="kp_5"), btn("6", callback_data="kp_6")],
        [btn("7", callback_data="kp_7"), btn("8", callback_data="kp_8"), btn("9", callback_data="kp_9")],
        [btn("⌫", callback_data="kp_backspace"), btn("0", callback_data="kp_0"), btn("C", callback_data="kp_clear")],
        [btn(f"₹{amount_str}", callback_data="kp_confirm", icon_custom_emoji_id=get_emoji_icon("check_icon"))],
        [btn(tr("btn_back", lang), callback_data="gateway_inr", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await message.edit_text(f"{get_emoji('money_icon')} <b>₹{amount_str}</b>", reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data.startswith("kp_"), UserStates.custom_amount_input)
async def keypad_handler(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    amount_str = data.get("amount_str", "0")
    action = call.data.split("_")[1]
    if action == "confirm":
        if amount_str == "0":
            return await call.answer("Amount cannot be zero.", show_alert=True)
        amount = float(amount_str)
        if amount < 1:
            return await call.answer("Minimum deposit is ₹1.", show_alert=True)
        await state.clear()
        await call.message.edit_text(f"{get_emoji('info_icon')} <b>Creating Payment Order...</b>", parse_mode='HTML')
        await generate_sgvip_order(call.from_user.id, amount, call.message)
        return
    if action == "backspace":
        amount_str = amount_str[:-1] if len(amount_str) > 1 else "0"
    elif action == "clear":
        amount_str = "0"
    else:
        amount_str = action if amount_str == "0" else (amount_str + action)[:6]
    await state.update_data(amount_str=amount_str)
    await show_keypad(call.message, amount_str, get_user_lang(call.from_user.id))
    await call.answer()


@dp.callback_query(F.data.startswith("pay_"))
async def process_sgvip_payment_callback(call: CallbackQuery):
    inr_amount = float(call.data.split("_")[1])
    await call.message.edit_text(f"{get_emoji('info_icon')} <b>Creating Payment Order...</b>", parse_mode='HTML')
    await generate_sgvip_order(call.from_user.id, inr_amount, call.message)


async def generate_sgvip_order(user_id: int, inr_amount: float, message_obj: Message) -> None:
    lang = get_user_lang(user_id)
    token = get_setting("sgvip_token", "")
    if not token:
        return await message_obj.edit_text(f"{get_emoji('info_icon')} Payment Gateway offline.", reply_markup=back_kb("gateway_inr", lang), parse_mode='HTML')

    current_time = int(time.time())
    order_id = f"SGVIP{user_id}{current_time}"
    user_row = db_query("SELECT phone FROM users WHERE user_id=?", (user_id,), fetchone=True)
    mobile = user_row[0] if user_row and user_row[0] else "9999999999"

    result = await create_sgvip_order(user_id, inr_amount, order_id, mobile)
    status_ok = result.get("status")
    if status_ok is not True and str(status_ok).lower() not in ("true", "success"):
        return await message_obj.edit_text(f"{get_emoji('shield_icon')} {result.get('message', 'Unknown error')}", reply_markup=back_kb("gateway_inr", lang), parse_mode='HTML')

    data = result.get("result", {}) or {}
    payment_url = data.get("payment_url")
    gateway_order_id = str(data.get("orderId", order_id))
    if not payment_url:
        return await message_obj.edit_text(f"{get_emoji('shield_icon')} Payment link not generated.", reply_markup=back_kb("gateway_inr", lang), parse_mode='HTML')

    expires_timestamp = int(time.time() + SGVIP_ORDER_TIMEOUT_MINUTES * 60)
    expires_at_str = (datetime.now() + timedelta(minutes=SGVIP_ORDER_TIMEOUT_MINUTES)).strftime("%d-%m-%Y %H:%M:%S")
    created_at = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

    db_query(
        "INSERT INTO transactions (order_id, user_id, amount_inr, status, timestamp, qr_url, upi_id, expires_at) VALUES (?, ?, ?, 'pending', ?, ?, ?, ?)",
        (order_id, user_id, inr_amount, current_time, payment_url, gateway_order_id, expires_timestamp)
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn(tr("btn_pay_now", lang), url=payment_url, icon_custom_emoji_id=get_emoji_icon("upi"))],
        [btn(tr("btn_verify_payment", lang), callback_data=f"verify_{order_id}", icon_custom_emoji_id=get_emoji_icon("check_icon"))],
        [btn(tr("btn_cancel_txn", lang), callback_data="menu_add_balance", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    text = (
        f"{get_emoji('upi')} <b>PAYMENT ORDER CREATED</b>\n\n"
        f"{get_emoji('money_icon')} <b>Amount:</b> {fmt_curr(inr_amount)}\n"
        f"{get_emoji('grid_id')} <b>Order ID:</b> <code>{order_id}</code>\n"
        f"{get_emoji('info_icon')} <b>Expires:</b> {expires_at_str}\n"
        f"{get_emoji('joined_grid')} <b>Created:</b> {created_at}"
    )
    await message_obj.edit_text(text, reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data.startswith("verify_"))
async def manual_verify_callback(call: CallbackQuery):
    order_id = call.data.split("_", 1)[1]
    await run_payment_verification(call.from_user.id, order_id, call)


# ==============================================================================
# 14. SHOP & PURCHASE
# ==============================================================================
@dp.callback_query(F.data == "menu_shop")
async def view_shop_panels(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    kb_rows = []
    text = f"{get_emoji('product_store')} <b><u>SELECT PRODUCT PANEL</u></b>\n━━━━━━━━━━━━━━━━━━\n\n{get_emoji('point_down')} <b>Choose a panel:</b>"
    for cat in FIXED_CATEGORIES:
        emoji_id = get_category_emoji(cat)
        kb_rows.append([btn(cat, callback_data=make_cb("cat_", cat), icon_custom_emoji_id=emoji_id)])
    kb_rows.append([btn(tr("btn_back", lang), callback_data="back_main", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data.startswith("cat_"))
async def view_panel_names(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    category = resolve_cb(call.data, "cat_")
    panel_names = db_query(
        "SELECT DISTINCT panel_name FROM products WHERE category=? AND is_active=1 AND panel_name != ''",
        (category,), fetchall=True
    )
    if not panel_names:
        prods = db_query(
            "SELECT id, name, price_inr, stock, reseller_price, validity, device_limit, product_pid, duration_string FROM products WHERE category=? AND is_active=1",
            (category,), fetchall=True
        )
        if not prods:
            return await call.answer("No products available in this category yet.", show_alert=True)
        await show_products_for_panel(call, prods, category)
        return

    kb_rows = []
    text = f"{get_emoji('product_store')} <b><u>{category.upper()} PANELS</u></b>\n━━━━━━━━━━━━━━━━━━\n\n{get_emoji('point_down')} <b>Choose a panel name:</b>"
    for pn in panel_names:
        panel = pn[0]
        emoji_id = get_panel_emoji(panel) or get_emoji_icon("product_store")
        kb_rows.append([btn(panel, callback_data=make_cb("pnl_", f"{category}|||{panel}"), icon_custom_emoji_id=emoji_id)])
    kb_rows.append([btn(tr("btn_back", lang), callback_data="menu_shop", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data.startswith("pnl_"))
async def view_products_for_panel(call: CallbackQuery):
    raw_sel = resolve_cb(call.data, "pnl_")
    parts = raw_sel.split("|||", 1)
    if len(parts) != 2:
        return await call.answer("Invalid selection.", show_alert=True)
    category, panel_name = parts[0], parts[1]
    prods = db_query(
        "SELECT id, name, price_inr, stock, reseller_price, validity, device_limit, product_pid, duration_string FROM products WHERE category=? AND panel_name=? AND is_active=1",
        (category, panel_name), fetchall=True
    )
    if not prods:
        return await call.answer("No products found for this panel.", show_alert=True)
    await show_products_for_panel(call, prods, f"{category} - {panel_name}")


async def show_products_for_panel(call: CallbackQuery, prods: List[Tuple], header: str):
    lang = get_user_lang(call.from_user.id)
    user = db_query("SELECT is_reseller, is_vip FROM users WHERE user_id=?", (call.from_user.id,), fetchone=True)
    is_reseller = bool(user[0]) if user else False
    is_vip = bool(user[1]) if user else False
    kb_rows = []
    text = f"{get_emoji('product_store')} <b><u>{header.upper()} PACKAGES</u></b>\n━━━━━━━━━━━━━━━━━━\n\n"
    for p in prods:
        prod_id, package_name, normal_price, stock, reseller_price, validity, device = p[:7]
        product_pid = p[7] if len(p) > 7 else ""
        duration_string = p[8] if len(p) > 8 else ""
        stock = stock or 0
        normal_price = safe_float(normal_price)
        reseller_price = safe_float(reseller_price)
        base_price = reseller_price if is_reseller else normal_price
        display_price = base_price - (base_price * (VIP_DISCOUNT_PERCENTAGE / 100)) if is_vip else base_price
        api_ready = product_api_ready(product_pid, duration_string)

        if stock > 0:
            stock_status = f"{get_emoji('check_icon')} In Stock"
        elif api_ready:
            stock_status = f"{get_emoji('info_icon')} Live API"
        else:
            stock_status = f"{get_emoji('shield_icon')} Out of Stock"

        text += f"{get_emoji('product_store')} <b>{package_name}</b>\n"
        if is_reseller or is_vip:
            text += f"{get_emoji('money_icon')} Regular: <s>{fmt_curr(normal_price)}</s>\n"
            text += f"{get_emoji('vip')} <b>Price: {fmt_curr(display_price)}</b>\n"
        else:
            text += f"{get_emoji('money_icon')} Price: {fmt_curr(normal_price)}\n"
        text += f"{get_emoji('info_icon')} {device} | {stock_status}\n\n"

        if stock > 0 or api_ready:
            kb_rows.append([btn(f"{package_name} - {fmt_curr(display_price)}", callback_data=f"buy_{prod_id}", icon_custom_emoji_id=get_emoji_icon("product_store"))])
        else:
            kb_rows.append([btn(f"{package_name}", callback_data="ignore_stock_click", icon_custom_emoji_id=get_emoji_icon("shield_icon"))])

    kb_rows.append([btn(tr("btn_back", lang), callback_data="menu_shop", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data == "ignore_stock_click")
async def ignore_stock_click(call: CallbackQuery):
    await call.answer("Out of Stock!", show_alert=True)


@dp.callback_query(F.data.startswith("buy_"))
async def process_buy(call: CallbackQuery, state: FSMContext):
    lang = get_user_lang(call.from_user.id)
    prod_id = int(call.data.split("_")[1])
    prod = db_query("SELECT name, price_inr, stock, apk_link, validity, device_limit, category, reseller_price, panel_name, key_type FROM products WHERE id=?", (prod_id,), fetchone=True)
    user = db_query("SELECT balance, is_reseller, total_saved, is_vip FROM users WHERE user_id=?", (call.from_user.id,), fetchone=True)
    if not prod:
        return await call.answer("Item not found!", show_alert=True)
    if not user:
        return await call.answer("Profile not found. Send /start.", show_alert=True)

    normal_price = safe_float(prod[1])
    reseller_price = safe_float(prod[7])
    is_reseller = bool(user[1])
    is_vip = bool(user[3])
    base_price = reseller_price if is_reseller else normal_price
    final_price = base_price - (base_price * (VIP_DISCOUNT_PERCENTAGE / 100)) if is_vip else base_price

    if user[0] < final_price:
        return await call.answer(f"Insufficient Balance! Need {fmt_curr(final_price)}.", show_alert=True)

    if str(prod[9] or "V2").upper() == "V1":
        await state.update_data(pending_buy_prod=prod_id)
        await state.set_state(UserStates.wait_for_android_id)
        await call.message.edit_text(
            f"{get_emoji('info_icon')} <b>Device-Lock Product</b>\nSend your <b>Android ID</b> (or type <code>skip</code>):",
            reply_markup=back_kb("menu_shop", lang), parse_mode='HTML'
        )
        return

    await call.answer()
    await finalize_purchase(call.message, call.from_user.id, prod_id, android_id=None)


@dp.message(UserStates.wait_for_android_id)
async def process_android_id(m: Message, state: FSMContext):
    data = await state.get_data()
    prod_id = data.get("pending_buy_prod")
    await state.clear()
    if not prod_id:
        return await m.answer("Session expired.", reply_markup=main_menu_kb(m.from_user.id, get_user_lang(m.from_user.id)), parse_mode='HTML')
    android_id = None if m.text.strip().lower() == "skip" else m.text.strip()
    await finalize_purchase(m, m.from_user.id, prod_id, android_id=android_id)


async def finalize_purchase(target_message: Message, user_id: int, prod_id: int, android_id: Optional[str] = None):
    lang = get_user_lang(user_id)
    prod = db_query("SELECT name, price_inr, stock, apk_link, validity, device_limit, category, reseller_price, panel_name, key_type FROM products WHERE id=?", (prod_id,), fetchone=True)
    user = db_query("SELECT balance, is_reseller, total_saved, is_vip FROM users WHERE user_id=?", (user_id,), fetchone=True)
    if not prod or not user:
        return await target_message.edit_text("Product/User not found.", reply_markup=back_kb("menu_shop", lang), parse_mode='HTML')

    normal_price = safe_float(prod[1])
    reseller_price = safe_float(prod[7])
    is_reseller = bool(user[1])
    is_vip = bool(user[3])
    base_price = reseller_price if is_reseller else normal_price
    final_price = base_price - (base_price * (VIP_DISCOUNT_PERCENTAGE / 100)) if is_vip else base_price
    savings = max(0.0, normal_price - final_price)

    if user[0] < final_price:
        return await target_message.edit_text(f"{get_emoji('shield_icon')} <b>Insufficient Balance!</b> Need {fmt_curr(final_price)}.", reply_markup=back_kb("menu_shop", lang), parse_mode='HTML')

    result = await fulfill_keys(prod_id, 1, android_id=android_id)
    if not result.get("success"):
        return await target_message.edit_text(
            f"{get_emoji('shield_icon')} <b>Stock unavailable.</b>\n{result.get('error')}\n{get_emoji('support')} {ADMIN_CONTACT}",
            reply_markup=back_kb("menu_shop", lang), parse_mode='HTML'
        )

    delivered_key = "\n".join(result["keys"])
    source = result.get("source", "LOCAL")
    product_full_name = f"{prod[6]} - {prod[8]} ({prod[0]})"

    db_query(
        "UPDATE users SET balance=?, spent=spent+?, orders_count=orders_count+1, total_saved=total_saved+? WHERE user_id=?",
        (user[0] - final_price, final_price, savings, user_id)
    )
    db_query(
        "INSERT INTO orders (user_id, product_name, price_paid, delivered_key, purchase_date, source, api_order_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, product_full_name, final_price, delivered_key, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), source, result.get("api_order_id", ""))
    )
    await send_advanced_notification(user_id, "ORDER", final_price, product=product_full_name, key=delivered_key)

    msg = (
        f"{get_emoji('check_icon')} <b>PURCHASE SUCCESSFUL!</b>\n━━━━━━━━━━━━━━━━━━\n"
        f"{get_emoji('product_store')} <b>Panel:</b> {prod[6]}\n{get_emoji('history')} <b>Panel Name:</b> {prod[8]}\n{get_emoji('info_icon')} <b>Package:</b> {prod[0]}\n"
        f"{get_emoji('money_icon')} <b>Paid:</b> {fmt_curr(final_price)}\n{get_emoji('redeem_icon')} <b>Key:</b>\n<code>{delivered_key}</code>"
    )
    if prod[3] and prod[3].startswith("http"):
        msg += f"\n{get_emoji('tutorial')} <b>APK:</b> <a href='{prod[3]}'>Download Here</a>"
    await target_message.edit_text(msg, reply_markup=back_kb("menu_shop", lang), disable_web_page_preview=True, parse_mode='HTML')


# ==============================================================================
# 15. USER DASHBOARD, PROFILE, TICKETS, TUTORIALS
# ==============================================================================
@dp.callback_query(F.data == "menu_vip_dash")
async def vip_dashboard(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    u = db_query("SELECT balance, is_vip, vip_since FROM users WHERE user_id=?", (call.from_user.id,), fetchone=True)
    is_vip = bool(u[1]) if u else False
    bal = safe_float(u[0]) if u else 0.0
    status_str = f"{get_emoji('check_icon')} Active" if is_vip else f"{get_emoji('info_icon')} Inactive"
    text = get_ui_text("vip_menu", lang=lang, vip_status=status_str)
    kb_rows = []
    if is_vip:
        text += f"\n{get_emoji('joined_grid')} <b>Since:</b> {u[2]}"
    else:
        text += f"\n\n{get_emoji('wallet')} <b>Balance:</b> {fmt_curr(bal)}"
        if bal >= VIP_PRICE_INR:
            kb_rows.append([btn(f"VIP ({fmt_curr(VIP_PRICE_INR)})", callback_data="execute_vip_upgrade", icon_custom_emoji_id=get_emoji_icon("vip"))])
        else:
            kb_rows.append([btn(tr("btn_add_balance", lang), callback_data="menu_add_balance", icon_custom_emoji_id=get_emoji_icon("add_balance"))])
    kb_rows.append([btn(tr("btn_back", lang), callback_data="back_main", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data == "execute_vip_upgrade")
async def execute_vip_upgrade(call: CallbackQuery):
    u = db_query("SELECT balance, is_vip FROM users WHERE user_id=?", (call.from_user.id,), fetchone=True)
    if not u or u[1]:
        return await call.answer("Already VIP!", show_alert=True)
    if u[0] < VIP_PRICE_INR:
        return await call.answer("Insufficient balance!", show_alert=True)
    db_query("UPDATE users SET balance=?, is_vip=1, vip_since=? WHERE user_id=?", (u[0] - VIP_PRICE_INR, datetime.now().strftime("%Y-%m-%d"), call.from_user.id))
    await call.answer("VIP Activated!", show_alert=True)
    await vip_dashboard(call)


@dp.callback_query(F.data == "menu_reseller_dash")
async def reseller_dashboard(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    u = db_query("SELECT balance, is_reseller, reseller_since, total_saved FROM users WHERE user_id=?", (call.from_user.id,), fetchone=True)
    system_status = get_setting("reseller_system_status", "ON")
    setup_fee = safe_float(get_setting("reseller_setup_fee", "200.0"))
    min_balance = safe_float(get_setting("reseller_min_balance", "500.0"))

    if u and u[1]:
        text = f"{get_emoji('reseller')} <b>RESELLER DASHBOARD</b>\n\n{get_emoji('check_icon')} Active\n{get_emoji('joined_grid')} Since: {u[2]}\n{get_emoji('money_icon')} Saved: {fmt_curr(safe_float(u[3]))}"
        await call.message.edit_text(text, reply_markup=back_kb("back_main", lang), parse_mode='HTML')
        return
    if system_status == "OFF":
        return await call.answer("Reseller registration is OFF.", show_alert=True)

    bal = safe_float(u[0]) if u else 0.0
    text = f"{get_emoji('reseller')} <b>RESELLER</b>\n\nMin Balance: <b>{fmt_curr(min_balance)}</b>\nSetup Fee: <b>{fmt_curr(setup_fee)}</b>\n{get_emoji('wallet')} {fmt_curr(bal)}"
    kb_rows = []
    if bal >= min_balance:
        kb_rows.append([btn(f"{fmt_curr(setup_fee)}", callback_data="execute_reseller_upgrade", icon_custom_emoji_id=get_emoji_icon("reseller"))])
    else:
        kb_rows.append([btn(tr("btn_add_balance", lang), callback_data="menu_add_balance", icon_custom_emoji_id=get_emoji_icon("add_balance"))])
    kb_rows.append([btn(tr("btn_back", lang), callback_data="back_main", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data == "execute_reseller_upgrade")
async def execute_reseller_upgrade(call: CallbackQuery):
    setup_fee = safe_float(get_setting("reseller_setup_fee", "200.0"))
    min_balance = safe_float(get_setting("reseller_min_balance", "500.0"))
    u = db_query("SELECT balance, is_reseller FROM users WHERE user_id=?", (call.from_user.id,), fetchone=True)
    if not u or u[1]:
        return await call.answer("Already Reseller!", show_alert=True)
    if u[0] < min_balance:
        return await call.answer("Insufficient balance!", show_alert=True)
    db_query("UPDATE users SET balance=?, is_reseller=1, reseller_since=?, account_type='Reseller' WHERE user_id=?", (u[0] - setup_fee, datetime.now().strftime("%Y-%m-%d"), call.from_user.id))
    await call.answer("Reseller Activated!", show_alert=True)
    await reseller_dashboard(call)


@dp.callback_query(F.data == "menu_profile")
async def show_profile(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    u = db_query("SELECT user_id, first_name, account_type, balance, orders_count, spent, joined_date, is_reseller, reseller_since, total_saved, is_vip FROM users WHERE user_id=?", (call.from_user.id,), fetchone=True)
    if not u:
        return await call.answer("Profile not found.", show_alert=True)
    tags = []
    if u[7]:
        tags.append(f"{get_emoji('reseller')} Reseller")
    if u[10]:
        tags.append(f"{get_emoji('vip')} VIP")
    type_str = " | ".join(tags) if tags else f"{get_emoji('regular_user')} Regular"
    orders = db_query("SELECT delivered_key FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10", (call.from_user.id,), fetchall=True) or []
    hist_lines = "\n".join([f"{get_emoji('redeem_icon')} <code>{o[0]}</code>" for o in orders]) if orders else f"{get_emoji('info_icon')} <i>No purchases yet.</i>"

    text = (
        f"{get_emoji('grid_id')} <b>ID:</b> <code>{u[0]}</code>\n"
        f"{get_emoji('name')} <b>Name:</b> {u[1]}\n"
        f"{get_emoji('account_level')} <b>Level:</b> {type_str}\n"
        f"{get_emoji('language')} <b>Language:</b> {SUPPORTED_LANGUAGES.get(lang, lang)}\n"
        f"{get_emoji('wallet')} <b>Balance:</b> {fmt_curr(safe_float(u[3]))}\n"
        f"{get_emoji('total_orders')} <b>Orders:</b> {u[4]} | {get_emoji('total_spent')} <b>Spent:</b> {fmt_curr(safe_float(u[5]))}\n"
        f"{get_emoji('joined_grid')} <b>Joined:</b> {u[6]}\n\n"
        f"{get_emoji('history')} <b>PURCHASE HISTORY</b>\n{hist_lines}"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn(tr("btn_redeem", lang), callback_data="redeem_coupon", icon_custom_emoji_id=get_emoji_icon("redeem_icon"))],
        [btn(tr("btn_language", lang), callback_data="menu_language", icon_custom_emoji_id=get_emoji_icon("language"))],
        [btn(tr("btn_back", lang), callback_data="back_main", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(text, reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "redeem_coupon")
async def redeem_coupon_start(call: CallbackQuery, state: FSMContext):
    lang = get_user_lang(call.from_user.id)
    await call.message.edit_text(f"{get_emoji('redeem_icon')} <b>Promo Code:</b>", reply_markup=back_kb("menu_profile", lang), parse_mode='HTML')
    await state.set_state(UserStates.wait_for_redeem)


@dp.message(UserStates.wait_for_redeem)
async def process_redeem(m: Message, state: FSMContext):
    lang = get_user_lang(m.from_user.id)
    code = m.text.strip().upper()
    user_id = m.from_user.id
    if db_query("SELECT * FROM redeemed WHERE user_id=? AND code=?", (user_id, code), fetchone=True):
        await m.answer(f"{get_emoji('info_icon')} Already redeemed!", reply_markup=main_menu_kb(user_id, lang), parse_mode='HTML')
        await state.clear()
        return
    coupon = db_query("SELECT amount, uses_left FROM coupons WHERE code=?", (code,), fetchone=True)
    if not coupon or coupon[1] <= 0:
        await m.answer(f"{get_emoji('shield_icon')} Invalid or expired code!", reply_markup=main_menu_kb(user_id, lang), parse_mode='HTML')
    else:
        db_query("UPDATE users SET balance = balance + ? WHERE user_id=?", (coupon[0], user_id))
        db_query("UPDATE coupons SET uses_left = uses_left - 1 WHERE code=?", (code,))
        db_query("INSERT INTO redeemed (user_id, code) VALUES (?, ?)", (user_id, code))
        await m.answer(f"{get_emoji('check_icon')} Added {fmt_curr(coupon[0])}!", reply_markup=main_menu_kb(user_id, lang), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "menu_how_to")
async def tutorial_system(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    video_link = get_setting("how_to_video", "None")
    text = (
        f"{get_emoji('tutorial')} <b><u>TUTORIALS & GUIDE</u></b>\n\n"
        f"{get_emoji('add_balance')} 1. Add Balance\n"
        f"{get_emoji('product_store')} 2. Product Store\n"
        f"{get_emoji('redeem_icon')} 3. Instant Key"
    )
    kb_rows = []
    if video_link and video_link != "None":
        kb_rows.append([btn(tr("btn_watch_video", lang), url=video_link, icon_custom_emoji_id=get_emoji_icon("tutorial"))])
    kb_rows.append([btn(tr("btn_back", lang), callback_data="back_main", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data == "menu_support")
async def support_center(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    telegram_link = get_setting("support_telegram", "https://t.me/YourSupport")
    whatsapp_link = get_setting("support_whatsapp", "https://wa.me/YourNumber")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn(tr("btn_contact_tg", lang), url=telegram_link, icon_custom_emoji_id=get_emoji_icon("telegram"))],
        [btn(tr("btn_contact_wa", lang), url=whatsapp_link, icon_custom_emoji_id=get_emoji_icon("whatsapp"))],
        [btn(tr("btn_open_ticket", lang), callback_data="open_ticket", icon_custom_emoji_id=get_emoji_icon("support")), btn(tr("btn_my_tickets", lang), callback_data="my_tickets", icon_custom_emoji_id=get_emoji_icon("history"))],
        [btn(tr("btn_back", lang), callback_data="back_main", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(f"{get_emoji('support')} <b>SUPPORT CENTER</b>", reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "my_tickets")
async def view_my_tickets(call: CallbackQuery):
    lang = get_user_lang(call.from_user.id)
    tickets = db_query("SELECT id, message, status, created_at FROM tickets WHERE user_id=? ORDER BY id DESC LIMIT 5", (call.from_user.id,), fetchall=True)
    if not tickets:
        return await call.message.edit_text(f"{get_emoji('info_icon')} No tickets found.", reply_markup=back_kb("menu_support", lang), parse_mode='HTML')
    text = f"{get_emoji('history')} <b>TICKETS</b>\n\n" + "\n".join([f"{get_emoji('support')} #{t[0]} [{t[2]}] ({t[3]}): {t[1][:80]}" for t in tickets])
    await call.message.edit_text(text, reply_markup=back_kb("menu_support", lang), parse_mode='HTML')


@dp.callback_query(F.data == "open_ticket")
async def open_ticket_start(call: CallbackQuery, state: FSMContext):
    lang = get_user_lang(call.from_user.id)
    await call.message.edit_text(f"{get_emoji('support')} <b>Message:</b>", reply_markup=back_kb("menu_support", lang), parse_mode='HTML')
    await state.set_state(UserStates.wait_for_ticket)


@dp.message(UserStates.wait_for_ticket)
async def process_ticket(m: Message, state: FSMContext):
    lang = get_user_lang(m.from_user.id)
    db_query("INSERT INTO tickets (user_id, message, created_at) VALUES (?, ?, ?)", (m.from_user.id, m.text, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    await m.answer(f"{get_emoji('check_icon')} Ticket submitted!", reply_markup=main_menu_kb(m.from_user.id, lang), parse_mode='HTML')
    try:
        await bot.send_message(ADMIN_ID, f"{get_emoji('support')} <b>NEW TICKET</b> from <code>{m.from_user.id}</code>:\n{m.text}", parse_mode='HTML')
    except Exception:
        pass
    await state.clear()


# ==============================================================================
# 18–24. ADMIN PANEL (INCLUDING SAVE & RESTORE ALL DATA)
# ==============================================================================
@dp.message(Command("admin"))
async def admin_panel(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await state.clear()
    await message.answer(
        f"{get_emoji('shield_icon')} <b>Admin Terminal</b>\n"
        f"{get_emoji('money_icon')} <b>USD Rate:</b> 1 USD = ₹{get_usd_rate():.2f}\n"
        f"{get_emoji('wallet')} <b>Binance ID:</b> <code>{get_binance_id()}</code>",
        reply_markup=admin_kb(),
        parse_mode='HTML'
    )


@dp.callback_query(F.data == "admin_panel_back")
async def back_to_admin(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.clear()
    await call.message.edit_text(
        f"{get_emoji('shield_icon')} <b>Admin Terminal</b>\n"
        f"{get_emoji('money_icon')} <b>USD Rate:</b> 1 USD = ₹{get_usd_rate():.2f}\n"
        f"{get_emoji('wallet')} <b>Binance ID:</b> <code>{get_binance_id()}</code>",
        reply_markup=admin_kb(),
        parse_mode='HTML'
    )


@dp.callback_query(F.data == "admin_edit_usd_rate")
async def admin_edit_usd_rate_start(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await call.message.edit_text(
        f"{get_emoji('money_icon')} <b>Edit USD Rate</b>\n"
        f"Current Rate: <b>1 USD = ₹{get_usd_rate():.2f}</b>\n\n"
        f"Enter new INR value per 1 USD (e.g. <code>98.5</code>):",
        reply_markup=admin_back_kb(),
        parse_mode='HTML'
    )
    await state.set_state(AdminStates.wait_for_usd_rate)


@dp.message(AdminStates.wait_for_usd_rate)
async def admin_save_usd_rate(m: Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID:
        return
    try:
        rate = float((m.text or "").strip())
        if rate <= 0:
            return await m.answer(f"{get_emoji('shield_icon')} Rate must be greater than 0.", reply_markup=admin_back_kb(), parse_mode='HTML')
        set_setting("usd_rate", str(round(rate, 2)))
        await state.clear()
        await m.answer(
            f"{get_emoji('check_icon')} <b>USD Rate Updated!</b>\nNew Rate: <b>1 USD = ₹{rate:.2f}</b>",
            reply_markup=admin_kb(),
            parse_mode='HTML'
        )
    except ValueError:
        await m.answer(f"{get_emoji('shield_icon')} Enter a valid number (e.g. <code>97.5</code>).", reply_markup=admin_back_kb(), parse_mode='HTML')


@dp.callback_query(F.data == "admin_set_binance_id")
async def admin_set_binance_id_start(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await call.message.edit_text(
        f"{get_emoji('wallet')} <b>Set / Edit Binance ID</b>\n"
        f"Current Binance ID: <code>{get_binance_id()}</code>\n\n"
        f"Send your new <b>Binance Pay ID / Binance ID</b>:",
        reply_markup=admin_back_kb(),
        parse_mode='HTML'
    )
    await state.set_state(AdminStates.wait_for_binance_id)


@dp.message(AdminStates.wait_for_binance_id)
async def admin_save_binance_id(m: Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID:
        return
    bid = (m.text or "").strip()
    if len(bid) < 2:
        return await m.answer(f"{get_emoji('shield_icon')} Enter a valid Binance ID.", reply_markup=admin_back_kb(), parse_mode='HTML')
    set_setting("binance_id", bid)
    set_setting("binance_address", bid)
    await state.clear()
    await m.answer(
        f"{get_emoji('check_icon')} <b>Binance ID Saved!</b>\nActive Binance ID: <code>{bid}</code>",
        reply_markup=admin_kb(),
        parse_mode='HTML'
    )


@dp.callback_query(F.data == "admin_save_all_data")
async def admin_save_all_data(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    await call.answer("Saving all data...", show_alert=False)
    try:
        _, json_path, counts = save_all_data_snapshot()
        with open(json_path, "rb") as f:
            doc = BufferedInputFile(f.read(), filename=os.path.basename(json_path))
        summary = (
            f"{get_emoji('check_icon')} <b>ALL DATA SAVED!</b>\n"
            f"{get_emoji('profile')} Users: <b>{counts.get('users', 0)}</b>\n"
            f"{get_emoji('product_store')} Products: <b>{counts.get('products', 0)}</b>\n"
            f"{get_emoji('redeem_icon')} Keys: <b>{counts.get('product_keys', 0)}</b>\n"
            f"{get_emoji('history')} Orders: <b>{counts.get('orders', 0)}</b>\n"
            f"{get_emoji('wallet')} Transactions: <b>{counts.get('transactions', 0)}</b>"
        )
        await call.message.answer_document(document=doc, caption=summary, parse_mode='HTML')
    except Exception as e:
        logger.error(f"Save all data failed: {e}")
        await call.message.answer(f"Failed: <code>{e}</code>", reply_markup=admin_back_kb(), parse_mode='HTML')


@dp.callback_query(F.data == "admin_restore_data")
async def admin_restore_data_start(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.set_state(AdminStates.wait_for_restore_file)
    await call.message.edit_text(
        f"{get_emoji('check_icon')} <b>RESTORE ALL DATA</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{get_emoji('point_down')} Send the <b>Save All Data</b> backup file (<code>.json</code> or <code>.db</code>) as a document now.\n\n"
        f"{get_emoji('info_icon')} Bot will automatically detect and merge:\n"
        f"• All users & balances\n"
        f"• All orders & payment history\n"
        f"• Products, keys, coupons & settings",
        reply_markup=admin_back_kb(),
        parse_mode='HTML'
    )


@dp.message(AdminStates.wait_for_restore_file, F.document)
async def admin_process_restore_file(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return

    doc = message.document
    fname = doc.file_name or "backup.json"
    if not (fname.lower().endswith(".json") or fname.lower().endswith(".db")):
        return await message.answer(
            f"{get_emoji('shield_icon')} Please send a valid <code>.json</code> or <code>.db</code> backup file.",
            reply_markup=admin_back_kb(),
            parse_mode='HTML'
        )

    os.makedirs(BACKUP_DIR, exist_ok=True)
    temp_path = os.path.join(BACKUP_DIR, f"incoming_{int(time.time())}_{fname}")

    status_msg = await message.answer(f"{get_emoji('info_icon')} <b>Detecting & restoring data...</b>", parse_mode='HTML')
    try:
        tg_file = await bot.get_file(doc.file_id)
        await bot.download_file(tg_file.file_path, destination=temp_path)
        result = restore_from_uploaded_file(temp_path, fname)
        st = result["stats"]
        await state.clear()

        report = (
            f"{get_emoji('check_icon')} <b>DATA RESTORED & MERGED!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{get_emoji('info_icon')} <b>Mode:</b> <code>{result['mode']}</code>\n"
            f"{get_emoji('profile')} <b>New Users Added:</b> <b>{st['users_added']}</b>\n"
            f"{get_emoji('wallet')} <b>Existing Users Merged:</b> <b>{st['users_merged']}</b>\n"
            f"{get_emoji('history')} <b>Orders Imported:</b> <b>{st['orders_imported']}</b>\n"
            f"{get_emoji('upi')} <b>Transactions Imported:</b> <b>{st['transactions_imported']}</b>\n"
            f"{get_emoji('product_store')} <b>Products Imported:</b> <b>{st['products_imported']}</b>\n"
            f"{get_emoji('redeem_icon')} <b>Keys Imported:</b> <b>{st['keys_imported']}</b>\n"
            f"{get_emoji('check_icon')} <b>Coupons Imported:</b> <b>{st['coupons_imported']}</b>"
        )
        await status_msg.edit_text(report, reply_markup=admin_kb(), parse_mode='HTML')
    except Exception as e:
        logger.error(f"Restore failed: {e}")
        await status_msg.edit_text(
            f"{get_emoji('shield_icon')} <b>Restore Failed!</b>\n<code>{e}</code>",
            reply_markup=admin_back_kb(),
            parse_mode='HTML'
        )
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass


@dp.message(AdminStates.wait_for_restore_file)
async def admin_expect_restore_file(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer(
        f"{get_emoji('info_icon')} Please send the backup file as a <b>Document</b> (<code>.json</code> or <code>.db</code>).",
        reply_markup=admin_back_kb(),
        parse_mode='HTML'
    )


@dp.callback_query(F.data == "admin_toggle_vip_sys")
async def toggle_vip_sys(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    current = get_setting("vip_status", "OFF")
    set_setting("vip_status", "ON" if current == "OFF" else "OFF")
    await call.message.edit_reply_markup(reply_markup=admin_kb())


@dp.callback_query(F.data == "admin_toggle_bot")
async def toggle_bot(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    current = get_setting("bot_status", "ON")
    set_setting("bot_status", "OFF" if current == "ON" else "ON")
    await call.message.edit_reply_markup(reply_markup=admin_kb())


@dp.callback_query(F.data == "admin_view_stats")
async def admin_dashboard_stats(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    t_users = db_query("SELECT COUNT(*) FROM users", fetchone=True)[0]
    t_resellers = db_query("SELECT COUNT(*) FROM users WHERE is_reseller=1", fetchone=True)[0]
    t_vip = db_query("SELECT COUNT(*) FROM users WHERE is_vip=1", fetchone=True)[0]
    t_prods = db_query("SELECT COUNT(*) FROM products", fetchone=True)[0]
    t_keys = db_query("SELECT COUNT(*) FROM product_keys WHERE is_used=0", fetchone=True)[0]
    t_rev = safe_float(db_query("SELECT SUM(spent) FROM users", fetchone=True)[0], 0.0)
    msg = (
        f"{get_emoji('global_stats')} <b>BOT STATISTICS</b>\n━━━━━━━━━━━━━━━━━━\n"
        f"{get_emoji('profile')} Users: <b>{t_users}</b> | {get_emoji('reseller')} Resellers: <b>{t_resellers}</b> | {get_emoji('vip')} VIP: <b>{t_vip}</b>\n"
        f"{get_emoji('product_store')} Products: <b>{t_prods}</b> | {get_emoji('redeem_icon')} Keys: <b>{t_keys}</b>\n"
        f"{get_emoji('money_icon')} Revenue: <b>{fmt_curr(t_rev)}</b>"
    )
    await call.message.edit_text(msg, reply_markup=admin_back_kb(), parse_mode='HTML')


@dp.callback_query(F.data == "admin_user_control_start")
async def admin_user_control_start(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("Download Full User List", callback_data="admin_download_userlist", icon_custom_emoji_id=get_emoji_icon("history"))],
        [btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(f"{get_emoji('profile')} <b>User Control</b>\nEnter <b>User ID</b> or <b>@Username</b>:", reply_markup=kb, parse_mode='HTML')
    await state.set_state(AdminStates.manage_target_user)


@dp.callback_query(F.data == "admin_download_userlist")
async def admin_download_userlist(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    users = db_query("SELECT username, user_id, phone, balance, orders_count, is_vip, is_reseller, language FROM users", fetchall=True)
    if not users:
        return await call.answer("No users found.", show_alert=True)
    lines = ["FULL USER LIST", "=" * 80]
    for u in users:
        lines.append(f"UID: {u[1]} | UNAME: {u[0] or 'None'} | LANG: {u[7] or 'en'} | BAL: ₹{safe_float(u[3]):.2f} | BUY: {u[4]} | VIP: {'YES' if u[5] else 'NO'} | RES: {'YES' if u[6] else 'NO'}")
    doc = BufferedInputFile("\n".join(lines).encode("utf-8"), filename=f"users_{datetime.now().strftime('%Y%m%d')}.txt")
    await call.message.answer_document(document=doc, caption="User list exported.")
    await call.answer()


@dp.message(AdminStates.manage_target_user)
async def process_user_lookup(m: Message, state: FSMContext):
    target = (m.text or "").strip().lstrip("@")
    user_q = db_query("SELECT user_id, first_name, username, balance, is_reseller, orders_count, spent, joined_date, is_banned, warnings, is_vip FROM users WHERE user_id=? OR username=? COLLATE NOCASE", (target, target), fetchone=True)
    if not user_q:
        return await m.answer("User not found.", reply_markup=admin_back_kb(), parse_mode='HTML')
    u_id, u_name, u_user, bal, is_res, orders, spent, joined, is_banned, warnings, is_vip = user_q
    await state.update_data(target_u_id=u_id)
    text = (
        f"{get_emoji('profile')} <b>{u_name}</b> (@{u_user or 'None'})\n"
        f"{get_emoji('grid_id')} <code>{u_id}</code> | {'BANNED' if is_banned else 'ACTIVE'}\n"
        f"{get_emoji('wallet')} {fmt_curr(safe_float(bal))} | {get_emoji('total_orders')} {orders} | {get_emoji('total_spent')} {fmt_curr(safe_float(spent))}"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("Add Funds", callback_data=f"usrctrl_add_{u_id}", icon_custom_emoji_id=get_emoji_icon("add_balance")), btn("Minus Funds", callback_data=f"usrctrl_min_{u_id}", icon_custom_emoji_id=get_emoji_icon("money_icon"))],
        [btn("Unban" if is_banned else "Ban", callback_data=f"usrctrl_ban_{u_id}", icon_custom_emoji_id=get_emoji_icon("shield_icon")), btn("Warn", callback_data=f"usrctrl_warn_{u_id}", icon_custom_emoji_id=get_emoji_icon("info_icon"))],
        [btn("Remove VIP" if is_vip else "Give VIP", callback_data=f"usrctrl_vip_{u_id}", icon_custom_emoji_id=get_emoji_icon("vip"))],
        [btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await m.answer(text, reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data.startswith("usrctrl_"))
async def handle_user_actions(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    _, action, u_id_str = call.data.split("_", 2)
    u_id = int(u_id_str)
    await state.update_data(target_u_id=u_id)
    if action == "ban":
        cur = db_query("SELECT is_banned FROM users WHERE user_id=?", (u_id,), fetchone=True)[0]
        if cur == 0:
            kb = InlineKeyboardMarkup(inline_keyboard=[[btn("Confirm Ban", callback_data=f"confirm_ban_{u_id}", icon_custom_emoji_id=get_emoji_icon("shield_icon")), btn("Cancel", callback_data="admin_user_control_start", icon_custom_emoji_id=get_emoji_icon("back"))]])
            await call.message.edit_text(f"Ban user <code>{u_id}</code>?", reply_markup=kb, parse_mode='HTML')
            await state.set_state(AdminStates.confirm_ban)
        else:
            db_query("UPDATE users SET is_banned=0 WHERE user_id=?", (u_id,))
            await call.answer("User unbanned!", show_alert=True)
    elif action == "vip":
        cur = db_query("SELECT is_vip FROM users WHERE user_id=?", (u_id,), fetchone=True)[0]
        if cur == 1:
            db_query("UPDATE users SET is_vip=0 WHERE user_id=?", (u_id,))
            await call.answer("VIP Removed!", show_alert=True)
        else:
            db_query("UPDATE users SET is_vip=1, vip_since=? WHERE user_id=?", (datetime.now().strftime("%Y-%m-%d"), u_id))
            await call.answer("VIP Granted!", show_alert=True)
    elif action == "add":
        await call.message.edit_text("Enter amount to <b>ADD</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
        await state.set_state(AdminStates.wait_for_add_money)
    elif action == "min":
        await call.message.edit_text("Enter amount to <b>DEDUCT</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
        await state.set_state(AdminStates.wait_for_minus_money)
    elif action == "warn":
        await call.message.edit_text("Type warning message:", reply_markup=admin_back_kb(), parse_mode='HTML')
        await state.set_state(AdminStates.wait_for_warning)


@dp.callback_query(F.data.startswith("confirm_ban_"))
async def confirm_ban(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    u_id = int(call.data.split("_")[2])
    db_query("UPDATE users SET is_banned=1 WHERE user_id=?", (u_id,))
    await state.clear()
    await call.answer("User banned!", show_alert=True)
    await back_to_admin(call, state)


@dp.message(AdminStates.wait_for_add_money)
async def exec_add_money(m: Message, state: FSMContext):
    try:
        amt = float(m.text)
        u_id = (await state.get_data())['target_u_id']
        db_query("UPDATE users SET balance = balance + ? WHERE user_id=?", (amt, u_id))
        await m.answer(f"{get_emoji('check_icon')} Added {fmt_curr(amt)} to <code>{u_id}</code>.", reply_markup=admin_kb(), parse_mode='HTML')
        await state.clear()
    except ValueError:
        await m.answer("Enter a valid number.")


@dp.message(AdminStates.wait_for_minus_money)
async def exec_minus_money(m: Message, state: FSMContext):
    try:
        amt = float(m.text)
        u_id = (await state.get_data())['target_u_id']
        db_query("UPDATE users SET balance = MAX(balance - ?, 0) WHERE user_id=?", (amt, u_id))
        await m.answer(f"{get_emoji('check_icon')} Deducted {fmt_curr(amt)} from <code>{u_id}</code>.", reply_markup=admin_kb(), parse_mode='HTML')
        await state.clear()
    except ValueError:
        await m.answer("Enter a valid number.")


@dp.message(AdminStates.wait_for_warning)
async def exec_warn_user(m: Message, state: FSMContext):
    u_id = (await state.get_data())['target_u_id']
    db_query("UPDATE users SET warnings = warnings + 1 WHERE user_id=?", (u_id,))
    try:
        await bot.send_message(u_id, f"{get_emoji('shield_icon')} <b>ADMIN WARNING:</b>\n\n{m.text}", parse_mode='HTML')
    except Exception:
        pass
    await m.answer(f"{get_emoji('check_icon')} Warning sent to <code>{u_id}</code>.", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


# --- Add Product ---
@dp.callback_query(F.data == "admin_add_prod")
async def add_prod_start(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    kb_rows = [[btn(cat, callback_data=make_cb("addprod_cat_", cat), icon_custom_emoji_id=get_category_emoji(cat))] for cat in FIXED_CATEGORIES]
    kb_rows.append([btn("Cancel", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text("<b>Step 1:</b> Choose <b>Category</b>:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data.startswith("addprod_cat_"))
async def add_prod_category_selected(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.update_data(cat=resolve_cb(call.data, "addprod_cat_"))
    await call.message.edit_text("<b>Step 2:</b> Enter <b>PANEL NAME</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.add_prod_panel_name)


@dp.message(AdminStates.add_prod_panel_name)
async def add_prod_panel_name(m: Message, state: FSMContext):
    await state.update_data(panel_name=m.text.strip())
    await m.answer("<b>Step 3:</b> Enter <b>PACKAGE NAME</b>:", parse_mode='HTML')
    await state.set_state(AdminStates.add_prod_name)


@dp.message(AdminStates.add_prod_name)
async def add_prod_name(m: Message, state: FSMContext):
    await state.update_data(name=m.text.strip())
    await m.answer("Enter <b>Validity</b>:", parse_mode='HTML')
    await state.set_state(AdminStates.add_prod_validity)


@dp.message(AdminStates.add_prod_validity)
async def add_prod_validity(m: Message, state: FSMContext):
    await state.update_data(validity=m.text.strip())
    await m.answer("Enter <b>Device Limit</b>:", parse_mode='HTML')
    await state.set_state(AdminStates.add_prod_device_limit)


@dp.message(AdminStates.add_prod_device_limit)
async def add_prod_device_limit(m: Message, state: FSMContext):
    await state.update_data(device_limit=m.text.strip())
    await m.answer("Enter <b>User Price (₹)</b>:", parse_mode='HTML')
    await state.set_state(AdminStates.add_prod_price)


@dp.message(AdminStates.add_prod_price)
async def add_prod_price(m: Message, state: FSMContext):
    try:
        await state.update_data(price=float(m.text.strip()))
        await m.answer("Enter <b>Reseller Price (₹)</b>:", parse_mode='HTML')
        await state.set_state(AdminStates.add_prod_reseller_price)
    except ValueError:
        await m.answer("Enter a valid number.")


@dp.message(AdminStates.add_prod_reseller_price)
async def add_prod_reseller_price(m: Message, state: FSMContext):
    try:
        await state.update_data(reseller_price=float(m.text.strip()))
        await m.answer("Enter <b>APK Download Link</b> (or type <code>none</code>):", parse_mode='HTML')
        await state.set_state(AdminStates.add_prod_apk)
    except ValueError:
        await m.answer("Enter a valid number.")


@dp.message(AdminStates.add_prod_apk)
async def add_prod_apk(m: Message, state: FSMContext):
    await state.update_data(apk="" if m.text.strip().lower() == "none" else m.text.strip())
    await m.answer("Enter <b>Reseller Product PID</b> (or type <code>none</code>):", parse_mode='HTML')
    await state.set_state(AdminStates.add_prod_pid)


@dp.message(AdminStates.add_prod_pid)
async def add_prod_pid(m: Message, state: FSMContext):
    pid = "" if m.text.strip().lower() == "none" else m.text.strip()
    await state.update_data(product_pid=pid)
    await m.answer("Enter <b>API Duration String</b> (or <code>none</code>):", parse_mode='HTML')
    await state.set_state(AdminStates.add_prod_duration)


@dp.message(AdminStates.add_prod_duration)
async def add_prod_duration(m: Message, state: FSMContext):
    dur = "" if m.text.strip().lower() == "none" else m.text.strip()
    await state.update_data(duration_string=dur)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("V2 / Direct Key", callback_data="keytype_V2"), btn("V1 / Device-Lock", callback_data="keytype_V1")]
    ])
    await m.answer("Select <b>Key Type</b>:", reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data.startswith("keytype_"))
async def add_prod_key_type(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.update_data(key_type=call.data.split("_", 1)[1])
    kb = InlineKeyboardMarkup(inline_keyboard=[[btn("Skip Local Keys (API-only)", callback_data="skip_local_keys", icon_custom_emoji_id=get_emoji_icon("back"))]])
    await call.message.edit_text("Paste <b>Keys</b> (1 per line) or tap Skip:", reply_markup=kb, parse_mode='HTML')
    await state.set_state(AdminStates.add_prod_keys)
    await call.answer()


def _persist_new_product(data: Dict[str, Any], keys: List[str]) -> int:
    conn = sqlite3.connect(DB_FILE)
    try:
        c = conn.cursor()
        c.execute(
            "INSERT INTO products (category, panel_name, name, price_inr, reseller_price, stock, apk_link, validity, device_limit, product_pid, duration_string, key_type, is_active) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
            (
                data['cat'], data['panel_name'], data['name'], data['price'], data['reseller_price'],
                len(keys), data['apk'], data['validity'], data['device_limit'],
                data.get('product_pid', ''), data.get('duration_string', ''), data.get('key_type', 'V2')
            )
        )
        prod_id = c.lastrowid
        for k in keys:
            c.execute("INSERT INTO product_keys (product_id, key_text, is_used) VALUES (?, ?, 0)", (prod_id, k))
        conn.commit()
        return prod_id
    finally:
        conn.close()


@dp.message(AdminStates.add_prod_keys)
async def add_prod_keys(m: Message, state: FSMContext):
    raw = (m.text or "").strip()
    keys = [] if raw.lower() in {"none", "skip", "no", "0", "-"} else [k.strip() for k in raw.splitlines() if k.strip()]
    data = await state.get_data()
    _persist_new_product(data, keys)
    await m.answer(f"{get_emoji('check_icon')} <b>Product Added!</b>\n{data['cat']} -> {data['panel_name']} -> {data['name']}\nStock: {len(keys)}", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "skip_local_keys", AdminStates.add_prod_keys)
async def skip_local_keys(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    data = await state.get_data()
    _persist_new_product(data, [])
    await call.message.edit_text(f"{get_emoji('check_icon')} <b>API Product Added!</b>\n{data['cat']} -> {data['panel_name']} -> {data['name']}", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()
    await call.answer()


# --- Manage Products (Paginated) ---
@dp.callback_query(F.data == "admin_manage_prods")
@dp.callback_query(F.data.startswith("admin_manage_prods_page_"))
async def admin_manage_prods(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return

    page = 0
    if call.data.startswith("admin_manage_prods_page_"):
        try:
            page = max(0, int(call.data.rsplit("_", 1)[1]))
        except ValueError:
            page = 0

    per_page = 8
    prods = db_query("SELECT id, name, category, panel_name, stock, is_active FROM products ORDER BY id DESC", fetchall=True) or []
    if not prods:
        return await call.message.edit_text("No products in database.", reply_markup=admin_back_kb(), parse_mode='HTML')

    total_pages = (len(prods) - 1) // per_page + 1
    page = min(page, total_pages - 1)
    start = page * per_page
    end = start + per_page
    page_prods = prods[start:end]

    kb_rows = []
    for p in page_prods:
        panel_name = p[3] or "General"
        emo = get_emoji_icon("check_icon") if p[5] else get_emoji_icon("shield_icon")
        kb_rows.append([btn(f"[{p[2]}] {panel_name} - {p[1]} (Stock: {p[4] or 0})", callback_data=f"admin_view_p_{p[0]}", icon_custom_emoji_id=emo)])

    nav_row = []
    if page > 0:
        nav_row.append(btn("Prev", callback_data=f"admin_manage_prods_page_{page - 1}", icon_custom_emoji_id=get_emoji_icon("back")))
    if end < len(prods):
        nav_row.append(btn("Next", callback_data=f"admin_manage_prods_page_{page + 1}", icon_custom_emoji_id=get_emoji_icon("point_down")))
    if nav_row:
        kb_rows.append(nav_row)

    kb_rows.append([btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(
        f"{get_emoji('product_store')} <b>Manage Products:</b> Page {page + 1}/{total_pages}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
        parse_mode='HTML'
    )


@dp.callback_query(F.data.startswith("admin_view_p_"))
async def admin_view_product_cb(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    p_id = int(call.data.split("_")[3])
    await render_product_detail(call, p_id)


async def render_product_detail(call: CallbackQuery, p_id: int):
    sync_product_stock(p_id)
    prod = db_query("SELECT * FROM products WHERE id=?", (p_id,), fetchone=True)
    if not prod:
        return await call.answer("Product not found!", show_alert=True)

    panel_name = prod[2] or "General"
    price_inr = safe_float(prod[4])
    reseller_price = safe_float(prod[5])
    text = (
        f"{get_emoji('product_store')} <b>PRODUCT DETAILS</b>\n━━━━━━━━━━━━━━━━━━\n"
        f"<b>ID:</b> <code>{prod[0]}</code>\n"
        f"<b>Category:</b> {prod[1]}\n"
        f"<b>Panel Name:</b> {panel_name}\n"
        f"<b>Package:</b> {prod[3]}\n"
        f"<b>User Price:</b> {fmt_curr(price_inr)}\n"
        f"<b>Reseller Price:</b> {fmt_curr(reseller_price)}\n"
        f"<b>Stock:</b> {prod[6] or 0}\n"
        f"<b>Validity:</b> {prod[8]} | <b>Limit:</b> {prod[9]}\n"
        f"<b>Status:</b> {'Active' if prod[10] else 'Hidden'}"
    )
    toggle_text = "Hide Product" if prod[10] else "Unhide Product"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("Edit Category", callback_data=f"edit_p_{p_id}_cat"), btn("Edit Panel Name", callback_data=f"edit_p_{p_id}_panel_name")],
        [btn("Edit Package", callback_data=f"edit_p_{p_id}_name"), btn("Edit Price", callback_data=f"edit_p_{p_id}_price")],
        [btn("Edit R-Price", callback_data=f"edit_p_{p_id}_rprice"), btn("Edit Validity", callback_data=f"edit_p_{p_id}_validity")],
        [btn("Edit Device", callback_data=f"edit_p_{p_id}_device"), btn("Edit APK", callback_data=f"edit_p_{p_id}_apk")],
        [btn("Add Keys", callback_data=f"edit_p_{p_id}_keys"), btn("Delete Key", callback_data=f"delkey_p_{p_id}")],
        [btn(toggle_text, callback_data=f"toggle_p_{p_id}"), btn("Delete Product", callback_data=f"delete_p_{p_id}")],
        [btn("BACK", callback_data="admin_manage_prods", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(text, reply_markup=kb, disable_web_page_preview=True, parse_mode='HTML')


@dp.callback_query(F.data.startswith("toggle_p_"))
async def admin_toggle_product(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    p_id = int(call.data.split("_")[2])
    cur = db_query("SELECT is_active FROM products WHERE id=?", (p_id,), fetchone=True)
    if not cur:
        return await call.answer("Product not found!", show_alert=True)
    new_val = 0 if cur[0] == 1 else 1
    db_query("UPDATE products SET is_active=? WHERE id=?", (new_val, p_id))
    await call.answer("Visibility updated!", show_alert=True)
    await render_product_detail(call, p_id)


@dp.callback_query(F.data.startswith("edit_p_"))
async def start_edit_product(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    parts = call.data.split("_", 3)
    if len(parts) < 4:
        return await call.answer("Invalid callback.", show_alert=True)
    p_id = int(parts[2])
    field = parts[3]
    await state.update_data(edit_p_id=p_id, edit_field=field)
    if field == "keys":
        await call.message.edit_text("Paste <b>NEW KEYS</b> (1 per line):", reply_markup=admin_back_kb(), parse_mode='HTML')
        await state.set_state(AdminStates.wait_for_add_keys)
    else:
        labels = {
            'cat': 'New Category',
            'panel_name': 'New Panel Name',
            'name': 'New Package Name',
            'price': 'New User Price (₹)',
            'rprice': 'New Reseller Price (₹)',
            'validity': 'New Validity',
            'device': 'New Device Limit',
            'apk': 'New APK Link (or none)'
        }
        await call.message.edit_text(f"Enter <b>{labels.get(field, field)}</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
        await state.set_state(AdminStates.wait_for_new_value)


@dp.message(AdminStates.wait_for_new_value)
async def process_edit_value(m: Message, state: FSMContext):
    data = await state.get_data()
    p_id = data['edit_p_id']
    field = data['edit_field']
    new_val: Any = m.text.strip()

    if field in ['price', 'rprice']:
        try:
            new_val = float(new_val)
        except ValueError:
            return await m.answer("Enter a valid number.")
    elif field == 'apk':
        new_val = "" if new_val.lower() == "none" else new_val

    col_map = {
        'cat': 'category',
        'panel_name': 'panel_name',
        'name': 'name',
        'price': 'price_inr',
        'rprice': 'reseller_price',
        'validity': 'validity',
        'device': 'device_limit',
        'apk': 'apk_link'
    }
    db_query(f"UPDATE products SET {col_map[field]}=? WHERE id=?", (new_val, p_id))
    await m.answer(f"{get_emoji('check_icon')} <b>Product updated!</b>", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.message(AdminStates.wait_for_add_keys)
async def process_add_keys(m: Message, state: FSMContext):
    data = await state.get_data()
    p_id = data.get('edit_p_id')
    if not p_id:
        await state.clear()
        return await m.answer("Session expired.", reply_markup=admin_kb(), parse_mode='HTML')

    raw = (m.text or "").strip()
    keys = [line.strip() for chunk in raw.splitlines() for line in chunk.split(",") if line.strip()]
    if not keys:
        return await m.answer("No valid keys found.", reply_markup=admin_back_kb(), parse_mode='HTML')

    conn = sqlite3.connect(DB_FILE)
    try:
        c = conn.cursor()
        for k in keys:
            c.execute("INSERT INTO product_keys (product_id, key_text, is_used) VALUES (?, ?, 0)", (p_id, k))
        unused = c.execute("SELECT COUNT(*) FROM product_keys WHERE product_id=? AND is_used=0", (p_id,)).fetchone()[0]
        c.execute("UPDATE products SET stock=? WHERE id=?", (unused, p_id))
        conn.commit()
    finally:
        conn.close()

    await m.answer(f"{get_emoji('check_icon')} <b>{len(keys)} keys added!</b> Stock: <b>{unused}</b>", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data.startswith("delete_p_"))
async def admin_delete_product(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    p_id = int(call.data.split("_")[2])
    db_query("DELETE FROM products WHERE id=?", (p_id,))
    db_query("DELETE FROM product_keys WHERE product_id=?", (p_id,))
    await call.answer("Product deleted!", show_alert=True)
    await admin_manage_prods(call)


@dp.callback_query(F.data.startswith("delkey_p_"))
async def admin_delete_key_start(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    p_id = int(call.data.split("_")[2])
    await state.update_data(del_p_id=p_id)
    await call.message.edit_text("Send exact <b>key text</b> to delete:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_delete_key)


@dp.message(AdminStates.wait_for_delete_key)
async def process_delete_key(m: Message, state: FSMContext):
    p_id = (await state.get_data())['del_p_id']
    key_to_delete = m.text.strip()
    key_data = db_query("SELECT id, is_used FROM product_keys WHERE product_id=? AND key_text=?", (p_id, key_to_delete), fetchone=True)
    if not key_data:
        return await m.answer("Key not found.", reply_markup=admin_back_kb(), parse_mode='HTML')
    if key_data[1] == 1:
        return await m.answer("Cannot delete already used key.", reply_markup=admin_back_kb(), parse_mode='HTML')
    db_query("DELETE FROM product_keys WHERE id=?", (key_data[0],))
    sync_product_stock(p_id)
    await m.answer(f"{get_emoji('check_icon')} Key deleted!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


# --- Bulk Add Keys (Paginated) ---
@dp.callback_query(F.data == "admin_bulk_keys")
@dp.callback_query(F.data.startswith("admin_bulk_keys_page_"))
async def admin_bulk_keys(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return

    page = 0
    if call.data.startswith("admin_bulk_keys_page_"):
        try:
            page = max(0, int(call.data.rsplit("_", 1)[1]))
        except ValueError:
            page = 0

    per_page = 8
    prods = db_query("SELECT id, name, category, panel_name, stock FROM products ORDER BY id DESC", fetchall=True) or []
    if not prods:
        return await call.message.edit_text("No products found.", reply_markup=admin_back_kb(), parse_mode='HTML')

    total_pages = (len(prods) - 1) // per_page + 1
    page = min(page, total_pages - 1)
    start = page * per_page
    end = start + per_page
    page_prods = prods[start:end]

    kb_rows = []
    for p in page_prods:
        panel_name = p[3] or "General"
        kb_rows.append([btn(f"[{p[2]}] {panel_name} - {p[1]} (Stock: {p[4] or 0})", callback_data=f"bulkkeys_p_{p[0]}", icon_custom_emoji_id=get_emoji_icon("redeem_icon"))])

    nav_row = []
    if page > 0:
        nav_row.append(btn("Prev", callback_data=f"admin_bulk_keys_page_{page - 1}", icon_custom_emoji_id=get_emoji_icon("back")))
    if end < len(prods):
        nav_row.append(btn("Next", callback_data=f"admin_bulk_keys_page_{page + 1}", icon_custom_emoji_id=get_emoji_icon("point_down")))
    if nav_row:
        kb_rows.append(nav_row)

    kb_rows.append([btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(
        f"{get_emoji('redeem_icon')} <b>Bulk Add Keys:</b> Page {page + 1}/{total_pages}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
        parse_mode='HTML'
    )


@dp.callback_query(F.data.startswith("bulkkeys_p_"))
async def admin_bulk_keys_select(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    p_id = int(call.data.split("_")[2])
    prod = db_query("SELECT name, category, panel_name FROM products WHERE id=?", (p_id,), fetchone=True)
    if not prod:
        return await call.answer("Product not found.", show_alert=True)
    await state.update_data(edit_p_id=p_id)
    await state.set_state(AdminStates.wait_for_add_keys)
    await call.message.edit_text(
        f"{get_emoji('redeem_icon')} <b>Bulk Add Keys -> {prod[1]} / {prod[2]} / {prod[0]}</b>\n\n"
        "Send keys now (1 key per line):",
        reply_markup=admin_back_kb(), parse_mode='HTML'
    )
    await call.answer()


# --- Reseller API Settings ---
@dp.callback_query(F.data == "admin_reseller_api")
async def admin_reseller_api(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    cfg = get_reseller_config()
    status = cfg["status"].upper()
    text = (
        f"{get_emoji('info_icon')} <b>RESELLER API SETTINGS</b>\n━━━━━━━━━━━━━━━━━━\n"
        f"URL: {cfg['url']}\n"
        f"API Key: <code>{cfg['api_key']}</code>\n"
        f"Status: {'ON' if status == 'ON' else 'OFF'}"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("Edit Endpoint", callback_data="reseller_edit_url"), btn("Edit API Key", callback_data="reseller_edit_api_key")],
        [btn("Edit Master Key", callback_data="reseller_edit_master_key"), btn(f"Toggle ({status})", callback_data="reseller_toggle_status")],
        [btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(text, reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "reseller_toggle_status")
async def reseller_toggle_status(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    cur = get_setting("reseller_api_status", "ON").upper()
    set_setting("reseller_api_status", "OFF" if cur == "ON" else "ON")
    await admin_reseller_api(call)


@dp.callback_query(F.data == "reseller_edit_url")
async def reseller_edit_url(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await call.message.edit_text("Send new <b>Reseller API URL</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_reseller_url)


@dp.message(AdminStates.wait_for_reseller_url)
async def save_reseller_url(m: Message, state: FSMContext):
    set_setting("reseller_api_url", m.text.strip())
    await m.answer(f"{get_emoji('check_icon')} Updated!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "reseller_edit_api_key")
async def reseller_edit_api_key(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await call.message.edit_text("Send new <b>Reseller API Key</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_reseller_api_key)


@dp.message(AdminStates.wait_for_reseller_api_key)
async def save_reseller_api_key(m: Message, state: FSMContext):
    set_setting("reseller_api_key", m.text.strip())
    await m.answer(f"{get_emoji('check_icon')} Updated!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "reseller_edit_master_key")
async def reseller_edit_master_key(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await call.message.edit_text("Send new <b>Master Key</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_reseller_master_key)


@dp.message(AdminStates.wait_for_reseller_master_key)
async def save_reseller_master_key(m: Message, state: FSMContext):
    set_setting("reseller_master_key", m.text.strip())
    await m.answer(f"{get_emoji('check_icon')} Updated!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


# --- Tickets, Broadcast, Coupons, Reseller, Settings ---
@dp.callback_query(F.data == "admin_view_tickets")
async def admin_view_tickets(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    tickets = db_query("SELECT id, user_id, message, created_at FROM tickets WHERE status='Open' LIMIT 1", fetchall=True)
    if not tickets:
        return await call.answer("No open tickets!", show_alert=True)
    t = tickets[0]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("Reply", callback_data=f"reply_ticket_{t[0]}_{t[1]}", icon_custom_emoji_id=get_emoji_icon("support")), btn("Close", callback_data=f"close_ticket_{t[0]}", icon_custom_emoji_id=get_emoji_icon("check_icon"))],
        [btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(f"{get_emoji('support')} <b>Ticket #{t[0]}</b> from <code>{t[1]}</code>\n{t[2]}", reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data.startswith("close_ticket_"))
async def close_ticket(call: CallbackQuery):
    db_query("UPDATE tickets SET status='Closed' WHERE id=?", (call.data.split("_")[2],))
    await call.answer("Closed!", show_alert=True)
    await admin_view_tickets(call)


@dp.callback_query(F.data.startswith("reply_ticket_"))
async def reply_ticket_start(call: CallbackQuery, state: FSMContext):
    _, _, ticket_id, user_id = call.data.split("_")
    await state.update_data(ticket_id=ticket_id, user_id=user_id)
    await call.message.edit_text(f"Reply to <code>{user_id}</code>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.ticket_reply_msg)


@dp.message(AdminStates.ticket_reply_msg)
async def send_ticket_reply(m: Message, state: FSMContext):
    data = await state.get_data()
    try:
        await bot.send_message(data['user_id'], f"{get_emoji('support')} <b>Admin Reply (#{data['ticket_id']}):</b>\n\n{m.text}", parse_mode='HTML')
        db_query("UPDATE tickets SET status='Closed' WHERE id=?", (data['ticket_id'],))
    except Exception:
        pass
    await m.answer(f"{get_emoji('check_icon')} Reply sent!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_broadcast_btn")
async def admin_broadcast_start(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await call.message.edit_text("Send broadcast message:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.broadcast_msg)


@dp.message(AdminStates.broadcast_msg)
async def admin_broadcast_send(message: Message, state: FSMContext):
    users = db_query("SELECT user_id FROM users", fetchall=True) or []
    sent, failed = 0, 0
    for u in users:
        try:
            await message.send_copy(chat_id=u[0])
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    await message.answer(f"{get_emoji('check_icon')} Broadcast done! Sent: {sent}, Failed: {failed}", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_create_coupon")
async def admin_create_coupon_start(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await call.message.edit_text("Enter coupon code:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.add_coupon_code)


@dp.message(AdminStates.add_coupon_code)
async def admin_coupon_code(m: Message, state: FSMContext):
    await state.update_data(code=m.text.strip().upper())
    await m.answer("Enter reward amount (₹):", parse_mode='HTML')
    await state.set_state(AdminStates.add_coupon_amount)


@dp.message(AdminStates.add_coupon_amount)
async def admin_coupon_amount(m: Message, state: FSMContext):
    try:
        await state.update_data(amount=float(m.text.strip()))
        await m.answer("Enter max uses:", parse_mode='HTML')
        await state.set_state(AdminStates.add_coupon_uses)
    except ValueError:
        await m.answer("Enter valid number.")


@dp.message(AdminStates.add_coupon_uses)
async def admin_coupon_uses(m: Message, state: FSMContext):
    try:
        uses = int(m.text.strip())
        data = await state.get_data()
        db_query("INSERT OR REPLACE INTO coupons (code, amount, uses_left) VALUES (?, ?, ?)", (data['code'], data['amount'], uses))
        await m.answer(f"{get_emoji('check_icon')} Coupon <b>{data['code']}</b> created!", reply_markup=admin_kb(), parse_mode='HTML')
        await state.clear()
    except ValueError:
        await m.answer("Enter valid integer.")


@dp.callback_query(F.data == "admin_reseller_menu")
async def admin_reseller_menu(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    sys_status = get_setting("reseller_system_status", "ON")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("Grant Reseller", callback_data="reseller_make", icon_custom_emoji_id=get_emoji_icon("check_icon")), btn("Revoke Reseller", callback_data="reseller_remove", icon_custom_emoji_id=get_emoji_icon("shield_icon"))],
        [btn("View Resellers", callback_data="reseller_view", icon_custom_emoji_id=get_emoji_icon("reseller"))],
        [btn(f"Auto-Upgrade: {sys_status}", callback_data="admin_toggle_reseller_sys", icon_custom_emoji_id=get_emoji_icon("info_icon"))],
        [btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(f"{get_emoji('reseller')} <b>Reseller Management</b>", reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "admin_toggle_reseller_sys")
async def toggle_reseller_sys(call: CallbackQuery):
    cur = get_setting("reseller_system_status", "ON")
    set_setting("reseller_system_status", "OFF" if cur == "ON" else "ON")
    await admin_reseller_menu(call)


@dp.callback_query(F.data.in_(["reseller_make", "reseller_remove"]))
async def reseller_prompt_id(call: CallbackQuery, state: FSMContext):
    await state.update_data(reseller_action=call.data)
    await call.message.edit_text("Send <b>User ID</b> or <b>@username</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.reseller_manage_id)


@dp.message(AdminStates.reseller_manage_id)
async def process_reseller_manage(m: Message, state: FSMContext):
    data = await state.get_data()
    target = m.text.strip().lstrip("@")
    user_q = db_query("SELECT user_id, first_name FROM users WHERE user_id=? OR username=? COLLATE NOCASE", (target, target), fetchone=True)
    if not user_q:
        return await m.answer("User not found.", reply_markup=admin_back_kb(), parse_mode='HTML')
    u_id, u_name = user_q
    if data['reseller_action'] == "reseller_make":
        db_query("UPDATE users SET is_reseller=1, reseller_since=?, account_type='Reseller' WHERE user_id=?", (datetime.now().strftime("%Y-%m-%d"), u_id))
        await m.answer(f"{get_emoji('check_icon')} {u_name} (<code>{u_id}</code>) is now Reseller.", reply_markup=admin_kb(), parse_mode='HTML')
    else:
        db_query("UPDATE users SET is_reseller=0, account_type='Regular' WHERE user_id=?", (u_id,))
        await m.answer(f"{get_emoji('check_icon')} Revoked reseller from {u_name} (<code>{u_id}</code>).", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "reseller_view")
async def reseller_view(call: CallbackQuery):
    resellers = db_query("SELECT user_id, first_name, username FROM users WHERE is_reseller=1", fetchall=True) or []
    if not resellers:
        return await call.message.edit_text("No resellers.", reply_markup=admin_back_kb(), parse_mode='HTML')
    text = f"{get_emoji('reseller')} <b>ACTIVE RESELLERS</b>\n\n" + "\n".join([f"{get_emoji('profile')} {r[1]} (@{r[2] or 'None'}) - <code>{r[0]}</code>" for r in resellers])
    await call.message.edit_text(text, reply_markup=admin_back_kb(), parse_mode='HTML')


@dp.callback_query(F.data == "admin_set_video")
async def admin_set_video_start(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text("Send Tutorial Video URL (or <code>None</code>):", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_howto_video)


@dp.message(AdminStates.wait_for_howto_video)
async def exec_set_video(m: Message, state: FSMContext):
    set_setting("how_to_video", m.text.strip())
    await m.answer(f"{get_emoji('check_icon')} Video updated!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_edit_emojis")
async def admin_edit_emojis(call: CallbackQuery):
    rows = db_query("SELECT key, value FROM settings WHERE key LIKE 'emoji_%' ORDER BY key", fetchall=True) or []
    kb_rows = [
        [btn(f"{r[0].replace('emoji_', '')}: {r[1]}", callback_data=make_cb("edit_emoji_", r[0].replace('emoji_', '')), icon_custom_emoji_id=r[1] if str(r[1]).isdigit() else None)]
        for r in rows
    ]
    kb_rows.append([btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(f"{get_emoji('check_icon')} <b>Edit Premium Emojis</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data.startswith("edit_emoji_"))
async def admin_edit_emoji_prompt(call: CallbackQuery, state: FSMContext):
    slot = resolve_cb(call.data, "edit_emoji_")
    await state.update_data(emoji_slot=slot)
    await call.message.edit_text(f"Enter numeric emoji ID for <b>{slot}</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_emoji_slot)


@dp.message(AdminStates.wait_for_emoji_slot)
async def save_emoji_slot(m: Message, state: FSMContext):
    slot = (await state.get_data())['emoji_slot']
    val = m.text.strip()
    if not val.isdigit():
        return await m.answer("Must be numeric ID.")
    set_setting(f"emoji_{slot}", val)
    await m.answer(f"{get_emoji('check_icon')} Updated {slot} -> {val}", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_edit_ui_menu")
async def admin_edit_ui_menu(call: CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("Start Menu Text", callback_data="edit_ui_start"), btn("VIP Menu Text", callback_data="edit_ui_vip")],
        [btn("Add Balance Text", callback_data="edit_ui_add_balance")],
        [btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text("<b>Edit UI Texts</b>", reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data.startswith("edit_ui_"))
async def admin_edit_ui_prompt(call: CallbackQuery, state: FSMContext):
    ui_key = call.data.split("_")[2]
    await state.update_data(ui_key=ui_key)
    await call.message.edit_text(f"Send new text for <b>{ui_key}</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.edit_ui_text)


@dp.message(AdminStates.edit_ui_text)
async def admin_save_ui_text(m: Message, state: FSMContext):
    ui_key = (await state.get_data())['ui_key']
    set_setting(f"ui_{ui_key}", m.text)
    await m.answer(f"{get_emoji('check_icon')} UI text saved!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_edit_reseller_price")
@dp.callback_query(F.data.startswith("admin_edit_rprice_page_"))
async def admin_edit_reseller_price_start(call: CallbackQuery, state: FSMContext):
    page = 0
    if call.data.startswith("admin_edit_rprice_page_"):
        try:
            page = max(0, int(call.data.rsplit("_", 1)[1]))
        except ValueError:
            page = 0

    per_page = 8
    prods = db_query("SELECT id, name, category, panel_name, reseller_price FROM products ORDER BY id DESC", fetchall=True) or []
    if not prods:
        return await call.message.edit_text("No products.", reply_markup=admin_back_kb(), parse_mode='HTML')

    total_pages = (len(prods) - 1) // per_page + 1
    page = min(page, total_pages - 1)
    start = page * per_page
    end = start + per_page
    page_prods = prods[start:end]

    kb_rows = [[btn(f"{p[2]} - {p[3]} - {p[1]} (₹{safe_float(p[4]):.2f})", callback_data=f"edit_reseller_{p[0]}", icon_custom_emoji_id=get_emoji_icon("money_icon"))] for p in page_prods]

    nav_row = []
    if page > 0:
        nav_row.append(btn("Prev", callback_data=f"admin_edit_rprice_page_{page - 1}", icon_custom_emoji_id=get_emoji_icon("back")))
    if end < len(prods):
        nav_row.append(btn("Next", callback_data=f"admin_edit_rprice_page_{page + 1}", icon_custom_emoji_id=get_emoji_icon("point_down")))
    if nav_row:
        kb_rows.append(nav_row)

    kb_rows.append([btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text(
        f"{get_emoji('reseller')} <b>Edit Reseller Price</b> (Page {page + 1}/{total_pages})",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
        parse_mode='HTML'
    )


@dp.callback_query(F.data.startswith("edit_reseller_"))
async def admin_edit_reseller_price_prompt(call: CallbackQuery, state: FSMContext):
    await state.update_data(edit_reseller_prod_id=int(call.data.split("_")[2]))
    await call.message.edit_text("Enter new Reseller Price (₹):", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.edit_reseller_price)


@dp.message(AdminStates.edit_reseller_price)
async def admin_save_reseller_price(m: Message, state: FSMContext):
    try:
        new_price = float(m.text.strip())
        prod_id = (await state.get_data())['edit_reseller_prod_id']
        db_query("UPDATE products SET reseller_price=? WHERE id=?", (new_price, prod_id))
        await m.answer(f"{get_emoji('check_icon')} Reseller price updated!", reply_markup=admin_kb(), parse_mode='HTML')
        await state.clear()
    except ValueError:
        await m.answer("Invalid number.")


@dp.callback_query(F.data == "admin_set_reseller_fee")
async def admin_set_reseller_fee(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text("Enter new Reseller Setup Fee (₹):", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_reseller_setup_fee)


@dp.message(AdminStates.wait_for_reseller_setup_fee)
async def admin_save_reseller_fee(m: Message, state: FSMContext):
    try:
        set_setting("reseller_setup_fee", str(float(m.text.strip())))
        await m.answer(f"{get_emoji('check_icon')} Setup fee updated!", reply_markup=admin_kb(), parse_mode='HTML')
        await state.clear()
    except ValueError:
        await m.answer("Invalid number.")


@dp.callback_query(F.data == "admin_set_reseller_min")
async def admin_set_reseller_min(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text("Enter new Min Balance for Reseller (₹):", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_reseller_min_balance)


@dp.message(AdminStates.wait_for_reseller_min_balance)
async def admin_save_reseller_min(m: Message, state: FSMContext):
    try:
        set_setting("reseller_min_balance", str(float(m.text.strip())))
        await m.answer(f"{get_emoji('check_icon')} Min balance updated!", reply_markup=admin_kb(), parse_mode='HTML')
        await state.clear()
    except ValueError:
        await m.answer("Invalid number.")


@dp.callback_query(F.data == "admin_set_support_links")
async def admin_set_support_links(call: CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("Set Telegram Link", callback_data="admin_set_telegram", icon_custom_emoji_id=get_emoji_icon("telegram")), btn("Set WhatsApp Link", callback_data="admin_set_whatsapp", icon_custom_emoji_id=get_emoji_icon("whatsapp"))],
        [btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))]
    ])
    await call.message.edit_text(f"{get_emoji('support')} <b>Support Links</b>", reply_markup=kb, parse_mode='HTML')


@dp.callback_query(F.data == "admin_set_telegram")
async def admin_set_telegram(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text("Enter Telegram URL:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_support_telegram)


@dp.message(AdminStates.wait_for_support_telegram)
async def save_telegram_link(m: Message, state: FSMContext):
    set_setting("support_telegram", m.text.strip())
    await m.answer(f"{get_emoji('check_icon')} Telegram link saved!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_set_whatsapp")
async def admin_set_whatsapp(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text("Enter WhatsApp URL:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_support_whatsapp)


@dp.message(AdminStates.wait_for_support_whatsapp)
async def save_whatsapp_link(m: Message, state: FSMContext):
    set_setting("support_whatsapp", m.text.strip())
    await m.answer(f"{get_emoji('check_icon')} WhatsApp link saved!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_set_category_emojis")
async def admin_set_category_emojis(call: CallbackQuery):
    kb_rows = [
        [btn(f"{cat} ({get_category_emoji(cat) or 'Default'})", callback_data=make_cb("set_cat_emoji_", cat), icon_custom_emoji_id=get_category_emoji(cat))]
        for cat in FIXED_CATEGORIES
    ]
    kb_rows.append([btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text("<b>Set Category Emojis</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data.startswith("set_cat_emoji_"))
async def admin_set_category_emoji_prompt(call: CallbackQuery, state: FSMContext):
    await state.update_data(cat_emoji_category=resolve_cb(call.data, "set_cat_emoji_"))
    await call.message.edit_text("Enter numeric emoji ID:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_category_emoji)


@dp.message(AdminStates.wait_for_category_emoji)
async def save_category_emoji(m: Message, state: FSMContext):
    cat = (await state.get_data())['cat_emoji_category']
    val = m.text.strip()
    if not val.isdigit():
        return await m.answer("Must be numeric.")
    set_setting(f"cat_emoji_{cat}", val)
    await m.answer(f"{get_emoji('check_icon')} Category emoji updated!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_set_panel_emojis")
async def admin_set_panel_emojis(call: CallbackQuery):
    panels = db_query("SELECT DISTINCT panel_name FROM products WHERE panel_name != '' ORDER BY panel_name", fetchall=True) or []
    if not panels:
        return await call.message.edit_text("No panel names found.", reply_markup=admin_back_kb(), parse_mode='HTML')
    kb_rows = [
        [btn(f"{p[0]} ({get_panel_emoji(p[0]) or 'Default'})", callback_data=make_cb("set_panel_emoji_", p[0]), icon_custom_emoji_id=get_panel_emoji(p[0]))]
        for p in panels
    ]
    kb_rows.append([btn("Back to Admin", callback_data="admin_panel_back", icon_custom_emoji_id=get_emoji_icon("back"))])
    await call.message.edit_text("<b>Set Panel Emojis</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode='HTML')


@dp.callback_query(F.data.startswith("set_panel_emoji_"))
async def admin_set_panel_emoji_prompt(call: CallbackQuery, state: FSMContext):
    await state.update_data(panel_emoji_name=resolve_cb(call.data, "set_panel_emoji_"))
    await call.message.edit_text("Enter numeric emoji ID:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_panel_emoji_id)


@dp.message(AdminStates.wait_for_panel_emoji_id)
async def save_panel_emoji(m: Message, state: FSMContext):
    panel = (await state.get_data())['panel_emoji_name']
    val = m.text.strip()
    if not val.isdigit():
        return await m.answer("Must be numeric.")
    set_setting(f"panel_emoji_{panel}", val)
    await m.answer(f"{get_emoji('check_icon')} Panel emoji updated!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


@dp.callback_query(F.data == "admin_setup_sgvip")
async def setup_sgvip_start(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text("Send new <b>SGVIP API Token</b>:", reply_markup=admin_back_kb(), parse_mode='HTML')
    await state.set_state(AdminStates.wait_for_sgvip_token)


@dp.message(AdminStates.wait_for_sgvip_token)
async def setup_sgvip_token(m: Message, state: FSMContext):
    token = m.text.strip()
    if len(token) < 8:
        return await m.answer("Invalid token.")
    set_setting("sgvip_token", token)
    await m.answer(f"{get_emoji('check_icon')} SGVIP token saved!", reply_markup=admin_kb(), parse_mode='HTML')
    await state.clear()


# ==============================================================================
# 25. WEB SERVER (RENDER PORT BINDING) & MAIN
# ==============================================================================
async def _health_handler(request: web.Request) -> web.Response:
    return web.Response(text="OK", status=200)


async def start_web_server() -> web.AppRunner:
    port = int(os.environ.get("PORT", 10000))
    app = web.Application()
    app.router.add_get("/", _health_handler)
    app.router.add_get("/health", _health_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()
    logger.info(f"HTTP health server listening on 0.0.0.0:{port}")
    return runner


async def main() -> None:
    init_db()
    migrate_categories()
    runner = await start_web_server()
    verify_task = asyncio.create_task(auto_verify_task())
    logger.info("Bot is running...")
    try:
        await dp.start_polling(bot)
    finally:
        verify_task.cancel()
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped.")
