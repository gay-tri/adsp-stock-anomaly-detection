import yfinance as yf
import pandas as pd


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

    if data.empty:
        return None

    data.reset_index(inplace=True)
    if "Datetime" in data.columns and "Date" not in data.columns:
        data.rename(columns={"Datetime": "Date"}, inplace=True)

    return data