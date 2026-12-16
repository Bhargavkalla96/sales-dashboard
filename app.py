import pandas as pd
import streamlit as st

st.set_page_config(page_title="Executive Regional Sales Dashboard", layout="wide")

REGIONS = ["North", "South", "East", "West"]

# Monthly revenue (USD) and order counts by region.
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


@st.cache_data
def load_sales() -> pd.DataFrame:
    frame = pd.DataFrame(
        SAMPLE_ROWS, columns=["region", "month", "revenue", "orders"]
    )
    frame["month"] = pd.Categorical(
        frame["month"],
        categories=["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
        ordered=True,
    )
    return frame


def format_currency(value: float) -> str:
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

    filtered = sales if selected == "All regions" else sales[sales["region"] == selected]

    total_revenue = float(filtered["revenue"].sum())
    total_orders = int(filtered["orders"].sum())
    avg_order_value = total_revenue / total_orders if total_orders else 0.0
    monthly = (
        filtered.groupby("month", observed=True)["revenue"].sum().sort_index()
    )
    if len(monthly) >= 2 and monthly.iloc[0] != 0:
        mom_change = (monthly.iloc[-1] - monthly.iloc[-2]) / monthly.iloc[-2] * 100
    else:
        mom_change = 0.0

    kpi_cols = st.columns(4)
    kpi_cols[0].metric("Total revenue", format_currency(total_revenue))
    kpi_cols[1].metric("Orders", f"{total_orders:,}")
    kpi_cols[2].metric("Avg. order value", format_currency(avg_order_value))
    kpi_cols[3].metric(
        "Latest month change",
        f"{mom_change:+.1f}%",
        help="Change in revenue from the prior month in the current filter.",
    )

    by_region = (
        filtered.groupby("region", observed=True)["revenue"]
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
            filtered.pivot_table(
                index="month",
                columns="region",
                values="revenue",
                aggfunc="sum",
                observed=True,
            )
            .reindex(columns=[r for r in REGIONS if r in filtered["region"].unique()])
            .fillna(0)
        )
        st.dataframe(
            detail.style.format("${:,.0f}"),
            use_container_width=True,
        )


if __name__ == "__main__":
    main()
