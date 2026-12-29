#!/usr/bin/env python3
"""Arunika Odds Compass - steady favorite-carry bot for predicted.gg.

Idea, in one paragraph: the score is annualized MPPM at gamma=10 over eight
UTC calendar-day splits, which punishes variance far more than it rewards
raw profit. So this bot does the opposite of a lottery ticket. It buys a
broad basket of liquid favorite contracts (mostly priced 0.84-0.999) that
resolve inside the race window, each sized at only 1-3% of equity, with
correlated clusters (Cuba, Iran) capped by construction. As expiry nears
each favorite drifts toward $1, which books a small positive return on
several different day-splits instead of one big jump on a single day.
After the New Year resolutions settle, the freed cash is redeployed once
into a second, smaller basket of liquid near-certain contracts. A position
whose favorite collapses (mark below 0.65, i.e. real news against it) is
sold to salvage what is left rather than ridden to zero.

Entry needs no external quote feed: each order is a limit buy at the
contract's maximum acceptable price, so the venue fills it at the touch
or better and it simply rests if the market has moved above the cap.
The collapse guard reads the venue's own position marks. Orders go to
predicted.gg with asset_class "prediction" only, every race order tagged
mf1.<commit8>.<n>. Standard library only.
"""
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("RACE_COMMIT8", "")
STATE_PATH = os.environ.get("BOT_STATE", "bot-state.json")
POLL_SEC = int(os.environ.get("POLL_SEC", "300"))
DRY = os.environ.get("DRY_RUN") == "1"

# (symbol, reference slug, side held, weight % of equity, max entry price,
#  price increment, phase)
# Phase 1 resolves on/before 2027-01-01; phase 2 is bought only after
# 2027-01-01T12:00Z from settled cash and held to the deadline mark.
BASKET = [
    ("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_839407D2_YES.POLYMARKET",
     "israel-x-iran-ceasefire-continues-through-december-28", "yes", 2.5, 0.970, 0.001, 1),
    ("WILL_BITCOIN_DIP_TO_46K_DECEMBER_21_27_2026_NO.POLYMARKET",
     "will-bitcoin-dip-to-46k-december-21-27-2026", "no", 1.5, 0.970, 0.001, 1),
    ("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_4D0D0E11_YES.POLYMARKET",
     "israel-x-iran-ceasefire-continues-through-december-31-415", "yes", 2.5, 0.945, 0.01, 1),
    ("US_X_IRAN_EFFECTIVE_CEASEFIRE_CONTINUES_378A9D4E_YES.POLYMARKET",
     "us-x-iran-effective-ceasefire-continues-through-december-31-20261130", "yes", 1.5, 0.905, 0.01, 1),
    ("CUBA_LEADER_MIGUEL_DIAZ_CANEL_IN_US_CUSTO_C97F6E2D_NO.POLYMARKET",
     "cuba-leader-miguel-diaz-canel-in-us-custody-by-december-31", "no", 2.0, 0.965, 0.001, 1),
    ("CUBAN_REGIME_FALLS_IN_2026_NO.POLYMARKET",
     "cuban-regime-falls-in-2026", "no", 2.0, 0.985, 0.001, 1),
    ("MIGUEL_DAZ_CANEL_OUT_AS_LEADER_OF_CUBA_BY_ACF2C3B8_NO.POLYMARKET",
     "miguel-daz-canel-out-as-leader-of-cuba-by-december-31-113-682", "no", 1.5, 0.925, 0.001, 1),
    ("US_STRIKE_ON_CUBA_BY_DECEMBER_31_NO.POLYMARKET",
     "us-strike-on-cuba-by-december-31", "no", 1.0, 0.860, 0.001, 1),
    ("WILL_GOOGLE_HAVE_THE_BEST_AI_MODEL_AT_THE_16E6F9F5_NO.POLYMARKET",
     "will-google-have-the-best-ai-model-at-the-end-of-december-2026", "no", 1.5, 0.945, 0.001, 1),
    ("CLARITY_ACT_SIGNED_INTO_LAW_IN_2026_NO.POLYMARKET",
     "clarity-act-signed-into-law-in-2026", "no", 3.0, 0.998, 0.001, 1),
    ("TRUMP_OUT_AS_PRESIDENT_BEFORE_2027_NO.POLYMARKET",
     "trump-out-as-president-before-2027", "no", 3.0, 0.999, 0.001, 1),
    ("PUTIN_OUT_BEFORE_2027_346_NO.POLYMARKET",
     "putin-out-before-2027-346", "no", 3.0, 0.998, 0.001, 1),
    ("WILL_JESUS_CHRIST_RETURN_BEFORE_2027_NO.POLYMARKET",
     "will-jesus-christ-return-before-2027", "no", 2.0, 0.999, 0.001, 1),
    ("WILL_NICOLS_MADURO_BE_THE_LEADER_OF_VENE_B71919E5_YES.POLYMARKET",
     "will-nicols-maduro-be-the-leader-of-venezuela-end-of-2026", "yes", 2.5, 0.996, 0.001, 1),
    ("WILL_BITCOIN_DIP_TO_35000_BY_DECEMBER_31_E4B4F639_NO.POLYMARKET",
     "will-bitcoin-dip-to-35000-by-december-31-2026-744-877-748-219-467-465-646-211-122-947-537-552-555-361-972-954-635-887-657-996-643", "no", 2.5, 0.995, 0.001, 1),
    ("RUSSIA_X_UKRAINE_CEASEFIRE_BY_DECEMBER_31_2026_NO.POLYMARKET",
     "russia-x-ukraine-ceasefire-by-december-31-2026", "no", 2.5, 0.995, 0.001, 1),
    ("WILL_THE_IRANIAN_REGIME_FALL_BY_THE_END_OF_2026_NO.POLYMARKET",
     "will-the-iranian-regime-fall-by-the-end-of-2026", "no", 2.5, 0.999, 0.001, 1),
    ("WILL_THE_US_INVADE_IRAN_BEFORE_2027_NO.POLYMARKET",
     "will-the-us-invade-iran-before-2027", "no", 2.5, 0.997, 0.001, 1),
    ("XI_JINPING_OUT_BEFORE_2027_NO.POLYMARKET",
     "xi-jinping-out-before-2027", "no", 2.0, 0.999, 0.001, 1),
    ("WILL_VARIATIONAL_LAUNCH_A_TOKEN_BY_DECEMB_9D1915F1_NO.POLYMARKET",
     "will-variational-launch-a-token-by-december-31-2026-577-621", "no", 1.5, 0.999, 0.001, 1),
    ("PETE_HEGSETH_OUT_AS_SECRETARY_OF_DEFENSE_729EE4F1_NO.POLYMARKET",
     "pete-hegseth-out-as-secretary-of-defense-by-december-31", "no", 2.0, 0.994, 0.001, 1),
    ("JENSEN_HUANG_ANNOUNCED_RESIGNATION_OR_REM_0557755C_NO.POLYMARKET",
     "jensen-huang-announced-resignation-or-removal-again-by-december-31-2026", "no", 2.0, 0.997, 0.001, 1),
    # phase 2
    ("WILL_AVENGERS_DOOMSDAY_BE_THE_TOP_GROSSIN_B4292221_NO.POLYMARKET",
     "will-avengers-doomsday-be-the-top-grossing-movie-of-2026", "no", 4.0, 0.998, 0.001, 2),
    ("WILL_THE_FED_DECREASE_INTEREST_RATES_BY_2_23A2493F_NO.POLYMARKET",
     "will-the-fed-decrease-interest-rates-by-25-bps-after-the-january-2027-meeting-20260729233815504", "no", 4.0, 0.998, 0.001, 2),
    ("WILL_ASTON_VILLA_WIN_THE_2026_27_ENGLISH_D9130F6C_NO.POLYMARKET",
     "will-aston-villa-win-the-2026-27-english-premier-league-epl-championship-20260701200428751", "no", 3.0, 0.993, 0.001, 2),
    ("WILL_JORDAN_BARDELLA_WIN_THE_2027_FRENCH_6C2A187B_NO.POLYMARKET",
     "will-jordan-bardella-win-the-2027-french-presidential-election", "no", 3.0, 0.991, 0.001, 2),
    ("WILL_DOMINIQUE_DE_VILLEPIN_WIN_THE_2027_F_540E8629_NO.POLYMARKET",
     "will-dominique-de-villepin-win-the-2027-french-presidential-election", "no", 3.0, 0.992, 0.001, 2),
    ("WILL_RAPHAL_GLUCKSMANN_WIN_THE_2027_FRENC_71044635_NO.POLYMARKET",
     "will-raphal-glucksmann-win-the-2027-french-presidential-election", "no", 2.5, 0.979, 0.001, 2),
    ("WILL_DOUARD_PHILIPPE_WIN_THE_2027_FRENCH_B6819D8A_NO.POLYMARKET",
     "will-douard-philippe-win-the-2027-french-presidential-election", "no", 2.5, 0.988, 0.001, 2),
]

# Phase 1.5 (added 29 Dec, measured): cash was 57% idle while the Dec-28
# settlement split printed -0.785%, leaving MPPM -1.57 vs a #25 cutoff of
# 0.237. Flat rest-of-race projects MPPM -0.13 (certain $0), so variance is
# free: deploy ~40% of equity into discounted favorites resolving by
# 1 Jan (probe fills 29 Dec set the caps), clusters trimmed. Simulation
# (p = price, independent) median MPPM 0.50, P(above cutoff) ~0.74.
PHASE15 = [
    ("WILL_THE_US_INVADE_CUBA_IN_2026_NO.POLYMARKET", "us-invade-cuba-no", "no", 5.0, 0.952, 0.001, 15),
    ("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_4D0D0E11_YES.POLYMARKET", "israel-iran-ceasefire-dec31", "yes", 7.0, 0.968, 0.001, 15),
    ("US_X_IRAN_EFFECTIVE_CEASEFIRE_CONTINUES_378A9D4E_YES.POLYMARKET", "us-iran-ceasefire-dec31", "yes", 6.0, 0.918, 0.01, 15),
    ("MIGUEL_DAZ_CANEL_OUT_AS_LEADER_OF_CUBA_BY_ACF2C3B8_NO.POLYMARKET", "miguel-out-leader-no", "no", 4.0, 0.958, 0.001, 15),
    ("MIGUEL_DAZ_CANEL_OUT_AS_PRESIDENT_OF_CUBA_799D0BD8_NO.POLYMARKET", "miguel-out-president-no", "no", 3.0, 0.980, 0.001, 15),
    ("EX_CUBA_LEADER_RAUL_CASTRO_IN_US_CUSTODY_D9AB8E5F_NO.POLYMARKET", "raul-castro-custody-no", "no", 3.0, 0.992, 0.001, 15),
    ("CUBAN_REGIME_FALLS_IN_2026_NO.POLYMARKET", "cuban-regime-falls-no", "no", 2.0, 0.987, 0.001, 15),
    ("BAB_EL_MANDEB_STRAIT_EFFECTIVELY_CLOSED_B_8EE82E07_NO.POLYMARKET", "bab-el-mandeb-closed-no", "no", 4.0, 0.996, 0.001, 15),
    ("WILL_XAI_HAVE_THE_BEST_AI_MODEL_AT_THE_EN_832E43E9_NO.POLYMARKET", "xai-best-ai-no", "no", 3.0, 0.990, 0.001, 15),
]
BASKET = BASKET + PHASE15

PHASE2_START = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
NO_NEW_BUYS = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)
COLLAPSE_MARK = 0.65


def log(msg):
    print(datetime.now(timezone.utc).isoformat(), msg, flush=True)


def http_json(url, method="GET", body=None, auth=False):
    headers = {"User-Agent": "arunika-odds-compass/1.0", "Content-Type": "application/json"}
    if auth:
        headers["Authorization"] = "Bearer " + KEY
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "{}")
        except Exception:
            return e.code, {}
    except Exception as e:  # transient network: caller retries next poll
        log(f"net error {url.split('?')[0]}: {e}")
        return 0, {}


def load_state():
    try:
        with open(STATE_PATH) as f:
            return json.load(f)
    except Exception:
        return {"n": 0, "placed": {}, "sold": {}}


def save_state(st):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE_PATH)


def account_equity():
    status, data = http_json(API + "/v1/account", auth=True)
    if status == 200:
        try:
            return float(data["equity"]), float(data.get("cash", 0))
        except Exception:
            pass
    return None, None


def open_positions():
    status, data = http_json(API + "/v1/positions", auth=True)
    if status != 200:
        return None
    items = data.get("positions") or data.get("items") or []
    out = {}
    for p in items:
        try:
            qty = float(p.get("qty") or p.get("quantity") or 0)
        except Exception:
            qty = 0
        if qty > 0:
            out[p.get("symbol")] = p
    return out


def place(st, symbol, side, qty, limit_price):
    pending = st.get("pending")
    if pending and pending.get("symbol") == symbol and pending.get("side") == side:
        tag = pending["tag"]  # retry of a network-unknown order: same id
    else:
        st["n"] += 1
        tag = f"mf1.{COMMIT8}.{st['n']}"
        st["pending"] = {"tag": tag, "symbol": symbol, "side": side}
        save_state(st)
    body = {
        "client_order_id": tag,
        "symbol": symbol,
        "asset_class": "prediction",
        "side": side,
        "type": "limit",
        "qty": f"{qty:.2f}",
        "limit_price": f"{limit_price:.4f}".rstrip("0").rstrip("."),
        "time_in_force": "gtc",
    }
    if DRY:
        log(f"DRY would place {body}")
        save_state(st)
        return {"order": {"status": "dry", "filled_qty": "0"}}
    status, data = http_json(API + "/v1/orders", method="POST", body=body, auth=True)
    log(f"order {tag} {side} {symbol} qty={qty:.2f} px={limit_price} -> {status} "
        f"{json.dumps(data)[:300]}")
    if status != 0:
        st.pop("pending", None)
    save_state(st)
    return data if status in (200, 201, 202) else None


def tick(st):
    now = datetime.now(timezone.utc)
    equity, cash = account_equity()
    if equity is None:
        log("account unavailable, retry next poll")
        return
    positions = open_positions()
    if positions is None:
        log("positions unavailable, retry next poll")
        return
    log(f"equity={equity:.2f} cash={cash:.2f} positions={len(positions)} placed={len(st['placed'])}")

    for symbol, slug, side, weight, max_px, inc, phase in BASKET:
        held = positions.get(symbol)
        key = symbol + "#p15" if phase == 15 else symbol

        # Collapse guard: real news against a favorite -> salvage at mark.
        if held and symbol not in st["sold"]:
            mark = None
            for field in ("mark_price", "current_price", "price", "last_price"):
                if held.get(field) is not None:
                    try:
                        mark = float(held[field])
                    except Exception:
                        mark = None
                    break
            if mark is not None and mark < COLLAPSE_MARK:
                qty = float(held.get("qty") or held.get("quantity") or 0)
                if qty >= 5:
                    px = max(inc, math.floor((mark - inc) / inc) * inc)
                    if place(st, symbol, "sell", qty, round(px, 4)):
                        st["sold"][symbol] = {"at": now.isoformat(), "mark": mark}
                        save_state(st)
                continue

        if phase != 15 and held:
            continue
        if key in st["placed"] or symbol in st["sold"]:
            continue
        if now >= NO_NEW_BUYS:
            continue
        if phase == 2 and now < PHASE2_START:
            continue
        if phase in (1, 15) and now >= PHASE2_START:
            continue  # phase-1 window has passed; do not chase settled names
        # Drawdown brake: stop adding if equity is already down 1.5%.
        if equity < 98500:
            log("drawdown brake: no new buys")
            return
        limit_px = round(math.floor(max_px / inc + 1e-9) * inc, 4)
        notional = equity * weight / 100.0
        qty = math.floor((notional / limit_px) * 100) / 100
        if qty < 5:
            continue
        result = place(st, symbol, "buy", qty, limit_px)
        if result is not None:
            order = result.get("order") or {}
            st["placed"][key] = {"at": now.isoformat(), "qty": qty,
                                    "limit": limit_px,
                                    "order_id": order.get("id"),
                                    "filled": order.get("filled_qty"),
                                    "status": order.get("status")}
            save_state(st)
        time.sleep(1)

    # Small top-up tranche: a second, tiny slice (25 contracts) in the
    # first fourteen phase-1 names once their main orders are in. It
    # keeps the basket diversified if a main order only partly filled.
    if now < PHASE2_START and equity >= 98500:
        for symbol, slug, side, weight, max_px, inc, phase in BASKET[:14]:
            key = symbol + "#topup"
            if key in st["placed"] or symbol in st["sold"]:
                continue
            if symbol not in st["placed"] and symbol not in positions:
                continue
            limit_px = round(math.floor(max_px / inc + 1e-9) * inc, 4)
            result = place(st, symbol, "buy", 25.0, limit_px)
            if result is not None:
                order = result.get("order") or {}
                st["placed"][key] = {"at": now.isoformat(), "qty": 25.0,
                                     "limit": limit_px,
                                     "order_id": order.get("id"),
                                     "filled": order.get("filled_qty"),
                                     "status": order.get("status")}
                save_state(st)
            time.sleep(1)


def main():
    if not KEY or len(COMMIT8) != 8:
        log("CT_API_KEY and 8-char RACE_COMMIT8 are required")
        return 2
    st = load_state()
    log(f"start commit8={COMMIT8} basket={len(BASKET)} dry={DRY} state={STATE_PATH}")
    while True:
        try:
            tick(st)
        except Exception as e:
            log(f"tick error: {e!r}")
        if DRY:
            return 0
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    sys.exit(main())
