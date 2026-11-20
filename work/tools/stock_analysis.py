"""AAPL hisse analizi icin yfinance tabanli arac."""
import yfinance as yf


def get_stock_data(ticker: str = "AAPL", period: str = "1mo"):
    t = yf.Ticker(ticker)
    return t.history(period=period)


def get_summary(ticker: str = "AAPL") -> dict:
    t = yf.Ticker(ticker)
    info = t.info
    return {
        "symbol": info.get("symbol"),
        "price": info.get("currentPrice"),
        "marketCap": info.get("marketCap"),
        "peRatio": info.get("trailingPE"),
        "52wHigh": info.get("fiftyTwoWeekHigh"),
        "52wLow": info.get("fiftyTwoWeekLow"),
    }


if __name__ == "__main__":
    print(get_summary("AAPL"))
