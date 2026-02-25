# ============================================================
#  quant_engine.py — EV + KELLY + BAYES
#  Otak matematik bot — semua keputusan trade dari sini
# ============================================================

import math
import logging
from dataclasses import dataclass
from typing import Optional
from weather import WeatherForecast

logger = logging.getLogger(__name__)


# ─── STRUKTUR KEPUTUSAN TRADE ──────────────────────────────

@dataclass
class TradeDecision:
    should_trade: bool
    action: str              # "BUY_YES" atau "BUY_NO"
    entry_price: float       # Harga masuk
    prob_win: float          # Kebarangkalian menang (Bayesian)
    ev_per_dollar: float     # EV per $1 dibet
    kelly_fraction: float    # Fraction modal optimum
    bet_size_usdc: float     # Saiz bet sebenar dalam USDC
    reason: str              # Penjelasan keputusan
    reject_reason: str       # Kenapa ditolak (kalau ditolak)


# ─── STEP 1: BAYESIAN PROBABILITY UPDATE ───────────────────

def bayesian_update(
    prior: float,
    current_temp: float,
    target_temp: float,
    direction: str,   # "above", "below", atau "between"
    low_bound: float = 0,
    high_bound: float = 0,
    hours_remaining: float = 12.0
) -> float:
    """
    Update kebarangkalian menggunakan Bayes Theorem.

    LOGIK:
    ─────────────────────────────────────────────
    Prior = Forecast awal dari NOAA/ECMWF
    Evidence = Suhu SEKARANG vs Target
    Posterior = Kebarangkalian dikemaskini

    Semakin dekat suhu sekarang dengan target,
    semakin tinggi keyakinan kita.
    ─────────────────────────────────────────────
    """

    posterior = prior

    if direction == "above":
        # Berapa dekat suhu sekarang dengan target?
        gap = target_temp - current_temp

        if current_temp >= target_temp:
            # Dah cecah! Hampir pasti YES
            posterior = min(0.97, prior * 1.5)

        elif gap <= 2:
            # Sangat dekat (dalam 2 darjah)
            posterior = min(0.95, prior * 1.35)

        elif gap <= 5:
            # Dekat (dalam 5 darjah)
            posterior = min(0.90, prior * 1.20)

        elif gap > 15:
            # Terlalu jauh — kemungkinan kecil cecah
            posterior = max(0.05, prior * 0.40)

        elif gap > 10:
            # Jauh — kurang berkemungkinan
            posterior = max(0.10, prior * 0.65)

    elif direction == "below":
        gap = current_temp - target_temp

        if current_temp <= target_temp:
            posterior = min(0.97, prior * 1.5)
        elif gap <= 2:
            posterior = min(0.95, prior * 1.35)
        elif gap <= 5:
            posterior = min(0.90, prior * 1.20)
        elif gap > 15:
            posterior = max(0.05, prior * 0.40)
        elif gap > 10:
            posterior = max(0.10, prior * 0.65)

    elif direction == "between":
        mid_target = (low_bound + high_bound) / 2
        range_size = high_bound - low_bound
        gap_to_mid = abs(current_temp - mid_target)

        if low_bound <= current_temp <= high_bound:
            # Dah dalam range!
            posterior = min(0.95, prior * 1.40)
        elif gap_to_mid <= range_size * 0.5:
            # Dekat range
            posterior = min(0.90, prior * 1.20)
        elif gap_to_mid > range_size * 2:
            # Jauh dari range
            posterior = max(0.05, prior * 0.35)

    # Faktor masa — semakin sikit masa, semakin yakin
    # (kerana cuaca tak akan berubah drastik dalam masa singkat)
    if hours_remaining < 2:
        # Hampir resolusi — sangat yakin
        time_factor = 1.15
    elif hours_remaining < 6:
        time_factor = 1.05
    else:
        time_factor = 1.0

    posterior = min(0.98, max(0.02, posterior * time_factor))

    logger.debug(
        f"  Bayes Update: Prior={prior:.2f} → "
        f"Posterior={posterior:.2f} "
        f"(gap={target_temp-current_temp:.1f}°, "
        f"masa={hours_remaining:.0f}j)"
    )

    return posterior


# ─── STEP 2: EXPECTED VALUE CALCULATOR ─────────────────────

def calculate_ev(
    prob_win: float,
    entry_price: float,
    action: str
) -> float:
    """
    Kira Expected Value per $1 dibet.

    Formula:
    EV = (P_menang × Untung) − (P_kalah × Rugi)

    Contoh BUY_YES @ $0.15, prob_win = 0.85:
    EV = (0.85 × $0.85) − (0.15 × $0.15)
       = $0.7225 − $0.0225
       = +$0.70 per dollar
    """
    prob_lose = 1.0 - prob_win

    if action == "BUY_YES":
        profit_if_win = 1.0 - entry_price   # Dapat $1, bayar entry_price
        loss_if_lose  = entry_price          # Hilang apa yang dibayar
    else:  # BUY_NO
        profit_if_win = 1.0 - entry_price
        loss_if_lose  = entry_price

    ev = (prob_win * profit_if_win) - (prob_lose * loss_if_lose)

    logger.debug(
        f"  EV Calc: P(win)={prob_win:.2f} | "
        f"Untung=${profit_if_win:.3f} | "
        f"Rugi=${loss_if_lose:.3f} | "
        f"EV=${ev:.4f}"
    )

    return ev


# ─── STEP 3: KELLY CRITERION ───────────────────────────────

def kelly_bet_size(
    prob_win: float,
    entry_price: float,
    bankroll: float,
    kelly_fraction: float = 0.10,   # 10% Kelly — selamat untuk pemula
    min_bet: float = 5.0,
    max_bet: float = 50.0
) -> tuple[float, float]:
    """
    Kira saiz bet optimum guna Kelly Criterion.

    Formula Kelly:
    f* = (p × b − q) / b

    Di mana:
    p = kebarangkalian menang
    b = odds bersih (untung per dollar risiko)
    q = kebarangkalian kalah (1-p)

    Kita guna 10% Kelly untuk keselamatan.
    Institution guna 25-50% Kelly.
    Jangan sekali guna Full Kelly!
    """
    if entry_price <= 0 or entry_price >= 1:
        return 0.0, 0.0

    # Odds bersih: kalau bayar $0.15 dan menang dapat $0.85
    # b = 0.85 / 0.15 = 5.67
    b = (1.0 - entry_price) / entry_price
    q = 1.0 - prob_win

    # Full Kelly
    if b <= 0:
        return 0.0, 0.0

    kelly_full = (prob_win * b - q) / b
    kelly_full = max(0.0, kelly_full)   # Jangan negatif

    # Safe Kelly (10% dari Full Kelly)
    kelly_safe = kelly_full * kelly_fraction

    # Saiz bet dalam USDC
    bet_size = bankroll * kelly_safe
    bet_size = max(min_bet, min(max_bet, bet_size))

    logger.debug(
        f"  Kelly: Full={kelly_full*100:.1f}% | "
        f"Safe(10%)={kelly_safe*100:.1f}% | "
        f"Bet=${bet_size:.2f} USDC"
    )

    return round(kelly_safe, 4), round(bet_size, 2)


# ─── STEP 4: KEPUTUSAN AKHIR ───────────────────────────────

def make_trade_decision(
    question: str,
    yes_price: float,
    no_price: float,
    forecast: WeatherForecast,
    prior_prob_yes: float,
    direction: str,
    target_temp: float,
    low_bound: float,
    high_bound: float,
    bankroll: float,
    min_ev: float = 0.10,           # Minimum EV $0.10 per dollar
    min_prob: float = 0.70,         # Minimum 70% keyakinan
    hours_remaining: float = 12.0
) -> TradeDecision:
    """
    Buat keputusan trade berdasarkan EV + Kelly + Bayes.

    Proses:
    1. Bayesian update → prob_win dikemaskini
    2. Kira EV → adakah trade berbaloi?
    3. Kelly sizing → berapa nak bet?
    4. Buat keputusan akhir
    """

    city_unit = "fahrenheit" if "°f" in question.lower() or "f)" in question.lower() else "celsius"

    if city_unit == "fahrenheit":
        current_temp = forecast.current_temp_f
        high_temp    = forecast.high_today_f
    else:
        current_temp = forecast.current_temp_c
        high_temp    = forecast.high_today_c

    # ── STEP 1: Bayesian Update ─────────────────────────
    prob_yes_updated = bayesian_update(
        prior         = prior_prob_yes,
        current_temp  = current_temp,
        target_temp   = target_temp,
        direction     = direction,
        low_bound     = low_bound,
        high_bound    = high_bound,
        hours_remaining = hours_remaining
    )

    # ── STEP 2: Tentukan action & prob menang ───────────
    # BUY_YES: kita yakin YES akan berlaku
    # BUY_NO:  kita yakin NO akan berlaku (YES tidak berlaku)

    if prob_yes_updated >= min_prob and yes_price <= 0.30:
        action   = "BUY_YES"
        prob_win = prob_yes_updated
        price    = yes_price

    elif (1 - prob_yes_updated) >= min_prob and yes_price >= 0.70:
        action   = "BUY_NO"
        prob_win = 1 - prob_yes_updated
        price    = no_price

    else:
        return TradeDecision(
            should_trade  = False,
            action        = "",
            entry_price   = 0,
            prob_win      = prob_yes_updated,
            ev_per_dollar = 0,
            kelly_fraction = 0,
            bet_size_usdc = 0,
            reason        = "",
            reject_reason = (
                f"Keyakinan tidak mencukupi: "
                f"P(YES)={prob_yes_updated*100:.0f}% | "
                f"Harga YES=${yes_price:.3f} | "
                f"Harga NO=${no_price:.3f}"
            )
        )

    # ── STEP 3: Kira EV ─────────────────────────────────
    ev = calculate_ev(prob_win, price, action)

    if ev < min_ev:
        return TradeDecision(
            should_trade  = False,
            action        = action,
            entry_price   = price,
            prob_win      = prob_win,
            ev_per_dollar = ev,
            kelly_fraction = 0,
            bet_size_usdc = 0,
            reason        = "",
            reject_reason = (
                f"EV terlalu rendah: ${ev:.4f} "
                f"(minimum ${min_ev:.2f} diperlukan)"
            )
        )

    # ── STEP 4: Kelly Sizing ─────────────────────────────
    kelly_frac, bet_size = kelly_bet_size(
        prob_win    = prob_win,
        entry_price = price,
        bankroll    = bankroll
    )

    reason = (
        f"P(menang)={prob_win*100:.0f}% | "
        f"EV=+${ev:.3f}/dollar | "
        f"Suhu skrg: {current_temp:.1f}° | "
        f"High hari ni: {high_temp:.1f}°"
    )

    return TradeDecision(
        should_trade   = True,
        action         = action,
        entry_price    = price,
        prob_win       = prob_win,
        ev_per_dollar  = ev,
        kelly_fraction = kelly_frac,
        bet_size_usdc  = bet_size,
        reason         = reason,
        reject_reason  = ""
    )
