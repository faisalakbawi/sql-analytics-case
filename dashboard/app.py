"""Streamlit dashboard over the Northwind analytics views.

Run:  streamlit run dashboard/app.py
Reads from the same embedded Postgres as everything else (src/db.py).
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import db

st.set_page_config(page_title="Northwind sales analytics", layout="wide")


@st.cache_resource
def engine():
    return create_engine(db.ensure().replace("postgresql://", "postgresql+psycopg2://"))


@st.cache_data(ttl=300)
def load(view):
    return pd.read_sql(f"SELECT * FROM {view}", engine())


st.title("Northwind sales analytics")
st.caption("All numbers come from the SQL views in sql/views.sql (CTEs + window functions). "
           "Sample data: 830 orders, Jul 1996 - May 1998. May 1998 is a partial month.")

monthly = load("v_monthly_revenue")
monthly["month"] = pd.to_datetime(monthly["month"])
customers = load("v_customer_value")
products = load("v_product_performance")
employees = load("v_employee_quarterly")
shipping = load("v_shipping_speed")

full = monthly[monthly.month < "1998-05-01"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Revenue (full period)", f"${monthly.revenue.sum():,.0f}")
c2.metric("Best full month", f"{full.loc[full.revenue.idxmax(), 'month']:%b %Y}")
c3.metric("Buying customers", len(customers))
c4.metric("Avg days to ship", f"{shipping.days_to_ship.mean():.1f}")

tab1, tab2, tab3, tab4 = st.tabs(["Trend", "Customers", "Products", "Team & shipping"])

with tab1:
    st.subheader("Monthly revenue with 3-month moving average")
    st.line_chart(full.set_index("month")[["revenue", "moving_avg_3m"]])
    st.dataframe(monthly, use_container_width=True)

with tab2:
    st.subheader("Customer concentration")
    countries = st.multiselect("Countries", sorted(customers.country.unique()),
                               default=sorted(customers.country.unique()))
    sub = customers[customers.country.isin(countries)]
    st.bar_chart(sub.head(15).set_index("company_name")["revenue"])
    st.dataframe(sub[["company_name", "country", "orders", "revenue",
                      "revenue_rank", "revenue_quartile", "pct_of_total_revenue"]],
                 use_container_width=True)

with tab3:
    st.subheader("Products within their category")
    cat = st.selectbox("Category", sorted(products.category_name.unique()))
    sub = products[products.category_name == cat].sort_values("rank_in_category")
    st.bar_chart(sub.set_index("product_name")["revenue"])
    st.dataframe(sub[["product_name", "revenue", "units_sold", "rank_in_category",
                      "pct_of_category", "running_revenue_in_category", "discontinued"]],
                 use_container_width=True)

with tab4:
    st.subheader("Sales reps per quarter")
    piv = employees.pivot_table(index="quarter", columns="employee", values="revenue")
    st.line_chart(piv)
    st.subheader("Shippers")
    s = shipping.groupby("shipper").agg(avg_days=("days_to_ship", "mean"),
                                        orders=("order_id", "count")).round(1)
    st.bar_chart(s["avg_days"])
    st.dataframe(s, use_container_width=True)
