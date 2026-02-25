# ============================================================
#  executor.py — HANTAR ORDER KE POLYMARKET
# ============================================================

import logging
from config import (
    PRIVATE_KEY, API_KEY, API_SECRET, API_PASSPHRASE,
    POLYMARKET_HOST, POLYGON_CHAIN_ID, DRY_RUN
)
from telegram_notify import notify_trade_result

logger = logging.getLogger(__name__)

try:
    from py_clob_client.client import ClobClient
    from py_clob_client.clob_types import ApiCreds, MarketOrderArgs, OrderType, Side
    CLOB_OK = True
except ImportError:
    CLOB_OK = False


def get_client():
    if not CLOB_OK or "ISI" in PRIVATE_KEY:
        return None
    try:
        creds  = ApiCreds(api_key=API_KEY, api_secret=API_SECRET,
                          api_passphrase=API_PASSPHRASE)
        client = ClobClient(host=POLYMARKET_HOST,
                            chain_id=POLYGON_CHAIN_ID,
                            key=PRIVATE_KEY, creds=creds)
        logger.info("✅ Sambungan CLOB berjaya!")
        return client
    except Exception as e:
        logger.error(f"❌ {e}")
        return None


def execute(client, opp) -> bool:
    """Laksanakan trade berdasarkan peluang yang ditemui."""

    # Tentukan token mana nak beli
    if opp.action == "BUY_YES":
        token_id = opp.market.token_yes
        side     = Side.BUY if CLOB_OK else None
    else:  # BUY_NO
        token_id = opp.market.token_no
        side     = Side.BUY if CLOB_OK else None

    # ── DRY RUN ──────────────────────────────────────────
    if DRY_RUN:
        logger.info(
            f"  [SIM] {opp.action} @ ${opp.entry_price:.3f} | "
            f"${opp.trade_size:.2f} USDC | "
            f"{opp.market.city}"
        )
        notify_trade_result(opp, True, DRY_RUN)
        return True

    # ── LIVE TRADING ─────────────────────────────────────
    if client is None:
        logger.error("❌ Tiada sambungan CLOB!")
        notify_trade_result(opp, False, DRY_RUN)
        return False

    try:
        order_args = MarketOrderArgs(
            token_id=token_id,
            amount=opp.trade_size,
            side=side
        )
        signed = client.create_market_order(order_args)
        resp   = client.post_order(signed, OrderType.FOK)

        success = resp and resp.get("status") == "matched"
        notify_trade_result(opp, success, DRY_RUN)

        if success:
            logger.info(f"  ✅ Order berjaya!")
        else:
            logger.warning(f"  ⚠️  Order tidak diisi: {resp}")

        return success

    except Exception as e:
        logger.error(f"  ❌ Order gagal: {e}")
        notify_trade_result(opp, False, DRY_RUN)
        return False
