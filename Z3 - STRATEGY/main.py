import time
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from trading.websocket_handler import start_websocket_v2
from trading.websocket_dhan import start_dhan_market_feed
from trading.trade_logic import process_symbol_live,safe_process_symbol
from trading.config import logger

def main():
    try:
        df_input = pd.read_excel("input_data_file.xlsx")
        security_ids = df_input["SECURITY_ID"].astype(int).tolist()

        logger.info("🚀 Starting trading bot...")
        #start_websocket_v2(security_ids)
        start_dhan_market_feed(security_ids)
        time.sleep(2)

        results = []
        with ThreadPoolExecutor(max_workers=len(df_input)) as executor:
            futures = [executor.submit(safe_process_symbol, row) for _, row in df_input.iterrows()]
            for future in as_completed(futures):
                res = future.result()
                if res:
                    results.append(res)

        pd.DataFrame(results).to_excel("live_trade_report_ws_v2.xlsx", index=False)
        logger.info("✅ Live trading completed. Report saved.")

    except Exception as e:
        logger.exception("🚨 Error in main()")

if __name__ == "__main__":
    main()
