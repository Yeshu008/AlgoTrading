import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed

def process_symbol(row, historical_data):
    symbol = row['SCRIPT LIST']
    stop_loss_pct = row['STOP_LOSS (%)'] / 100
    shares = row['NO. OF SHARES']
    df = historical_data[symbol]

    candle_13_1 = df[df['datetime'].dt.time == pd.to_datetime("15:29:00").time()]
    candle_13_2 = df[df['datetime'].dt.time == pd.to_datetime("09:15:00").time()]

    if candle_13_1.empty or candle_13_2.empty:
        print(f"Data missing 09:23 or 09:24 candle for {symbol}, skipping...")
        return None

    close_923 = candle_13_1.iloc[0]['close']
    close_924 = candle_13_2.iloc[0]['close']

    if close_924 > close_923:
        signal = "LONG"
    elif close_924 < close_923:
        signal = "SHORT"
    else:
        print(f"No trade signal for {symbol}")
        return None

    entry_price = close_924

    if signal == "LONG":
        stop_loss_price = entry_price * (1 - stop_loss_pct)
    else:
        stop_loss_price = entry_price * (1 + stop_loss_pct)

    monitor_candles = df[(df['datetime'].dt.time >= pd.to_datetime("09:15:00").time()) & 
                         (df['datetime'].dt.time <= pd.to_datetime("15:24:00").time())].copy()

    exit_price = None
    exit_time = None
    stop_loss_hit = False

    for _, candle in monitor_candles.iterrows():
        low = candle['low']
        high = candle['high']
        current_time = candle['datetime']

        if signal == "LONG" and low <= stop_loss_price:
            exit_price = stop_loss_price
            exit_time = current_time
            stop_loss_hit = True
            break
        elif signal == "SHORT" and high >= stop_loss_price:
            exit_price = stop_loss_price
            exit_time = current_time
            stop_loss_hit = True
            break

    if not stop_loss_hit:
        last_candle = monitor_candles.iloc[-1]
        exit_price = last_candle['close']
        exit_time = last_candle['datetime']

    points = (exit_price - entry_price) if signal == "LONG" else (entry_price - exit_price)
    pnl = points * shares

    return {
        "Symbol": symbol,
        "Signal": signal,
        "Entry Price": entry_price,
        "Stop Loss": stop_loss_price,
        "Exit Price": exit_price,
        "Exit Time": exit_time,
        "Points": points,
        "Shares": shares,
        "P&L": pnl,
        "SL Hit": stop_loss_hit
    }


def main():
    input_df = pd.read_excel("input_data_file.xlsx")

    symbols = input_df['SCRIPT LIST'].tolist()
    historical_data = {}
    for sym in symbols:
        df = pd.read_csv(f"{sym}_intraday.csv")
        df['datetime'] = pd.to_datetime(df['datetime'])
        historical_data[sym] = df

    results = []

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(process_symbol, row, historical_data) for _, row in input_df.iterrows()]
        for future in as_completed(futures):
            res = future.result()
            if res:
                results.append(res)

    results_df = pd.DataFrame(results)
    results_df.to_excel("backtest_results_parallel.xlsx", index=False)
    print("Parallel backtest complete. Results saved to backtest_results_parallel.xlsx")


if __name__ == "__main__":
    main()
