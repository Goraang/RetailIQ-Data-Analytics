"""Create README dashboard snapshots from verified pipeline output (not sample data)."""
from pathlib import Path
import json

from PIL import Image, ImageDraw, ImageFont
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
ASSETS = ROOT / "assets"
W, H = 1440, 900
BG, CARD, TEXT, MUTED, BLUE, TEAL, RED, GRID = "#F8FAFC", "#FFFFFF", "#0F172A", "#64748B", "#2563EB", "#14B8A6", "#EF4444", "#E2E8F0"


def font(size, bold=False):
    name = "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"
    return ImageFont.truetype(name, size)


def box(draw, xy, radius=12):
    draw.rounded_rectangle(xy, radius=radius, fill=CARD, outline=GRID, width=1)


def text(draw, xy, value, size=18, color=TEXT, bold=False):
    draw.text(xy, value, font=font(size, bold), fill=color)


def line_chart(draw, frame, values, color, title):
    x0, y0, x1, y1 = frame
    box(draw, frame)
    text(draw, (x0 + 20, y0 + 16), title, 17, bold=True)
    chart = (x0 + 54, y0 + 64, x1 - 18, y1 - 42)
    for i in range(4):
        y = chart[1] + (chart[3] - chart[1]) * i / 3
        draw.line((chart[0], y, chart[2], y), fill=GRID, width=1)
    lo, hi = min(values), max(values)
    points = []
    for i, value in enumerate(values):
        x = chart[0] + (chart[2] - chart[0]) * i / (len(values) - 1)
        y = chart[3] - (value - lo) / (hi - lo) * (chart[3] - chart[1])
        points.append((x, y))
    draw.line(points, fill=color, width=4, joint="curve")
    for point in points:
        draw.ellipse((point[0] - 4, point[1] - 4, point[0] + 4, point[1] + 4), fill=color)
    text(draw, (chart[0], y1 - 29), "Dec 2010", 12, MUTED)
    text(draw, (chart[2] - 76, y1 - 29), "Dec 2011", 12, MUTED)


def horizontal_bars(draw, frame, labels, values, color, title, formatter=lambda x: f"£{x/1000:.0f}k"):
    x0, y0, x1, y1 = frame
    box(draw, frame)
    text(draw, (x0 + 20, y0 + 16), title, 17, bold=True)
    max_value = max(values)
    top, row_h = y0 + 63, (y1 - y0 - 80) / len(values)
    for i, (label, value) in enumerate(zip(labels, values)):
        y = top + row_h * i
        text(draw, (x0 + 20, y), label[:25], 13, MUTED)
        bar_x = x0 + 250
        bar_w = (x1 - bar_x - 76) * value / max_value
        draw.rounded_rectangle((bar_x, y + 3, bar_x + bar_w, y + 18), 6, fill=color)
        text(draw, (x1 - 64, y), formatter(value), 13, TEXT, True)


def header(draw, subtitle):
    text(draw, (46, 28), "RetailIQ", 31, bold=True)
    text(draw, (46, 70), subtitle, 16, MUTED)
    draw.rounded_rectangle((1138, 32, 1378, 70), 16, fill="#E8F0FF")
    text(draw, (1160, 43), "UCI Online Retail · GBP", 13, BLUE, True)


def main():
    ASSETS.mkdir(exist_ok=True)
    metrics = json.loads((OUT / "metrics.json").read_text())["kpis"]
    monthly = pd.read_csv(OUT / "monthly.csv")
    products = pd.read_csv(OUT / "products.csv").head(5)
    countries = pd.read_csv(OUT / "countries.csv").head(5)
    customers = pd.read_csv(OUT / "customers.csv")

    overview = Image.new("RGB", (W, H), BG); draw = ImageDraw.Draw(overview); header(draw, "Revenue and customer intelligence")
    cards = [(46, 115, 304, 206), (324, 115, 582, 206), (602, 115, 860, 206), (880, 115, 1138, 206), (1158, 115, 1394, 206)]
    values = [("Gross sales", f"£{metrics['gross_sales']/1_000_000:.2f}m"), ("Net recorded sales", f"£{metrics['net_recorded_sales']/1_000_000:.2f}m"), ("Orders", f"{metrics['orders']:,}"), ("Average order value", f"£{metrics['aov']:,.0f}"), ("Repeat customer rate", f"{metrics['repeat_customer_rate']:.1%}")]
    for frame, (label, value) in zip(cards, values):
        box(draw, frame); text(draw, (frame[0] + 16, frame[1] + 16), label, 14, MUTED); text(draw, (frame[0] + 16, frame[1] + 45), value, 25, bold=True)
    line_chart(draw, (46, 230, 1394, 535), monthly["gross_sales"].tolist(), BLUE, "Monthly gross sales")
    horizontal_bars(draw, (46, 555, 708, 858), products["description"].tolist(), products["revenue"].tolist(), BLUE, "Top product codes by gross sales")
    horizontal_bars(draw, (728, 555, 1394, 858), countries["Country"].tolist(), countries["revenue"].tolist(), TEAL, "Top countries by gross sales")
    overview.save(ASSETS / "dashboard-overview.png", optimize=True)

    customer = Image.new("RGB", (W, H), BG); draw = ImageDraw.Draw(customer); header(draw, "Customer intelligence")
    segment = customers.groupby("segment", as_index=False).agg(customers=("CustomerID", "size"), gross_sales=("monetary", "sum")).sort_values("gross_sales", ascending=False)
    horizontal_bars(draw, (46, 115, 840, 430), segment["segment"].tolist(), segment["gross_sales"].tolist(), BLUE, "Historical gross sales by RFM segment")
    risk = customers[customers["segment"] == "At-risk high value"].sort_values("monetary", ascending=False).head(10)
    box(draw, (46, 458, 1394, 858)); text(draw, (66, 480), "At-risk high-value customers · outreach review list", 18, bold=True)
    heads = ["Customer ID", "Last purchase", "Orders", "Historical gross sales", "Recency (days)"]
    x = [66, 315, 595, 790, 1100]
    for xx, head in zip(x, heads): text(draw, (xx, 525), head, 13, MUTED, True)
    for i, (_, row) in enumerate(risk.iterrows()):
        y = 558 + i * 27
        if i % 2 == 0: draw.rectangle((62, y - 4, 1372, y + 20), fill="#F8FAFC")
        vals = [str(row.CustomerID), str(row.last_purchase)[:10], f"{row.frequency:,}", f"£{row.monetary:,.0f}", str(row.recency)]
        for xx, value in zip(x, vals): text(draw, (xx, y), value, 13)
    customer.save(ASSETS / "dashboard-customers.png", optimize=True)


if __name__ == "__main__":
    main()
