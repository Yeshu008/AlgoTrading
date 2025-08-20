import time
import threading
import pandas as pd
from datetime import datetime, time as dt_time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dhanhq import dhanhq, MarketFeed

# ——— CONFIG ———
CLIENT_ID = "your_client_id"
ACCESS_TOKEN = "your_access_token"
ENTRY_TIME = dt_time(9, 24, 59)
EXIT_TIME = dt_time(15, 24, 59)
CHECK_INTERVAL = 1  # seconds between each LTP check

dhan = dhanhq(CLIENT_ID, ACCESS_TOKEN)

# LTP Store and Lock
ltp_store = {}
ltp_lock = threading.Lock()


# ——— MarketFeed LTP Callback ———
def on_tick(tick):
    try:
        sec_id = int(tick['security_id'])
        ltp = tick['last_traded_price']
        with ltp_lock:
            ltp_store[sec_id] = ltp
    except Exception as e:
        print(f"[Tick Error] {e}")


def get_ltp_from_store(sec_id):
    with ltp_lock:
        return ltp_store.get(sec_id, 0.0)


# ——— Start WebSocket Feed ———
def start_marketfeed(security_ids):
    feed = MarketFeed(
        client_id=CLIENT_ID,
        access_token=ACCESS_TOKEN,
        instruments=[{
            "security_id": sec_id,
            "exchange_segment": "NSE_EQ"
        } for sec_id in security_ids],
        on_message=on_tick
    )
    feed.connect()
    print("✅ MarketFeed connected.")
    return feed


# ——— Trade Logic Per Symbol ———
def process_symbol_live(row):
    symbol = row["SCRIPT LIST"]
    sec_id = int(row["SECURITY_ID"])
    sl_pct = row["STOP_LOSS (%)"] / 100
    shares = int(row["NO. OF SHARES"])

    print(f"[{symbol}] ⏳ Waiting for entry time...")

    while datetime.now().time() < ENTRY_TIME:
        time.sleep(1)

    # Signal candle: 09:23 and 09:24
    today = datetime.now().strftime("%Y-%m-%d")
    res = dhan.intraday_minute_data(
        security_id=sec_id,
        exchange_segment="NSE_EQ",
        instrument_type="EQUITY",
        interval="1",
        from_date=f"{today} 09:23:00",
        to_date=f"{today} 09:24:00"
    )

    candles = pd.DataFrame(res.get("data", []))
    if candles.empty or len(candles) < 2:
        print(f"[{symbol}] ❌ Not enough candle data.")
        return None

    candles["dt"] = pd.to_datetime(candles["timestamp"], unit='s', utc=True)\
        .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)

    prev, curr = candles.iloc[0], candles.iloc[1]
    entry_price = curr["close"]

    if curr["close"] > prev["close"]:
        signal = "LONG"
        direction = dhanhq.BUY
        sl_price = entry_price * (1 - sl_pct)
    else:
        signal = "SHORT"
        direction = dhanhq.SELL
        sl_price = entry_price * (1 + sl_pct)

    print(f"[{symbol}] 📈 {signal} | Entry: {entry_price:.2f} | SL: {sl_price:.2f}")

    order = dhan.place_order(
        security_id=sec_id,
        exchange_segment="NSE_EQ",
        transaction_type=direction,
        quantity=shares,
        order_type="MARKET",
        product_type="INTRADAY"
    )
    print(f"[{symbol}] ✅ Entry Order Placed")

    # Monitor SL
    sl_hit = False
    exit_price = None
    exit_time = None

    while datetime.now().time() < EXIT_TIME:
        ltp = get_ltp_from_store(sec_id)
        if ltp == 0.0:
            time.sleep(CHECK_INTERVAL)
            continue

        if (signal == "LONG" and ltp <= sl_price) or (signal == "SHORT" and ltp >= sl_price):
            exit_price = sl_price
            exit_time = datetime.now()
            sl_hit = True
            print(f"[{symbol}] ❌ SL HIT @ {ltp}")
            break

        time.sleep(CHECK_INTERVAL)

    # Exit at 15:24:59 if SL not hit
    if not sl_hit:
        exit_price = get_ltp_from_store(sec_id)
        exit_time = datetime.now()
        print(f"[{symbol}] ⏰ SL not hit. Exiting at {exit_price:.2f}")

    points = (exit_price - entry_price) if signal == "LONG" else (entry_price - exit_price)
    pnl = round(points * shares, 2)

    return {
        "Symbol": symbol,
        "Signal": signal,
        "Entry Price": round(entry_price, 2),
        "Stop Loss": round(sl_price, 2),
        "Exit Price": round(exit_price, 2),
        "Exit Time": exit_time.strftime("%Y-%m-%d %H:%M:%S"),
        "P&L": pnl,
        "SL Hit": sl_hit
    }


# ——— Main Function ———
def main():
    df_input = pd.read_excel("input_data_file.xlsx")
    security_ids = df_input["SECURITY_ID"].astype(int).tolist()

    marketfeed = start_marketfeed(security_ids)
    time.sleep(2)  # Wait for WS to stabilize

    results = []
    with ThreadPoolExecutor(max_workers=len(df_input)) as executor:
        futures = [executor.submit(process_symbol_live, row) for _, row in df_input.iterrows()]
        for future in as_completed(futures):
            res = future.result()
            if res:
                results.append(res)

    pd.DataFrame(results).to_excel("live_trade_report_marketfeed.xlsx", index=False)
    print("✅ Live trading complete. Report saved to live_trade_report_marketfeed.xlsx")

    # Optional: clean disconnect after all trades
    marketfeed.disconnect()
    print("🔌 MarketFeed disconnected.")


if __name__ == "__main__":
    main()
