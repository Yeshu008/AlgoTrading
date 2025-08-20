from dhanhq import dhanhq
import pandas as pd

client_id = "1106700129"
access_token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzU3OTM5MzIzLCJ0b2tlbkNvbnN1bWVyVHlwZSI6IlNFTEYiLCJ3ZWJob29rVXJsIjoiIiwiZGhhbkNsaWVudElkIjoiMTEwNjcwMDEyOSJ9.cuBe4vvU-uRg8yrVc0Ckmgf-UsX-Qv0cNQRH2Y_QGO0svK0Zi-ny1LN7vdV-LI7qSOcwFghg_z9-8SzlVMZ9tQ"

dhan = dhanhq(client_id, access_token)

stocks = {
    "RELIANCE": 2885,
    "TITAN": 3506,
    "ICICIBANK": 4963
}

from_date = "2025-08-13 15:26:00"
to_date = "2025-08-14 15:30:00"


for symbol, security_id in stocks.items():
    try:
        print(f"Fetching intraday data for {symbol}...")
        response = dhan.intraday_minute_data(
            security_id=security_id,
            exchange_segment="NSE_EQ",
            instrument_type="EQUITY",
            from_date=from_date,
            to_date=to_date
        )

        data_list = response.get('data')
        if not data_list:
            print(f"No data found for {symbol}")
            continue

        df = pd.DataFrame(data_list)

        if 'timestamp' in df.columns:
            df['datetime'] = pd.to_datetime(df['timestamp'], unit='s', utc=True)
            df['datetime'] = df['datetime'].dt.tz_convert('Asia/Kolkata').dt.tz_localize(None)
        else:
            print("Timestamp column not found in data")

        df['symbol'] = symbol

        df = df[['datetime', 'symbol', 'open', 'high', 'low', 'close', 'volume']]

        df.to_csv(f"{symbol}_intraday.csv", index=False)
        print(f"{symbol} data saved to {symbol}_intraday.csv ✅")

    except Exception as e:
        print(f"Error fetching data for {symbol}: {e}")