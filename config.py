# ============================================================
#  config.py — WEATHER ARB BOT v2 (EV + Kelly + Bayes)
# ============================================================

# ─── POLYMARKET API ────────────────────────────────────────
PRIVATE_KEY    = "0xISI_PRIVATE_KEY_ANDA"
API_KEY        = "ISI_API_KEY_ANDA"
API_SECRET     = "ISI_API_SECRET_ANDA"
API_PASSPHRASE = "ISI_PASSPHRASE_ANDA"

# ─── TELEGRAM ──────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = "ISI_TOKEN_BOT_TELEGRAM_ANDA"
TELEGRAM_CHAT_ID   = "ISI_CHAT_ID_ANDA"

# ─── QUANT PARAMETERS ──────────────────────────────────────
# Minimum EV per dollar sebelum bot masuk trade
# $0.10 = perlu untung sekurang-kurangnya 10 sen per dollar dibet
MIN_EV_PER_DOLLAR    = 0.10

# Minimum keyakinan Bayesian sebelum masuk trade
MIN_CONFIDENCE       = 0.70     # 70%

# Kelly Criterion fraction (10% = selamat untuk pemula)
KELLY_FRACTION       = 0.10

# Had harga — hanya beli YES kalau murah, NO kalau mahal
MAX_YES_PRICE        = 0.30     # Beli YES kalau < $0.30
MIN_YES_FOR_NO       = 0.70     # Beli NO kalau YES > $0.70

# ─── TRADING ───────────────────────────────────────────────
BANKROLL_USDC        = 100.0    # Jumlah modal kau
MAX_TOTAL_EXPOSURE   = 80.0     # Maksimum 80% modal dalam trade
MIN_BET_USDC         = 5.0      # Minimum bet
MAX_BET_USDC         = 30.0     # Maksimum bet per trade
SCAN_INTERVAL_SECONDS = 60

# ─── MOD ───────────────────────────────────────────────────
DRY_RUN = True

# ─── LAPORAN ───────────────────────────────────────────────
REPORT_INTERVAL_MINUTES = 60

# ─── BANDAR ────────────────────────────────────────────────
CITIES = {
    "New York": {
        "lat": 40.7128, "lon": -74.0060,
        "keywords": ["new york", "nyc", "manhattan"],
        "unit": "fahrenheit"
    },
    "London": {
        "lat": 51.5074, "lon": -0.1278,
        "keywords": ["london"],
        "unit": "celsius"
    },
    "Los Angeles": {
        "lat": 34.0522, "lon": -118.2437,
        "keywords": ["los angeles", "la ", "l.a"],
        "unit": "fahrenheit"
    },
    "Chicago": {
        "lat": 41.8781, "lon": -87.6298,
        "keywords": ["chicago"],
        "unit": "fahrenheit"
    },
    "Miami": {
        "lat": 25.7617, "lon": -80.1918,
        "keywords": ["miami"],
        "unit": "fahrenheit"
    },
}

# ─── URL ───────────────────────────────────────────────────
POLYMARKET_HOST  = "https://clob.polymarket.com"
GAMMA_API_URL    = "https://gamma-api.polymarket.com"
POLYGON_CHAIN_ID = 137
OPEN_METEO_URL   = "https://api.open-meteo.com/v1/forecast"
