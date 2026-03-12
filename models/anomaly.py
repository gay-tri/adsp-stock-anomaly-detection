from models import db

class AnomalyRecord(db.Model):
    __tablename__ = "anomaly_records"

    id = db.Column(db.Integer, primary_key=True)

    model_result_id = db.Column(db.Integer, db.ForeignKey("model_results.id"), nullable=False)

    date = db.Column(db.Date)
    anomaly_score = db.Column(db.Float)
    is_anomaly = db.Column(db.Boolean)

    model_result = db.relationship("ModelResult", backref="anomalies")

    def __repr__(self):
        return f"<Anomaly {self.date} Score:{self.anomaly_score}>"