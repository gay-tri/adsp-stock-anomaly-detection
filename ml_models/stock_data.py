import yfinance as yf
import pandas as pd


<<<<<<< HEAD
def fetch_stock_data(symbol):

    stock = yf.Ticker(symbol)
    
    # EXACT logic from Colab
    data = stock.history(period="7d", interval="5m")
    
    if data.empty:
        data = stock.history(period="1mo", interval="1h")
        
    if data.empty:
        data = stock.history(period="6mo", interval="1d")
=======
def _period_for_interval(interval: str) -> str:
    mapping = {
        "5m": "7d",
        "15m": "60d",
        "1h": "730d",
        "1d": "5y",
        "1wk": "10y",
    }
    return mapping.get(interval, "5y")


def fetch_stock_data(symbol, interval="1d"):

    stock = yf.Ticker(symbol)

    period = _period_for_interval(interval)
    data = stock.history(period=period, interval=interval)

    # Fallback to daily if provider has sparse intraday data.
    if data.empty and interval != "1d":
        data = stock.history(period="5y", interval="1d")
>>>>>>> c78be9e (Improved ml model behaviour, changed dashboard UX, and fixed watchlist/admin behaviors)

    if data.empty:
        return None

    data.reset_index(inplace=True)
<<<<<<< HEAD
    
    # Yfinance 5m logic returns 'Datetime' instead of 'Date', ensure we rename for consistency
    if 'Datetime' in data.columns:
        data.rename(columns={'Datetime': 'Date'}, inplace=True)
=======
>>>>>>> c78be9e (Improved ml model behaviour, changed dashboard UX, and fixed watchlist/admin behaviors)

    return data