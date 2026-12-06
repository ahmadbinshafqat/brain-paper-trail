from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sample_receipt.pdf"

lines = [
    "Corner Market",
    "123 Main Street, Springfield",
    "Receipt",
    "Date: 2024-05-17",
    "Organic Apples 2 x $3.50 $7.00",
    "Sourdough Bread $4.25",
    "Coffee Beans $12.99",
    "Subtotal $24.24",
    "Sales Tax $1.94",
    "Total $26.18",
    "Thank you for shopping!",
]

c = canvas.Canvas(str(OUT), pagesize=letter)
width, height = letter
c.setFont("Helvetica-Bold", 18)
y = height - 72
c.drawString(72, y, lines[0])
y -= 28
c.setFont("Helvetica", 11)
for line in lines[1:]:
    c.drawString(72, y, line)
    y -= 22
c.save()
print(f"Created {OUT}")
