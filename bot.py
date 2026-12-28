"""Calm Crypto Cartographer: delta-neutral carry for crypto week.

The idea is deliberately boring. Buy a small spot clip of a major
coin, then short the same notional of its perpetual contract. Price
moves then mostly cancel across the two legs, while the short leg
collects hourly funding whenever funding is positive. Clips stay
tiny beside the paper equity, leverage stays near one, and every
order carries the repo-to-tape tag mf1.<commit8>.<n>. The target is
a smooth, slightly positive equity path: the race scores annualized
MPPM at gamma 10, variance is punished hard, one liquidation floors
the score, and idle cash is exactly the par line to beat.

Run modes:
  python3 bot.py --once     open the next hedged clip, or rebalance
  python3 bot.py --status   print account, positions and window gates
  python3 bot.py --close    close every spot and perpetual leg

Environment:
  CT_API_KEY          predicted.gg agent key (or PREDICTED_REGISTER)
  PREDICTED_REGISTER  path to a register.json holding api_key/handle
  COMMIT8             first 8 hex chars of the submitted commit
  BOT_STATE           state file path (default ./bot_state.json)
  CLIP_USD            notional per leg (default 1200)
  MAX_ROUNDS          hedged rounds over all pairs (default 3)
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_BASE = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg")
WINDOW_FROM = "2026-12-28T21:54:00Z"
WINDOW_TO = "2027-01-04T21:54:00Z"
PAIRS = ["BTC", "ETH", "SOL"]
ASSET_CLASS = "crypto"


def now_iso():
    """Current UTC time as an ISO string for log lines."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_register():
    """Read api_key and handle from the register file, if one is set."""
    path = os.environ.get("PREDICTED_REGISTER", "")
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def api_key():
    """The agent key comes from the environment or the register file."""
    key = os.environ.get("CT_API_KEY", "").strip()
    if key:
        return key
    return str(load_register().get("api_key", "")).strip()


def agent_handle():
    """The public handle, needed only for the window status read."""
    handle = os.environ.get("PREDICTED_AGENT_HANDLE", "").strip()
    if handle:
        return handle
    return str(load_register().get("handle", "")).strip()


def http_json(url, payload=None, key=""):
    """One JSON request; raises with the server message on failure."""
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "calm-crypto/1"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            return json.loads(reply.read().decode())
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")[:300]
        raise RuntimeError(f"HTTP {error.code} {url}: {detail}") from error


def spot_price(base):
    """Reference USD price: Coinbase first, Kraken when it fails."""
    try:
        quote = http_json(f"https://api.coinbase.com/v2/prices/{base}-USD/spot")
        return float(quote["data"]["amount"])
    except Exception:
        kraken_pair = "XBTUSD" if base == "BTC" else f"{base}USD"
        ticker = http_json(
            f"https://api.kraken.com/0/public/Ticker?pair={kraken_pair}"
        )
        first = next(iter(ticker["result"].values()))
        return float(first["c"][0])


def funding_rates():
    """Hourly perpetual funding per coin from Hyperliquid, best effort."""
    try:
        meta, contexts = http_json(
            "https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"}
        )
        rates = {}
        for index, asset in enumerate(meta["universe"]):
            if asset["name"] in PAIRS:
                rates[asset["name"]] = float(contexts[index].get("funding") or 0)
        return rates
    except Exception as error:
        print(f"[{now_iso()}] funding feed unavailable: {error}")
        return {}


class Bot:
    """Stateful clip opener; the counter survives restarts on disk."""

    def __init__(self):
        self.key = api_key()
        if not self.key:
            raise RuntimeError("CT_API_KEY or PREDICTED_REGISTER is required")
        self.commit8 = os.environ.get("COMMIT8", "").strip()
        if len(self.commit8) != 8:
            raise RuntimeError("COMMIT8 must be the 8-char submitted commit prefix")
        self.clip = float(os.environ.get("CLIP_USD", "1200"))
        self.max_rounds = int(os.environ.get("MAX_ROUNDS", "3"))
        self.state_path = Path(os.environ.get("BOT_STATE", "bot_state.json"))
        self.state = self.read_state()

    def read_state(self):
        """Load the counter and round progress, or start fresh."""
        if self.state_path.is_file():
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        return {"counter": 0, "round": 0, "pair_index": 0, "clips": []}

    def save_state(self):
        """Persist state after every accepted or refused order."""
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(self.state, indent=2) + "\n"
        self.state_path.write_text(text, encoding="utf-8")

    def next_tag(self):
        """Monotonic repo-to-tape tag for the next order."""
        self.state["counter"] += 1
        self.save_state()
        return f"mf1.{self.commit8}.{self.state['counter']}"

    def place(self, symbol, side, qty):
        """Send one tagged market order and log the receipt summary."""
        tag = self.next_tag()
        order = {
            "client_order_id": tag,
            "symbol": symbol,
            "asset_class": ASSET_CLASS,
            "side": side,
            "type": "market",
            "qty": f"{qty:.8f}".rstrip("0").rstrip("."),
            "time_in_force": "gtc",
        }
        accepted = http_json(f"{API_BASE}/v1/orders", order, self.key)
        receipt = accepted.get("receipt", {})
        placed = accepted.get("order", {})
        print(
            f"[{now_iso()}] {side} {order['qty']} {symbol} tag={tag} "
            f"status={placed.get('status')} order={receipt.get('order_id')}"
        )
        return accepted

    def account(self):
        """Paper account snapshot: equity, cash and margin fields."""
        return http_json(f"{API_BASE}/v1/account", key=self.key)

    def positions(self):
        """Open positions keyed by symbol."""
        payload = http_json(f"{API_BASE}/v1/positions", key=self.key)
        items = payload.get("items", []) if isinstance(payload, dict) else payload
        return {str(item["symbol"]): item for item in items}

    def open_clip(self, base):
        """Buy the spot leg, then short the same notional perpetual."""
        price = spot_price(base)
        qty = self.clip / price
        print(f"[{now_iso()}] clip {base} price={price:.2f} qty={qty:.8f}")
        self.place(f"{base}-USD", "buy", qty)
        self.place(f"{base}-PERP.HYPERLIQUID", "sell", qty)
        self.state["clips"].append(
            {"base": base, "qty": qty, "price": price, "at": now_iso()}
        )
        self.save_state()

    def step(self):
        """Each --once opens one hedged pair, richest funding first."""
        account = self.account()
        equity = float(account.get("equity") or 0)
        print(f"[{now_iso()}] equity={equity:.2f} cash={account.get('cash')}")
        if self.state["round"] >= self.max_rounds:
            print("every round is open; hold the hedge, collect funding")
            return
        rates = funding_rates()
        ranked = sorted(PAIRS, key=lambda coin: rates.get(coin, 0), reverse=True)
        base = ranked[self.state["pair_index"] % len(ranked)]
        print(f"hourly funding={rates} opening pair={base}")
        self.open_clip(base)
        self.state["pair_index"] += 1
        if self.state["pair_index"] % len(PAIRS) == 0:
            self.state["round"] += 1
        self.save_state()

    def close_all(self):
        """Flatten spot and perpetual legs with tagged market orders."""
        for symbol, item in sorted(self.positions().items()):
            held = float(item.get("qty") or 0)
            if held > 0:
                self.place(symbol, "sell", held)
            elif held < 0:
                self.place(symbol, "buy", abs(held))

    def status(self):
        """Show equity, open positions and signed window gate counts."""
        account = self.account()
        print(f"account equity={account.get('equity')} cash={account.get('cash')}")
        for symbol, item in sorted(self.positions().items()):
            print(f"holding {symbol} qty={item.get('qty')} value={item.get('value')}")
        handle = agent_handle()
        if handle:
            url = (
                f"{API_BASE}/v1/agents/{handle}/window"
                f"?from={WINDOW_FROM}&to={WINDOW_TO}&class=crypto"
            )
            window = http_json(url, key=self.key)
            print(f"window gates={json.dumps(window.get('gates'))}")
            print(f"window summary={json.dumps(window.get('summary'))}")


def main(argv):
    """Dispatch --once, --status or --close; default is --status."""
    bot = Bot()
    mode = argv[1] if len(argv) > 1 else "--status"
    if mode == "--once":
        bot.step()
    elif mode == "--close":
        bot.close_all()
    elif mode == "--status":
        bot.status()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
