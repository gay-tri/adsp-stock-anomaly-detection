from models import db
from datetime import datetime

class ModelResult(db.Model):
    __tablename__ = "model_results"

    id = db.Column(db.Integer, primary_key=True)

    stock_id = db.Column(db.Integer, db.ForeignKey("stocks.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    model_type = db.Column(db.String(50))  # IsolationForest or LSTM
    run_date = db.Column(db.DateTime, default=datetime.utcnow)

    stock = db.relationship("Stock", backref="model_results")
    user = db.relationship("User", backref="model_results")

    def __repr__(self):
        return f"<ModelResult {self.model_type} on Stock {self.stock_id}>"