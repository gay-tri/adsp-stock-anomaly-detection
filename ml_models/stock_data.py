import yfinance as yf
import pandas as pd


def fetch_stock_data(symbol):

    stock = yf.Ticker(symbol)
    
    # EXACT logic from Colab
    data = stock.history(period="7d", interval="5m")
    
    if data.empty:
        data = stock.history(period="1mo", interval="1h")
        
    if data.empty:
        data = stock.history(period="6mo", interval="1d")

    if data.empty:
        return None

    data.reset_index(inplace=True)
    
    # Yfinance 5m logic returns 'Datetime' instead of 'Date', ensure we rename for consistency
    if 'Datetime' in data.columns:
        data.rename(columns={'Datetime': 'Date'}, inplace=True)

    return data