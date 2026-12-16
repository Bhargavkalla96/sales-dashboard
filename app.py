import json
import sqlite3
import urllib.request
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Executive Regional Sales Dashboard", layout="wide")

REGIONS = ["North", "South", "East", "West"]
DB_PATH = Path(__file__).resolve().parent / "sales.db"
FX_URL = "https://api.frankfurter.app/latest?from=USD&to=INR"

# Monthly revenue (USD) and order counts by region. Seeded into sales.db.
SAMPLE_ROWS = [
    ("North", "Jan", 182_400, 410),
    ("North", "Feb", 176_800, 398),
    ("North", "Mar", 201_250, 445),
    ("North", "Apr", 194_600, 428),
    ("North", "May", 218_900, 472),
    ("North", "Jun", 225_150, 489),
    ("South", "Jan", 154_200, 362),
    ("South", "Feb", 148_750, 351),
    ("South", "Mar", 167_300, 384),
    ("South", "Apr", 171_900, 391),
    ("South", "May", 183_450, 412),
    ("South", "Jun", 190_200, 427),
    ("East", "Jan", 132_600, 305),
    ("East", "Feb", 128_400, 294),
    ("East", "Mar", 141_850, 322),
    ("East", "Apr", 138_200, 316),
    ("East", "May", 149_750, 338),
    ("East", "Jun", 156_400, 351),
    ("West", "Jan", 210_500, 468),
    ("West", "Feb", 204_300, 455),
    ("West", "Mar", 228_900, 502),
    ("West", "Apr", 221_600, 488),
    ("West", "May", 239_750, 521),
    ("West", "Jun", 246_100, 534),
]


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS regional_sales (
                region TEXT NOT NULL,
                month TEXT NOT NULL,
                revenue REAL NOT NULL,
                orders INTEGER NOT NULL
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM regional_sales").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO regional_sales (region, month, revenue, orders) VALUES (?, ?, ?, ?)",
                SAMPLE_ROWS,
            )
            conn.commit()


@st.cache_data
def load_sales() -> pd.DataFrame:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        frame = pd.read_sql_query("SELECT * FROM regional_sales", conn)
    frame["month"] = pd.Categorical(
        frame["month"],
        categories=["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
        ordered=True,
    )
    return frame


@st.cache_data(ttl=300)
def fetch_usd_inr() -> float:
    request = urllib.request.Request(FX_URL, headers={"User-Agent": "sales-dashboard"})
    with urllib.request.urlopen(request, timeout=10) as response:
        payload = json.load(response)
    return float(payload["rates"]["INR"])


def format_currency(value: float, currency: str) -> str:
    if currency == "INR":
        return f"₹{value:,.0f}"
    return f"${value:,.0f}"


def main() -> None:
    sales = load_sales()

    st.title("Regional Sales Dashboard")
    st.caption("Sample revenue for North, South, East, and West — January through June.")

    with st.sidebar:
        st.header("Filters")
        selected = st.selectbox(
            "Region",
            options=["All regions", *REGIONS],
            index=0,
        )
        currency = st.radio("Currency", options=["USD", "INR"], horizontal=True)

    rate = 1.0
    rate_error = None
    if currency == "INR":
        try:
            rate = fetch_usd_inr()
        except Exception as exc:
            rate_error = exc
            currency = "USD"

    with st.sidebar:
        if currency == "INR":
            st.caption(f"Live rate: 1 USD = ₹{rate:,.2f}")
        elif rate_error is not None:
            st.warning(f"Could not load the USD to INR rate ({rate_error}). Showing USD.")

    filtered = sales if selected == "All regions" else sales[sales["region"] == selected]
    display = filtered.copy()
    display["revenue"] = display["revenue"] * rate

    total_revenue = float(display["revenue"].sum())
    total_orders = int(display["orders"].sum())
    avg_order_value = total_revenue / total_orders if total_orders else 0.0
    monthly = (
        display.groupby("month", observed=True)["revenue"].sum().sort_index()
    )
    if len(monthly) >= 2 and monthly.iloc[0] != 0:
        mom_change = (monthly.iloc[-1] - monthly.iloc[-2]) / monthly.iloc[-2] * 100
    else:
        mom_change = 0.0

    money = lambda value: format_currency(value, currency)

    kpi_cols = st.columns(4)
    kpi_cols[0].metric("Total revenue", money(total_revenue))
    kpi_cols[1].metric("Orders", f"{total_orders:,}")
    kpi_cols[2].metric("Avg. order value", money(avg_order_value))
    kpi_cols[3].metric(
        "Latest month change",
        f"{mom_change:+.1f}%",
        help="Change in revenue from the prior month in the current filter.",
    )

    by_region = (
        display.groupby("region", observed=True)["revenue"]
        .sum()
        .reindex(REGIONS)
        .dropna()
        .sort_values(ascending=False)
    )

    st.subheader("Revenue by region")
    if by_region.empty:
        st.info("No revenue for the selected region.")
    else:
        chart = by_region.rename("Revenue").to_frame()
        st.bar_chart(chart, y="Revenue")

    with st.expander("Monthly detail"):
        detail = (
            display.pivot_table(
                index="month",
                columns="region",
                values="revenue",
                aggfunc="sum",
                observed=True,
            )
            .reindex(columns=[r for r in REGIONS if r in display["region"].unique()])
            .fillna(0)
        )
        st.dataframe(
            detail.style.format(lambda value: money(value)),
            use_container_width=True,
        )


if __name__ == "__main__":
    main()
