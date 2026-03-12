import os

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")

    # ---------------- DATABASE ----------------
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "instance/adsp.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ---------------- MAIL CONFIG ----------------
    MAIL_SERVER = "smtp.gmail.com"
    MAIL_PORT = 587
    MAIL_USE_TLS = True

    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")

    MAIL_DEFAULT_SENDER = MAIL_USERNAME