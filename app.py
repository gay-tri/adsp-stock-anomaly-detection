from dotenv import load_dotenv
load_dotenv()
<<<<<<< HEAD
from flask import Flask, render_template, request, redirect, url_for
=======
from flask import Flask, render_template, request, redirect, url_for, jsonify, session
>>>>>>> c78be9e (Improved ml model behaviour, changed dashboard UX, and fixed watchlist/admin behaviors)
from config import Config
from models import db
from models.user import User
from models.watchlist import Watchlist
from models.stock import Stock
from models.alert import Alert
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from flask_mail import Mail, Message
from datetime import datetime, timedelta
from ml_models.stock_data import fetch_stock_data
<<<<<<< HEAD
from ml_models.inference import analyze_and_predict
=======
from models.watchlist import Watchlist
from models.stock import Stock
from models.analysis_record import AnalysisRecord
from flask import flash
>>>>>>> c78be9e (Improved ml model behaviour, changed dashboard UX, and fixed watchlist/admin behaviors)
import secrets
import random
from sqlalchemy import inspect, text
import yfinance as yf



login_manager = LoginManager()
bcrypt = Bcrypt()
mail = Mail()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    mail.init_app(app)

    login_manager.login_view = "login"

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    @app.context_processor
    def inject_portfolio_counts():
        if current_user.is_authenticated and current_user.role == "user":
            watchlist_count = Watchlist.query.filter_by(user_id=current_user.id).count()
            return {
                "watchlist_count": watchlist_count,
                "alerts_count": watchlist_count,
                "last_fetched_at": session.get("last_fetched_at", ""),
            }
        return {
            "watchlist_count": 0,
            "alerts_count": 0,
            "last_fetched_at": session.get("last_fetched_at", ""),
        }

    # ---------------- HOME ----------------
    @app.route("/")
    def home():
        return redirect("/login")

    # ---------------- REGISTER ----------------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        error = None
        if request.method == "POST":
            full_name = request.form["full_name"]
            email     = request.form["email"]
            password  = request.form["password"]

            existing_user = User.query.filter_by(email=email).first()
            if existing_user:
                error = "An account with this email already exists."
            else:
                hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")
                new_user = User(
                    full_name=full_name,
                    email=email,
                    password=hashed_password,
                    role="user"
                )
                db.session.add(new_user)
                db.session.commit()
                return redirect("/login")

        return render_template("register.html", error=error)

    # ---------------- LOGIN ----------------
    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            email    = request.form["email"]
            password = request.form["password"]

            user = User.query.filter_by(email=email).first()

            if not user:
                error = "No account found with that email address."
            elif not bcrypt.check_password_hash(user.password, password):
                error = "Incorrect password. Please try again."
            else:
                login_user(user)
                if user.role == "admin":
                    return redirect("/admin-dashboard")
                else:
                    return redirect("/user-dashboard")

        return render_template("login.html", error=error)

    # ---------------- LOGOUT ----------------
    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect("/login")

    # ---------------- SETTINGS ----------------
    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not full_name:
                flash("Full name cannot be empty.", "error")
                return redirect(url_for("settings"))

            current_user.full_name = full_name

            if new_password or confirm_password:
                if new_password != confirm_password:
                    flash("New password and confirm password do not match.", "error")
                    return redirect(url_for("settings"))
                if len(new_password) < 6:
                    flash("Password must be at least 6 characters.", "error")
                    return redirect(url_for("settings"))
                current_user.password = bcrypt.generate_password_hash(new_password).decode("utf-8")

            db.session.commit()
            flash("Settings updated successfully.", "success")
            return redirect(url_for("settings"))

        return render_template("settings.html", user=current_user)

    # ---------------- USER DASHBOARD ----------------
    @app.route("/user-dashboard")
    @login_required
    def user_dashboard():
        if current_user.role != "user":
            return "Access Denied"
        records = (
            AnalysisRecord.query
            .filter_by(user_id=current_user.id)
            .order_by(AnalysisRecord.created_at.desc())
            .limit(8)
            .all()
        )
        stocks_analyzed_count = AnalysisRecord.query.filter_by(user_id=current_user.id).count()
        total_anomalies_found = (
            db.session.query(db.func.coalesce(db.func.sum(AnalysisRecord.anomaly_count), 0))
            .filter(AnalysisRecord.user_id == current_user.id)
            .scalar()
        )
        return render_template(
            "user_dashboard.html",
            user=current_user,
            records=records,
            stocks_analyzed_count=stocks_analyzed_count,
            total_anomalies_found=total_anomalies_found,
        )

    @app.route("/analysis-history/clear", methods=["POST"])
    @login_required
    def clear_analysis_history():
        if current_user.role != "user":
            return "Access Denied"

        deleted = AnalysisRecord.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        flash(f"Cleared {deleted} analysis record(s).", "success")
        return redirect(url_for("user_dashboard"))

    # ---------------- WATCHLIST ----------------
    @app.route("/watchlist")
    @login_required
    def watchlist():
        if current_user.role != "user":
            return "Access Denied"
        watchlist_items = (
            Watchlist.query
            .filter_by(user_id=current_user.id)
            .join(Stock)
            .order_by(Stock.symbol.asc())
            .all()
        )
        return render_template("watchlist.html", watchlist_items=watchlist_items)

    @app.route("/watchlist/add", methods=["POST"])
    @login_required
    def add_to_watchlist():
        if current_user.role != "user":
            return "Access Denied"

        symbol = request.form.get("symbol", "").upper().strip()
        next_url = request.form.get("next", "").strip()
        if not symbol:
            flash("Please provide a valid stock symbol.", "error")
            return redirect(next_url or request.referrer or url_for("watchlist"))

        stock = Stock.query.filter_by(symbol=symbol).first()
        if not stock:
            stock = Stock(symbol=symbol, company_name=symbol)
            db.session.add(stock)
            db.session.flush()

        existing = Watchlist.query.filter_by(user_id=current_user.id, stock_id=stock.id).first()
        if existing:
            flash(f"{symbol} is already in your watchlist.", "info")
            if next_url:
                return redirect(next_url)
            if request.referrer and request.referrer.rstrip("/").endswith("/analyze-stock"):
                return redirect(url_for("user_dashboard"))
            return redirect(request.referrer or url_for("watchlist"))

        db.session.add(Watchlist(user_id=current_user.id, stock_id=stock.id))
        db.session.commit()
        flash(f"{symbol} added to watchlist.", "success")
        if next_url:
            return redirect(next_url)
        if request.referrer and request.referrer.rstrip("/").endswith("/analyze-stock"):
            return redirect(url_for("user_dashboard"))
        return redirect(request.referrer or url_for("watchlist"))

    @app.route("/watchlist/remove/<int:item_id>", methods=["POST"])
    @login_required
    def remove_from_watchlist(item_id):
        if current_user.role != "user":
            return "Access Denied"

        item = Watchlist.query.filter_by(id=item_id, user_id=current_user.id).first()
        if not item:
            flash("Watchlist item not found.", "error")
            return redirect(url_for("watchlist"))

        symbol = item.stock.symbol if item.stock else "Stock"
        db.session.delete(item)
        db.session.commit()
        flash(f"{symbol} removed from watchlist.", "success")
        return redirect(url_for("watchlist"))

    # ---------------- ALERTS ----------------
    @app.route("/alerts")
    @login_required
    def alerts():
        if current_user.role != "user":
            return "Access Denied"

        watchlist_items = (
            Watchlist.query
            .filter_by(user_id=current_user.id)
            .join(Stock)
            .order_by(Stock.symbol.asc())
            .all()
        )

        alert_items = []
        severities = ["High", "Medium", "Low"]
        for index, item in enumerate(watchlist_items):
            change = round(random.uniform(-6.8, 6.8), 2)
            alert_items.append({
                "symbol": item.stock.symbol,
                "message": f"Anomaly watch active for {item.stock.symbol}",
                "severity": severities[index % len(severities)],
                "change": change,
            })

        return render_template("alerts.html", alert_items=alert_items)

    # ---------------- ADMIN DASHBOARD ----------------
    @app.route("/admin-dashboard")
    @login_required
    def admin_dashboard():
        if current_user.role != "admin":
            return "Access Denied"
        total_users = User.query.count()
        total_admins = User.query.filter_by(role="admin").count()
        total_regular_users = User.query.filter_by(role="user").count()
        total_stocks = Stock.query.count()
        unique_stocks = Stock.query.order_by(Stock.symbol.asc()).all()

        recent_users = User.query.order_by(User.id.desc()).limit(8).all()
        recent_watchlist = (
            db.session.query(Watchlist, User, Stock)
            .join(User, Watchlist.user_id == User.id)
            .join(Stock, Watchlist.stock_id == Stock.id)
            .order_by(Watchlist.id.desc())
            .limit(12)
            .all()
        )

        return render_template(
            "admin_dashboard.html",
            total_users=total_users,
            total_admins=total_admins,
            total_regular_users=total_regular_users,
            total_stocks=total_stocks,
            recent_users=recent_users,
            recent_watchlist=recent_watchlist,
            unique_stocks=unique_stocks,
        )

    # ---------------- FORGOT PASSWORD ----------------
    @app.route("/forgot-password", methods=["GET", "POST"])
    def forgot_password():
        message = None
        error   = None
        if request.method == "POST":
            email = request.form["email"]
            user  = User.query.filter_by(email=email).first()

            if not user:
                error = "No account found with that email address."
            else:
                token = secrets.token_urlsafe(32)
                user.reset_token        = token
                user.reset_token_expiry = datetime.utcnow() + timedelta(minutes=15)
                db.session.commit()

                reset_link = url_for("reset_password", token=token, _external=True)
                msg = Message(
                    "Password Reset Request",
                    sender=app.config["MAIL_USERNAME"],
                    recipients=[email]
                )
                msg.body = f"Click the link to reset your password:\n{reset_link}"
                mail.send(msg)
                message = "Reset link sent! Check your inbox."

        return render_template("forgot_password.html", message=message, error=error)

    # ---------------- RESET PASSWORD ----------------
    @app.route("/reset-password/<token>", methods=["GET", "POST"])
    def reset_password(token):
        user = User.query.filter_by(reset_token=token).first()

        if not user:
            return render_template("reset_password.html", error="Invalid or expired token.")

        if user.reset_token_expiry < datetime.utcnow():
            return render_template("reset_password.html", error="This reset link has expired.")

        if request.method == "POST":
            new_password = request.form["password"]
            hashed       = bcrypt.generate_password_hash(new_password).decode("utf-8")
            user.password           = hashed
            user.reset_token        = None
            user.reset_token_expiry = None
            db.session.commit()
            return redirect("/login")

        return render_template("reset_password.html", error=None)

    # ---------------- ANALYZE STOCK ----------------
    @app.route("/analyze-stock", methods=["POST"])
    @login_required
    def analyze_stock():
        symbol   = request.form.get("symbol", "").upper().strip()
        interval = request.form.get("interval", "1d")

        def _as_series(value):
            # yfinance/some transforms may return single-column DataFrame instead of Series.
            return value.iloc[:, 0] if hasattr(value, "columns") else value

        if not symbol:
            return render_template("user_dashboard.html", user=current_user,
                                   error="Please enter a stock symbol.")

        # Default values (used by both ML and fallback branches)
        model_note = "⚠️ Using demo data — ML model integration coming soon"
        dates = []
        closes = []
        anomaly_flags = []
        anomalies = []

        try:
            # Colab-aligned path: train+infer on current request data.
            # This keeps behavior closest to your original notebook flow.
            from ml_models.hybrid_anomaly import train_hybrid_model
            model_df, _bundle = train_hybrid_model(
                symbol=symbol,
                interval=interval,
                seq_length=20,
                contamination=0.01,
                epochs=10,
                batch_size=32,
            )
            model_note = "✅ Hybrid ML model inference completed"

            if model_df is None or model_df.empty:
                raise ValueError("ML pipeline returned no rows.")

            model_df = model_df.tail(90).copy()
            date_col = "Datetime" if "Datetime" in model_df.columns else "Date"
            if date_col not in model_df.columns:
                raise ValueError("No Datetime/Date column in ML result.")

            date_series = _as_series(model_df[date_col]).astype(str)
            close_series = _as_series(model_df["Close"]).astype(float)
            anomaly_series = _as_series(model_df["final_anomaly"]).fillna(0).astype(int)

            dates = date_series.tolist()
            closes = [round(float(v), 2) for v in close_series.tolist()]
            anomaly_flags = [int(v) for v in anomaly_series.tolist()]

            # Build anomaly table using model-derived labels + lightweight explanations
            for date, price, flag, row in zip(dates, closes, anomaly_flags, model_df.to_dict("records")):
                if flag != 1:
                    continue

                iso_flag = int(row.get("iso_anomaly", 0) or 0)
                lstm_flag = int(row.get("lstm_anomaly", 0) or 0)

                if iso_flag == 1 and lstm_flag == 1:
                    reason = "Outlier detected by Isolation Forest + LSTM"
                    severity = "High"
                elif lstm_flag == 1:
                    reason = "Outlier detected by LSTM sequence model"
                    severity = "Medium"
                elif iso_flag == 1:
                    reason = "Outlier detected by Isolation Forest"
                    severity = "Medium"
                else:
                    reason = "Outlier detected by hybrid model"
                    severity = "Low"

                anomalies.append({
                    "date": date,
                    "price": price,
                    "reason": reason,
                    "severity": severity,
                    "change": round(float(row.get("return", 0) or 0) * 100, 2),
                })

            anomalies = sorted(anomalies, key=lambda x: x["date"], reverse=True)

        except Exception as ml_error:
            app.logger.exception("ML pipeline failed for symbol=%s interval=%s", symbol, interval)
            # Safe fallback: simple data-driven anomaly logic so UI never breaks.
            model_note = f"⚠️ ML fallback mode active: {str(ml_error)[:120]}"
            data = fetch_stock_data(symbol, interval=interval)
            if data is None or data.empty:
                return render_template("user_dashboard.html", user=current_user,
                                       error=f"Could not find data for '{symbol}'. Please check the symbol and try again.")

            df = data.tail(90).copy()
            fallback_date_col = "Datetime" if "Datetime" in df.columns else ("Date" if "Date" in df.columns else None)
            dates = df[fallback_date_col].astype(str).tolist() if fallback_date_col else [str(i) for i in range(len(df))]
            closes = [round(float(v), 2) for v in df["Close"].tolist()]
            close_series = df["Close"].astype(float)
            return_series = close_series.pct_change().fillna(0.0)
            roll_std = return_series.rolling(20).std().fillna(return_series.std() or 0.0)
            zscore = (return_series.abs() / (roll_std + 1e-9)).fillna(0.0)

            if "Volume" in df.columns:
                vol_change = df["Volume"].astype(float).pct_change().replace([float("inf"), float("-inf")], 0.0).fillna(0.0)
            else:
                vol_change = return_series * 0.0

            anomaly_flags = [
                1 if (zs > 2.5 or abs(vc) > 0.8) else 0
                for zs, vc in zip(zscore.tolist(), vol_change.tolist())
            ]

            for flag, date, price, ret, zs, vc in zip(
                anomaly_flags,
                dates,
                closes,
                return_series.tolist(),
                zscore.tolist(),
                vol_change.tolist(),
            ):
                if not flag:
                    continue

                if zs > 3.5:
                    reason, severity = "Large return deviation detected", "High"
                elif abs(vc) > 1.2:
                    reason, severity = "Unusual volume change detected", "Medium"
                else:
                    reason, severity = "Statistical threshold anomaly", "Low"

                anomalies.append({
                    "date": date,
                    "price": price,
                    "reason": reason,
                    "severity": severity,
                    "change": round(float(ret) * 100, 2),
                })

            anomalies = sorted(anomalies, key=lambda x: x["date"], reverse=True)

        # ---- Summary stats (prefer live quote values when available) ----
        current_price = closes[-1]
        prev_price    = closes[-2] if len(closes) > 1 else closes[-1]
        price_change  = round(current_price - prev_price, 2)
        pct_change    = round((price_change / prev_price) * 100, 2) if prev_price else 0

        high_52w = round(max(closes), 2)
        low_52w  = round(min(closes), 2)
        market_status = "Unknown"
        quote_time = "N/A"

        try:
            ticker = yf.Ticker(symbol)
            fast_info = getattr(ticker, "fast_info", {}) or {}
            info = {}
            try:
                info = ticker.info or {}
            except Exception:
                info = {}

            live_price = fast_info.get("lastPrice") or fast_info.get("regularMarketPrice") or info.get("regularMarketPrice")
            year_high = fast_info.get("yearHigh") or info.get("fiftyTwoWeekHigh")
            year_low = fast_info.get("yearLow") or info.get("fiftyTwoWeekLow")
            prev_close_live = fast_info.get("previousClose") or info.get("regularMarketPreviousClose")
            market_state = info.get("marketState")
            if isinstance(market_state, str) and market_state:
                market_status = market_state.capitalize()
            quote_time_val = fast_info.get("lastPriceTime")
            if quote_time_val:
                try:
                    quote_time = datetime.utcfromtimestamp(int(quote_time_val)).strftime("%Y-%m-%d %H:%M:%S UTC")
                except Exception:
                    quote_time = str(quote_time_val)

            if live_price is not None:
                current_price = round(float(live_price), 2)
            if year_high is not None:
                high_52w = round(float(year_high), 2)
            if year_low is not None:
                low_52w = round(float(year_low), 2)
            if prev_close_live is not None:
                prev_price = float(prev_close_live)
                price_change = round(current_price - prev_price, 2)
                pct_change = round((price_change / prev_price) * 100, 2) if prev_price else 0
        except Exception:
            pass

        summary = {
            "symbol":         symbol,
            "interval":       interval,
            "current_price":  round(current_price, 2),
            "price_change":   price_change,
            "pct_change":     pct_change,
            "high_52w":       high_52w,
            "low_52w":        low_52w,
            "total_points":   len(closes),
            "anomaly_count":  len(anomalies),
            "anomaly_rate":   round((len(anomalies) / len(closes)) * 100, 1) if closes else 0,
            "model_note":     model_note,
            "market_status":  market_status,
            "quote_time":     quote_time,
        }

        session["last_fetched_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

        db.session.add(AnalysisRecord(
            user_id=current_user.id,
            symbol=symbol,
            interval=interval,
            anomaly_count=summary["anomaly_count"],
            anomaly_rate=summary["anomaly_rate"],
        ))
        db.session.commit()

        return render_template(
            "results.html",
            user      = current_user,
            summary   = summary,
            anomalies = anomalies,
            dates     = dates,
            closes    = closes,
            anomaly_flags = anomaly_flags,
        )

    # ---------------- ANALYZE STOCK ----------------
    @app.route("/analyze-stock", methods=["POST"])
    @login_required
    def analyze_stock():

        symbol = request.form["symbol"].upper()

        results = analyze_and_predict(symbol)

        if results is None:
            return "Invalid stock symbol or error during prediction"

        return render_template("user_dashboard.html", user=current_user, results=results)

    # ---------------- WATCHLIST ----------------
    @app.route("/watchlist")
    @login_required
    def watchlist():
        if current_user.role != "user":
            return "Access Denied"
        watchlists = Watchlist.query.filter_by(user_id=current_user.id).all()
        return render_template("watchlist.html", watchlists=watchlists)

    @app.route("/watchlist/add", methods=["POST"])
    @login_required
    def add_watchlist():
        if current_user.role != "user":
            return "Access Denied"
        symbol = request.form.get("symbol", "").upper()
        if symbol:
            stock = Stock.query.filter_by(symbol=symbol).first()
            if not stock: # create stock if not exist
                stock = Stock(symbol=symbol, company_name=symbol)
                db.session.add(stock)
                db.session.commit()
            
            existing = Watchlist.query.filter_by(user_id=current_user.id, stock_id=stock.id).first()
            if not existing:
                wl = Watchlist(user_id=current_user.id, stock_id=stock.id)
                db.session.add(wl)
                db.session.commit()
        return redirect("/watchlist")

    @app.route("/watchlist/remove/<int:id>", methods=["POST"])
    @login_required
    def remove_watchlist(id):
        if current_user.role != "user":
            return "Access Denied"
        wl = Watchlist.query.get(id)
        if wl and wl.user_id == current_user.id:
            db.session.delete(wl)
            db.session.commit()
        return redirect("/watchlist")

    # ---------------- ALERTS ----------------
    @app.route("/alerts")
    @login_required
    def alerts():
        if current_user.role != "user":
            return "Access Denied"
        user_alerts = Alert.query.filter_by(user_id=current_user.id).all()
        return render_template("alerts.html", alerts=user_alerts)

    @app.route("/alerts/add", methods=["POST"])
    @login_required
    def add_alert():
        if current_user.role != "user":
            return "Access Denied"
        symbol = request.form.get("symbol", "").upper()
        condition = request.form.get("condition")
        if symbol and condition:
            new_alert = Alert(user_id=current_user.id, symbol=symbol, condition=condition, is_active=True)
            db.session.add(new_alert)
            db.session.commit()
        return redirect("/alerts")

    @app.route("/alerts/remove/<int:id>", methods=["POST"])
    @login_required
    def remove_alert(id):
        if current_user.role != "user":
            return "Access Denied"
        alert_obj = Alert.query.get(id)
        if alert_obj and alert_obj.user_id == current_user.id:
            db.session.delete(alert_obj)
            db.session.commit()
        return redirect("/alerts")

    # ---------------- SETTINGS ----------------
    @app.route("/settings")
    @login_required
    def settings():
        return render_template("settings.html", user=current_user)

    @app.route("/settings/update_profile", methods=["POST"])
    @login_required
    def update_profile():
        full_name = request.form.get("full_name")
        if full_name:
            current_user.full_name = full_name
            db.session.commit()
        return redirect("/settings")

    @app.route("/settings/update_password", methods=["POST"])
    @login_required
    def update_password():
        current_password = request.form.get("current_password")
        new_password = request.form.get("new_password")
        
        if not bcrypt.check_password_hash(current_user.password, current_password):
            return "Incorrect current password"
            
        hashed = bcrypt.generate_password_hash(new_password).decode("utf-8")
        current_user.password = hashed
        db.session.commit()
        return redirect("/settings")

    # ---------------- CREATE TABLES ----------------
    with app.app_context():
        db.create_all()
        ensure_sqlite_schema()
        migrate_legacy_user_table()
        create_admin()

    return app


# ---------------- CREATE DEFAULT ADMIN ----------------
def ensure_sqlite_schema():
    """
    Keep legacy SQLite schema in sync for newly added columns.
    db.create_all() creates tables but does not alter existing tables.
    """
    engine = db.engine
    if engine.dialect.name != "sqlite":
        return

    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return

    user_columns = {col["name"] for col in inspector.get_columns("users")}

    with engine.connect() as conn:
        if "reset_token" not in user_columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN reset_token VARCHAR(200)"))
        if "reset_token_expiry" not in user_columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN reset_token_expiry DATETIME"))
        conn.commit()


def migrate_legacy_user_table():
    """
    Migrate records from legacy `user` table to `users` table (SQLite only).
    Keeps existing `users` records intact and inserts only missing emails.
    """
    engine = db.engine
    if engine.dialect.name != "sqlite":
        return

    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "user" not in table_names or "users" not in table_names:
        return

    with engine.connect() as conn:
        conn.execute(text("""
            INSERT OR IGNORE INTO users (
                id, full_name, email, password, role, reset_token, reset_token_expiry
            )
            SELECT
                u.id, u.full_name, u.email, u.password, u.role, NULL, NULL
            FROM user u
            WHERE NOT EXISTS (
                SELECT 1 FROM users n WHERE n.email = u.email
            )
        """))
        conn.commit()


def create_admin():
    if not User.query.filter_by(role="admin").first():
        hashed_password = bcrypt.generate_password_hash("admin123").decode("utf-8")
        admin = User(
            full_name="Admin",
            email="admin@gmail.com",
            password=hashed_password,
            role="admin"
        )
        db.session.add(admin)
        db.session.commit()


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)