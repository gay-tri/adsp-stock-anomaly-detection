from models import db

class Stock(db.Model):
    __tablename__ = "stocks"

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(20), unique=True, nullable=False)
    company_name = db.Column(db.String(150))

    def __repr__(self):
        return f"<Stock {self.symbol}>"