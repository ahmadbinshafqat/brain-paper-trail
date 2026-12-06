from datetime import date, datetime
from pydantic import BaseModel


class LineItemOut(BaseModel):
    id: int
    description: str
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = None

    model_config = {"from_attributes": True}


class DocumentOut(BaseModel):
    id: int
    filename: str
    uploaded_at: datetime
    status: str
    merchant: str | None = None
    purchase_date: date | None = None
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    currency: str
    line_items: list[LineItemOut]

    model_config = {"from_attributes": True}
