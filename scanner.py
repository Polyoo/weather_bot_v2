# ============================================================
#  scanner.py — WEATHER SCANNER + QUANT ENGINE
#  Setiap peluang dikira EV + Kelly + Bayes dulu!
# ============================================================

import requests
import json
import re
import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple
from config import (
    GAMMA_API_URL, CITIES,
    MAX_YES_PRICE, MIN_YES_FOR_NO,
    MIN_EV_PER_DOLLAR, MIN_CONFIDENCE,
    KELLY_FRACTION, BANKROLL_USDC,
    MIN_BET_USDC, MAX_BET_USDC
)
from weather import fetch_all_forecasts, WeatherForecast
from quant_engine import make_trade_decision, TradeDecision

logger = logging.getLogger(__name__)


@dataclass
class WeatherMarket:
    market_id: str
    question: str
    city: str
    yes_price: float
    no_price: float
    token_yes: str
    token_no: str
    volume: float


@dataclass
class WeatherOpportunity:
    market: WeatherMarket
    forecast: WeatherForecast
    decision: TradeDecision


def fetch_weather_markets() -> List[WeatherMarket]:
    """Cari semua weather markets aktif di Polymarket."""
    logger.info("📡 Mencari weather markets...")

    keywords = [
        "temperature", "degrees", "fahrenheit", "celsius",
        "weather", "high temp", "low temp", "°f", "°c"
    ]

    try:
        r = requests.get(
            f"{GAMMA_API_URL}/markets",
            params={
                "active": "true", "closed": "false",
                "order": "volumeNum", "ascending": "false",
                "limit": 500
            },
            timeout=30
        )
        r.raise_for_status()

        markets = []
        for m in r.json():
            q = m.get("question", "").lower()

            if not any(kw in q for kw in keywords):
                continue

            city_found = None
            for city, data in CITIES.items():
                if any(kw in q for kw in data["keywords"]):
                    city_found = city
                    break

            if not city_found:
                continue

            try:
                prices    = json.loads(m.get("outcomePrices", "[]"))
                token_ids = json.loads(m.get("clobTokenIds", "[]"))

                if len(prices) < 2 or len(token_ids) < 2:
                    continue

                yes_p = float(prices[0])
                no_p  = float(prices[1])

                if yes_p <= 0.01 or yes_p >= 0.99:
                    continue

                markets.append(WeatherMarket(
                    market_id = m.get("id", ""),
                    question  = m.get("question", ""),
                    city      = city_found,
                    yes_price = yes_p,
                    no_price  = no_p,
                    token_yes = token_ids[0],
                    token_no  = token_ids[1],
                    volume    = float(m.get("volumeNum", 0))
                ))
            except Exception:
                continue

        logger.info(f"✅ {len(markets)} weather markets dijumpai")
        return markets

    except Exception as e:
        logger.error(f"❌ {e}")
        return []


def extract_market_params(question: str) -> Optional[Tuple]:
    """
    Extract parameter suhu dari soalan pasaran.
    Return: (direction, target, low_bound, high_bound)
    """
    q = question.lower()

    # Between X and Y
    m = re.search(r'between\s+(\d+(?:\.\d+)?)\s+and\s+(\d+(?:\.\d+)?)', q)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        return ("between", (lo+hi)/2, lo, hi)

    # X-Y range
    m = re.search(r'(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*(?:°|degrees|f|c)', q)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        return ("between", (lo+hi)/2, lo, hi)

    # Above/exceed/over X
    m = re.search(r'(?:above|exceed|over|higher than|at least|reach)\s+(\d+(?:\.\d+)?)', q)
    if m:
        t = float(m.group(1))
        return ("above", t, 0, 0)

    # Below/under/less than X
    m = re.search(r'(?:below|under|less than|lower than|not exceed)\s+(\d+(?:\.\d+)?)', q)
    if m:
        t = float(m.group(1))
        return ("below", t, 0, 0)

    return None


def get_prior_probability(
    forecast: WeatherForecast,
    direction: str,
    target: float,
    low_bound: float,
    high_bound: float,
    city: str
) -> float:
    """
    Kira prior probability dari forecast NOAA/ECMWF.
    Ini adalah anggaran awal sebelum Bayesian update.
    """
    unit = CITIES[city]["unit"]

    if unit == "fahrenheit":
        high = forecast.high_today_f
        low  = forecast.low_today_f
    else:
        high = forecast.high_today_c
        low  = forecast.low_today_c

    conf = forecast.confidence

    if direction == "above":
        if high > target + 5:
            return conf * 0.95
        elif high > target:
            return conf * 0.80
        elif high > target - 3:
            return conf * 0.50
        elif high > target - 8:
            return conf * 0.25
        else:
            return conf * 0.05

    elif direction == "below":
        if low < target - 5:
            return conf * 0.95
        elif low < target:
            return conf * 0.80
        elif low < target + 3:
            return conf * 0.50
        else:
            return conf * 0.10

    elif direction == "between":
        if low_bound <= high <= high_bound:
            return conf * 0.85
        elif abs(high - (low_bound+high_bound)/2) < (high_bound-low_bound):
            return conf * 0.50
        else:
            return conf * 0.10

    return 0.5


def scan_weather_markets(bankroll: float) -> List[WeatherOpportunity]:
    """
    Scan semua weather markets dengan quant engine.
    Setiap peluang mesti lulus EV + Kelly + Bayes test.
    """
    logger.info(f"\n🌤️  WEATHER QUANT SCAN | Bankroll: ${bankroll:.2f}")
    logger.info(f"   Min EV: ${MIN_EV_PER_DOLLAR} | Min Confidence: {MIN_CONFIDENCE*100:.0f}%")

    forecasts = fetch_all_forecasts()
    if not forecasts:
        logger.error("❌ Gagal ambil cuaca!")
        return []

    markets = fetch_weather_markets()
    if not markets:
        logger.warning("⚠️  Tiada weather markets")
        return []

    opportunities = []
    rejected      = 0

    for market in markets:
        forecast = forecasts.get(market.city)
        if not forecast:
            continue

        params = extract_market_params(market.question)
        if not params:
            continue

        direction, target, low_b, high_b = params

        # Kira prior probability dari forecast
        prior = get_prior_probability(
            forecast, direction, target,
            low_b, high_b, market.city
        )

        # Hantar ke Quant Engine untuk EV + Kelly + Bayes
        decision = make_trade_decision(
            question        = market.question,
            yes_price       = market.yes_price,
            no_price        = market.no_price,
            forecast        = forecast,
            prior_prob_yes  = prior,
            direction       = direction,
            target_temp     = target,
            low_bound       = low_b,
            high_bound      = high_b,
            bankroll        = bankroll,
            min_ev          = MIN_EV_PER_DOLLAR,
            min_prob        = MIN_CONFIDENCE,
            hours_remaining = 12.0
        )

        if decision.should_trade:
            opportunities.append(WeatherOpportunity(
                market=market,
                forecast=forecast,
                decision=decision
            ))
            logger.info(
                f"\n  ✅ LULUS QUANT TEST!"
                f"\n     {market.question[:55]}..."
                f"\n     Bandar   : {market.city}"
                f"\n     Tindakan : {decision.action} @ ${decision.entry_price:.3f}"
                f"\n     P(menang): {decision.prob_win*100:.0f}%"
                f"\n     EV       : +${decision.ev_per_dollar:.3f} per dollar"
                f"\n     Kelly    : {decision.kelly_fraction*100:.1f}% → Bet ${decision.bet_size_usdc:.2f}"
                f"\n     Sebab    : {decision.reason}"
            )
        else:
            rejected += 1
            logger.debug(f"  ❌ Ditolak: {decision.reject_reason}")

    logger.info(
        f"\n📊 Keputusan Scan:"
        f"\n   ✅ Lulus  : {len(opportunities)} peluang"
        f"\n   ❌ Ditolak: {rejected} pasaran"
        f"\n   📋 Jumlah : {len(markets)} weather markets"
    )

    return opportunities
