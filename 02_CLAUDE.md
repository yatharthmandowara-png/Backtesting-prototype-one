# Groww Trading API — Python SDK Complete Reference (`growwapi`)

> **Purpose of this file:** This is a complete, self-contained reference for the Groww Trading API Python SDK, compiled from the official docs at `https://groww.in/trade-api/docs/python-sdk`. It is written to be dropped into a repo (e.g., as `CLAUDE.md` context or `docs/GROWW_API_REFERENCE.md`) so that Claude Code can build an algo-trading project against the Groww API **without hallucinating method names, parameters, or constants**. Every method signature, parameter table, SDK constant, response payload, and code example below is taken directly from the official documentation.

---

## Table of Contents

1. [Overview & Key Features](#1-overview--key-features)
2. [Prerequisites & Installation](#2-prerequisites--installation)
3. [Authentication (2 flows)](#3-authentication)
4. [SDK Constants (Annexures) — USE THESE, NEVER RAW STRINGS](#4-sdk-constants-annexures)
5. [Instruments](#5-instruments)
6. [Orders](#6-orders)
7. [Smart Orders (GTT & OCO)](#7-smart-orders-gtt--oco)
8. [Portfolio (Holdings & Positions)](#8-portfolio)
9. [Margin](#9-margin)
10. [Live Data (Quote, LTP, OHLC, Option Chain, Greeks)](#10-live-data)
11. [Historical Data (deprecated method)](#11-historical-data-deprecated)
12. [Backtesting (Groww Symbol, Expiries, Contracts, Historical Candles)](#12-backtesting)
13. [Live Feed (WebSocket streaming)](#13-live-feed-websocket)
14. [User Profile](#14-user-profile)
15. [Exceptions & Error Handling](#15-exceptions--error-handling)
16. [Rate Limits](#16-rate-limits)
17. [Rules & Gotchas for Claude Code (READ THIS)](#17-rules--gotchas-for-claude-code)
18. [Official Documentation Links](#18-official-documentation-links)

---

## 1. Overview & Key Features

The Groww Trading API enables building and automating trading strategies with access to real-time market data, order placement, and portfolio management. The Python SDK (`growwapi`) wraps Groww's REST-like APIs into Python methods.

**Capabilities:**
- Place, modify, and cancel orders across Equity (CASH), F&O (FNO), and Commodities (COMMODITY).
- Real-time market data: live prices, historical candles, order-book depth.
- OAuth 2.0–based secure authentication (API Key + Secret, or TOTP).
- WebSockets (`GrowwFeed`) for streaming market feeds, order updates, and position updates.
- Multi-exchange: **NSE, BSE, MCX**.
- Smart Orders: **GTT** (Good Till Triggered) and **OCO** (One Cancels the Other).
- Backtesting endpoints: expiries, contracts, and historical candles (FNO data from 2020).

**Two main classes exported by the `growwapi` module:**

| Class | Purpose |
|---|---|
| `GrowwAPI` | REST-style methods: orders, portfolio, margin, live data, historical data, instruments, user |
| `GrowwFeed` | WebSocket streaming: LTP, index values, market depth, order updates, position updates |

---

## 2. Prerequisites & Installation

**Requirements:**
- A Groww account.
- Python **3.9+**.
- An **active Trading API subscription** — purchase from: `https://groww.in/user/profile/trading-apis`.
- API keys generated from the **Groww Cloud API Keys Page**: `https://groww.in/trade-api/api-keys`.

**Install / upgrade:**

```bash
pip install growwapi
pip install --upgrade growwapi   # keep SDK current; auth flows require latest version
pip install pyotp                # required only for the TOTP auth flow
```

---

## 3. Authentication

There are **two** ways to authenticate. Both produce an `access_token`, which is then passed to the `GrowwAPI` constructor.

### 3.1 Approach 1 — API Key + Secret Flow

- Requires **daily approval** on the Groww Cloud API Keys Page.
- Steps to get credentials: go to `https://groww.in/trade-api/api-keys` → log in → click **"Generate API key"** → name the key → Continue → copy the **API Key** and **Secret**.

**Exact SDK code (from official docs):**

```python
from growwapi import GrowwAPI
import pyotp

api_key = "YOUR_API_KEY"
secret = "YOUR_API_SECRET"

access_token = GrowwAPI.get_access_token(api_key=api_key, secret=secret)
# Use access_token to initiate GrowwAPI
groww = GrowwAPI(access_token)
```

### 3.2 Approach 2 — TOTP Flow

- Uses a **TOTP token + TOTP secret/QR** — **no expiry** (no daily approval needed). Preferred for unattended algo bots.
- Steps: on the API Keys page, click **"Generate TOTP token"** (dropdown under the *Generate API Key* button) → name it → copy the **TOTP token** and **Secret** (or scan the QR in an authenticator app).
- Requires `pyotp` (`pip install pyotp`).

**Exact SDK code (from official docs):**

```python
from growwapi import GrowwAPI
import pyotp

api_key = "YOUR_TOTP_TOKEN"

# totp can be obtained using the authenticator app or can be generated like this
totp_gen = pyotp.TOTP('YOUR_TOTP_SECRET')
totp = totp_gen.now()

access_token = GrowwAPI.get_access_token(api_key=api_key, totp=totp)
# Use access_token to initiate GrowwAPI
groww = GrowwAPI(access_token)
```

### 3.3 Initializing the client (used by every method below)

```python
from growwapi import GrowwAPI

API_AUTH_TOKEN = "your_token"   # access token generated above
groww = GrowwAPI(API_AUTH_TOKEN)
```

> **Note for Claude Code:** `GrowwAPI.get_access_token(...)` is a **class/static method** called on the class itself. The instance is constructed with the resulting token: `GrowwAPI(access_token)`. Never hard-code tokens; load from environment variables (e.g., `os.environ["GROWW_API_KEY"]`) or a `.env` file that is `.gitignore`d.

---

## 4. SDK Constants (Annexures)

The SDK exposes named constants on the `GrowwAPI` class / instance. **Always use these constants instead of raw strings** (e.g., `groww.EXCHANGE_NSE`, not `"NSE"`), for type safety and forward compatibility.

### 4.1 Exchange

| SDK Constant | Value | Description |
|---|---|---|
| `GrowwAPI.EXCHANGE_BSE` | `BSE` | Bombay Stock Exchange (SENSEX) |
| `GrowwAPI.EXCHANGE_NSE` | `NSE` | National Stock Exchange (largest by volume) |
| `GrowwAPI.EXCHANGE_MCX` | `MCX` | Multi Commodity Exchange (commodity derivatives) |

### 4.2 Segment

| SDK Constant | Value | Description |
|---|---|---|
| `GrowwAPI.SEGMENT_CASH` | `CASH` | Regular equity market (delivery-capable) |
| `GrowwAPI.SEGMENT_FNO` | `FNO` | Futures & Options derivatives |
| `GrowwAPI.SEGMENT_COMMODITY` | `COMMODITY` | Commodity futures & options on MCX |

### 4.3 Order Type

| SDK Constant | Value | Description |
|---|---|---|
| `GrowwAPI.ORDER_TYPE_LIMIT` | `LIMIT` | Exact price; price control, may not fill immediately |
| `GrowwAPI.ORDER_TYPE_MARKET` | `MARKET` | Immediate execution at best available price |
| `GrowwAPI.ORDER_TYPE_STOP_LOSS` | `SL` | Stop-Loss limit order triggered at specified price |
| `GrowwAPI.ORDER_TYPE_STOP_LOSS_MARKET` | `SL_M` | Stop-Loss market order triggered at specified price |

### 4.4 Product

| SDK Constant | Value | Description |
|---|---|---|
| `GrowwAPI.PRODUCT_CNC` | `CNC` | Cash & Carry — delivery-based equity, full upfront payment |
| `GrowwAPI.PRODUCT_MIS` | `MIS` | Margin Intraday Square-off — higher leverage, must close by day end |
| `GrowwAPI.PRODUCT_NRML` | `NRML` | Regular margin — overnight positions, standard leverage |

### 4.5 Transaction Type

| SDK Constant | Value | Description |
|---|---|---|
| `GrowwAPI.TRANSACTION_TYPE_BUY` | `BUY` | Long position |
| `GrowwAPI.TRANSACTION_TYPE_SELL` | `SELL` | Short position |

### 4.6 Validity

| SDK Constant | Value | Description |
|---|---|---|
| `GrowwAPI.VALIDITY_DAY` | `DAY` | Valid until market close on the same trading day |

### 4.7 Candle Interval (for `get_historical_candles`)

| SDK Constant | Value |
|---|---|
| `GrowwAPI.CANDLE_INTERVAL_MIN_1` | `1minute` |
| `GrowwAPI.CANDLE_INTERVAL_MIN_2` | `2minute` |
| `GrowwAPI.CANDLE_INTERVAL_MIN_3` | `3minute` |
| `GrowwAPI.CANDLE_INTERVAL_MIN_5` | `5minute` |
| `GrowwAPI.CANDLE_INTERVAL_MIN_10` | `10minute` |
| `GrowwAPI.CANDLE_INTERVAL_MIN_15` | `15minute` |
| `GrowwAPI.CANDLE_INTERVAL_MIN_30` | `30minute` |
| `GrowwAPI.CANDLE_INTERVAL_HOUR_1` | `1hour` |
| `GrowwAPI.CANDLE_INTERVAL_HOUR_4` | `4hour` |
| `GrowwAPI.CANDLE_INTERVAL_DAY` | `1day` |
| `GrowwAPI.CANDLE_INTERVAL_WEEK` | `1week` |
| `GrowwAPI.CANDLE_INTERVAL_MONTH` | `1month` |

### 4.8 Smart Order Constants

```python
groww.SMART_ORDER_TYPE_GTT  # "GTT"
groww.SMART_ORDER_TYPE_OCO  # "OCO"

groww.TRIGGER_DIRECTION_UP    # "UP"
groww.TRIGGER_DIRECTION_DOWN  # "DOWN"

groww.SMART_ORDER_STATUS_ACTIVE      # "ACTIVE"    - Order is monitoring trigger conditions
groww.SMART_ORDER_STATUS_TRIGGERED   # "TRIGGERED" - Trigger condition met, order placed
groww.SMART_ORDER_STATUS_CANCELLED   # "CANCELLED" - User cancelled the order
groww.SMART_ORDER_STATUS_EXPIRED     # "EXPIRED"   - Order expired due to time/date expiry
groww.SMART_ORDER_STATUS_FAILED      # "FAILED"    - Order placement or trigger failed
groww.SMART_ORDER_STATUS_COMPLETED   # "COMPLETED" - Order successfully completed
```

### 4.9 Order Status values (returned in responses)

| Value | Description |
|---|---|
| `NEW` | Newly created, pending further processing |
| `ACKED` | Acknowledged by the system |
| `TRIGGER_PENDING` | Waiting for a trigger event |
| `APPROVED` | Approved and ready for execution |
| `REJECTED` | Rejected by the system |
| `FAILED` | Execution failed |
| `EXECUTED` | Successfully executed |
| `DELIVERY_AWAITED` | Executed, awaiting delivery |
| `CANCELLED` | Cancelled |
| `CANCELLATION_REQUESTED` | Cancellation initiated |
| `MODIFICATION_REQUESTED` | Modification initiated |
| `COMPLETED` | Completed |

### 4.10 After-Market Order (AMO) Status values

| Value | Description |
|---|---|
| `NA` | Status not available |
| `PENDING` | Pending execution |
| `DISPATCHED` | Dispatched for execution |
| `PARKED` | Parked for later execution |
| `PLACED` | Placed in the market |
| `FAILED` | Execution failed |
| `MARKET` | Order is a market order |

### 4.11 Instrument Type values

| Value | Description |
|---|---|
| `EQ` | Equity |
| `IDX` | Index |
| `FUT` | Futures |
| `CE` | Call Option |
| `PE` | Put Option |

---

## 5. Instruments

Instruments are all tradable assets (stocks, futures, options, commodities, indices). The full instrument master is a CSV:

**Instrument CSV URL:** `https://growwapi-assets.groww.in/instruments/instrument.csv`
(Also available on the SDK as `groww.INSTRUMENT_CSV_URL`.)

### 5.1 CSV Columns

| Column | Type | Description |
|---|---|---|
| `exchange` | string | Exchange where the instrument is traded |
| `exchange_token` | string | Unique token assigned by the exchange (needed for the Feed/WebSocket) |
| `trading_symbol` | string | Trading symbol used to place orders |
| `groww_symbol` | string | Groww's own identifier (e.g., `NSE-RELIANCE`, `NSE-NIFTY-30Sep25-24650-CE`) |
| `name` | string | Instrument name |
| `instrument_type` | string | `EQ` / `IDX` / `FUT` / `CE` / `PE` |
| `segment` | string | `CASH`, `FNO`, etc. |
| `series` | string | Series (e.g., EQ, A, B) |
| `isin` | string | ISIN of the instrument |
| `underlying_symbol` | string | Underlying (derivatives only) |
| `underlying_exchange_token` | string | Exchange token of the underlying |
| `lot_size` | number | Minimum lot size |
| `expiry_date` | string | Expiry date (derivatives) |
| `strike_price` | number | Strike price (options) |
| `tick_size` | number | Minimum price movement |
| `freeze_quantity` | number | Quantity frozen for trading |
| `is_reserved` | boolean | Whether reserved for trading |
| `buy_allowed` | boolean | Whether buying is allowed |
| `sell_allowed` | boolean | Whether selling is allowed |

### 5.2 `get_instrument_by_groww_symbol(groww_symbol)`

```python
from growwapi import GrowwAPI

API_AUTH_TOKEN = "your_token"
groww = GrowwAPI(API_AUTH_TOKEN)

get_instrument_by_groww_symbol_response = groww.get_instrument_by_groww_symbol(
    groww_symbol="NSE-RELIANCE"
)
print(get_instrument_by_groww_symbol_response)
```

Example output (dict):

```python
{'exchange': 'NSE', 'exchange_token': 2885, 'trading_symbol': 'RELIANCE',
 'groww_symbol': 'NSE-RELIANCE', 'name': 'Reliance Industries', 'instrument_type': 'EQ',
 'segment': 'CASH', 'series': 'EQ', 'isin': 'INE002A01018', 'underlying_symbol': nan,
 'underlying_exchange_token': nan, 'lot_size': 1, 'expiry_date': nan, 'strike_price': nan,
 'tick_size': 5, 'freeze_quantity': nan, 'is_reserved': 0, 'buy_allowed': 1, 'sell_allowed': 1}
```

### 5.3 `get_instrument_by_exchange_and_trading_symbol(exchange, trading_symbol)`

```python
get_instrument_by_trading_symbol_response = groww.get_instrument_by_exchange_and_trading_symbol(
    exchange=groww.EXCHANGE_NSE,
    trading_symbol="RELIANCE"
)
print(get_instrument_by_trading_symbol_response)
```

### 5.4 `get_instrument_by_exchange_token(exchange_token)`

```python
get_instrument_by_exchange_token_response = groww.get_instrument_by_exchange_token(
    exchange_token="2885"
)
print(get_instrument_by_exchange_token_response)
```

### 5.5 `get_all_instruments()` → pandas DataFrame

```python
instruments_df = groww.get_all_instruments()
print(instruments_df.head())
```

### 5.6 Loading the CSV yourself

```python
import pandas as pd

instrument_df = pd.read_csv(groww.INSTRUMENT_CSV_URL)  # URL of the instrument csv file
# OR
instrument_df = groww._load_instruments()
print(instrument_df.head())
```

### 5.7 Example — instrument → live LTP

```python
selected = groww.get_instrument_by_groww_symbol("NSE-RELIANCE")

ltp_response = groww.get_ltp(
    exchange_trading_symbols="NSE_" + selected['trading_symbol'],
    segment=selected['segment'],
)
print("Live Data:", ltp_response)   # e.g. {"ltp": 149.5}
```

---

## 6. Orders

All order methods live on the `GrowwAPI` instance. All prices are in **rupees**.

### 6.1 `place_order(...)` — Place Order

Returns a unique Groww order ID and initial status.

```python
from growwapi import GrowwAPI

API_AUTH_TOKEN = "your_token"
groww = GrowwAPI(API_AUTH_TOKEN)

place_order_response = groww.place_order(
    trading_symbol="WIPRO",
    quantity=1,
    validity=groww.VALIDITY_DAY,
    exchange=groww.EXCHANGE_NSE,
    segment=groww.SEGMENT_CASH,
    product=groww.PRODUCT_CNC,
    order_type=groww.ORDER_TYPE_LIMIT,  # or ORDER_TYPE_MARKET / ORDER_TYPE_STOP_LOSS / ORDER_TYPE_STOP_LOSS_MARKET
    transaction_type=groww.TRANSACTION_TYPE_BUY,
    price=250,               # Optional: price (for LIMIT orders)
    trigger_price=245,       # Optional: trigger price (if applicable)
    order_reference_id="Ab-654321234-1628190"  # Optional: 8-20 char alphanumeric, max two hyphens
)
print(place_order_response)
```

**Request parameters** (`*` = required):

| Name | Type | Description |
|---|---|---|
| `trading_symbol` * | string | Trading symbol as defined by the exchange |
| `quantity` * | int | Quantity to order |
| `price` | float | Price in rupees (LIMIT orders) |
| `trigger_price` | float | Trigger price in rupees |
| `validity` * | string | Order validity (use `groww.VALIDITY_DAY`) |
| `exchange` * | string | Exchange constant |
| `segment` * | string | Segment constant (`CASH`, `FNO`, `COMMODITY`) |
| `product` * | string | Product constant (`CNC`, `MIS`, `NRML`) |
| `order_type` * | string | Order type constant |
| `transaction_type` * | string | `BUY` / `SELL` constant |
| `order_reference_id` | string | User-provided 8–20 char alphanumeric ID, at most two hyphens |

**Response:**

```json
{
    "groww_order_id": "GMK39038RDT490CCVRO",
    "order_status": "OPEN",
    "order_reference_id": "Ab-654321234-1628190",
    "remark": "Order placed successfully"
}
```

### 6.2 `modify_order(...)` — Modify Order

Modify any pending/open order.

```python
modify_order_response = groww.modify_order(
    quantity=1,
    order_type=groww.ORDER_TYPE_MARKET,  # or LIMIT / SL / SL_M
    segment=groww.SEGMENT_CASH,
    groww_order_id="GMK39038RDT490CCVRO",
)
print(modify_order_response)
```

**Request parameters** (`*` = required): `quantity`* (int), `price` (float), `trigger_price` (float), `order_type`* (string), `segment`* (string), `groww_order_id`* (string).

**Response:** `{"groww_order_id": "GMK39038RDT490CCVRO", "order_status": "OPEN"}`

### 6.3 `cancel_order(...)` — Cancel Order

```python
cancel_order_response = groww.cancel_order(
    segment=groww.SEGMENT_CASH,
    groww_order_id="GMK39038RDT490CCVRO",
)
print(cancel_order_response)
```

**Request parameters:** `segment`* (string), `groww_order_id`* (string).
**Response:** `{"groww_order_id": "...", "order_status": "OPEN"}`

### 6.4 `get_trade_list_for_order(...)` — Trades for an Order

Max `page_size` is **50**.

```python
trade_list_response = groww.get_trade_list_for_order(
    groww_order_id="GMK39038RDT490CCVRO",
    segment=groww.SEGMENT_CASH,
    page=0,        # page number for paginated results
    page_size=50   # trades per page (default 50, max 50)
)
print(trade_list_response)
```

**Response payload (fields):** each trade has `price`, `isin`, `quantity`, `groww_order_id`, `groww_trade_id`, `exchange_trade_id`, `exchange_order_id`, `trade_status`, `trading_symbol`, `remark`, `exchange`, `segment`, `product`, `transaction_type`, `created_at` (ISO datetime), `trade_date_time` (ISO datetime), `settlement_number`.

```json
{
    "trade_list": [
      {
        "price": 250,
        "isin": "INE075A01022",
        "quantity": 1,
        "groww_order_id": "GMK39038RDT490CCVRO",
        "groww_trade_id": "",
        "exchange_trade_id": "202402120123456789",
        "exchange_order_id": "1100000057528630",
        "trade_status": "EXECUTED",
        "trading_symbol": "WIPRO",
        "remark": "Order placed successfully",
        "exchange": "NSE",
        "segment": "CASH",
        "product": "CNC",
        "transaction_type": "BUY",
        "created_at": "2019-08-24T14:15:22Z",
        "trade_date_time": "2019-08-24T14:15:22Z",
        "settlement_number": "2024052"
      }
    ]
}
```

### 6.5 `get_order_status(...)` — Order Status by Groww ID

```python
order_status_response = groww.get_order_status(
    groww_order_id="GMK39038RDT490CCVRO",
    segment=groww.SEGMENT_CASH,
)
print(order_status_response)
```

**Response:**

```json
{
    "groww_order_id": "GMK39038RDT490CCVRO",
    "order_status": "OPEN",
    "remark": "Order placed successfully",
    "filled_quantity": 100,
    "order_reference_id": "Ab-654321234-1628190"
}
```

### 6.6 `get_order_status_by_reference(...)` — Order Status by Reference ID

```python
order_status_by_ref_response = groww.get_order_status_by_reference(
    order_reference_id="Ab-654321234-1628190",
    segment=groww.SEGMENT_CASH,
)
print(order_status_by_ref_response)
```

Response shape is identical to `get_order_status`.

### 6.7 `get_order_list(...)` — All Orders of the Day

Docs note "Maximum `page_size` is 100" in the heading (code comments say default 100; the schema table says max 25 — treat 25 as the safe maximum per page and paginate).

```python
# Both CASH and FNO segments:
order_list_response = groww.get_order_list(
    page=0,
    page_size=100
)

# Only CASH segment:
cash_order_list_response = groww.get_order_list(
    segment=groww.SEGMENT_CASH,
    page=0,
    page_size=100
)
print(order_list_response)
```

**Response (each order):** `groww_order_id`, `trading_symbol`, `order_status`, `remark`, `quantity`, `price`, `trigger_price`, `filled_quantity`, `remaining_quantity`, `average_fill_price`, `deliverable_quantity`, `amo_status`, `validity`, `exchange`, `order_type`, `transaction_type`, `segment`, `product`, `created_at`, `exchange_time`, `trade_date`, `order_reference_id`.

```json
{
    "order_list": [
        {
            "groww_order_id": "GMK39038RDT490CCVRO",
            "trading_symbol": "WIPRO",
            "order_status": "OPEN",
            "remark": "Order placed successfully",
            "quantity": 100,
            "price": 250,
            "trigger_price": 245,
            "filled_quantity": 100,
            "remaining_quantity": 10,
            "average_fill_price": 250,
            "deliverable_quantity": 10,
            "amo_status": "PENDING",
            "validity": "DAY",
            "exchange": "NSE",
            "order_type": "MARKET",
            "transaction_type": "BUY",
            "segment": "CASH",
            "product": "CNC",
            "created_at": "2019-08-24T14:15:22Z",
            "exchange_time": "2019-08-24T14:15:22Z",
            "trade_date": "2019-08-24T14:15:22Z",
            "order_reference_id": "Ab-654321234-1628190"
        }
    ]
}
```

### 6.8 `get_order_detail(...)` — Full Details of One Order

```python
order_detail_response = groww.get_order_detail(
    groww_order_id="GMK39038RDT490CCVRO",
    segment=groww.SEGMENT_CASH,
)
print(order_detail_response)
```

Response fields are the same as a single item of `get_order_list` above (flat dict, not a list).

---

## 7. Smart Orders (GTT & OCO)

Smart Orders automate entries/exits. Two types:

- **GTT (Good Till Triggered):** triggers a single order when price crosses your trigger.
- **OCO (One Cancels the Other):** places target + stop-loss together; execution of one cancels the other.

> **Restrictions:**
> - The `COMMODITY` segment is **NOT supported** for Smart Orders.
> - **OCO orders are meant to EXIT an existing position.** In **F&O** you must already hold the contract. In **CASH**, OCO is restricted to intraday (`MIS`) positions.
> - All prices for smart orders are **decimal strings** (e.g., `"3985.00"`), unlike regular orders which take floats.

### 7.1 `create_smart_order(...)` — GTT

```python
gtt_response = groww.create_smart_order(
    smart_order_type=groww.SMART_ORDER_TYPE_GTT,
    reference_id="gtt-ref-unique123",
    segment=groww.SEGMENT_CASH,
    trading_symbol="TCS",
    quantity=10,
    product_type=groww.PRODUCT_CNC,
    exchange=groww.EXCHANGE_NSE,
    duration=groww.VALIDITY_DAY,
    # GTT-specific parameters
    trigger_price="3985.00",
    trigger_direction=groww.TRIGGER_DIRECTION_DOWN,
    order={
        "order_type": groww.ORDER_TYPE_LIMIT,
        "price": "3990.00",
        "transaction_type": groww.TRANSACTION_TYPE_BUY
    }
)
print(gtt_response)
```

**GTT parameters** (`*` = required):

| Name | Type | Description |
|---|---|---|
| `smart_order_type` * | str | `GTT` |
| `reference_id` * | str | 8–20 char alphanumeric idempotency key, at most two hyphens |
| `segment` * | str | `CASH` or `FNO` |
| `trading_symbol` * | str | Exchange trading symbol |
| `quantity` * | int | Post-trigger order quantity (FNO must respect lot size) |
| `trigger_price` * | str | Trigger price as decimal string, e.g. `"3985.00"` |
| `trigger_direction` * | str | `UP` or `DOWN` (use `groww.TRIGGER_DIRECTION_*`) |
| `order` * | dict | Post-trigger order: `order_type`* , `price` (required for LIMIT/SL), `transaction_type`* |
| `child_legs` | dict | Optional bracket legs (target/stop-loss) |
| `product_type` * | str | `CNC` / `MIS` / `NRML` |
| `exchange` * | str | e.g. `NSE` |
| `duration` * | str | e.g. `DAY` |

**GTT response (full schema):**

```json
{
  "smart_order_id": "gtt_91a7f4",
  "smart_order_type": "GTT",
  "status": "ACTIVE",
  "trading_symbol": "TCS",
  "exchange": "NSE",
  "quantity": 10,
  "product_type": "CNC",
  "duration": "DAY",
  "order": { "order_type": "LIMIT", "price": "3990.00", "transaction_type": "BUY" },
  "trigger_direction": "DOWN",
  "trigger_price": "3985.00",
  "segment": "CASH",
  "ltp": 4000.50,
  "remark": null,
  "display_name": "TCS Ltd",
  "child_legs": null,
  "is_cancellation_allowed": true,
  "is_modification_allowed": true,
  "created_at": "2025-09-30T07:00:00",
  "expire_at": "2026-09-30T07:00:00",
  "triggered_at": null,
  "updated_at": "2025-09-30T07:00:00"
}
```

### 7.2 `create_smart_order(...)` — OCO

```python
oco_response = groww.create_smart_order(
    smart_order_type=groww.SMART_ORDER_TYPE_OCO,
    reference_id="oco-ref-unique456",
    segment=groww.SEGMENT_FNO,
    trading_symbol="NIFTY25OCT24000CE",
    quantity=50,
    product_type=groww.PRODUCT_MIS,
    exchange=groww.EXCHANGE_NSE,
    duration=groww.VALIDITY_DAY,
    # OCO-specific parameters
    net_position_quantity=50,
    transaction_type=groww.TRANSACTION_TYPE_SELL,
    target={
        "trigger_price": "120.50",
        "order_type": groww.ORDER_TYPE_LIMIT,
        "price": "121.00"
    },
    stop_loss={
        "trigger_price": "95.00",
        "order_type": groww.ORDER_TYPE_STOP_LOSS_MARKET,
        "price": None
    }
)
print(oco_response)
```

**OCO parameters** (`*` = required):

| Name | Type | Description |
|---|---|---|
| `smart_order_type` * | str | `OCO` |
| `reference_id` * | str | 8–20 char alphanumeric idempotency key, ≤ two hyphens |
| `segment` * | str | `FNO` or `CASH` |
| `trading_symbol` * | str | Exchange trading symbol |
| `quantity` * | int | Total quantity for both legs; must be ≤ `abs(net_position_quantity)` |
| `net_position_quantity` * | int | Your current net position in this symbol (derives leg directions) |
| `transaction_type` * | str | Direction of protection/exit for your position |
| `target` * | dict | `trigger_price`* (str), `order_type`* (`LIMIT`/`MARKET`), `price` (required if LIMIT) |
| `stop_loss` * | dict | `trigger_price`* (str), `order_type`* (`SL`/`SL_M`), `price` (required if SL) |
| `product_type` * | str | For OCO in CASH segment, **only `MIS`** is supported currently |
| `exchange` * | str | e.g. `NSE` |
| `duration` * | str | e.g. `DAY` |

**OCO response:**

```json
{
  "smart_order_id": "oco_a12bc3",
  "smart_order_type": "OCO",
  "status": "ACTIVE",
  "trading_symbol": "NIFTY25OCT24000CE",
  "exchange": "NSE",
  "quantity": 50,
  "product_type": "MIS",
  "duration": "DAY",
  "target": { "trigger_price": "120.50", "order_type": "LIMIT", "price": "121.00" },
  "stop_loss": { "trigger_price": "95.00", "order_type": "SL_M", "price": null },
  "is_cancellation_allowed": true,
  "is_modification_allowed": true,
  "created_at": "2025-09-30T07:00:00",
  "expire_at": null,
  "triggered_at": null,
  "updated_at": "2025-09-30T07:00:00"
}
```

### 7.3 `modify_smart_order(...)`

Only these fields are honoured on modify; everything else is ignored/rejected. Use **cancel + create** for anything else.

**Modifiable — GTT:** `quantity`, `trigger_price`, `trigger_direction`, `order.order_type`, `order.price` (required for LIMIT/SL; set `None` for MARKET/SL_M), `child_legs`.
**Modifiable — OCO:** `quantity`, `duration`, `product_type`, `target.trigger_price`, `stop_loss.trigger_price`.

```python
# Modify GTT
modify_response = groww.modify_smart_order(
    smart_order_id="gtt_91a7f4",
    smart_order_type=groww.SMART_ORDER_TYPE_GTT,
    segment=groww.SEGMENT_CASH,
    quantity=12,
    trigger_price="3980.00",
    trigger_direction=groww.TRIGGER_DIRECTION_DOWN,
    order={
        "order_type": groww.ORDER_TYPE_LIMIT,
        "price": "3985.00",
        "transaction_type": groww.TRANSACTION_TYPE_BUY   # required but NOT modifiable
    }
)
print(modify_response)

# Modify OCO
modify_oco_response = groww.modify_smart_order(
    smart_order_id="oco_a12bc3",
    smart_order_type=groww.SMART_ORDER_TYPE_OCO,
    segment=groww.SEGMENT_FNO,
    quantity=40,
    duration=groww.VALIDITY_DAY,
    product_type=groww.PRODUCT_MIS,
    target={"trigger_price": "122.00"},
    stop_loss={"trigger_price": "97.50"}
)
print(modify_oco_response)
```

**Modify vs Cancel-Create decision table:**

| Change needed | GTT | OCO | Action |
|---|---|---|---|
| Quantity | ✅ Modify | ✅ Modify | Use modify |
| Trigger price | ✅ Modify | ✅ Modify (both legs) | Use modify |
| Trigger direction | ✅ Modify | N/A | Use modify |
| Order type | ✅ Modify | ❌ | GTT: modify; OCO: cancel+create |
| Limit price | ✅ Modify | ❌ | GTT: modify; OCO: cancel+create |
| Duration/validity | ❌ | ✅ Modify | OCO: modify; GTT: cancel+create |
| Product type | ❌ | ✅ Modify | OCO: modify; GTT: cancel+create |
| Symbol/contract | ❌ | ❌ | Cancel + create |
| Exchange | ❌ | ❌ | Cancel + create |
| Segment | ❌ | ❌ | Cancel + create |
| Smart order type (GTT↔OCO) | ❌ | ❌ | Cancel + create |

### 7.4 `cancel_smart_order(...)`

```python
cancel_response = groww.cancel_smart_order(
    segment=groww.SEGMENT_CASH,
    smart_order_type=groww.SMART_ORDER_TYPE_GTT,
    smart_order_id="gtt_91a7f4"
)
print(cancel_response)
# {"smart_order_id": "gtt_91a7f4", "smart_order_type": "GTT", "status": "CANCELLED"}
```

### 7.5 `get_smart_order(...)`

```python
order_details = groww.get_smart_order(
    segment=groww.SEGMENT_CASH,
    smart_order_type=groww.SMART_ORDER_TYPE_GTT,
    smart_order_id="gtt_91a7f4"
)
print(order_details)
```

### 7.6 `get_smart_order_list(...)`

```python
orders_list = groww.get_smart_order_list(
    segment=groww.SEGMENT_FNO,
    smart_order_type=groww.SMART_ORDER_TYPE_OCO,
    status=groww.SMART_ORDER_STATUS_ACTIVE,
    page=0,                 # 0–500
    page_size=10,           # 1–50
    start_date_time="2025-01-16T09:15:00",   # ISO 8601, inclusive
    end_date_time="2025-01-16T15:30:00"      # ISO 8601, inclusive
)
print(orders_list)
```

**Validations:** `end_date_time` must not be before `start_date_time`; the range must not exceed **one month**. The `ACTIVE` filter only returns live untriggered orders — use `TRIGGERED`/`CANCELLED`/`COMPLETED` for others.

**Smart Order quick tips (from docs):**
- Use a unique `reference_id` per new smart order to avoid accidental duplicates.
- For OCO, ensure `quantity` ≤ `abs(net_position_quantity)`; leg directions are derived from your net position.
- All prices are decimal **strings** (e.g., `"3985.00"`).
- Use SDK constants (like `SMART_ORDER_TYPE_GTT`) for type safety.

---

## 8. Portfolio

### 8.1 `get_holdings_for_user(timeout=...)` — DEMAT Holdings

Holdings = long-term equity delivery stocks in the DEMAT account.

```python
holdings_response = groww.get_holdings_for_user(timeout=5)  # timeout (seconds) is optional
print(holdings_response)
```

**Response:**

```json
{
  "holdings": [
    {
      "isin": "INE545U01014",
      "trading_symbol": "RELIANCE",
      "quantity": 10,
      "average_price": 100,
      "pledge_quantity": 2,
      "demat_locked_quantity": 1,
      "groww_locked_quantity": 1.5,
      "repledge_quantity": 0.5,
      "t1_quantity": 3,
      "demat_free_quantity": 5,
      "corporate_action_additional_quantity": 1,
      "active_demat_transfer_quantity": 1
    }
  ]
}
```

### 8.2 `get_positions_for_user(segment=...)` — All Positions

Covers CASH, FNO, and COMMODITY. `segment` is optional.

```python
# All positions (CASH, FNO, COMMODITY)
user_positions_response = groww.get_positions_for_user()

# Segment-specific
cash_positions_response = groww.get_positions_for_user(segment=groww.SEGMENT_CASH)
fno_positions_response = groww.get_positions_for_user(segment=groww.SEGMENT_FNO)
commodity_positions_response = groww.get_positions_for_user(segment=groww.SEGMENT_COMMODITY)
```

**Response (each position):** `trading_symbol`, `segment`, `credit_quantity`, `credit_price`, `debit_quantity`, `debit_price`, `carry_forward_credit_quantity`, `carry_forward_credit_price`, `carry_forward_debit_quantity`, `carry_forward_debit_price`, `exchange`, `symbol_isin`, `quantity` (net), `product`, `net_carry_forward_quantity`, `net_price`, `net_carry_forward_price`, `realised_pnl`.

```json
{
  "positions": [
    {
      "trading_symbol": "RELIANCE",
      "segment": "CASH",
      "credit_quantity": 10,
      "credit_price": 12500,
      "debit_quantity": 5,
      "debit_price": 12000,
      "carry_forward_credit_quantity": 8,
      "carry_forward_credit_price": 12300,
      "carry_forward_debit_quantity": 3,
      "carry_forward_debit_price": 11800,
      "exchange": "NSE",
      "symbol_isin": "INE123A01016",
      "quantity": 15,
      "product": "CNC",
      "net_carry_forward_quantity": 10,
      "net_price": 12400,
      "net_carry_forward_price": 12200,
      "realised_pnl": 500
    }
  ]
}
```

### 8.3 `get_position_for_trading_symbol(trading_symbol, segment)` — One Symbol

```python
trading_symbol_position_response = groww.get_position_for_trading_symbol(
    trading_symbol="RELIANCE",
    segment=groww.SEGMENT_CASH
)
print(trading_symbol_position_response)
```

Response shape is the same `positions` list as above, filtered to that symbol.

---

## 9. Margin

### 9.1 `get_available_margin_details()` — Available User Margin

```python
available_margin_details_response = groww.get_available_margin_details()
print(available_margin_details_response)
```

**Response (all rupees):**

```json
{
  "clear_cash": 96.21,
  "net_margin_used": 1.8,
  "brokerage_and_charges": 0.0,
  "collateral_used": 0.0,
  "collateral_available": 0.0,
  "adhoc_margin": 0.0,
  "fno_margin_details": {
    "net_fno_margin_used": 0.0,
    "span_margin_used": 0.0,
    "exposure_margin_used": 0.0,
    "future_balance_available": 94.41,
    "option_buy_balance_available": 94.41,
    "option_sell_balance_available": 94.41
  },
  "equity_margin_details": {
    "net_equity_margin_used": -1.8,
    "cnc_margin_used": -1.8,
    "mis_margin_used": 0.0,
    "cnc_balance_available": 94.41,
    "mis_balance_available": 94.41
  },
  "commodity_margin_details": {
    "commodity_span_margin": 7000,
    "commodity_exposure_margin": 4000,
    "commodity_tender_margin": 2000,
    "commodity_special_margin": 1000,
    "commodity_additional_margin": 3000,
    "commodity_unrealised_m2m": 1500,
    "commodity_realised_m2m": 2500
  }
}
```

> Commodity orders require SPAN + Exposure margins; requirements vary by product type (MIS intraday / NRML carry-forward), contract value & volatility, and exchange regulations.

### 9.2 `get_order_margin_details(segment, orders)` — Required Margin for Order(s)

Calculates required margin for a single order or a **basket** (basket only supported for `FNO`).

```python
order_details = [
    {
        "trading_symbol": "RELIANCE",
        "transaction_type": groww.TRANSACTION_TYPE_BUY,
        "quantity": 1,
        "price": 2500,  # Optional: include for limit orders
        "order_type": groww.ORDER_TYPE_LIMIT,
        "product": groww.PRODUCT_CNC,
        "exchange": groww.EXCHANGE_NSE
    }
]
order_margin_details_response = groww.get_order_margin_details(
    segment=groww.SEGMENT_CASH,
    orders=order_details,
)
print(order_margin_details_response)
```

**Response:**

```json
{
  "exposure_required": 0.0,
  "span_required": 0.0,
  "option_buy_premium": 0.0,
  "brokerage_and_charges": 0.2,
  "total_requirement": 100.2,
  "cash_cnc_margin_required": 100.0,
  "physical_delivery_margin_requirement": 0.0
}
```

(May also include `cash_mis_margin_required` for MIS orders.)

---

## 10. Live Data

REST-style polling of live data. Rate limit: **10/sec, 300/min** (shared across Quote, LTP, OHLC).

### 10.1 `get_quote(exchange, segment, trading_symbol)` — Full Quote (single instrument)

```python
quote_response = groww.get_quote(
    exchange=groww.EXCHANGE_NSE,
    segment=groww.SEGMENT_CASH,
    trading_symbol="NIFTY"
)
print(quote_response)
```

**Response (all rupees):**

```json
{
  "average_price": 150.25,
  "bid_quantity": 1000,
  "bid_price": 150,
  "day_change": -0.5,
  "day_change_perc": -0.33,
  "upper_circuit_limit": 151,
  "lower_circuit_limit": 148.5,
  "ohlc": { "open": 149.50, "high": 150.50, "low": 148.50, "close": 149.50 },
  "depth": {
    "buy":  [ {"price": 100.5, "quantity": 1000} ],
    "sell": [ {"price": 100.5, "quantity": 1000} ]
  },
  "high_trade_range": 150.5,
  "implied_volatility": 0.25,
  "last_trade_quantity": 500,
  "last_trade_time": 1633072800000,
  "low_trade_range": 148.25,
  "last_price": 149.5,
  "market_cap": 5000000000,
  "offer_price": 150.5,
  "offer_quantity": 2000,
  "oi_day_change": 100,
  "oi_day_change_percentage": 0.5,
  "open_interest": 2000,
  "previous_open_interest": 1900,
  "total_buy_quantity": 5000,
  "total_sell_quantity": 4000,
  "volume": 10000,
  "week_52_high": 160,
  "week_52_low": 140
}
```

(`last_trade_time` is epoch **milliseconds**.)

### 10.2 `get_ltp(segment, exchange_trading_symbols)` — Last Traded Price (up to 50 instruments)

Symbols are formatted `"{EXCHANGE}_{TRADING_SYMBOL}"` (e.g., `"NSE_RELIANCE"`). Pass a single string or a tuple of strings.

```python
ltp_response = groww.get_ltp(
    segment=groww.SEGMENT_CASH,
    exchange_trading_symbols="NSE_NIFTY"
)
print(ltp_response)

# multiple instruments at once (max 50 per call)
multiple_ltp_response = groww.get_ltp(
    segment=groww.SEGMENT_CASH,
    exchange_trading_symbols=("NSE_NIFTY", "NSE_RELIANCE")
)
print(multiple_ltp_response)
# {"NSE_RELIANCE": 2500.5, "NSE_NIFTY": 22962.10}
```

### 10.3 `get_ohlc(segment, exchange_trading_symbols)` — Real-time OHLC snapshot (up to 50 instruments)

Use segment `FNO` for derivatives and `CASH` for stocks and indices. This is the **current-day real-time snapshot** — for interval candles use Historical Data / Backtesting.

```python
ohlc_response = groww.get_ohlc(
    segment=groww.SEGMENT_CASH,
    exchange_trading_symbols="NSE_NIFTY"
)

multiple_ohlc_response = groww.get_ohlc(
    segment=groww.SEGMENT_CASH,
    exchange_trading_symbols=("NSE_NIFTY", "NSE_RELIANCE")
)
print(multiple_ohlc_response)
```

```json
{
  "NSE_NIFTY":    { "open": 22516.45, "high": 22613.3, "low": 22526.4, "close": 22547.55 },
  "NSE_RELIANCE": { "open": 1212.8,   "high": 1215.0,  "low": 1201.0,  "close": 1204.0 }
}
```

### 10.4 `get_option_chain(exchange, underlying, expiry_date)` — Full Option Chain + Greeks

```python
option_chain_response = groww.get_option_chain(
    exchange=groww.EXCHANGE_NSE,
    underlying="NIFTY",
    expiry_date="2025-11-28"   # YYYY-MM-DD
)
print(option_chain_response)
```

**Response structure:** `underlying_ltp` (float), and `strikes` — a dict keyed by strike price; each strike has `CE` and `PE` objects containing `greeks` (`delta`, `gamma`, `theta`, `vega`, `rho`, `iv`), `trading_symbol`, `ltp`, `open_interest`, `volume`.

```json
{
  "underlying_ltp": 25641.7,
  "strikes": {
    "23400": {
      "CE": {
        "greeks": { "delta": 0.9936, "gamma": 0, "theta": -1.0787, "vega": 0.6943, "rho": 5.1802, "iv": 25.3409 },
        "trading_symbol": "NIFTY25N1823400CE",
        "ltp": 2200,
        "open_interest": 7,
        "volume": 5
      },
      "PE": {
        "greeks": { "delta": -0.0064, "gamma": 0, "theta": -1.0787, "vega": 0.6943, "rho": -0.0373, "iv": 25.3409 },
        "trading_symbol": "NIFTY25N1823400PE",
        "ltp": 2.05,
        "open_interest": 7453,
        "volume": 9339
      }
    }
  }
}
```

### 10.5 `get_greeks(exchange, underlying, trading_symbol, expiry)` — Greeks for one contract

```python
greeks_response = groww.get_greeks(
    exchange=groww.EXCHANGE_NSE,
    underlying="NIFTY",
    trading_symbol="NIFTY25O1425100CE",
    expiry="2025-10-14"   # YYYY-MM-DD
)
print(greeks_response)
# {"greeks": {"delta": 0.6006, "gamma": 0.0014, "theta": -8.1073, "vega": 13.1433, "rho": 2.7333, "iv": 8.2383}}
```

**Greeks meanings (from docs):** delta = option price change per ₹1 change in underlying; gamma = rate of change of delta; theta = time decay (usually negative); vega = option price change per 1% IV change; rho = interest-rate sensitivity; iv = implied volatility (%).

---

## 11. Historical Data (deprecated)

> **⚠️ DEPRECATED:** `get_historical_candle_data` is deprecated and will be removed in future releases. **Use `get_historical_candles` (Backtesting section) instead.** Kept here for legacy code understanding only.

### `get_historical_candle_data(...)`

```python
from growwapi import GrowwAPI
import time

API_AUTH_TOKEN = "your_token"
groww = GrowwAPI(API_AUTH_TOKEN)

# Times programmatically (epoch milliseconds):
end_time_in_millis = int(time.time() * 1000)
start_time_in_millis = end_time_in_millis - (24 * 60 * 60 * 1000)  # last 24 hours

# OR as "yyyy-MM-dd HH:mm:ss" strings:
end_time = "2025-02-27 14:00:00"
start_time = "2025-02-27 10:00:00"

historical_data_response = groww.get_historical_candle_data(
    trading_symbol="RELIANCE",
    exchange=groww.EXCHANGE_NSE,
    segment=groww.SEGMENT_CASH,
    start_time=start_time,
    end_time=end_time,
    interval_in_minutes=5   # Optional
)
print(historical_data_response)
```

**Response:** `candles` is a list of `[epoch_second_timestamp, open, high, low, close, volume]`; plus `start_time`, `end_time`, `interval_in_minutes`.

**Legacy interval limits:**

| Candle Interval | Max Duration per Request | Historical Data Available |
|---|---|---|
| 1 min | 7 days | Last 3 months |
| 5 min | 15 days | Last 3 months |
| 10 min | 30 days | Last 3 months |
| 1 hour (60 min) | 150 days | Last 3 months |
| 4 hours (240 min) | 365 days | Last 3 months |
| 1 day (1440 min) | 1080 days (~3 years) | Full history |
| 1 week (10080 min) | No limit | Full history |

---

## 12. Backtesting

> Backtesting APIs currently support **CASH and FNO** segments only. FNO/equities/indices data available **from 2020**.

### 12.1 The Groww Symbol format

`groww_symbol` = `EXCHANGE-TRADINGSYMBOL[-EXPIRY(DDMmmYY)][-STRIKE][-CE|PE|FUT]`

| Instrument | Example |
|---|---|
| Equity | `NSE-WIPRO`, `BSE-RELIANCE` |
| Index | `NSE-NIFTY`, `BSE-SENSEX` |
| Future | `NSE-NIFTY-30Sep25-FUT`, `BSE-SENSEX-25Sep25-FUT` |
| Call Option | `NSE-NIFTY-30Sep25-24650-CE`, `BSE-SENSEX-25Sep25-79500-CE` |
| Put Option | `NSE-NIFTY-30Sep25-24650-PE`, `BSE-SENSEX-25Sep25-79500-PE` |

Groww symbols also exist in the instruments CSV.

### 12.2 `get_expiries(exchange, underlying_symbol, year=None, month=None)`

```python
expiries_response = groww.get_expiries(
    exchange=groww.EXCHANGE_NSE,
    underlying_symbol="NIFTY",
    year=2024,   # optional; 2020–current year; defaults to current year
    month=1      # optional; 1-12; omit for whole year
)
print(expiries_response)
# {"expiries": ["2024-01-25", "2024-01-31", "2024-02-29", "2024-03-28"]}
```

### 12.3 `get_contracts(exchange, underlying_symbol, expiry_date)`

```python
contracts_response = groww.get_contracts(
    exchange=groww.EXCHANGE_NSE,
    underlying_symbol="NIFTY",
    expiry_date="2025-01-25"   # YYYY-MM-DD
)
print(contracts_response)
# {"contracts": ["NSE-NIFTY-02Jan25-28500-PE", "NSE-NIFTY-02Jan25-24000-PE", ...]}
```

### 12.4 `get_historical_candles(...)` — THE current historical-candles method

Provides OHLC for all instruments, **volume** for tradable instruments (Equities & FNO), and **open interest** for FNO.

```python
historical_candles_response = groww.get_historical_candles(
    exchange=groww.EXCHANGE_NSE,
    segment=groww.SEGMENT_CASH,
    groww_symbol="NSE-WIPRO",
    start_time="2025-09-24 10:56:00",   # yyyy-MM-dd HH:mm:ss OR epoch seconds
    end_time="2025-09-24 12:00:00",
    candle_interval=groww.CANDLE_INTERVAL_MIN_30
)
print(historical_candles_response)
```

**Combined workflow — expiries → contracts → candles (FNO backtesting):**

```python
jan2024_nifty_expiries = groww.get_expiries(
    exchange=groww.EXCHANGE_NSE,
    underlying_symbol="NIFTY",
    year=2024,
    month=1
)
print("NIFTY Expiries in Jan 2024:", jan2024_nifty_expiries)

nifty_24_jan_contracts = groww.get_contracts(
    exchange=groww.EXCHANGE_NSE,
    underlying_symbol="NIFTY",
    expiry_date=jan2024_nifty_expiries['expiries'][0]
)
print("NIFTY Contracts in Jan 2024:", nifty_24_jan_contracts)

candles = groww.get_historical_candles(
    exchange=groww.EXCHANGE_NSE,
    segment=groww.SEGMENT_FNO,
    groww_symbol=nifty_24_jan_contracts['contracts'][0],
    start_time="2024-01-01 09:15:00",
    end_time="2024-01-10 15:30:00",
    candle_interval=groww.CANDLE_INTERVAL_MIN_15
)
print(candles)
```

**Response:** each candle = `[timestamp("yyyy-MM-ddTHH:mm:ss"), open, high, low, close, volume, open_interest]` — `open_interest` is `null` for non-FNO instruments. Plus top-level `closing_price`, `start_time`, `end_time`, `interval_in_minutes`.

```json
{
  "candles": [
    ["2025-09-24T10:30:00", 245.95, 246.15, 245.05, 245.6, 735060, null],
    ["2025-09-24T11:00:00", 245.64, 245.66, 244.8, 244.94, 682373, null]
  ],
  "closing_price": 245.40,
  "start_time": "2025-09-24 10:30:00",
  "end_time": "2025-09-24 12:00:00",
  "interval_in_minutes": 30
}
```

**Backtesting data limits (per request):**

| Candle Intervals | Max Duration per Request |
|---|---|
| 1 min, 2 min, 3 min, 5 min | 30 days |
| 10 min, 15 min, 30 min | 90 days |
| 1 hour, 4 hours, 1 day, 1 week, 1 month | 180 days |

> To pull longer ranges, chunk requests within these limits and stitch the results.

---

## 13. Live Feed (WebSocket)

The `GrowwFeed` class streams live data. It can be used **asynchronously** (callback triggered on new data + blocking `feed.consume()`) or **synchronously** (subscribe, then poll getter methods).

**Key facts:**
- Requires the **`exchange_token`** of each instrument (from the instruments CSV: `https://growwapi-assets.groww.in/instruments/instrument.csv`).
- Up to **1000 subscriptions** at a time.
- `feed.consume()` is a **BLOCKING call** — nothing after it runs. For an algo bot, run it in a dedicated thread.
- Construct with an authenticated `GrowwAPI` instance: `feed = GrowwFeed(groww)`.

### 13.1 LTP feed — equity & derivatives

Methods: `subscribe_ltp(instruments_list, on_data_received=None)`, `get_ltp()`, `unsubscribe_ltp(instruments_list)`.

```python
from growwapi import GrowwFeed, GrowwAPI

API_AUTH_TOKEN = "your_token"
groww = GrowwAPI(API_AUTH_TOKEN)
feed = GrowwFeed(groww)

def on_data_received(meta):  # callback triggered when data is received
    print("Data received")
    print(feed.get_ltp())

# exchange_token comes from the instruments csv file
instruments_list = [
    {"exchange": "NSE", "segment": "CASH", "exchange_token": "2885"},
    {"exchange": "NSE", "segment": "FNO",  "exchange_token": "35241"},
]

feed.subscribe_ltp(instruments_list, on_data_received=on_data_received)
feed.consume()   # BLOCKING call. Nothing after this will run.

# --- OR synchronous polling ---
feed.subscribe_ltp(instruments_list)
for i in range(10):
    time.sleep(3)
    print(feed.get_ltp())
feed.unsubscribe_ltp(instruments_list)
```

**`get_ltp()` output shape** (nested by exchange → segment → exchange_token):

```json
{
  "ltp": {
    "NSE": {
      "CASH": { "2885":  { "tsInMillis": 1746174479582.0, "ltp": 1419.1 } },
      "FNO":  { "35241": { "tsInMillis": 1746174479582.0, "ltp": 26111.10 } }
    }
  }
}
```

### 13.2 Index value feed

Methods: `subscribe_index_value(instruments_list, on_data_received=None)`, `get_index_value()`, `unsubscribe_index_value(instruments_list)`.

```python
def on_data_received(meta):
    print("Data received")
    print(feed.get_index_value())

instruments_list = [
    {"exchange": "NSE", "segment": "CASH", "exchange_token": "NIFTY"},
    {"exchange": "BSE", "segment": "CASH", "exchange_token": "1"},
]
feed.subscribe_index_value(instruments_list, on_data_received=on_data_received)
feed.consume()  # BLOCKING

# --- OR synchronous ---
feed.subscribe_index_value(instruments_list)
for i in range(10):
    print(feed.get_index_value())
feed.unsubscribe_index_value(instruments_list)
```

**Output:** `{"NSE": {"CASH": {"NIFTY": {"tsInMillis": ..., "value": 24386.7}}}, "BSE": {...}}`

### 13.3 Market depth feed (5-level order book)

Methods: `subscribe_market_depth(instruments_list, on_data_received=None)`, `get_market_depth()`, `unsubscribe_market_depth(instruments_list)`.

```python
def on_data_received(meta):
    print("Data received")
    print(feed.get_market_depth())

instruments_list = [
    {"exchange": "NSE", "segment": "CASH", "exchange_token": "2885"},
    {"exchange": "NSE", "segment": "FNO",  "exchange_token": "35241"},
]
feed.subscribe_market_depth(instruments_list, on_data_received=on_data_received)
feed.consume()  # BLOCKING
```

**Output per token:** `tsInMillis`, `buyBook` and `sellBook` — dicts keyed by level (`"1"`..`"5"`) with `{"price": float, "qty": float}` at each level.

### 13.4 Order update feeds

FNO: `subscribe_fno_order_updates(on_data_received=None)` / `get_fno_order_update()` / `unsubscribe_fno_order_updates()`.
Equity: `subscribe_equity_order_updates(on_data_received=None)` / `get_equity_order_update()` / `unsubscribe_equity_order_updates()`.

```python
# FNO order updates
def on_data_received(meta):
    if meta["feed_type"] == "order_updates" and meta["segment"] == groww.SEGMENT_FNO:
        print(feed.get_fno_order_update())

feed.subscribe_fno_order_updates(on_data_received=on_data_received)
feed.consume()  # BLOCKING

# Equity order updates
def on_data_received(meta):
    if meta["feed_type"] == "order_updates" and meta["segment"] == groww.SEGMENT_CASH:
        print(feed.get_equity_order_update())

feed.subscribe_equity_order_updates(on_data_received=on_data_received)
feed.consume()
```

**FNO order update example:**

```json
{
  "qty": 75, "price": "130", "filledQty": 75, "avgFillPrice": "110",
  "growwOrderId": "GMKFO250214150557M2HR6EJF2HSE",
  "exchangeOrderId": "1400000179694433",
  "orderStatus": "EXECUTED", "duration": "DAY",
  "exchange": "NSE", "segment": "FNO", "product": "NRML",
  "contractId": "NIFTY2522025400CE"
}
```

**Equity order update example:**

```json
{
  "qty": 3, "filledQty": 3, "avgFillPrice": "145",
  "growwOrderId": "GMK250502123553ZXM5BKVXX9LM",
  "exchangeOrderId": "1100000051248116",
  "orderStatus": "EXECUTED", "duration": "DAY",
  "exchange": "NSE", "contractId": "INE221H01019"
}
```

(`contractId` = ISIN for stocks, contract symbol for derivatives. `avgFillPrice`/`price` arrive as **strings**.)

### 13.5 Position update feed (derivatives)

Methods: `subscribe_fno_position_updates(on_data_received=None)` / `get_fno_position_update()` / `unsubscribe_fno_position_updates()`.

```python
def on_data_received(meta):
    print(feed.get_fno_position_update())

feed.subscribe_fno_position_updates(on_data_received=on_data_received)
feed.consume()  # BLOCKING
```

**Output:**

```json
{
  "symbolIsin": "NIFTY2550824800CE",
  "exchangePosition": {
    "BSE": {},
    "NSE": { "creditQty": 300.0, "creditPrice": 3555.0, "debitQty": 75.0, "debitPrice": 5475.0 }
  }
}
```

### 13.6 Callback metadata

Every callback receives a `meta` dict:

| Field | Type | Description |
|---|---|---|
| `exchange` | str | Exchange |
| `segment` | str | Segment |
| `feed_type` | str | e.g. `ltp`, `order_updates`, `position_updates` |
| `feed_key` | str | Exchange token / unique feed topic identifier |

Use it to filter/route inside a single callback:

```python
def on_data_received(meta):
    print("Metadata received:")
    print(meta)
    # route based on meta["feed_type"], meta["segment"], meta["feed_key"] ...
```

---

## 14. User Profile

### `get_user_profile()`

```python
user_profile_response = groww.get_user_profile()
print(user_profile_response)
```

**Response:**

```json
{
  "vendor_user_id": "d86890d1-c60d-4ebd-9730-4feee5451670",
  "ucc": "924189",
  "nse_enabled": true,
  "bse_enabled": true,
  "ddpi_enabled": false,
  "active_segments": ["CASH", "FNO", "COMMODITY"]
}
```

| Field | Description |
|---|---|
| `vendor_user_id` | Unique user identifier |
| `ucc` | Unique Client Code |
| `nse_enabled` / `bse_enabled` | Exchange access flags |
| `ddpi_enabled` | If true, broker can debit securities without per-transaction TPIN+OTP (needed for smooth automated selling of holdings) |
| `active_segments` | Enabled segments (`CASH`, `FNO`, `COMMODITY`) |

> **Algo tip:** call this at bot startup to verify the required segment (e.g., `FNO`) is active and (for delivery selling) whether `ddpi_enabled` is true.

---

## 15. Exceptions & Error Handling

All custom exceptions are in the **`growwapi.groww.exceptions`** module.

**Hierarchy & attributes:**

| Exception | Attributes | Raised when |
|---|---|---|
| `GrowwBaseException` | `msg` | Base class / generic catch-all |
| `GrowwAPIException` | `msg`, `code` | Client-related errors (invalid requests, auth failures) |
| `GrowwAPIAuthenticationException` | `msg`, `code` | Authentication with the API fails (bad API key/token) |
| `GrowwAPIAuthorisationException` | `msg`, `code` | Authorization fails (permissions) |
| `GrowwAPIBadRequestException` | `msg`, `code` | Malformed request payload/parameters |
| `GrowwAPINotFoundException` | `msg`, `code` | Requested resource does not exist |
| `GrowwAPIRateLimitException` | `msg`, `code` | Rate limit exceeded — throttle your requests |
| `GrowwAPITimeoutException` | `msg`, `code` | Request timed out (network/server issues) |
| `GrowwFeedException` | `msg` | Feed-related errors (connection/subscription) |
| `GrowwFeedConnectionException` | `msg` | Feed connection failed |
| `GrowwFeedNotSubscribedException` | `msg`, `topic` | Reading a feed you haven't subscribed to (`topic` = required subscription topic) |

**Recommended handling pattern for an algo bot:**

```python
import time
from growwapi import GrowwAPI
from growwapi.groww.exceptions import (
    GrowwAPIException,
    GrowwAPIAuthenticationException,
    GrowwAPIBadRequestException,
    GrowwAPIRateLimitException,
    GrowwAPITimeoutException,
)

def safe_place_order(groww: GrowwAPI, max_retries: int = 3, **order_kwargs):
    """Place an order with retry ONLY for transient errors.
    NEVER blind-retry order placement without an idempotency key —
    always pass a stable order_reference_id so retries can't double-order."""
    for attempt in range(max_retries):
        try:
            return groww.place_order(**order_kwargs)
        except GrowwAPIRateLimitException:
            time.sleep(2 ** attempt)          # exponential backoff, then retry
        except GrowwAPITimeoutException:
            # Timeout is AMBIGUOUS: the order may have gone through.
            # Check status by reference id before retrying.
            status = groww.get_order_status_by_reference(
                order_reference_id=order_kwargs["order_reference_id"],
                segment=order_kwargs["segment"],
            )
            if status.get("groww_order_id"):
                return status                  # it actually got placed
        except GrowwAPIBadRequestException as e:
            raise                              # bug in our payload — do not retry
        except GrowwAPIAuthenticationException:
            raise                              # re-auth needed — do not retry blindly
        except GrowwAPIException as e:
            print(f"API error [{e.code}]: {e.msg}")
            raise
    raise RuntimeError("Order placement failed after retries")
```

---

## 16. Rate Limits

Limits apply **per type** (group), not per individual API. Exhausting one API in a group rate-limits the whole group until the window resets.

| Type | Requests covered | Per second | Per minute |
|---|---|---|---|
| **Orders** | Create, Modify, Cancel Order | 10 | 250 |
| **Live Data** | Market Quote, LTP, OHLC | 10 | 300 |
| **Non Trading** | Order Status, Order list, Trade list, Positions, Holdings, Margin | 20 | 500 |

- **Live Feed:** up to **1000 subscriptions** at a time.
- On breach the SDK raises `GrowwAPIRateLimitException` — implement client-side throttling (e.g., a token bucket) rather than reacting to exceptions.

---

## 17. Rules & Gotchas for Claude Code

Non-obvious constraints Claude Code MUST respect when generating code against this SDK:

1. **Auth:** `GrowwAPI.get_access_token(api_key=..., secret=...)` (Key+Secret flow, needs daily approval) OR `GrowwAPI.get_access_token(api_key=TOTP_TOKEN, totp=pyotp.TOTP(secret).now())` (TOTP flow, no expiry — best for bots). Then `groww = GrowwAPI(access_token)`.
2. **Always use SDK constants** (`groww.EXCHANGE_NSE`, `groww.SEGMENT_CASH`, `groww.ORDER_TYPE_LIMIT`, `groww.PRODUCT_CNC`, `groww.TRANSACTION_TYPE_BUY`, `groww.VALIDITY_DAY`, `groww.CANDLE_INTERVAL_MIN_5`, `groww.SMART_ORDER_TYPE_GTT`, `groww.TRIGGER_DIRECTION_DOWN`, …), never raw strings.
3. **Symbol formats differ per API — do not mix them up:**
   - `place_order` / `get_quote` / positions → `trading_symbol` (e.g., `"RELIANCE"`, `"NIFTY25OCT24000CE"`)
   - `get_ltp` / `get_ohlc` → `exchange_trading_symbols` = `"NSE_RELIANCE"` style (underscore-joined; str or tuple, **max 50**)
   - `get_historical_candles` / backtesting → `groww_symbol` (e.g., `"NSE-RELIANCE"`, `"NSE-NIFTY-30Sep25-24650-CE"`)
   - `GrowwFeed` subscriptions → `exchange_token` from the instruments CSV
4. **Regular orders take numeric prices (float); Smart Orders (GTT/OCO) take price strings** like `"3985.00"`.
5. **`feed.consume()` blocks forever** — run it in a `threading.Thread(daemon=True)` if your bot needs to do anything else.
6. **`get_historical_candle_data` is deprecated** — always use `get_historical_candles` with `groww_symbol` + `candle_interval` constants.
7. **Respect per-request candle limits** (Section 12.4) — chunk long date ranges.
8. **Order reference IDs:** 8–20 alphanumeric chars, at most two hyphens. Use them as idempotency keys and for `get_order_status_by_reference` after timeouts.
9. **Smart orders don't support COMMODITY.** OCO exits existing positions only; CASH OCO supports `MIS` only; OCO `quantity` ≤ `abs(net_position_quantity)`.
10. **FNO quantities are in units, must respect `lot_size`** from the instruments CSV. Also check `freeze_quantity`, `buy_allowed`, `sell_allowed`, and `tick_size` before placing orders.
11. **Rate limits are grouped** (Section 16). Add client-side throttling; catch `GrowwAPIRateLimitException` with backoff as a safety net.
12. **Feed getter before subscribe raises `GrowwFeedNotSubscribedException`.**
13. **Response number types vary** (some prices documented as int, feed prices as strings like `avgFillPrice: "110"`) — parse defensively with `float(...)`.
14. **Secrets:** read `GROWW_API_KEY` / `GROWW_API_SECRET` / `GROWW_TOTP_SECRET` from environment variables; never commit them.
15. **Startup checklist for a bot:** `get_user_profile()` (verify segments/DDPI) → `get_available_margin_details()` (verify funds) → load instruments (`get_all_instruments()` or CSV) → then trade.

### Minimal end-to-end algo skeleton

```python
import os
import threading
import pyotp
from growwapi import GrowwAPI, GrowwFeed

# --- Auth (TOTP flow: best for unattended bots) ---
access_token = GrowwAPI.get_access_token(
    api_key=os.environ["GROWW_TOTP_TOKEN"],
    totp=pyotp.TOTP(os.environ["GROWW_TOTP_SECRET"]).now(),
)
groww = GrowwAPI(access_token)

# --- Startup checks ---
profile = groww.get_user_profile()
assert "FNO" in profile["active_segments"], "FNO not active on this account"
margin = groww.get_available_margin_details()
print("Clear cash:", margin["clear_cash"])

# --- Instrument lookup ---
inst = groww.get_instrument_by_groww_symbol("NSE-RELIANCE")

# --- Live feed in a background thread ---
feed = GrowwFeed(groww)
instruments = [{"exchange": inst["exchange"], "segment": inst["segment"],
                "exchange_token": str(inst["exchange_token"])}]

def on_tick(meta):
    data = feed.get_ltp()
    # strategy logic here ...

feed.subscribe_ltp(instruments, on_data_received=on_tick)
threading.Thread(target=feed.consume, daemon=True).start()

# --- Example order (guarded by margin check) ---
req = groww.get_order_margin_details(
    segment=groww.SEGMENT_CASH,
    orders=[{
        "trading_symbol": inst["trading_symbol"],
        "transaction_type": groww.TRANSACTION_TYPE_BUY,
        "quantity": 1,
        "order_type": groww.ORDER_TYPE_MARKET,
        "product": groww.PRODUCT_CNC,
        "exchange": groww.EXCHANGE_NSE,
    }],
)
if req["total_requirement"] <= margin["clear_cash"]:
    resp = groww.place_order(
        trading_symbol=inst["trading_symbol"],
        quantity=1,
        validity=groww.VALIDITY_DAY,
        exchange=groww.EXCHANGE_NSE,
        segment=groww.SEGMENT_CASH,
        product=groww.PRODUCT_CNC,
        order_type=groww.ORDER_TYPE_MARKET,
        transaction_type=groww.TRANSACTION_TYPE_BUY,
        order_reference_id="mybot-0001-entry1",
    )
    print(resp)
```

---

## 18. Official Documentation Links

| Section | URL |
|---|---|
| Introduction | https://groww.in/trade-api/docs/python-sdk |
| Instruments | https://groww.in/trade-api/docs/python-sdk/instruments |
| Orders | https://groww.in/trade-api/docs/python-sdk/orders |
| Smart Orders | https://groww.in/trade-api/docs/python-sdk/smart-orders |
| Portfolio | https://groww.in/trade-api/docs/python-sdk/portfolio |
| Margin | https://groww.in/trade-api/docs/python-sdk/margin |
| Live Data | https://groww.in/trade-api/docs/python-sdk/live-data |
| Historical Data | https://groww.in/trade-api/docs/python-sdk/historical-data |
| Backtesting | https://groww.in/trade-api/docs/python-sdk/backtesting |
| Feed | https://groww.in/trade-api/docs/python-sdk/feed |
| User | https://groww.in/trade-api/docs/python-sdk/user |
| Annexures | https://groww.in/trade-api/docs/python-sdk/annexures |
| Exceptions | https://groww.in/trade-api/docs/python-sdk/exceptions |
| Changelog | https://groww.in/trade-api/docs/python-sdk/changelog |
| API Keys page | https://groww.in/trade-api/api-keys |
| Subscription purchase | https://groww.in/user/profile/trading-apis |
| Instrument CSV | https://growwapi-assets.groww.in/instruments/instrument.csv |

---

*Compiled on 2026-07-20 from the official Groww Python SDK documentation. Verify against the Changelog for any updates before relying on exact behavior in production. Trading involves financial risk — always test with small quantities first.*

