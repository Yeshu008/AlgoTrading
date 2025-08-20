import time
import pandas as pd
from datetime import datetime, timedelta
from trading.config import ENTRY_TIME, EXIT_TIME, CHECK_INTERVAL, CLIENT_ID, ACCESS_TOKEN, logger, IS_PAPER_TRADING
from trading.ltp_store import get_ltp
from trading.util import retry_api_call,paper_place_order, rate_limited_api_call
from dhanhq import dhanhq  

dhan = dhanhq(CLIENT_ID, ACCESS_TOKEN)

def process_symbol_live(row):
    symbol = row["SCRIPT LIST"]
    sec_id = int(row["SECURITY_ID"])
    sl_pct = row["STOP_LOSS (%)"] / 100
    shares = int(row["NO. OF SHARES"])

    try:
        while datetime.now().time() < ENTRY_TIME:
            logger.info(f"[{symbol}] Awaiting entry time...")
            time.sleep(1)

        now = datetime.now()
        to_dt = now.replace(second=0, microsecond=0)
        from_dt = to_dt - timedelta(minutes=2)
        from_str = from_dt.strftime("%Y-%m-%d %H:%M:%S")
        to_str = to_dt.strftime("%Y-%m-%d %H:%M:%S")

        # today = datetime.now().strftime("%Y-%m-%d")
        # from_date=f"{today} 09:23:00",
        # to_date=f"{today} 09:24:00"
        res = rate_limited_api_call(
            dhan.intraday_minute_data,
            security_id=sec_id,
            exchange_segment="NSE_EQ",
            instrument_type="EQUITY",
            interval=1,
            from_date=from_str,
            to_date=to_str
        )
        
        print(f"Symbol: {symbol}, Data Returned: {res.get('data', None)}")
        data = res.get("data", [])

        if not isinstance(data, dict) or len(data) == 0:
            logger.error(f"No valid candle data received for {symbol}")
            return None

        candles = pd.DataFrame(data)
        if candles.empty or len(candles) < 2:
            logger.warning(f"[{symbol}] ❌ Not enough candle data.")
            return None

        candles["dt"] = pd.to_datetime(candles["timestamp"], unit='s', utc=True)\
            .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)

        prev, curr = candles.iloc[0], candles.iloc[1]
        entry_price = curr["close"]

        if curr["close"] > prev["close"]:
            signal = "LONG"
            direction = dhanhq.BUY
            exit_direction = dhanhq.SELL
            sl_price = entry_price * (1 - sl_pct)
        else:
            signal = "SHORT"
            direction = dhanhq.SELL
            exit_direction = dhanhq.BUY
            sl_price = entry_price * (1 + sl_pct)

        logger.info(f"[{symbol}] 📈 {signal} | Entry: {entry_price:.2f} | SL: {sl_price:.2f}")

        if IS_PAPER_TRADING:
            order= paper_place_order(
                symbol=symbol,
                direction=direction,
                quantity=shares,
                price=entry_price,
                reason="Entry"
            )
        else:
            try:
                order = dhan.place_order(
                    security_id=sec_id,
                    exchange_segment="NSE_EQ",
                    transaction_type=direction,
                    quantity=shares,
                    order_type=dhan.MARKET,
                    product_type=dhan.INTRA,
                    price=0
                )
            except Exception as e:
                logger.error(f"[{order}] Place Order failed: {e}")
                return
        
        logger.info(f"[{symbol}] ✅ Entry Order Placed: {order}")

        sl_hit = False
        exit_price = None
        exit_time = None
        ltp_retry_count = 0
        max_ltp_retries = 10

        while datetime.now().time() < EXIT_TIME:
            ltp = get_ltp(sec_id)
            if ltp == 0.0:
                ltp_retry_count += 1
                if ltp_retry_count >= max_ltp_retries:
                    logger.error(f"[{symbol}] ❌ LTP fetch failed too many times. Exiting trade.")
                    return None
                time.sleep(CHECK_INTERVAL)
                continue
            ltp_retry_count = 0 
            logger.info(f"[{symbol}] SL Check: LTP={ltp:.2f}, SL={sl_price:.2f}")
            if (signal == "LONG" and ltp <= sl_price) or (signal == "SHORT" and ltp >= sl_price):
                exit_price = ltp
                exit_time = datetime.now()
                sl_hit = True
                if IS_PAPER_TRADING:
                    exit_order = paper_place_order(
                        symbol=symbol,
                        direction=exit_direction,
                        quantity=shares,
                        price=exit_price,
                        reason="Exit - SL Hit" if sl_hit else "Exit - Time Exit"
                    )
                else:
                    exit_order = retry_api_call(
                    dhan.place_order,
                    security_id=sec_id,
                    exchange_segment="NSE_EQ",
                    transaction_type=exit_direction,
                    quantity=shares,
                    order_type=dhan.MARKET,
                    product_type=dhan.INTRA,
                    price=0
                )
                logger.warning(f"[{symbol}] ❌ SL HIT @ {ltp} | Exit Order Placed: {exit_order}")
                break

            time.sleep(CHECK_INTERVAL)

        if not sl_hit:
            exit_price = get_ltp(sec_id)
            exit_time = datetime.now()
            if IS_PAPER_TRADING:
                exit_order = paper_place_order(
                        symbol=symbol,
                        direction=exit_direction,
                        quantity=shares,
                        price=exit_price,
                        reason="Exit - SL Hit" if sl_hit else "Exit - Time Exit"
                )
            else:
                exit_order = retry_api_call(
                dhan.place_order,
                security_id=sec_id,
                exchange_segment="NSE_EQ",
                transaction_type=exit_direction,
                quantity=shares,
                order_type=dhan.MARKET,
                product_type=dhan.INTRA,
                price=0
            )
            logger.info(f"[{symbol}] ⏰ SL not hit. Exiting at {exit_price:.2f} | Exit Order Placed: {exit_order}")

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

    except Exception as e:
        logger.exception(f"[{symbol}] ❌ Error processing trade: {e}")
        return None


def safe_process_symbol(row, max_retries=5, retry_delay=2):
    for attempt in range(1, max_retries + 1):
        try:
            result = process_symbol_live(row)
            return result
        except Exception as e:
            logger.warning(f"Retry {attempt}/{max_retries} failed for {row['SECURITY_ID']}: {e}")
            if attempt == max_retries:
                logger.error(f"Max retries reached for {row['SECURITY_ID']}. Skipping.")
            else:
                time.sleep(retry_delay * attempt)