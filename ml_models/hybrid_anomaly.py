from typing import Dict, Tuple

import numpy as np
import pandas as pd
import yfinance as yf
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.layers import Dense, Input, LSTM, RepeatVector, TimeDistributed
from tensorflow.keras.models import Model


def _period_for_interval(interval: str) -> str:
    mapping = {
        "5m": "7d",
        "15m": "60d",
        "1h": "730d",
        "1d": "5y",
        "1wk": "10y",
    }
    return mapping.get(interval, "5y")


def fetch_stock(symbol: str = "AAPL", interval: str = "1d") -> pd.DataFrame:
    data = yf.download(
        symbol,
        period=_period_for_interval(interval),
        interval=interval,
        progress=False,
    )
    if data.empty and interval != "1d":
        data = yf.download(symbol, period="5y", interval="1d", progress=False)
    if data.empty:
        raise ValueError(f"No market data found for symbol '{symbol}'.")

    if isinstance(data.columns, pd.MultiIndex):
        data.columns = [col[0] if isinstance(col, tuple) else col for col in data.columns]

    data = data.reset_index()
    date_col = "Datetime" if "Datetime" in data.columns else "Date"
    data = data[[date_col, "Close"]].copy()
    if date_col != "Date":
        data.rename(columns={date_col: "Date"}, inplace=True)
    data.dropna(inplace=True)
    return data


def create_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["returns"] = df["Close"].pct_change()
    df["return"] = df["returns"]  # compatibility with app.py reason text
    df["rolling_mean"] = df["Close"].rolling(window=10).mean()
    df["rolling_std"] = df["Close"].rolling(window=10).std()
    df.dropna(inplace=True)
    return df


def isolation_forest_detection(df: pd.DataFrame, contamination: float = 0.05) -> Tuple[pd.DataFrame, IsolationForest]:
    model = IsolationForest(contamination=contamination, random_state=42)
    df = df.copy()
    df["iforest"] = model.fit_predict(df[["Close", "returns", "rolling_mean", "rolling_std"]])
    df["iso_anomaly"] = (df["iforest"] == -1).astype(int)
    return df, model


def lstm_autoencoder(
    df: pd.DataFrame,
    sequence_length: int = 20,
    epochs: int = 10,
    batch_size: int = 32,
) -> Tuple[pd.DataFrame, Dict]:
    df = df.copy()
    scaler = MinMaxScaler()
    scaled = scaler.fit_transform(df[["Close"]])

    X = []
    for i in range(len(scaled) - sequence_length):
        X.append(scaled[i : i + sequence_length])

    X = np.array(X)
    if len(X) == 0:
        df["lstm"] = 0
        df["lstm_anomaly"] = 0
        return df, {"scaler": scaler, "sequence_length": sequence_length, "threshold": None, "lstm_model": None}

    input_dim = X.shape[2]

    inputs = Input(shape=(sequence_length, input_dim))
    encoded = LSTM(64, activation="relu")(inputs)
    decoded = RepeatVector(sequence_length)(encoded)
    decoded = LSTM(64, activation="relu", return_sequences=True)(decoded)
    decoded = TimeDistributed(Dense(input_dim))(decoded)

    autoencoder = Model(inputs, decoded)
    autoencoder.compile(optimizer="adam", loss="mse")
    autoencoder.fit(X, X, epochs=epochs, batch_size=batch_size, verbose=0)

    reconstruction = autoencoder.predict(X, verbose=0)
    loss = np.mean(np.abs(reconstruction - X), axis=(1, 2))
    threshold = float(np.percentile(loss, 95))

    lstm_flags = [1 if l > threshold else 0 for l in loss]
    lstm_flags = [0] * sequence_length + lstm_flags
    lstm_flags = lstm_flags[: len(df)]

    df["lstm"] = lstm_flags
    df["lstm_anomaly"] = df["lstm"].astype(int)

    bundle = {
        "scaler": scaler,
        "sequence_length": sequence_length,
        "threshold": threshold,
        "lstm_model": autoencoder,
    }
    return df, bundle


def hybrid_detection(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["anomaly"] = ((df["iforest"] == -1) | (df["lstm"] == 1)).astype(int)
    df["final_anomaly"] = df["anomaly"].astype(int)
    return df


def train_hybrid_model(
    symbol: str,
    interval: str = "1d",
    seq_length: int = 20,
    contamination: float = 0.05,
    epochs: int = 10,
    batch_size: int = 32,
) -> Tuple[pd.DataFrame, Dict]:
    df = fetch_stock(symbol=symbol, interval=interval)
    df = create_features(df)
    df, iso_model = isolation_forest_detection(df, contamination=contamination)
    df, lstm_bundle = lstm_autoencoder(
        df,
        sequence_length=seq_length,
        epochs=epochs,
        batch_size=batch_size,
    )
    df = hybrid_detection(df)

    model_bundle = {
        "iso_model": iso_model,
        "lstm_model": lstm_bundle["lstm_model"],
        "scaler": lstm_bundle["scaler"],
        "seq_length": lstm_bundle["sequence_length"],
        "threshold": lstm_bundle["threshold"],
        "model_features": ["Close", "returns", "rolling_mean", "rolling_std"],
    }
    return df, model_bundle
