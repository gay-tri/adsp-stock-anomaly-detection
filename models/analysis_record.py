from datetime import datetime
from models import db


class AnalysisRecord(db.Model):
    __tablename__ = "analysis_records"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    symbol = db.Column(db.String(20), nullable=False, index=True)
    interval = db.Column(db.String(20), nullable=False, default="1d")
    anomaly_count = db.Column(db.Integer, nullable=False, default=0)
    anomaly_rate = db.Column(db.Float, nullable=False, default=0.0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    user = db.relationship("User", backref="analysis_records")
