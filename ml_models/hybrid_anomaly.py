import os
import time
from typing import Dict, Tuple

import joblib
import numpy as np
import pandas as pd
import yfinance as yf
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler
from tensorflow.keras.callbacks import EarlyStopping
from tensorflow.keras.layers import Dense, Dropout, Input, LSTM, RepeatVector, TimeDistributed
from tensorflow.keras.models import Model, load_model


FEATURE_COLUMNS = [
    "return",
    "rolling_mean",
    "rolling_std",
    "volume_change",
    "high_low",
    "momentum",
    "volatility",
]


def _period_for_interval(interval: str) -> str:
    mapping = {
        "5m": "7d",
        "15m": "60d",
        "1h": "730d",
        "1d": "5y",
        "1wk": "10y",
    }
    return mapping.get(interval, "5y")


def fetch_multi_interval_data(symbol: str, interval: str = "1d") -> pd.DataFrame:
    symbol = symbol.upper().strip()
    if not symbol:
        raise ValueError("Stock symbol is required.")

    interval = (interval or "1d").strip()
    data = yf.download(symbol, period=_period_for_interval(interval), interval=interval, progress=False)
    if data.empty and interval != "1d":
        data = yf.download(symbol, period="5y", interval="1d", progress=False)
    if data.empty:
        raise ValueError(f"No market data found for symbol '{symbol}'.")

    data = data.reset_index()
    return data


def build_features(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    feature_df = df.copy()

    feature_df["return"] = feature_df["Close"].pct_change()
    feature_df["rolling_mean"] = feature_df["Close"].rolling(10).mean()
    feature_df["rolling_std"] = feature_df["Close"].rolling(10).std()
    feature_df["volume_change"] = feature_df["Volume"].pct_change()
    feature_df["high_low"] = (feature_df["High"] - feature_df["Low"]) / feature_df["Close"]
    feature_df["momentum"] = feature_df["Close"] - feature_df["Close"].shift(5)
    feature_df["volatility"] = feature_df["rolling_std"] / feature_df["rolling_mean"]

    features = feature_df[FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan).dropna()
    feature_df = feature_df.loc[features.index].copy()

    return feature_df, features


def _create_sequences(data: np.ndarray, seq_length: int) -> np.ndarray:
    sequences = []
    for i in range(len(data) - seq_length):
        sequences.append(data[i : i + seq_length])
    return np.array(sequences)


def _build_autoencoder(timesteps: int, n_features: int) -> Model:
    inputs = Input(shape=(timesteps, n_features))
    encoded = LSTM(64)(inputs)
    encoded = Dropout(0.2)(encoded)
    decoded = RepeatVector(timesteps)(encoded)
    decoded = LSTM(64, return_sequences=True)(decoded)
    decoded = TimeDistributed(Dense(n_features))(decoded)
    autoencoder = Model(inputs, decoded)
    autoencoder.compile(optimizer="adam", loss="mse")
    return autoencoder


def train_hybrid_model(
    symbol: str,
    interval: str = "1d",
    seq_length: int = 20,
    contamination: float = 0.01,
    epochs: int = 10,
    batch_size: int = 32,
) -> Tuple[pd.DataFrame, Dict]:
    raw_df = fetch_multi_interval_data(symbol, interval=interval)
    df, features = build_features(raw_df)

    scaler = RobustScaler()
    scaled_features = scaler.fit_transform(features)

    iso_model = IsolationForest(
        n_estimators=200,
        contamination=contamination,
        random_state=42,
    )
    iso_preds = iso_model.fit_predict(scaled_features)
    iso_preds = np.where(iso_preds == -1, 1, 0)

    X = _create_sequences(scaled_features, seq_length)
    if len(X) == 0:
        df["iso_anomaly"] = iso_preds
        df["lstm_anomaly"] = np.zeros(len(df), dtype=int)
        df["final_anomaly"] = iso_preds
        model_bundle = {
            "iso_model": iso_model,
            "scaler": scaler,
            "seq_length": seq_length,
            "threshold": None,
            "model_features": FEATURE_COLUMNS,
        }
        return df, model_bundle

    autoencoder = _build_autoencoder(X.shape[1], X.shape[2])
    early_stop = EarlyStopping(monitor="loss", patience=3, restore_best_weights=True)
    autoencoder.fit(
        X,
        X,
        epochs=epochs,
        batch_size=batch_size,
        callbacks=[early_stop],
        verbose=0,
    )

    reconstructions = autoencoder.predict(X, verbose=0)
    mse = np.mean(np.power(X - reconstructions, 2), axis=(1, 2))
    threshold = float(np.percentile(mse, 99))
    lstm_preds = (mse > threshold).astype(int)
    lstm_preds = np.concatenate([np.zeros(seq_length, dtype=int), lstm_preds])

    score = (iso_preds * 0.4) + (lstm_preds * 0.6)
    final_anomaly = (score >= 0.6).astype(int)

    df["iso_anomaly"] = iso_preds
    df["lstm_anomaly"] = lstm_preds
    df["final_anomaly"] = final_anomaly

    model_bundle = {
        "iso_model": iso_model,
        "lstm_model": autoencoder,
        "scaler": scaler,
        "seq_length": seq_length,
        "threshold": threshold,
        "model_features": FEATURE_COLUMNS,
    }
    return df, model_bundle


def save_model_bundle(model_bundle: Dict, output_dir: str = "ml_models/artifacts") -> Dict[str, str]:
    os.makedirs(output_dir, exist_ok=True)

    model_path = os.path.join(output_dir, "adsp_lstm_autoencoder.keras")
    meta_path = os.path.join(output_dir, "adsp_bundle.joblib")

    bundle_copy = dict(model_bundle)
    lstm_model = bundle_copy.pop("lstm_model", None)
    if lstm_model is not None:
        lstm_model.save(model_path)

    joblib.dump(bundle_copy, meta_path)
    return {"meta_path": meta_path, "lstm_model_path": model_path if lstm_model is not None else ""}


def load_model_bundle(meta_path: str, lstm_model_path: str = "") -> Dict:
    model_bundle = joblib.load(meta_path)
    if lstm_model_path and os.path.exists(lstm_model_path):
        model_bundle["lstm_model"] = load_model(lstm_model_path)
    return model_bundle


def _artifact_paths(symbol: str, interval: str = "1d", output_dir: str = "ml_models/artifacts") -> Dict[str, str]:
    safe_symbol = symbol.upper().replace(".", "_").replace("-", "_")
    safe_interval = (interval or "1d").replace("/", "_")
    return {
        "meta_path": os.path.join(output_dir, f"{safe_symbol}_{safe_interval}_bundle.joblib"),
        "lstm_model_path": os.path.join(output_dir, f"{safe_symbol}_{safe_interval}_lstm_autoencoder.keras"),
    }


def train_and_save_symbol_model(
    symbol: str,
    interval: str = "1d",
    output_dir: str = "ml_models/artifacts",
    seq_length: int = 20,
    contamination: float = 0.01,
    epochs: int = 10,
    batch_size: int = 32,
) -> Dict[str, str]:
    _df, bundle = train_hybrid_model(
        symbol=symbol,
        interval=interval,
        seq_length=seq_length,
        contamination=contamination,
        epochs=epochs,
        batch_size=batch_size,
    )

    paths = _artifact_paths(symbol, interval=interval, output_dir=output_dir)
    os.makedirs(output_dir, exist_ok=True)

    lstm_model = bundle.pop("lstm_model", None)
    if lstm_model is not None:
        lstm_model.save(paths["lstm_model_path"])

    joblib.dump(bundle, paths["meta_path"])
    return paths


def predict_with_saved_model(
    symbol: str,
    interval: str = "1d",
    output_dir: str = "ml_models/artifacts",
) -> pd.DataFrame:
    paths = _artifact_paths(symbol, interval=interval, output_dir=output_dir)
    if not os.path.exists(paths["meta_path"]):
        raise FileNotFoundError(f"Missing model bundle for {symbol}")

    bundle = load_model_bundle(paths["meta_path"], paths["lstm_model_path"])
    raw_df = fetch_multi_interval_data(symbol, interval=interval)
    df, features = build_features(raw_df)
    if df.empty or features.empty:
        raise ValueError("No features available for prediction.")

    scaler = bundle["scaler"]
    iso_model = bundle["iso_model"]
    seq_length = int(bundle.get("seq_length", 20))
    threshold = bundle.get("threshold", None)

    scaled_features = scaler.transform(features)
    iso_preds = iso_model.predict(scaled_features)
    iso_preds = np.where(iso_preds == -1, 1, 0)

    lstm_preds = np.zeros(len(df), dtype=int)
    lstm_model = bundle.get("lstm_model")
    if lstm_model is not None and threshold is not None:
        X = _create_sequences(scaled_features, seq_length)
        if len(X) > 0:
            reconstructions = lstm_model.predict(X, verbose=0)
            mse = np.mean(np.power(X - reconstructions, 2), axis=(1, 2))
            seq_preds = (mse > float(threshold)).astype(int)
            lstm_preds = np.concatenate([np.zeros(seq_length, dtype=int), seq_preds])

    score = (iso_preds * 0.4) + (lstm_preds * 0.6)
    final_anomaly = (score >= 0.6).astype(int)

    df["iso_anomaly"] = iso_preds
    df["lstm_anomaly"] = lstm_preds
    df["final_anomaly"] = final_anomaly
    return df


def should_retrain_symbol_model(
    symbol: str,
    interval: str = "1d",
    output_dir: str = "ml_models/artifacts",
    max_age_hours: int = 24,
) -> bool:
    paths = _artifact_paths(symbol, interval=interval, output_dir=output_dir)
    if not os.path.exists(paths["meta_path"]):
        return True

    max_age_seconds = max_age_hours * 3600
    age_seconds = time.time() - os.path.getmtime(paths["meta_path"])
    return age_seconds > max_age_seconds
