from flask import Flask, render_template, request, redirect, url_for
from config import Config
from models import db
from models.user import User
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from flask_mail import Mail, Message
from datetime import datetime, timedelta
import secrets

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

    # ---------------- HOME ----------------
    @app.route("/")
    def home():
        return redirect("/login")

    # ---------------- REGISTER ----------------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":

            full_name = request.form["full_name"]
            email = request.form["email"]
            password = request.form["password"]

            existing_user = User.query.filter_by(email=email).first()
            if existing_user:
                return "Email already registered"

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

        return render_template("register.html")

    # ---------------- LOGIN ----------------
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":

            email = request.form["email"]
            password = request.form["password"]

            user = User.query.filter_by(email=email).first()

            if not user:
                return "Account does not exist"

            if not bcrypt.check_password_hash(user.password, password):
                return "Incorrect password"

            login_user(user)

            if user.role == "admin":
                return redirect("/admin-dashboard")
            else:
                return redirect("/user-dashboard")

        return render_template("login.html")

    # ---------------- LOGOUT ----------------
    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect("/login")

    # ---------------- USER DASHBOARD ----------------
    @app.route("/user-dashboard")
    @login_required
    def user_dashboard():
        if current_user.role != "user":
            return "Access Denied"
        return render_template("user_dashboard.html", user=current_user)

    # ---------------- ADMIN DASHBOARD ----------------
    @app.route("/admin-dashboard")
    @login_required
    def admin_dashboard():
        if current_user.role != "admin":
            return "Access Denied"
        return render_template("admin_dashboard.html")

    # ---------------- FORGOT PASSWORD ----------------
    @app.route("/forgot-password", methods=["GET", "POST"])
    def forgot_password():
        if request.method == "POST":

            email = request.form["email"]
            user = User.query.filter_by(email=email).first()

            if not user:
                return "No account with that email"

            token = secrets.token_urlsafe(32)
            user.reset_token = token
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

            return "Reset link sent to your email"

        return render_template("forgot_password.html")

    # ---------------- RESET PASSWORD ----------------
    @app.route("/reset-password/<token>", methods=["GET", "POST"])
    def reset_password(token):

        user = User.query.filter_by(reset_token=token).first()

        if not user:
            return "Invalid or expired token"

        if user.reset_token_expiry < datetime.utcnow():
            return "Token expired"

        if request.method == "POST":

            new_password = request.form["password"]
            hashed = bcrypt.generate_password_hash(new_password).decode("utf-8")

            user.password = hashed
            user.reset_token = None
            user.reset_token_expiry = None
            db.session.commit()

            return redirect("/login")

        return render_template("reset_password.html")

    # ---------------- CREATE TABLES ----------------
    with app.app_context():
        db.create_all()
        create_admin()

    return app


# ---------------- CREATE DEFAULT ADMIN ----------------
def create_admin():
    if not User.query.filter_by(role="admin").first():

        hashed_password = bcrypt.generate_password_hash("admin123").decode("utf-8")

        admin = User(
            full_name="Admin",
            email="admin@adsp.com",
            password=hashed_password,
            role="admin"
        )

        db.session.add(admin)
        db.session.commit()


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)