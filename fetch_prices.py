import os
import yfinance as yf
from supabase import create_client

url = os.environ["SUPABASE_URL"].strip().split("/rest")[0].rstrip("/")
key = os.environ["SUPABASE_SERVICE_KEY"].strip()
sb = create_client(url, key)

instruments = (sb.table("instruments").select("id,symbol")
               .in_("type", ["commodity", "forex"])
               .execute().data)

rows, failed = [], []
for inst in instruments:
    symbol = inst["symbol"]
    try:
        ticker = yf.Ticker(symbol)
        close = ticker.history(period="5d", interval="15m")["Close"].dropna()
        if close.empty:
            raise ValueError("no data")
        price = float(close.iloc[-1])
        if ticker.fast_info["currency"] == "USX":  # US cents
            price /= 100
        rows.append({
            "instrument_id": inst["id"],
            "price": price,
            "fetched_at": close.index[-1].isoformat(),
        })
        print(symbol, price)
    except Exception as e:
        print("Failed:", symbol, e)
        failed.append(symbol)

if rows:
    sb.table("prices").upsert(
        rows, on_conflict="instrument_id,fetched_at",
        ignore_duplicates=True).execute()
    print(f"Processed {len(rows)} prices")

if failed or not rows:
    raise SystemExit(f"Fetch incomplete. Failed: {failed}")
