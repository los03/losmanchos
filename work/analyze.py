import sys, json, math
try:
    import yfinance as yf
    import pandas as pd
except Exception as e:
    print("IMPORT_ERROR:", e); sys.exit(2)

tickers = ["AAPL","MSFT","NVDA","AMZN","GOOGL"]  # son 5 yilda en populer 5
end = pd.Timestamp.today().normalize()
start = end - pd.DateOffset(years=5)

results = {}
for t in tickers:
    try:
        df = yf.download(t, start=start, end=end, progress=False, auto_adjust=True)
        if df is None or df.empty:
            results[t] = {"error":"no_data"}; continue
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        close = df["Close"].dropna()
        vol = df["Volume"].dropna()
        if len(close) < 30:
            results[t] = {"error":"insufficient_data"}; continue
        ret = close.pct_change().dropna()
        total_ret = float(close.iloc[-1]/close.iloc[0] - 1)
        ann_ret = float((1+total_ret)**(252/len(close)) - 1)
        ann_vol = float(ret.std()*math.sqrt(252))
        sharpe = float(ann_ret/ann_vol) if ann_vol>0 else None
        max_dd = float((close/close.cummax()-1).min())
        results[t] = {
            "start": str(close.index[0].date()),
            "end": str(close.index[-1].date()),
            "n_days": int(len(close)),
            "last_price": round(float(close.iloc[-1]),2),
            "total_return_pct": round(total_ret*100,2),
            "annualized_return_pct": round(ann_ret*100,2),
            "annualized_vol_pct": round(ann_vol*100,2),
            "sharpe": round(sharpe,3) if sharpe is not None else None,
            "max_drawdown_pct": round(max_dd*100,2),
            "avg_daily_volume": int(vol.mean()),
            "trend_50_200": "bullish" if close.tail(200).mean() > close.tail(50).mean() else "bearish"
        }
    except Exception as e:
        results[t] = {"error": str(e)}

with open("analysis_results.json","w") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print(json.dumps(results, indent=2, ensure_ascii=False))
