#!/usr/bin/env python3
"""BigBang /postnow base/rh fix + manual relaxed filters + BigBangCall exclusivity (Nov 23 2026).

User report (Nov 23):
1. @BigBangCall posts must be EXCLUSIVE: whatever posts on @BigBangCall
   must NOT post on any other channel in the bot. Keep BigBangCall's level.
2. /postnow for BNB / Base / Robinhood replies "token not found" in
   ~1 second. He posts on BNB/Base/RH too, so a manual /postnow must
   actually post. NO limits on manual posts: tokens from 1K to 1M MC
   must be postable, no tension.

Root causes found in the live bot.py (bot-2.py + userbot_loop + eth_bnb
+ postnow_ethwatch):
(a) /postnow handler only accepted ("eth", "sol", "bsc", "bnb").
    "base" and "rh" were silently ignored -> chain=None -> ETH fallback
    -> "no suitable token". BNB worked via the bnb alias, but...
(b) /postnow went through the SAME solid filters as auto posts
    (liq $2K min, vol, age, txns, MC caps: bsc/sol 100K). A token that
    fails any of them is rejected in ~1s (pairs are cached). So even a
    real BNB/Base/RH token in the pool was rejected.
(c) No Base/RH discovery feed at all (only ETH + BNB have GT/Birdeye
    feeds). Base/RH only came from DexScreener boosts (SOL-heavy), so
    the pool usually had no Base/RH token to post.
(d) No cross-channel dedup except Daffodil: a token posted on
    @BigBangCall could also post on acid/MiniBang/Marvels.

Changes (all in bot.py, the BigBang bot in /root/bigbang):
1. /postnow handler: accept "base" and "rh" (usage line updated).
   Explicit chain = manual post: post_one(..., manual=bool(chain)).
2. post_one: new manual=False param. Exclusivity:
   - BigBangCall never reposts a token from ANY other channel.
   - Other channels never repost a BigBangCall token.
   (Daffodil keeps its existing global dedup.)
3. screen_pairs: new manual=False param. When manual:
   - MC range 1K-1M (overrides the 2K min and the 100K bsc/sol cap).
   - Skips the solid quality filters (liq min, vol, age, txns,
     buy/sell ratio, price-change dumps, FDV/liq) and the links check.
   - Keeps: address/created present, not already posted, priceUsd
     present. The security check in post_one (honeypot/tax/rug via
     GoPlus/RugCheck) STILL runs on every manual post.
   Auto posts (scheduler + ETH watcher) are untouched: manual=False.
4. gather_pairs: Base + RH discovery feeds (mirror of BNB):
   - GeckoTerminal base new_pools + robinhood new_pools.
   - Birdeye base new_listing (x-chain "base").
   - Birdeye does NOT index RH, so no Birdeye RH feed.
   Each feed is wrapped in try/except (a dead endpoint only logs).

Requires: the live /root/bigbang/bot.py (bot-2.py + userbot_loop +
eth_bnb + postnow_ethwatch). Run once from /root/bigbang:
    python3 apply_bigbang_postnow_nov23.py bot.py
VPS-only one-time script. Idempotent (marker BIGBANG_POSTNOW_NOV23).
Backup: bot.py.bak_postnow_nov23. Fail-safe: validates ALL anchors
before writing anything; aborts without touching the file on mismatch.
"""

import sys

MARKER = "BIGBANG_POSTNOW_NOV23"
PATH = sys.argv[1] if len(sys.argv) > 1 else "bot.py"

# --- E1: /postnow handler: accept base + rh, pass manual=True ---
OLD_E1 = """            if not name:
                say(chat, "Use: /postnow @channel [eth|sol|bsc|bnb]")
                return
            chain = None
            if rest and rest[0].lower() in ("eth", "sol", "bsc", "bnb"):
                # POSTNOW_ETHWATCH_NOV19: "bnb" is an alias for "bsc".
                # Users type bnb; the bot only knew bsc, so /postnow bnb
                # silently fell back to ETH-only and found nothing.
                chain = {"bnb": "bsc"}.get(rest[0].lower(), rest[0].lower())
            # BIGBANG_CHAINS_CASE_NOV18: bina chain ke /postnow ETH-first fallback hai (chain=None).
            say(chat, f"{name} ke liye token dhoond raha hun...")
            if not post_one(name, chain=chain):
                say(chat, "Abhi koi suitable token nahi mila (ya send fail hua).")"""
NEW_E1 = """            if not name:
                say(chat, "Use: /postnow @channel [eth|sol|bsc|bnb|base|rh]")
                return
            chain = None
            if rest and rest[0].lower() in ("eth", "sol", "bsc", "bnb", "base", "rh"):
                # POSTNOW_ETHWATCH_NOV19: "bnb" is an alias for "bsc".
                # Users type bnb; the bot only knew bsc, so /postnow bnb
                # silently fell back to ETH-only and found nothing.
                # BIGBANG_POSTNOW_NOV23: "base" and "rh" added (same reason).
                chain = {"bnb": "bsc"}.get(rest[0].lower(), rest[0].lower())
            # BIGBANG_CHAINS_CASE_NOV18: bina chain ke /postnow ETH-first fallback hai (chain=None).
            say(chat, f"{name} ke liye token dhoond raha hun...")
            # BIGBANG_POSTNOW_NOV23: explicit chain = manual post (relaxed
            # filters: MC 1K-1M, no solid limits; security check still runs).
            if not post_one(name, chain=chain, manual=bool(chain)):
                say(chat, "Abhi koi suitable token nahi mila (ya send fail hua).")"""

# --- E2: post_one: manual param + BigBangCall exclusivity ---
OLD_E2 = """def post_one(channel, dry=False, slot=None, today=None, chain=None):
    with POST_LOCK:
        with LOCK:
            ch = STATE["channels"][channel]
            posted = set(ch["posted"])
            if ch.get("daffodil"):
                # DAFFODIL_PIN_NOV18: Daffodil never repeats a token
                # already posted in any other channel.
                for _n, _c in STATE["channels"].items():
                    posted |= set(_c.get("posted") or [])
        pairs = gather_pairs()
        log.info("[%s] pairs: %d", channel, len(pairs))
        cands = screen_pairs(pairs, posted,
                             mc_max=BIGBANG_MC_MAX if channel == DEFAULT_CHANNEL else None,
                             min_links=0 if ch.get("daffodil") else None)"""
NEW_E2 = """def post_one(channel, dry=False, slot=None, today=None, chain=None, manual=False):
    with POST_LOCK:
        with LOCK:
            ch = STATE["channels"][channel]
            posted = set(ch["posted"])
            if ch.get("daffodil"):
                # DAFFODIL_PIN_NOV18: Daffodil never repeats a token
                # already posted in any other channel.
                for _n, _c in STATE["channels"].items():
                    posted |= set(_c.get("posted") or [])
            elif channel == DEFAULT_CHANNEL:
                # BIGBANG_POSTNOW_NOV23: BigBangCall never reposts a token
                # from any other channel (its level stays exclusive).
                for _n, _c in STATE["channels"].items():
                    posted |= set(_c.get("posted") or [])
            else:
                # BIGBANG_POSTNOW_NOV23: other channels never repost a
                # BigBangCall token (BigBangCall posts stay exclusive).
                _bb = STATE["channels"].get(DEFAULT_CHANNEL)
                if _bb:
                    posted |= set(_bb.get("posted") or [])
        pairs = gather_pairs()
        log.info("[%s] pairs: %d", channel, len(pairs))
        cands = screen_pairs(pairs, posted,
                             mc_max=BIGBANG_MC_MAX if channel == DEFAULT_CHANNEL else None,
                             min_links=0 if ch.get("daffodil") else None,
                             manual=manual)"""

# --- E3: screen_pairs: manual param + relaxed filters ---
OLD_E3 = """def screen_pairs(pairs, posted, mc_max=None, min_links=None):"""
NEW_E3 = """def screen_pairs(pairs, posted, mc_max=None, min_links=None, manual=False):"""

# --- E4: screen_pairs: manual MC range (1K-1M, ignore mc_max cap) ---
OLD_E4 = """        lo, hi = cfg["mc"]
        if mc_max is not None:
            cap = mc_max.get(key, min(mc_max.values())) if isinstance(mc_max, dict) else mc_max
            hi = min(hi, cap)     # BIGBANG_FILTERS_NOV14: per-channel MC cap
        if not (lo <= mc <= hi):
            continue
        # BIGBANG_SOLID2_NOV18: liquidity min 2K, max ki koi limit nahi.
        if liq < MIN_LIQUIDITY_USD:
            continue
        if vol24 < liq * MIN_VOL24_TO_LIQ:
            continue
        if not (MIN_AGE_HOURS <= age_h <= MAX_AGE_HOURS):
            continue
        if buys + sells < MIN_TXNS_H1 or sells == 0 or buys == 0:
            continue
        if not (BUY_SELL_RATIO_RANGE[0] <= buys / sells <= BUY_SELL_RATIO_RANGE[1]):
            continue
        if pc24 > MAX_PRICE_CHANGE_H24:
            continue
        if pc24 < MIN_PRICE_CHANGE_H24:
            continue
        if pc1 < MIN_PRICE_CHANGE_H1:
            continue
        if fdv and fdv > liq * MAX_FDV_TO_LIQ:
            continue
        if not num(p.get("priceUsd")):
            continue"""
NEW_E4 = """        # BIGBANG_POSTNOW_NOV23: manual /postnow has no solid limits:
        # MC 1K-1M (overrides the 2K min and the 100K bsc/sol cap).
        # The security check in post_one (honeypot/tax/rug) still runs.
        if manual:
            lo, hi = 1_000, 1_000_000
        else:
            lo, hi = cfg["mc"]
            if mc_max is not None:
                cap = mc_max.get(key, min(mc_max.values())) if isinstance(mc_max, dict) else mc_max
                hi = min(hi, cap)     # BIGBANG_FILTERS_NOV14: per-channel MC cap
        if not (lo <= mc <= hi):
            continue
        if not manual:
            # BIGBANG_SOLID2_NOV18: liquidity min 2K, max ki koi limit nahi.
            if liq < MIN_LIQUIDITY_USD:
                continue
            if vol24 < liq * MIN_VOL24_TO_LIQ:
                continue
            if not (MIN_AGE_HOURS <= age_h <= MAX_AGE_HOURS):
                continue
            if buys + sells < MIN_TXNS_H1 or sells == 0 or buys == 0:
                continue
            if not (BUY_SELL_RATIO_RANGE[0] <= buys / sells <= BUY_SELL_RATIO_RANGE[1]):
                continue
            if pc24 > MAX_PRICE_CHANGE_H24:
                continue
            if pc24 < MIN_PRICE_CHANGE_H24:
                continue
            if pc1 < MIN_PRICE_CHANGE_H1:
                continue
            if fdv and fdv > liq * MAX_FDV_TO_LIQ:
                continue
        if not num(p.get("priceUsd")):
            continue"""

# --- E5: screen_pairs: manual skips the links check ---
OLD_E5 = """        _min_links = min_links if min_links is not None else (0 if (isinstance(mc_max, dict) and key == "eth") else (2 if isinstance(mc_max, dict) else 1))"""
NEW_E5 = """        _min_links = 0 if manual else (min_links if min_links is not None else (0 if (isinstance(mc_max, dict) and key == "eth") else (2 if isinstance(mc_max, dict) else 1)))"""

# --- E6: gather_pairs: Base + RH discovery feeds (mirror of BNB) ---
OLD_E6 = """    log.info("eth tokens collected: %d", len(tokens.get("ethereum", set())))
    log.info("bsc tokens collected: %d", len(tokens.get("bsc", set())))"""
NEW_E6 = """    # BIGBANG_POSTNOW_NOV23: Base + RH discovery feeds (mirror of BNB).
    # Without these, /postnow base/rh only saw DexScreener boosts (SOL-heavy).
    try:
        data = None
        data = get_json(f"{GT}/networks/base/new_pools", params={"page": 1})
        for item in (data.get("data") or [])[:30]:
            rel = (item.get("relationships") or {}).get("base_token") or {}
            tid = ((rel.get("data") or {}).get("id") or "")
            if tid.startswith("base_"):
                tokens.setdefault("base", set()).add(tid[5:])
    except Exception as e:
        log.warning("geckoterminal base new_pools failed: %s", e)
    try:
        data = None
        data = get_json(f"{GT}/networks/robinhood/new_pools", params={"page": 1})
        for item in (data.get("data") or [])[:30]:
            rel = (item.get("relationships") or {}).get("base_token") or {}
            tid = ((rel.get("data") or {}).get("id") or "")
            if tid.startswith("robinhood_"):
                tokens.setdefault("robinhood", set()).add(tid[10:])
    except Exception as e:
        log.warning("geckoterminal robinhood new_pools failed: %s", e)
    # BIGBANG_POSTNOW_NOV23: Birdeye Base feed (mirror of BSC).
    # Birdeye does NOT index RH, so no Birdeye RH feed.
    try:
        _bk = os.getenv("BIRDEYE_API_KEY", "")
        if _bk:
            _resp = SESSION.get(
                "https://public-api.birdeye.so/defi/v2/tokens/new_listing",
                params={"limit": 20, "time_to": int(time.time())},
                headers={"X-API-KEY": _bk, "x-chain": "base"},
                timeout=20,
            )
            _resp.raise_for_status()
            _jd = _resp.json() or {}
            _dd = _jd.get("data") or {}
            _items = _dd.get("items") if isinstance(_dd, dict) else _dd
            _n = 0
            for _it in (_items or []):
                _a = (_it or {}).get("address") or ""
                if _a and _a.startswith("0x"):
                    tokens.setdefault("base", set()).add(_a)
                    _n += 1
            log.info("birdeye base new listings: %d", _n)
    except Exception as e:
        log.warning("birdeye base new_listing failed: %s", e)
    log.info("eth tokens collected: %d", len(tokens.get("ethereum", set())))
    log.info("bsc tokens collected: %d", len(tokens.get("bsc", set())))
    log.info("base tokens collected: %d", len(tokens.get("base", set())))
    log.info("rh tokens collected: %d", len(tokens.get("robinhood", set())))"""

EDITS = [
    ("E1 /postnow base+rh + manual flag", OLD_E1, NEW_E1),
    ("E2 post_one manual + exclusivity", OLD_E2, NEW_E2),
    ("E3 screen_pairs manual param", OLD_E3, NEW_E3),
    ("E4 screen_pairs manual MC + skip solid filters", OLD_E4, NEW_E4),
    ("E5 screen_pairs manual links", OLD_E5, NEW_E5),
    ("E6 gather_pairs base+rh feeds", OLD_E6, NEW_E6),
]


def main():
    try:
        with open(PATH, "r", encoding="utf-8") as f:
            src = f.read()
    except FileNotFoundError:
        print("FAIL: %s not found (run from /root/bigbang)" % PATH)
        return 1

    if MARKER in src:
        print("OK: %s already applied, nothing to do." % MARKER)
        return 0

    for name, old, new in EDITS:
        if src.count(old) != 1:
            print("FAIL: anchor missing/dup for %s (found %dx) -- NOT writing anything. "
                  "Send the live bot.py so the patch can be rebuilt." % (name, src.count(old)))
            return 1

    import shutil
    shutil.copy(PATH, PATH + ".bak_postnow_nov23")
    print("Backup: %s.bak_postnow_nov23" % PATH)
    for name, old, new in EDITS:
        src = src.replace(old, new, 1)
        print("OK: %s" % name)
    with open(PATH, "w", encoding="utf-8") as f:
        f.write(src)
    print("DONE. Now restart the BigBang bot:")
    print("  pkill -f 'python3 -u bot.py'; sleep 2; cd /root/bigbang && nohup python3 -u bot.py > nohup.out 2>&1 &")
    print("Then verify: /postnow @BigBangCall base, /postnow @BigBangCall rh,")
    print("/postnow @BigBangCall bnb -- each should post a token (MC 1K-1M).")
    print("And a BigBangCall token must NOT repost on acid/MiniBang/Marvels.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
