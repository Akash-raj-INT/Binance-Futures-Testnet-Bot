# Binance Futures Testnet Trading Bot

A clean, production-ready Python CLI application that places orders on the **Binance USDT-M Futures Testnet**.

---

## Features

| Feature | Detail |
|---|---|
| Order types | MARKET, LIMIT, STOP\_MARKET (bonus), STOP/Stop-Limit (bonus) |
| Order sides | BUY and SELL |
| CLI | `argparse` with full validation and coloured output |
| Logging | Structured to `logs/trading_bot.log` + console (INFO+) |
| Error handling | Validation errors, Binance API errors, network failures |
| Architecture | Separate `client.py` (transport), `orders.py` (logic), `validators.py`, `cli.py` (UX) |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # HMAC-signed REST client, time sync, retries
│   ├── orders.py          # Order construction & placement logic
│   ├── validators.py      # Input validation (symbol, side, qty, price …)
│   └── logging_config.py  # Structured dual-sink logging (file + console)
├── cli.py                 # CLI entry point (argparse)
├── logs/
│   └── trading_bot.log    # Written at runtime; sample included
├── .env.example           # Copy to .env and fill in credentials
├── requirements.txt
└── README.md
```

---

## Setup

### 1 — Get Testnet credentials

1. Visit <https://testnet.binancefuture.com>
2. Log in (GitHub OAuth) → **My Account → API Keys**
3. Click **Generate** — copy your API Key and Secret

### 2 — Clone / unzip and install dependencies

```bash
# Python 3.9+ required
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

### 3 — Configure credentials

```bash
cp .env.example .env
# Edit .env and set your keys:
#   BINANCE_API_KEY=...
#   BINANCE_API_SECRET=...
```

Alternatively, export them directly:

```bash
export BINANCE_API_KEY=your_key
export BINANCE_API_SECRET=your_secret
```

---

## How to Run

### Place a MARKET order

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
```

### Place a LIMIT order

```bash
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --qty 0.001 --price 70000
```

### Place a STOP_MARKET order (bonus)

```bash
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --qty 0.001 --stop-price 65000
```

### Place a Stop-Limit (STOP) order (bonus)

```bash
python cli.py place --symbol BTCUSDT --side SELL --type STOP --qty 0.001 --price 64500 --stop-price 65000
```

### View account balance

```bash
python cli.py account
```

### Extra flags

```bash
# Print raw JSON response
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001 --json

# Increase log verbosity (also writes DEBUG to log file)
python cli.py --log-level DEBUG place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
```

---

## Example Output

```
📋  Order Request Summary
────────────────────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
────────────────────────────────────────────────────────────

✅  Order Response
────────────────────────────────────────────────────────────
  Order ID       : 4286190948
  Symbol         : BTCUSDT
  Side           : BUY
  Type           : MARKET
  Status         : FILLED
  Orig Qty       : 0.00100000
  Executed Qty   : 0.00100000
  Avg Price      : 67312.5
────────────────────────────────────────────────────────────

✓  Order placed successfully — ID 4286190948
```

---

## Log Files

All sessions append to `logs/trading_bot.log`.  
The file ships with sample entries covering:

- A MARKET BUY (status: FILLED)
- A LIMIT SELL (status: NEW — resting on the book)
- A STOP\_MARKET SELL (bonus)
- A failed order (invalid symbol → API error -1121)

---

## Assumptions

1. **Testnet only** — `BASE_URL` is hard-coded to `https://testnet.binancefuture.com`. To target mainnet, pass a different `base_url` to `BinanceFuturesClient`.
2. **Hedge mode not supported** — all orders use `positionSide=BOTH` (one-way mode). Enable hedge mode in the Binance app if needed and pass `positionSide` explicitly.
3. **Quantity precision** — Binance enforces per-symbol step-size rules. If you get error `-1111`, round your quantity to the appropriate precision (e.g. 0.001 BTC).
4. **Credentials via `.env`** — the app uses `python-dotenv`; credentials are never printed to the console or log file.

---

## Requirements

```
requests>=2.31.0
urllib3>=2.0.0
python-dotenv>=1.0.0
```

Python ≥ 3.9 required (uses `dict` type hints natively).
