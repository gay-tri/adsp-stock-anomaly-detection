import os

class Config:
    SECRET_KEY = "adsp-secret-key"

    # ---------------- DATABASE ----------------
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "instance/adsp.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ---------------- MAIL CONFIG ----------------
    MAIL_SERVER = "smtp.gmail.com"
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = "gayatribembade111@gmail.com"      # <-- CHANGE THIS
    MAIL_PASSWORD = "dfasuwyibcxvdbwd"      # <-- CHANGE THIS
    MAIL_DEFAULT_SENDER = "gayatribembade111@gmail.com"    # <-- CHANGE THIS