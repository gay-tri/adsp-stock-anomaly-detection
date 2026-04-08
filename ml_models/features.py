import pandas as pd
import numpy as np

def create_features(data):

    df = data.copy()

    df["return"] = df["Close"].pct_change()
    df["abs_return"] = np.abs(df["return"])
    df["rolling_mean"] = df["Close"].rolling(10).mean()
    df["rolling_std"] = df["Close"].rolling(10).std()
    df["volume_change"] = df["Volume"].pct_change()
    df["high_low"] = (df["High"] - df["Low"]) / df["Close"]
    df["momentum"] = df["Close"] - df["Close"].shift(5)
    df["volatility"] = df["rolling_std"] / df["rolling_mean"]

    # Select the 6 specific features required by the LSTM Autoencoder
    feature_cols = [
        "return",
        "rolling_mean",
        "rolling_std",
        "volume_change",
        "momentum",
        "volatility"
    ]
    
    # Drop rows with NaN (due to rolling windows and shifts)
    df.dropna(subset=feature_cols, inplace=True)
    
    features = df[feature_cols].copy()

    return df, features