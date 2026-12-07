import os
import json
import time
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf
import requests

# ========================================================
# js-crypto-algo ULTRA-PRO INSTITUTIONAL SMC ENGINE (V2)
# Multi-Timeframe (1H + 15m) + BTC Market Guard + Anti-FOMO
# Setups: Liquidity Sweep | Engulfing OB | FVG Retest |
#         Fibo 61.8% Golden Pocket | EMA 9/15 Cross | SR(10) BOS
# ========================================================

BASE_DIR = Path(__file__).resolve().parent

TOKEN = os.getenv("TELEGRAM_TOKEN", "8931332082:AAGJjIdXlwqDQTudK8sMEqlyYhZOjCstsy0").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "8614440597").strip()

STATE_FILE = BASE_DIR / "crypto_state.json"
IST = timezone(timedelta(hours=5, minutes=30))

COOLDOWN_HOURS = 3  # Ek coin par 3 ghante baad hi dobara signal aayega

# CoinDCX & CoinSwitch Liquid Crypto Futures/Spot Pairs
CRYPTO_PAIRS = {
    "BTCUSDT": "BTC-USD",
    "ETHUSDT": "ETH-USD",
    "SOLUSDT": "SOL-USD",
    "BNBUSDT": "BNB-USD",
    "XRPUSDT": "XRP-USD",
    "DOGEUSDT": "DOGE-USD",
    "ADAUSDT": "ADA-USD",
    "TRXUSDT": "TRX-USD",
    "AVAXUSDT": "AVAX-USD",
    "TONUSDT": "TON11419-USD",
    "SHIBUSDT": "SHIB-USD",
    "LINKUSDT": "LINK-USD",
    "DOTUSDT": "DOT-USD",
    "BCHUSDT": "BCH-USD",
    "LTCUSDT": "LTC-USD",
    "NEARUSDT": "NEAR-USD",
    "SUIUSDT": "SUI20947-USD",
    "APTUSDT": "APT21794-USD",
    "UNIUSDT": "UNI7083-USD",
    "ICPUSDT": "ICP-USD",
    "HBARUSDT": "HBAR-USD",
    "XLMUSDT": "XLM-USD",
    "ATOMUSDT": "ATOM-USD",
    "FILUSDT": "FIL-USD",
    "VETUSDT": "VET-USD",
    "ALGOUSDT": "ALGO-USD",
    "PEPEUSDT": "PEPE24478-USD",
    "BONKUSDT": "BONK-USD",
    "WIFUSDT": "WIF-USD",
    "FLOKIUSDT": "FLOKI-USD",
    "POLUSDT": "POL28321-USD",
    "ARBUSDT": "ARB11841-USD",
    "OPUSDT": "OP-USD",
    "INJUSDT": "INJ-USD",
    "RENDERUSDT": "RENDER-USD",
    "FETUSDT": "FET-USD",
    "TIAUSDT": "TIA22861-USD",
    "SEIUSDT": "SEI-USD",
    "JUPUSDT": "JUP29210-USD",
    "WLDUSDT": "WLD-USD",
    "ORDIUSDT": "ORDI-USD",
    "STXUSDT": "STX4847-USD",
    "AAVEUSDT": "AAVE-USD",
    "MKRUSDT": "MKR-USD",
    "CRVUSDT": "CRV-USD",
    "LDOUSDT": "LDO-USD",
    "RUNEUSDT": "RUNE-USD",
    "GRTUSDT": "GRT6719-USD",
    "IMXUSDT": "IMX10603-USD",
    "GALAUSDT": "GALA-USD",
    "SANDUSDT": "SAND-USD",
    "MANAUSDT": "MANA-USD",
    "AXSUSDT": "AXS-USD",
    "CHZUSDT": "CHZ-USD",
    "APEUSDT": "APE18876-USD",
    "ENAUSDT": "ENA-USD",
    "ONDOUSDT": "ONDO-USD",
    "PENDLEUSDT": "PENDLE-USD",
    "PYTHUSDT": "PYTH-USD",
    "STRKUSDT": "STRK22691-USD",
    "ZROUSDT": "ZRO-USD",
    "EIGENUSDT": "EIGEN-USD",
    "NOTUSDT": "NOT-USD",
    "DOGSUSDT": "DOGS-USD",
    "HMSTRUSDT": "HMSTR-USD",
    "1000SATSUSDT": "SATS-USD",
    "JASMYUSDT": "JASMY-USD",
    "ENSUSDT": "ENS-USD",
    "DYDXUSDT": "DYDX-USD",
    "SNXUSDT": "SNX-USD",
    "COMPUSDT": "COMP-USD",
    "SUSHIUSDT": "SUSHI-USD",
    "EGLDUSDT": "EGLD-USD",
    "FLOWUSDT": "FLOW-USD",
    "KAVAUSDT": "KAVA-USD"
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)


# ========================================================
# TIME & STATE MANAGEMENT
# ========================================================

def now_ist():
    return datetime.now(IST)


def load_state():
    today_str = now_ist().strftime("%Y-%m-%d")
    default_state = {
        "date": today_str,
        "daily_count": 0,
        "cooldowns": {},
        "last_update_id": None
    }
    if not STATE_FILE.exists():
        return default_state
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if data.get("date") != today_str:
            data["date"] = today_str
            data["daily_count"] = 0
        data.setdefault("cooldowns", {})
        data.setdefault("last_update_id", None)
        return data
    except Exception:
        return default_state


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def is_in_cooldown(state, pair):
    last_ts = state["cooldowns"].get(pair)
    if last_ts is None:
        return False
    return (time.time() - last_ts) < (COOLDOWN_HOURS * 3600)


# ========================================================
# TELEGRAM
# ========================================================

def send_telegram(message):
    print(message)
    if not TOKEN or not CHAT_ID:
        logging.warning("Telegram TOKEN ya CHAT_ID missing hai!")
        return
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    try:
        r = requests.post(
            url,
            json={"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"},
            timeout=15
        )
        r.raise_for_status()
    except Exception as e:
        logging.error("Telegram error: %s", e)


# ========================================================
# MULTI-EXCHANGE DATA ENGINE (15m & 1H): KUCOIN + OKX + BINANCE + YAHOO
# ========================================================

def fetch_kucoin_klines(symbol, interval="15m", limit=220):
    try:
        base = symbol.replace("1000SATS", "SATS").replace("USDT", "")
        kc_sym = f"{base}-USDT"
        kc_tf = "1hour" if interval == "1h" else "15min"
        sec = 3600 if interval == "1h" else 900
        end_at = int(time.time())
        start_at = end_at - (limit * sec)
        r = requests.get(
            "https://api.kucoin.com/api/v1/market/candles",
            params={"type": kc_tf, "symbol": kc_sym, "startAt": start_at, "endAt": end_at},
            timeout=6
        )
        if r.status_code != 200:
            return None, None
        raw = r.json().get("data", [])
        if not raw or len(raw) < 70:
            return None, None
        raw = list(reversed(raw))
        df = pd.DataFrame(raw, columns=["time", "open", "close", "high", "low", "volume", "turnover"])
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = df[col].astype(float)
        df = df[["open", "high", "low", "close", "volume"]].iloc[:-1]
        return df.reset_index(drop=True), "KuCoin Live"
    except Exception:
        return None, None


def fetch_okx_klines(symbol, interval="15m", limit=220):
    try:
        base = symbol.replace("1000SATS", "SATS").replace("USDT", "")
        okx_sym = f"{base}-USDT"
        okx_tf = "1H" if interval == "1h" else "15m"
        r = requests.get(
            "https://www.okx.com/api/v5/market/candles",
            params={"instId": okx_sym, "bar": okx_tf, "limit": str(limit)},
            timeout=6
        )
        if r.status_code != 200:
            return None, None
        raw = r.json().get("data", [])
        if not raw or len(raw) < 70:
            return None, None
        raw = list(reversed(raw))
        df = pd.DataFrame(raw, columns=["ts", "open", "high", "low", "close", "vol", "volCcy", "volCcyQuote", "confirm"])
        df = df.rename(columns={"vol": "volume"})
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = df[col].astype(float)
        df = df[["open", "high", "low", "close", "volume"]].iloc[:-1]
        return df.reset_index(drop=True), "OKX Live"
    except Exception:
        return None, None


def fetch_binance_klines(symbol, interval="15m", limit=220):
    endpoints = [
        "https://fapi.binance.com/fapi/v1/klines",
        "https://api.binance.com/api/v3/klines"
    ]
    for url in endpoints:
        try:
            r = requests.get(
                url,
                params={"symbol": symbol, "interval": interval, "limit": limit},
                timeout=5
            )
            if r.status_code != 200:
                continue
            raw = r.json()
            if not raw or len(raw) < 70:
                continue
            df = pd.DataFrame(raw, columns=[
                "open_time", "open", "high", "low", "close", "volume",
                "close_time", "qav", "trades", "tbbav", "tbqav", "ignore"
            ])
            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = df[col].astype(float)
            df = df[["open", "high", "low", "close", "volume"]].iloc[:-1]
            return df.reset_index(drop=True), "Binance Live"
        except Exception:
            continue
    return None, None


def fetch_yahoo_klines(yf_symbol, interval="15m", period="15d"):
    try:
        df = yf.download(
            yf_symbol,
            interval=interval,
            period=period,
            progress=False,
            auto_adjust=True,
            threads=False
        )
        if df is None or df.empty:
            return None, None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df.columns = [str(c).lower() for c in df.columns]
        req = ["open", "high", "low", "close", "volume"]
        if not all(c in df.columns for c in req):
            return None, None
        df = df[req].dropna()
        if len(df) > 2:
            df = df.iloc[:-1]
        if len(df) < 70:
            return None, None
        return df.reset_index(drop=True), "Yahoo Finance"
    except Exception:
        return None, None


def get_market_data(pair_name, yf_symbol, interval="15m"):
    limit = 160 if interval == "1h" else 220
    df, src = fetch_kucoin_klines(pair_name, interval=interval, limit=limit)
    if df is not None:
        return df, src
    df, src = fetch_okx_klines(pair_name, interval=interval, limit=limit)
    if df is not None:
        return df, src
    df, src = fetch_binance_klines(pair_name, interval=interval, limit=limit)
    if df is not None:
        return df, src
    period = "30d" if interval == "1h" else "7d"
    return fetch_yahoo_klines(yf_symbol, interval=interval, period=period)


# ========================================================
# INDICATORS: EMA 9/15/50/200 + SR + MACD + SUPERTREND + ADX + VWAP
# ========================================================

def compute_supertrend(df, period=10, multiplier=3.0):
    hl2 = (df["high"] + df["low"]) / 2.0
    atr = df["atr"]
    upper_basic = hl2 + (multiplier * atr)
    lower_basic = hl2 - (multiplier * atr)

    upper_band = upper_basic.copy()
    lower_band = lower_basic.copy()
    st_dir = pd.Series(1, index=df.index)

    for i in range(1, len(df)):
        if upper_basic.iloc[i] < upper_band.iloc[i - 1] or df["close"].iloc[i - 1] > upper_band.iloc[i - 1]:
            upper_band.iloc[i] = upper_basic.iloc[i]
        else:
            upper_band.iloc[i] = upper_band.iloc[i - 1]

        if lower_basic.iloc[i] > lower_band.iloc[i - 1] or df["close"].iloc[i - 1] < lower_band.iloc[i - 1]:
            lower_band.iloc[i] = lower_basic.iloc[i]
        else:
            lower_band.iloc[i] = lower_band.iloc[i - 1]

        if st_dir.iloc[i - 1] == 1:
            st_dir.iloc[i] = -1 if df["close"].iloc[i] < lower_band.iloc[i] else 1
        else:
            st_dir.iloc[i] = 1 if df["close"].iloc[i] > upper_band.iloc[i] else -1

    df["supertrend_dir"] = st_dir
    return df


def add_indicators(df):
    c = df["close"]

    # EMA 9, 15, 50 & 200 (Institutional Trendline)
    df["ema9"] = c.ewm(span=9, adjust=False).mean()
    df["ema15"] = c.ewm(span=15, adjust=False).mean()
    df["ema50"] = c.ewm(span=50, adjust=False).mean()
    df["ema200"] = c.ewm(span=200, adjust=False).mean()

    # Rolling 24-candle Institutional VWAP Proxy
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    pv = tp * df["volume"]
    df["vwap"] = pv.rolling(24).sum() / df["volume"].rolling(24).sum().replace(0, np.nan)

    # SR Channel (10-candle Resistance & Support Breakout / Liquidity Pool)
    df["res_channel"] = df["high"].rolling(10).max().shift(1)
    df["sup_channel"] = df["low"].rolling(10).min().shift(1)

    # MACD Momentum (12, 26, 9)
    ema12 = c.ewm(span=12, adjust=False).mean()
    ema26 = c.ewm(span=26, adjust=False).mean()
    df["macd"] = ema12 - ema26
    df["macd_sig"] = df["macd"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd"] - df["macd_sig"]

    # RSI 14
    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))

    # ATR 14
    prev_c = c.shift(1)
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - prev_c).abs(),
        (df["low"] - prev_c).abs()
    ], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()

    # Fixed Supertrend (10, 3)
    df = compute_supertrend(df, period=10, multiplier=3.0)

    # ADX 14
    up = df["high"].diff()
    dn = -df["low"].diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    pdi = 100 * pdm.ewm(alpha=1/14, adjust=False).mean() / df["atr"].replace(0, np.nan)
    mdi = 100 * mdm.ewm(alpha=1/14, adjust=False).mean() / df["atr"].replace(0, np.nan)
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    df["adx"] = dx.ewm(alpha=1/14, adjust=False).mean()

    # Volume Average
    df["vol_ma"] = df["volume"].rolling(20).mean()
    df["vol_ratio"] = df["volume"] / df["vol_ma"].replace(0, np.nan)

    return df


# ========================================================
# BTC MARKET REGIME GUARD (PREVENTS ALTCOIN SL ON BTC DUMP/PUMP)
# ========================================================

def get_btc_regime():
    """Returns 'BULL', 'BEAR', or 'NEUTRAL' based on BTC 15m + 1H trend"""
    df_15m, _ = get_market_data("BTCUSDT", "BTC-USD", interval="15m")
    df_1h, _ = get_market_data("BTCUSDT", "BTC-USD", interval="1h")
    if df_15m is None or df_1h is None:
        return "NEUTRAL"

    df_15m = add_indicators(df_15m)
    df_1h = add_indicators(df_1h)
    c15 = df_15m.iloc[-1]
    c1h = df_1h.iloc[-1]

    if c1h["supertrend_dir"] == -1 and c15["supertrend_dir"] == -1 and c15["close"] < c15["ema50"]:
        return "BEAR"
    if c1h["supertrend_dir"] == 1 and c15["supertrend_dir"] == 1 and c15["close"] > c15["ema50"]:
        return "BULL"
    return "NEUTRAL"


# ========================================================
# PRO SMC DETECTORS: SWEEP + ENGULFING + FVG + FIBONACCI 61.8%
# ========================================================

def ema_9_15_crossed(df, direction="LONG", lookback=4):
    for i in range(1, lookback + 1):
        cur = df.iloc[-i]
        prev = df.iloc[-i - 1]
        if direction == "LONG":
            if prev["ema9"] <= prev["ema15"] and cur["ema9"] > cur["ema15"]:
                return True
        else:
            if prev["ema9"] >= prev["ema15"] and cur["ema9"] < cur["ema15"]:
                return True
    return False


def detect_liquidity_sweep(df):
    """Stop-Loss Hunting / Fake-Out Reversal on last 1-2 candles"""
    c1 = df.iloc[-1]
    c2 = df.iloc[-2]
    sup = c1["sup_channel"]
    res = c1["res_channel"]

    bull_sweep = (
        ((c1["low"] < sup and c1["close"] > sup) or (c2["low"] < sup and c2["close"] > sup))
        and c1["close"] > c1["open"]
    )
    bear_sweep = (
        ((c1["high"] > res and c1["close"] < res) or (c2["high"] > res and c2["close"] < res))
        and c1["close"] < c1["open"]
    )
    return bull_sweep, bear_sweep


def detect_engulfing(df):
    """Bullish & Bearish Engulfing Pattern (Institutional Order Block Creation)"""
    c = df.iloc[-1]
    p = df.iloc[-2]
    p_body = abs(p["close"] - p["open"])
    c_body = abs(c["close"] - c["open"])
    if p_body <= 0:
        return False, False

    bull_engulf = (
        p["close"] < p["open"]
        and c["close"] > c["open"]
        and c["open"] <= p["close"]
        and c["close"] >= p["open"]
        and c_body >= (1.15 * p_body)
    )
    bear_engulf = (
        p["close"] > p["open"]
        and c["close"] < c["open"]
        and c["open"] >= p["close"]
        and c["close"] <= p["open"]
        and c_body >= (1.15 * p_body)
    )
    return bull_engulf, bear_engulf


def detect_fvg_retest(df):
    """Fair Value Gap (FVG) Imbalance Retest & Bounce within recent 8 candles"""
    c = df.iloc[-1]
    bull_fvg = False
    bear_fvg = False

    for idx in range(len(df) - 7, len(df) - 2):
        if idx < 2:
            continue
        c1_fvg = df.iloc[idx - 2]
        c3_fvg = df.iloc[idx]

        if c3_fvg["low"] > c1_fvg["high"]:
            gap_low = c1_fvg["high"]
            gap_high = c3_fvg["low"]
            if c["low"] <= gap_high and c["close"] > gap_low and c["close"] > c["open"]:
                bull_fvg = True

        if c3_fvg["high"] < c1_fvg["low"]:
            gap_high = c1_fvg["low"]
            gap_low = c3_fvg["high"]
            if c["high"] >= gap_low and c["close"] < gap_high and c["close"] < c["open"]:
                bear_fvg = True

    return bull_fvg, bear_fvg


def detect_fibo_golden_pocket(df):
    """Fibonacci 50% - 61.8% Golden Ratio Retracement Pullback"""
    recent = df.iloc[-25:-1]
    c = df.iloc[-1]
    swing_high = recent["high"].max()
    swing_low = recent["low"].min()
    swing_range = swing_high - swing_low
    if swing_range <= 0:
        return False, False

    fib_long_top = swing_high - (0.382 * swing_range)
    fib_long_bot = swing_high - (0.650 * swing_range)
    bull_fibo = (
        c["ema9"] > c["ema15"]
        and fib_long_bot <= c["low"] <= fib_long_top
        and c["close"] > c["open"]
        and c["close"] >= c["ema15"]
    )

    fib_short_bot = swing_low + (0.382 * swing_range)
    fib_short_top = swing_low + (0.650 * swing_range)
    bear_fibo = (
        c["ema9"] < c["ema15"]
        and fib_short_bot <= c["high"] <= fib_short_top
        and c["close"] < c["open"]
        and c["close"] <= c["ema15"]
    )

    return bull_fibo, bear_fibo


def format_price(price):
    if price >= 1000:
        return f"{price:,.2f}"
    elif price >= 1:
        return f"{price:.4f}"
    elif price >= 0.01:
        return f"{price:.6f}"
    else:
        return f"{price:.8f}"


# ========================================================
# ULTRA-PRO MULTI-TIMEFRAME + ANTI-FOMO CONFIRM ENGINE
# ========================================================

def analyze_pair(pair_name, yf_symbol, btc_regime):
    df_15m, src = get_market_data(pair_name, yf_symbol, interval="15m")
    if df_15m is None:
        return None

    df_15m = add_indicators(df_15m)
    c15 = df_15m.iloc[-1]
    p15 = df_15m.iloc[-2]

    req = ["ema9", "ema15", "ema50", "ema200", "vwap", "res_channel", "sup_channel",
           "macd", "macd_sig", "supertrend_dir", "rsi", "atr", "adx", "vol_ratio"]
    if any(pd.isna(c15[k]) for k in req):
        return None

    # ----------------------------------------------------
    # 1. STRICT ANTI-FOMO / TOP-SPIKE / REJECTION WICK GUARD
    # ----------------------------------------------------
    c_range = c15["high"] - c15["low"]
    c_body = abs(c15["close"] - c15["open"])
    if c_range <= 0 or (c_body / c_range) < 0.35:
        return None  # Doji / Indecision candle block

    # Top-Spike Filter: Abnormal pump candle (> 2.2x ATR) block
    if c_body > (2.2 * c15["atr"]):
        return None

    # EMA Stretch Filter: Price EMA 9 se bahut door bhaag chuka hai toh FOMO entry block
    if abs(c15["close"] - c15["ema9"]) > (1.65 * c15["atr"]):
        return None

    # Rejection Wick Filter (Upper wick > 38% on Buy, Lower wick > 38% on Sell)
    upper_wick = c15["high"] - max(c15["open"], c15["close"])
    lower_wick = min(c15["open"], c15["close"]) - c15["low"]

    # ----------------------------------------------------
    # 2. CLASSIC + PRO SMC SETUPS
    # ----------------------------------------------------
    ema_cross_long = ema_9_15_crossed(df_15m, "LONG", lookback=4) and (c15["ema9"] > c15["ema15"])
    ema_cross_short = ema_9_15_crossed(df_15m, "SHORT", lookback=4) and (c15["ema9"] < c15["ema15"])

    sr_break_long = (c15["close"] > c15["res_channel"]) and (p15["close"] <= p15["res_channel"])
    sr_break_short = (c15["close"] < c15["sup_channel"]) and (p15["close"] >= p15["sup_channel"])

    ema_push_long = (c15["ema9"] > c15["ema15"]) and (c15["close"] > c15["ema9"]) and (p15["close"] <= p15["ema9"])
    ema_push_short = (c15["ema9"] < c15["ema15"]) and (c15["close"] < c15["ema9"]) and (p15["close"] >= p15["ema9"])

    bull_sweep, bear_sweep = detect_liquidity_sweep(df_15m)
    bull_engulf, bear_engulf = detect_engulfing(df_15m)
    bull_fvg, bear_fvg = detect_fvg_retest(df_15m)
    bull_fibo, bear_fibo = detect_fibo_golden_pocket(df_15m)

    smc_long = bull_sweep or bull_engulf or bull_fvg or bull_fibo
    smc_short = bear_sweep or bear_engulf or bear_fvg or bear_fibo

    trigger_long = ema_cross_long or sr_break_long or ema_push_long or smc_long
    trigger_short = ema_cross_short or sr_break_short or ema_push_short or smc_short

    # ----------------------------------------------------
    # 3. TREND, VOLUME & MOMENTUM CONFIRMATION
    # ----------------------------------------------------
    macd_long = (c15["macd"] > c15["macd_sig"]) and (c15["macd_hist"] > p15["macd_hist"])
    macd_short = (c15["macd"] < c15["macd_sig"]) and (c15["macd_hist"] < p15["macd_hist"])

    trend_long = (c15["supertrend_dir"] == 1) and (c15["close"] > c15["ema50"])
    trend_short = (c15["supertrend_dir"] == -1) and (c15["close"] < c15["ema50"])

    # ADX > 16 & Minimum Volume Confirmation (>= 0.95x average)
    if c15["adx"] < 16.0 or c15["vol_ratio"] < 0.95:
        return None

    long_confirmed = (
        trigger_long
        and (macd_long or bull_sweep or bull_engulf)
        and (trend_long or bull_sweep)
        and c15["close"] > c15["open"]
        and (upper_wick / c_range) <= 0.38
        and (42 <= c15["rsi"] <= 70)  # Strict Anti-Overbought (RSI > 70 blocked)
        and (btc_regime != "BEAR")    # BTC Dump Guard
    )

    short_confirmed = (
        trigger_short
        and (macd_short or bear_sweep or bear_engulf)
        and (trend_short or bear_sweep)
        and c15["close"] < c15["open"]
        and (lower_wick / c_range) <= 0.38
        and (30 <= c15["rsi"] <= 58)  # Strict Anti-Oversold (RSI < 30 blocked)
        and (btc_regime != "BULL")    # BTC Pump Guard
    )

    if not long_confirmed and not short_confirmed:
        return None

    is_long = long_confirmed

    # ----------------------------------------------------
    # 4. HIGHER TIMEFRAME (1H) MULTI-TIMEFRAME ALIGNMENT
    # ----------------------------------------------------
    df_1h, _ = get_market_data(pair_name, yf_symbol, interval="1h")
    htf_aligned = False
    if df_1h is not None:
        df_1h = add_indicators(df_1h)
        c1h = df_1h.iloc[-1]
        if is_long:
            if c1h["supertrend_dir"] == -1 and c1h["close"] < c1h["ema50"]:
                return None  # 1H strong downtrend mein Long block
            if c1h["supertrend_dir"] == 1 or c1h["close"] > c1h["ema50"]:
                htf_aligned = True
        else:
            if c1h["supertrend_dir"] == 1 and c1h["close"] > c1h["ema50"]:
                return None  # 1H strong uptrend mein Short block
            if c1h["supertrend_dir"] == -1 or c1h["close"] < c1h["ema50"]:
                htf_aligned = True

    entry = float(c15["close"])
    atr = float(c15["atr"])
    res_lvl = float(c15["res_channel"])
    sup_lvl = float(c15["sup_channel"])

    # Build Setup Labels
    triggers_used = []
    if (is_long and bull_sweep) or (not is_long and bear_sweep):
        triggers_used.append("SMC Liquidity Sweep")
    if (is_long and bull_engulf) or (not is_long and bear_engulf):
        triggers_used.append("SMC Engulfing OB")
    if (is_long and bull_fvg) or (not is_long and bear_fvg):
        triggers_used.append("SMC FVG Retest")
    if (is_long and bull_fibo) or (not is_long and bear_fibo):
        triggers_used.append("Fibo 61.8% Pullback")
    if (is_long and ema_cross_long) or (not is_long and ema_cross_short):
        triggers_used.append("EMA 9/15 Cross")
    elif (is_long and ema_push_long) or (not is_long and ema_push_short):
        triggers_used.append("EMA 9/15 Bounce")
    if (is_long and sr_break_long) or (not is_long and sr_break_short):
        triggers_used.append("SR Channel(10) BOS")

    setup_str = " + ".join(triggers_used[:3])

    trend_used = []
    if (is_long and c15["supertrend_dir"] == 1) or (not is_long and c15["supertrend_dir"] == -1):
        trend_used.append("Supertrend")
    if (is_long and c15["close"] > c15["ema50"]) or (not is_long and c15["close"] < c15["ema50"]):
        trend_used.append("EMA 50")
    if htf_aligned:
        trend_used.append("1H MTF")
    if not trend_used:
        trend_used.append("SMC Reversal")
    trend_str = " & ".join(trend_used)

    # ----------------------------------------------------
    # 5. INSTITUTIONAL CONFLUENCE SCORING (8.5 - 10.0 ONLY)
    # ----------------------------------------------------
    score = 7.5
    if len(triggers_used) >= 2:
        score += 0.8
    if len(triggers_used) >= 3:
        score += 0.4
    if htf_aligned:
        score += 0.5
    if (is_long and c15["close"] > c15["ema200"]) or (not is_long and c15["close"] < c15["ema200"]):
        score += 0.3
    if (is_long and c15["close"] > c15["vwap"]) or (not is_long and c15["close"] < c15["vwap"]):
        score += 0.2
    if c15["vol_ratio"] >= 1.25:
        score += 0.4
    score = min(round(score, 1), 10.0)

    # Strict Sniper Filter: Sirf 8.5 se 10.0 tak ke ultra-confirm signals hi bhejega
    if score < 8.5:
        return None

    # FAST TARGET 1 HIT (0.85x ATR Quick Hit before market turns)
    if is_long:
        t1 = entry + (0.85 * atr)
        t2 = entry + (1.65 * atr)
        t3 = entry + (2.50 * atr)
        sl = min(sup_lvl, entry - (1.10 * atr))
        t1_pct = ((t1 - entry) / entry) * 100
        sl_pct = ((entry - sl) / entry) * 100
    else:
        t1 = entry - (0.85 * atr)
        t2 = entry - (1.65 * atr)
        t3 = entry - (2.50 * atr)
        sl = max(res_lvl, entry + (1.10 * atr))
        t1_pct = ((entry - t1) / entry) * 100
        sl_pct = ((sl - entry) / entry) * 100

    return {
        "pair": pair_name,
        "is_long": is_long,
        "direction": "BUY / LONG" if is_long else "SELL / SHORT",
        "score": score,
        "vol_ratio": round(float(c15["vol_ratio"]), 2),
        "entry": format_price(entry),
        "t1": format_price(t1),
        "t2": format_price(t2),
        "t3": format_price(t3),
        "sl": format_price(sl),
        "t1_pct": round(t1_pct, 2),
        "sl_pct": round(sl_pct, 2),
        "setup_str": setup_str,
        "trend_str": trend_str,
        "btc_regime": btc_regime,
        "source": src
    }


def run_crypto_scan(state):
    time_str = now_ist().strftime("%I:%M %p IST")
    btc_regime = get_btc_regime()
    logging.info("BTC Market Regime: %s", btc_regime)

    candidates = []
    scanned = 0

    for pair_name, yf_symbol in CRYPTO_PAIRS.items():
        if is_in_cooldown(state, pair_name):
            continue
        scanned += 1
        sig = analyze_pair(pair_name, yf_symbol, btc_regime)
        if sig:
            candidates.append(sig)

    logging.info("Scanned %d coins | Found %d ultra-confirm signals (8.5+)", scanned, len(candidates))

    if not candidates:
        return

    # Sabse high-accuracy & high-volume signals pehle
    candidates.sort(key=lambda x: (-x["score"], -x["vol_ratio"]))

    # Top 2 best sniper signals per scan bhejein (no spam, max accuracy)
    for sig in candidates[:2]:
        state["daily_count"] += 1
        state["cooldowns"][sig["pair"]] = time.time()

        emoji = "🟢" if sig["is_long"] else "🔴"
        msg = (
            f"{emoji} <b>PRO SMC ULTRA-CONFIRM TARGET-1</b>\n\n"
            f"🪙 Pair: <b>{sig['pair']}</b> (CoinDCX / CoinSwitch)\n"
            f"📈 Action: <b>{sig['direction']}</b>\n"
            f"⭐ Accuracy: <b>{sig['score']}/10</b> | BTC: <b>{sig['btc_regime']}</b>\n"
            f"⚙️ Leverage: <b>2x - 3x Isolated</b>\n"
            f"🎯 Entry: <b>${sig['entry']}</b>\n\n"
            f"⚡ <b>FAST TARGET 1: ${sig['t1']}</b> (+{sig['t1_pct']}%)\n"
            f"✅ Target 2: <b>${sig['t2']}</b>\n"
            f"✅ Target 3: <b>${sig['t3']}</b>\n"
            f"🛡️ Stop-Loss: <b>${sig['sl']}</b> (-{sig['sl_pct']}%)\n\n"
            f"📐 Setup: <b>{sig['setup_str']}</b>\n"
            f"📊 Confirm: <b>{sig['trend_str']}</b>\n"
            f"📡 Data: {sig['source']} | ⏰ {time_str}\n"
            f"💡 <i>Target 1 hit hote hi profit book karein!</i>"
        )
        send_telegram(msg)


def main():
    state = load_state()
    run_crypto_scan(state)
    save_state(state)


if __name__ == "__main__":
    main()
