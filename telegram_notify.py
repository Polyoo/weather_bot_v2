# ============================================================
#  telegram_notify.py — NOTIFIKASI TELEGRAM v2
# ============================================================

import requests
import logging
from datetime import datetime
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

logger = logging.getLogger(__name__)


def send(msg: str, silent: bool = False) -> bool:
    if "ISI" in TELEGRAM_BOT_TOKEN:
        return False
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id":              TELEGRAM_CHAT_ID,
                "text":                 msg,
                "parse_mode":           "HTML",
                "disable_notification": silent
            },
            timeout=10
        )
        return r.status_code == 200
    except Exception as e:
        logger.warning(f"Telegram: {e}")
        return False


def notify_started(dry_run: bool, bankroll: float):
    send(
        f"🌤️ <b>WEATHER QUANT BOT v2 DIMULAKAN</b>\n"
        f"{'━'*30}\n"
        f"📋 Mod      : {'🔵 DRY RUN' if dry_run else '🔴 LIVE'}\n"
        f"💵 Bankroll : <b>${bankroll:.2f} USDC</b>\n"
        f"🧮 Engine   : EV + Kelly + Bayes\n"
        f"🌍 Bandar   : NYC, London, LA, Chicago, Miami\n"
        f"📡 Sumber   : Open-Meteo (NOAA + ECMWF)\n"
        f"{'━'*30}\n"
        f"⏰ {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
    )


def notify_weather(forecasts: dict):
    lines = [f"🌡️ <b>UPDATE CUACA</b> — {datetime.now().strftime('%H:%M')}\n{'━'*30}"]
    for city, f in forecasts.items():
        lines.append(
            f"📍 <b>{city}</b>\n"
            f"   🌡️ Skrg  : {f.current_temp_c}°C / {f.current_temp_f}°F\n"
            f"   🔺 High  : {f.high_today_c}°C / {f.high_today_f}°F\n"
            f"   🔻 Low   : {f.low_today_c}°C / {f.low_today_f}°F\n"
            f"   ☁️ Keadaan: {f.condition}\n"
            f"   📊 Yakin : {f.confidence*100:.0f}%"
        )
    send("\n".join(lines), silent=True)


def notify_opportunity(opp, dry_run: bool):
    d    = opp.decision
    mode = "[SIM]" if dry_run else "[LIVE]"
    send(
        f"🎯 <b>{mode} PELUANG DITEMUI — QUANT APPROVED</b>\n"
        f"{'━'*30}\n"
        f"📍 <b>{opp.market.city}</b>\n"
        f"❓ {opp.market.question[:60]}...\n"
        f"{'━'*30}\n"
        f"📊 Tindakan : <b>{d.action}</b>\n"
        f"💲 Harga    : <b>${d.entry_price:.3f}</b>\n"
        f"{'━'*30}\n"
        f"🧮 <b>QUANT ANALYSIS:</b>\n"
        f"   🎲 P(Menang) : <b>{d.prob_win*100:.0f}%</b>\n"
        f"   📈 EV/Dollar : <b>+${d.ev_per_dollar:.3f}</b>\n"
        f"   💰 Kelly Bet : <b>${d.bet_size_usdc:.2f} USDC</b>\n"
        f"   📐 Kelly %   : {d.kelly_fraction*100:.1f}% modal\n"
        f"{'━'*30}\n"
        f"🧠 {d.reason}"
    )


def notify_trade_result(opp, success: bool, dry_run: bool):
    d    = opp.decision
    mode = "[SIM]" if dry_run else ""
    emoji = "✅" if success else "❌"
    profit = d.bet_size_usdc * d.ev_per_dollar

    send(
        f"{emoji} <b>{mode} TRADE {'BERJAYA' if success else 'GAGAL'}</b>\n"
        f"{'━'*30}\n"
        f"📍 {opp.market.city} | {d.action}\n"
        f"💲 Harga   : ${d.entry_price:.3f}\n"
        f"💰 Dijangka: {'+'if success else '-'}${profit:.4f} USDC\n"
        f"⏰ {datetime.now().strftime('%H:%M:%S')}"
    )


def notify_hourly_report(
    scans: int, opps: int, trades: int, wins: int,
    profit: float, available: float,
    avg_ev: float, avg_prob: float, dry_run: bool
):
    win_rate = (wins/trades*100) if trades > 0 else 0
    send(
        f"📊 <b>LAPORAN SEJAM — {datetime.now().strftime('%H:%M %d/%m')}</b>\n"
        f"{'━'*30}\n"
        f"📋 Mod           : {'🔵 DRY RUN' if dry_run else '🔴 LIVE'}\n"
        f"{'━'*30}\n"
        f"🔍 Scan           : <b>{scans}</b>\n"
        f"🎯 Peluang Lulus  : <b>{opps}</b>\n"
        f"⚡ Trade Buat     : <b>{trades}</b>\n"
        f"✅ Trade Menang   : <b>{wins}</b>\n"
        f"📈 Win Rate       : <b>{win_rate:.1f}%</b>\n"
        f"{'━'*30}\n"
        f"🧮 <b>QUANT STATS:</b>\n"
        f"   Avg EV/Dollar : <b>${avg_ev:.3f}</b>\n"
        f"   Avg P(Menang) : <b>{avg_prob*100:.0f}%</b>\n"
        f"{'━'*30}\n"
        f"💰 Profit Sejam   : <b>${profit:.4f} USDC</b>\n"
        f"💵 Modal Tersedia : <b>${available:.2f} USDC</b>\n"
        f"⏰ {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
    )


def notify_stop(profit: float, trades: int, dry_run: bool):
    send(
        f"🛑 <b>BOT DIHENTIKAN</b>\n"
        f"{'━'*30}\n"
        f"📋 Mod         : {'🔵 DRY RUN' if dry_run else '🔴 LIVE'}\n"
        f"⚡ Total Trade  : <b>{trades}</b>\n"
        f"💰 Total Profit : <b>${profit:.4f} USDC</b>\n"
        f"⏰ {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
    )


def notify_emergency(reason: str):
    send(
        f"🚨 <b>EMERGENCY STOP!</b>\n"
        f"{'━'*30}\n"
        f"❌ {reason}\n"
        f"⏰ {datetime.now().strftime('%H:%M:%S')}"
    )
