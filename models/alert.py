from models import db

class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    symbol = db.Column(db.String(20), nullable=False)
    condition = db.Column(db.String(50), nullable=False) # e.g., "High Volatility", "Price Drop"
    is_active = db.Column(db.Boolean, default=True)

    user = db.relationship("User", backref="alerts")

    def __repr__(self):
        return f"<Alert User:{self.user_id} Symbol:{self.symbol} Condition:{self.condition}>"
