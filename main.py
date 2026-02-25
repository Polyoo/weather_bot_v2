#!/usr/bin/env python3
# ============================================================
#  main.py — WEATHER QUANT BOT v2
#  EV + Kelly Criterion + Bayesian Updates
#  Jalankan: python main.py
# ============================================================

import time
import logging
import sys
from datetime import datetime
from config import (
    SCAN_INTERVAL_SECONDS, BANKROLL_USDC,
    MAX_TOTAL_EXPOSURE, DRY_RUN,
    REPORT_INTERVAL_MINUTES, PRIVATE_KEY
)
from scanner import scan_weather_markets
from executor import get_client, execute
from weather import fetch_all_forecasts
from telegram_notify import (
    notify_started, notify_weather, notify_opportunity,
    notify_trade_result, notify_hourly_report,
    notify_stop, notify_emergency
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)


def banner():
    logger.info("=" * 55)
    logger.info("  🌤️  WEATHER QUANT BOT v2")
    logger.info("  EV Calculator + Kelly Criterion + Bayes Update")
    logger.info("=" * 55)
    logger.info(f"  Mod      : {'DRY RUN (Simulasi)' if DRY_RUN else '🔴 LIVE!'}")
    logger.info(f"  Bankroll : ${BANKROLL_USDC:.2f} USDC")
    logger.info(f"  Scan     : setiap {SCAN_INTERVAL_SECONDS} saat")
    logger.info(f"  Sumber   : Open-Meteo — NOAA + ECMWF (PERCUMA)")
    logger.info("=" * 55)
    logger.info("")
    logger.info("  LOGIK BOT:")
    logger.info("  1. Ambil forecast suhu dari NOAA + ECMWF")
    logger.info("  2. Bayesian Update → kemas kini probability")
    logger.info("  3. Kira EV → adakah trade berbaloi?")
    logger.info("  4. Kelly Criterion → berapa nak bet?")
    logger.info("  5. Execute hanya kalau semua 3 lulus!")
    logger.info("=" * 55)


def run():
    banner()

    client   = None
    deployed = 0.0

    if "ISI" not in PRIVATE_KEY and not DRY_RUN:
        client = get_client()

    # ── Statistik ──────────────────────────────────────────
    scan_count   = 0
    total_opps   = 0
    total_trades = 0
    total_wins   = 0
    session_profit = 0.0
    hour_profit    = 0.0
    all_ev         = []
    all_prob       = []
    last_report    = time.time()
    last_weather   = 0

    notify_started(DRY_RUN, BANKROLL_USDC)
    logger.info("\n🤖 Bot berjalan... (Ctrl+C untuk henti)\n")

    try:
        while True:
            scan_count += 1
            logger.info(f"\n{'─'*50}")
            logger.info(
                f"  SCAN #{scan_count} | "
                f"{datetime.now().strftime('%H:%M:%S')} | "
                f"Modal: ${BANKROLL_USDC - deployed:.2f} tersedia"
            )
            logger.info(f"{'─'*50}")

            # ── Update cuaca Telegram setiap 30 minit ─────
            now = time.time()
            if now - last_weather > 1800:
                forecasts = fetch_all_forecasts()
                if forecasts:
                    notify_weather(forecasts)
                    last_weather = now

            # ── Scan + Quant Analysis ──────────────────────
            opportunities = scan_weather_markets(
                bankroll=BANKROLL_USDC - deployed
            )
            total_opps += len(opportunities)

            if not opportunities:
                logger.info(
                    "💤 Tiada peluang lulus quant test sekarang.\n"
                    "   (EV terlalu rendah atau keyakinan tidak cukup)"
                )
            else:
                # Susun ikut EV tertinggi
                opportunities.sort(
                    key=lambda x: x.decision.ev_per_dollar,
                    reverse=True
                )

                for opp in opportunities:
                    d = opp.decision

                    # Semak modal
                    if deployed + d.bet_size_usdc > MAX_TOTAL_EXPOSURE:
                        logger.warning(
                            f"⚠️  Modal tidak cukup untuk "
                            f"${d.bet_size_usdc:.2f} bet"
                        )
                        continue

                    # Log quant summary
                    logger.info(
                        f"\n  🎯 QUANT APPROVED:"
                        f"\n     {opp.market.question[:55]}..."
                        f"\n     {d.action} @ ${d.entry_price:.3f}"
                        f"\n     P(Menang) = {d.prob_win*100:.0f}% | "
                        f"EV = +${d.ev_per_dollar:.3f}/$ | "
                        f"Bet = ${d.bet_size_usdc:.2f}"
                    )

                    # Telegram notification
                    notify_opportunity(opp, DRY_RUN)

                    # Track stats
                    all_ev.append(d.ev_per_dollar)
                    all_prob.append(d.prob_win)

                    # Execute
                    deployed     += d.bet_size_usdc
                    total_trades += 1
                    success       = execute(client, opp)
                    deployed     -= d.bet_size_usdc

                    notify_trade_result(opp, success, DRY_RUN)

                    if success:
                        total_wins     += 1
                        profit          = d.bet_size_usdc * d.ev_per_dollar
                        session_profit += profit
                        hour_profit    += profit
                        logger.info(
                            f"  💰 Trade berjaya! "
                            f"+${profit:.4f} USDC"
                        )
                    else:
                        logger.warning("  ❌ Trade gagal")

                    time.sleep(0.5)

            # ── Laporan sejam ──────────────────────────────
            elapsed = (time.time() - last_report) / 60
            if elapsed >= REPORT_INTERVAL_MINUTES:
                avg_ev   = sum(all_ev) / len(all_ev) if all_ev else 0
                avg_prob = sum(all_prob) / len(all_prob) if all_prob else 0

                notify_hourly_report(
                    scans     = scan_count,
                    opps      = total_opps,
                    trades    = total_trades,
                    wins      = total_wins,
                    profit    = hour_profit,
                    available = BANKROLL_USDC - deployed,
                    avg_ev    = avg_ev,
                    avg_prob  = avg_prob,
                    dry_run   = DRY_RUN
                )

                hour_profit = 0.0
                all_ev      = []
                all_prob    = []
                last_report = time.time()
                logger.info("📊 Laporan sejam → Telegram!")

            # ── Status ringkas ─────────────────────────────
            win_rate = (total_wins/total_trades*100) if total_trades > 0 else 0
            logger.info(
                f"\n  📈 {total_wins}/{total_trades} menang "
                f"({win_rate:.0f}%) | "
                f"Profit: ${session_profit:.4f} USDC"
            )
            logger.info(
                f"  ⏳ Scan seterusnya dalam "
                f"{SCAN_INTERVAL_SECONDS}s..."
            )
            time.sleep(SCAN_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        logger.info("\n\n👋 Bot dihentikan (Ctrl+C)")
        notify_stop(session_profit, total_trades, DRY_RUN)
        logger.info(f"\n  Total Profit : ${session_profit:.4f} USDC")
        logger.info(f"  Total Trade  : {total_trades}")
        logger.info(f"  Win Rate     : {(total_wins/total_trades*100) if total_trades else 0:.0f}%")

    except Exception as e:
        logger.critical(f"\n🚨 RALAT: {e}")
        logger.exception("Stack trace:")
        notify_emergency(str(e))
        sys.exit(1)


if __name__ == "__main__":
    run()
