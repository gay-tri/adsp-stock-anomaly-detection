import pandas as pd
import numpy as np
from sklearn.preprocessing import RobustScaler
from sklearn.ensemble import IsolationForest
from ml_models.stock_data import fetch_stock_data
from tensorflow.keras.models import Model
from tensorflow.keras.layers import Input, LSTM, RepeatVector, TimeDistributed, Dense, Dropout
from tensorflow.keras.callbacks import EarlyStopping
from ml_models.stock_data import fetch_stock_data

# Removed .pkl loading since the loaded object is a disconnected dictionary


def feature_engineering(df):
    df["return"] = df["Close"].pct_change()
    df["abs_return"] = np.abs(df["return"])
    df["rolling_mean"] = df["Close"].rolling(10).mean()
    df["rolling_std"] = df["Close"].rolling(10).std()
    df["volume_change"] = df["Volume"].pct_change()
    df["high_low"] = (df["High"] - df["Low"]) / df["Close"]
    df["momentum"] = df["Close"] - df["Close"].shift(5)
    df["volatility"] = df["rolling_std"] / df["rolling_mean"]

    feature_cols = [
        "return",
        "rolling_mean",
        "rolling_std",
        "volume_change",
        "high_low",
        "momentum",
        "volatility"
    ]
    
    features = df[feature_cols].copy()
    features = features.replace([np.inf, -np.inf], np.nan)
    features.dropna(inplace=True)
    
    df = df.loc[features.index]
    return df.copy(), features


def create_sequences(data, seq_length=20):
    sequences = []
    for i in range(len(data) - seq_length):
        sequences.append(data[i:i+seq_length])
    return np.array(sequences)


def get_anomaly_reasons(row, df):
    reasons = []
    vol_mean = df["volatility"].mean()
    mom_std = df["momentum"].std()
    hl_mean = df["high_low"].mean()

    ret = row["return"]
    vol = row["volatility"]
    volchg = row["volume_change"]
    mom = row["momentum"]
    hl = row["high_low"]

    if abs(ret) > 0.02:
        reasons.append("Sudden price movement")
    if vol > vol_mean * 1.5:
        reasons.append("High volatility")
    if abs(volchg) > 0.5:
        reasons.append("Volume spike")
    if abs(mom) > mom_std * 2:
        reasons.append("Strong momentum shift")
    if hl > hl_mean * 1.5:
        reasons.append("Large intraday range")
    
    if len(reasons) == 0:
        reasons.append("Unusual multi-feature deviation")
        
    return ", ".join(reasons)


def analyze_and_predict(symbol):
    data = fetch_stock_data(symbol)
    if data is None or data.empty:
        return None
        
    df, features = feature_engineering(data)
    
    # 1. Scale
    scaler = RobustScaler()
    scaled_features = scaler.fit_transform(features)

    # 2. Isolation Forest
    iso_model = IsolationForest(
        n_estimators=200, 
        contamination=0.01, 
        random_state=42
    )
    iso_preds = iso_model.fit_predict(scaled_features)
    iso_preds = np.where(iso_preds == -1, 1, 0)

    # 3. LSTM Autoencoder
    seq_length = 20
    X = create_sequences(scaled_features, seq_length)
    
    if len(X) == 0:
        df["iso_anomaly"] = iso_preds
        df["lstm_anomaly"] = 0
        df["final_anomaly"] = iso_preds
    else:
        try:
            timesteps = X.shape[1]
            n_features = X.shape[2]

            inputs = Input(shape=(timesteps, n_features))
            encoded = LSTM(64, activation="tanh")(inputs)
            encoded = Dropout(0.2)(encoded)

            decoded = RepeatVector(timesteps)(encoded)
            decoded = LSTM(64, activation="tanh", return_sequences=True)(decoded)
            decoded = TimeDistributed(Dense(n_features))(decoded)

            autoencoder = Model(inputs, decoded)
            autoencoder.compile(optimizer="adam", loss="mse")

            early_stop = EarlyStopping(
                monitor="loss",
                patience=3,
                restore_best_weights=True
            )

            # Fit dynamically directly mirroring the original script
            autoencoder.fit(
                X, X,
                epochs=10,
                batch_size=32,
                callbacks=[early_stop],
                verbose=0
            )

            reconstructions = autoencoder.predict(X, verbose=0)
            mse = np.mean(np.power(X - reconstructions, 2), axis=(1,2))
            threshold = np.percentile(mse, 99)
            lstm_preds = (mse > threshold).astype(int)
        except Exception as e:
            print(f"LSTM Prediction Error: {e}")
            lstm_preds = np.zeros(len(X))
                
        # Pad LSTM predictions mathematically to match main dataframe length
        lstm_preds = np.concatenate([np.zeros(seq_length), lstm_preds])
        
        # Avoid shape mismatch
        if len(iso_preds) != len(lstm_preds):
            lstm_preds = np.zeros(len(iso_preds))
            
        # 4. Weighted Hybrid Model
        iso_weight = 0.4
        lstm_weight = 0.6
        score = (iso_preds * iso_weight) + (lstm_preds * lstm_weight)
        final_anomaly = (score >= 0.6).astype(int)
        
        df["iso_anomaly"] = iso_preds
        df["lstm_anomaly"] = lstm_preds
        df["final_anomaly"] = final_anomaly

    # Prepare data for the UI
    df['is_anomaly'] = df['final_anomaly'] == 1
    total_anomalies = df['is_anomaly'].sum()
    
    recent_volatility = df['rolling_std'].iloc[-1]
    mean_volatility = df['rolling_std'].mean()
    volatility_status = "High" if recent_volatility > mean_volatility * 1.5 else "Low" if recent_volatility < mean_volatility * 0.5 else "Normal"
    
    anomalies_df = df[df['is_anomaly']]
    if not anomalies_df.empty:
        last_anomaly_date = anomalies_df['Date'].iloc[-1].strftime('%b %d %H:%M')
    else:
        last_anomaly_date = "None Detected"

    # Chart Data taking tail 100 points
    plot_df = df.tail(100).copy()
    min_price = plot_df['Close'].min()
    max_price = plot_df['Close'].max()
    price_range = max_price - min_price if max_price > min_price else 1
    
    chart_data = []
    total_points = len(plot_df)
    
    for i, (_, row) in enumerate(plot_df.iterrows()):
        left_pct = (i / max(total_points - 1, 1)) * 100
        bottom_pct = ((row['Close'] - min_price) / price_range) * 80 + 10
        price_str = f"${row['Close']:.2f}"
        chart_data.append({
            'left': left_pct,
            'bottom': bottom_pct,
            'price': price_str,
            'is_anomaly': bool(row['is_anomaly'])
        })
        
    # Table Data with REASONS
    log_data = []
    for _, row in anomalies_df.tail(6).iterrows():
        ret = row['return'] * 100
        ret_formatted = f"+{ret:.1f}%" if ret > 0 else f"{ret:.1f}%"
        
        reasons_text = get_anomaly_reasons(row, df)
        
        log_data.append({
            'datetime': row['Date'].strftime('%m-%d %H:%M'),
            'price': f"${row['Close']:.2f}",
            'return': ret_formatted,
            'is_positive': ret > 0,
            'reasons': reasons_text
        })
        
    # Reverse log to show newest first!
    log_data.reverse()

    return {
        'symbol': symbol,
        'total_anomalies': total_anomalies,
        'volatility': volatility_status,
        'last_anomaly': last_anomaly_date,
        'chart_data': chart_data,
        'log_data': log_data
    }
