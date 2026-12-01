#!/usr/bin/env python3
"""
apply_bigbang_chains_dec01.py - Add Monad / Hyperliquid / Elysium to BigBang bot.

v2 (Dec 1 ~15:44 PKT): E1 anchor fixed to the LIVE /root/bigbang/bot.py.
The live file differs from GitHub/local: its "rh" entry has emoji
6012512773366357646 (not 5866254272055747007) and mc (2_000, 1_000_000)
(not (30_000, 60_000)). The v1 patch failed live on E1 for that reason.
This v2 uses the live anchor (verified by the user's grep output).
v3 (Dec 1 ~15:50 PKT): E3 anchor fixed to the LIVE UPDATE_EMOJI
(lines 1747-1749, grep-verified): base emoji 6012589885209189503
(not 6035137724778812386), rh emoji 6012512773366357646
(not 5863990510758141125). v2 applied E1+E2 live, then failed on E3.
v4 (Dec 1 ~15:53 PKT): E5 anchor fixed to the LIVE post_one.
The live file is far more evolved than the local copy: screen_pairs takes
mc_max / min_links / manual, and there is a _filter_candidates() call
(line 1633). E5 now anchors on that line and uses the live `manual`
flag (True = /postnow, False = auto) instead of the slot check.
v3 applied E1-E4 live, then failed on E5.

User order (Dec 1 ~15:26 PKT). Emoji IDs supplied by the user:
  OTHER channels (acid_call etc.) - one emoji per chain:
    Elysium  5796291578381214635
    HYPE     5794211396870741689
    Monad    5796146000464716667
  BIGBANGCALL - TWO emojis per chain (main + details):
    Elysium  main 6314555321960375776 / details 5796689300942758863
    Monad    main 5794374184721195819 / details 5796427067419533129
    HYPE     main 6188199853718250222 / details 5796387682569430149
Rules (user):
  - Other channels: every chain gets a chance in auto-posts, no issue.
  - BigBangCall: new chains ONLY when the user posts manually via the bot
    (/postnow). Auto-posts on BigBangCall never pick the new chains.
  - DaffodilCalls: NO emojis (chain in brackets, e.g. (BNB)) - untouched here.
  - BigBangCall has DIFFERENT emojis; other channels share the SAME set.

Edits (target: /root/bigbang/bot.py, repo bzzywizard-wq/bot):
  E1: CHAINS dict += monad / hyperliquid / elysium (BigBangCall main+details
      emojis; ids = DexScreener chainIds; kind evm; mc 30K-60K; goplus None
      because GoPlus does not cover these chains).
  E2: ZH_CHAIN_EMOJI (acid_call) += the 3 chains with the other-channels IDs.
  E3: UPDATE_EMOJI (chart updates) += the 3 chains with BigBang main IDs.
  E4: security_evm() guard - goplus None means skip the check (else every
      new-chain token would be rejected because SECURITY_FAIL_OPEN=False).
  E5: post_one() - on @BigBangCall auto-posts (slot set) skip new-chain
      candidates; manual /postnow (slot None) may use them. Other channels
      unaffected (every chain gets a chance).

Marker: BIGBANG_NEWCHAINS_DEC01. Idempotent, .bak backup, fail-safe on
anchor mismatch (refuses and names the failing edit, changes nothing).
Restart bigbang.service after applying.
"""
import os
import sys

MARKER = "BIGBANG_NEWCHAINS_DEC01"

EDITS = [
    # E1: CHAINS dict - insert the 3 new chains before the closing brace
    # (after the "rh" entry). Anchor = LIVE values (grep-verified Dec 1).
    (
        '    "rh": dict(ids=["robinhood", "robinhoodchain", "robinhood-chain"], short="RH", name="Robinhood",\n'
        '               emoji="6012512773366357646", small=None,\n'
        '               mc=(2_000, 1_000_000), kind=None, goplus=None),\n'
        '}',
        '    "rh": dict(ids=["robinhood", "robinhoodchain", "robinhood-chain"], short="RH", name="Robinhood",\n'
        '               emoji="6012512773366357646", small=None,\n'
        '               mc=(2_000, 1_000_000), kind=None, goplus=None),\n'
        '    "monad": dict(ids=["monad"], short="MON", name="Monad",  # BIGBANG_NEWCHAINS_DEC01\n'
        '                emoji="5794374184721195819", small="5796427067419533129",\n'
        '                mc=(30_000, 60_000), kind="evm", goplus=None),\n'
        '    "hyperliquid": dict(ids=["hyperliquid"], short="HYPE", name="Hyperliquid",  # BIGBANG_NEWCHAINS_DEC01\n'
        '                emoji="6188199853718250222", small="5796387682569430149",\n'
        '                mc=(30_000, 60_000), kind="evm", goplus=None),\n'
        '    "elysium": dict(ids=["elysium"], short="PYR", name="Elysium",  # BIGBANG_NEWCHAINS_DEC01\n'
        '                emoji="6314555321960375776", small="5796689300942758863",\n'
        '                mc=(30_000, 60_000), kind="evm", goplus=None),\n'
        '}',
    ),
    # E2: ZH_CHAIN_EMOJI (acid_call) - one emoji per new chain.
    (
        'ZH_CHAIN_EMOJI = {"base": "5922793719756498359", "rh": "5925025792785391919", "sol": "5436032229853646001",\n'
        '                  "eth": "5433964911770225918", "bsc": "5433631991675244306"}',
        'ZH_CHAIN_EMOJI = {"base": "5922793719756498359", "rh": "5925025792785391919", "sol": "5436032229853646001",\n'
        '                  "eth": "5433964911770225918", "bsc": "5433631991675244306",\n'
        '                  "monad": "5796146000464716667", "hyperliquid": "5794211396870741689", "elysium": "5796291578381214635"}  # BIGBANG_NEWCHAINS_DEC01',
    ),
    # E3: UPDATE_EMOJI (chart updates) - BigBang main emojis.
    # Anchor = LIVE values (lines 1747-1749, grep-verified Dec 1).
    (
        'UPDATE_EMOJI = {"bsc": "5911127111111808440", "eth": "5913733941512114592",\n'
        '                "sol": "5911034996948211350", "base": "6012589885209189503",\n'
        '                "rh": "6012512773366357646"}',
        'UPDATE_EMOJI = {"bsc": "5911127111111808440", "eth": "5913733941512114592",\n'
        '                "sol": "5911034996948211350", "base": "6012589885209189503",\n'
        '                "rh": "6012512773366357646",\n'
        '                "monad": "5794374184721195819", "hyperliquid": "6188199853718250222", "elysium": "6314555321960375776"}  # BIGBANG_NEWCHAINS_DEC01',
    ),
    # E4: security_evm guard - skip when GoPlus does not cover the chain.
    (
        'def security_evm(cand):\n'
        '    addr = cand["addr"]',
        'def security_evm(cand):\n'
        '    # BIGBANG_NEWCHAINS_DEC01: GoPlus does not cover Monad/Hyperliquid/\n'
        '    # Elysium (goplus=None) - skip the security check for those chains\n'
        '    # instead of failing every token (SECURITY_FAIL_OPEN is False).\n'
        '    if not cand["cfg"].get("goplus"):\n'
        '        return True, None, None\n'
        '    addr = cand["addr"]',
    ),
    # E5: post_one - BigBangCall auto-posts never pick the new chains.
    # Anchor = LIVE _filter_candidates line (line 1633, grep-verified).
    # Uses the live `manual` flag (True = /postnow, False = auto).
    (
        '        cands = _filter_candidates(channel, cands, slot=slot, today=today, target=chain)',
        '        cands = _filter_candidates(channel, cands, slot=slot, today=today, target=chain)\n'
        '        # BIGBANG_NEWCHAINS_DEC01: on @BigBangCall, auto-posts (not manual)\n'
        '        # never pick the 3 new chains; only manual /postnow may use them.\n'
        '        # Other channels allow every chain in auto-posts.\n'
        '        if not manual and channel.lstrip("@").lower() == "bigbangcall":\n'
        '            cands = [c for c in cands if c.get("key") not in ("monad", "hyperliquid", "elysium")]',
    ),
]


def _apply(path):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: %s already applied." % MARKER)
        return 0
    bak = path + ".bak_" + MARKER
    with open(bak, "w", encoding="utf-8") as f:
        f.write(src)
    new = src
    for i, (old, rep) in enumerate(EDITS, 1):
        if old not in new:
            print("FAIL: E%d anchor not found." % i)
            print("  anchor: %r" % old[:100])
            with open(path, "w", encoding="utf-8") as f:
                f.write(src)
            os.remove(bak)
            return 1
        new = new.replace(old, rep, 1)
        print("E%d OK" % i)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    print("DONE %s: %d edit(s). Backup: %s" % (MARKER, len(EDITS), bak))
    return 0


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "bot.py"
    sys.exit(_apply(target))
