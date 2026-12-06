import nbformat as nbf

nb = nbf.v4.new_notebook()
nb.metadata = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
               "language_info": {"name": "python"}}

def md(s): return nbf.v4.new_markdown_cell(s)
def code(s): return nbf.v4.new_code_cell(s)

nb.cells = [
md("""# Northwind sales analytics

Pandas analysis on top of the SQL views in `sql/views.sql` (all computation
that can live in SQL lives there; pandas is used for plotting and presentation).
The database is the Northwind sample: 830 orders, 77 products, 91 customers,
July 1996 - May 1998. **May 1998 is a partial month** (data ends in the first
week), so it is excluded from trend conclusions."""),
code("""import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import create_engine
import os, subprocess, sys
sys.path.insert(0, "..")
from src import db
dsn = db.ensure()
engine = create_engine(dsn.replace("postgresql://", "postgresql+psycopg2://"))
monthly = pd.read_sql("SELECT * FROM v_monthly_revenue ORDER BY month", engine)
monthly["month"] = pd.to_datetime(monthly["month"])
customers = pd.read_sql("SELECT * FROM v_customer_value ORDER BY revenue_rank", engine)
products = pd.read_sql("SELECT * FROM v_product_performance", engine)
employees = pd.read_sql("SELECT * FROM v_employee_quarterly", engine)
shipping = pd.read_sql("SELECT * FROM v_shipping_speed", engine)
print(len(monthly), "months,", len(customers), "customers,", len(products), "products")"""),
md("""## 1. Revenue trend

Monthly revenue with the 3-month moving average from `v_monthly_revenue`
(CTEs + `LAG` + a windowed `AVG`)."""),
code("""full = monthly[monthly.month < "1998-05-01"]
fig, ax = plt.subplots(figsize=(10, 4))
ax.bar(pd.to_datetime(full.month), full.revenue, width=20, alpha=0.4, label="monthly revenue")
ax.plot(pd.to_datetime(full.month), full.moving_avg_3m, color="darkred", lw=2, label="3-month moving avg")
ax.set_title("Northwind monthly revenue (May 1998 partial month excluded)")
ax.legend(); fig.tight_layout()
fig.savefig("../docs/nb_monthly_revenue.png", dpi=110)
best = full.loc[full.revenue.idxmax()]
print(f"best full month: {best.month} with ${best.revenue:,.0f}")"""),
md("""**Insight:** revenue trends upward through 1997 into early 1998 - the best
full month is April 1998 at $123,799, and the 3-month average at the end of the
data is roughly 3x its level at the start (~$28k in July 1996). The apparent
-85% crash in May 1998 is an artifact: the data ends in the first week of May."""),
md("""## 2. Customer concentration

`v_customer_value` uses `RANK`, `NTILE(4)` and a windowed share-of-total."""),
code("""top10 = customers.head(10)
fig, ax = plt.subplots(figsize=(10, 4))
ax.barh(top10.company_name[::-1], top10.revenue[::-1])
ax.set_title("Top 10 customers by lifetime revenue")
for i, (_, r) in enumerate(top10[::-1].iterrows()):
    ax.text(r.revenue, i, f" {r.pct_of_total_revenue}%", va="center", fontsize=8)
fig.tight_layout(); fig.savefig("../docs/nb_top_customers.png", dpi=110)
print(f"top 10 of {len(customers)} customers = {customers.head(10).pct_of_total_revenue.sum():.1f}% of revenue")
print(f"top quartile (23 customers) = {customers[customers.revenue_quartile==1].pct_of_total_revenue.sum():.1f}% of revenue")"""),
md("""**Insight:** revenue is concentrated but not fragile - the top 10 of 89
buying customers bring 45.0% of revenue, and the top quartile brings 67.4%.
QUICK-Stop alone is 8.7%. By country, the USA ($245.6k) and Germany ($230.3k)
lead, with Austria third ($128.0k) - over 21 customer countries in total."""),
md("""## 3. Category and product performance

`v_product_performance` ranks products within their category and keeps a
running revenue total down each category's bestseller list."""),
code("""cat = products.groupby("category_name").revenue.sum().sort_values()
fig, ax = plt.subplots(figsize=(10, 4))
ax.barh(cat.index, cat.values)
ax.set_title("Revenue by category")
fig.tight_layout(); fig.savefig("../docs/nb_categories.png", dpi=110)
top = products.loc[products.groupby("category_name").revenue.idxmax(),
                   ["category_name", "product_name", "revenue", "pct_of_category"]].sort_values("revenue", ascending=False)
print(top.head(4).to_string(index=False))"""),
md("""**Insight:** Beverages ($267.9k) and Dairy ($234.5k) lead the catalog.
Single-product risk is visible in the running totals: Côte de Blaye alone is
52.8% of Beverages revenue, and Thüringer Rostbratwurst is 49.3% of
Meat/Poultry - two categories lean on one hero product each."""),
md("""## 4. Sales team

`v_employee_quarterly` ranks the 9 reps inside each quarter."""),
code("""piv = employees.pivot_table(index="quarter", columns="employee", values="revenue")
total = employees.groupby("employee").revenue.sum().sort_values()
fig, ax = plt.subplots(figsize=(10, 4))
ax.barh(total.index, total.values)
ax.set_title("Lifetime revenue by sales rep")
fig.tight_layout(); fig.savefig("../docs/nb_employees.png", dpi=110)
wins = employees[employees.rank_in_quarter == 1].groupby("employee").size().sort_values(ascending=False)
print("quarter wins:"); print(wins.head(3).to_string())
print("top total:", total.index[-1], f"${total.iloc[-1]:,.0f}")"""),
md("""**Insight:** Margaret Peacock leads on lifetime revenue ($232.9k, average
quarterly rank 2.3) but shares quarter wins evenly with Janet Leverling
(3 each) - the top of the team is competitive rather than dominated by one
rep. Note the dataset only covers 8 quarters, so single orders can swing a
quarter."""),
md("""## 5. Shipping

`v_shipping_speed` compares the three shippers on days-to-ship and lateness
against the required date."""),
code("""s = shipping.groupby("shipper").agg(avg_days=("days_to_ship", "mean"),
                                    orders=("order_id", "count"),
                                    late_pct=("days_early_late", lambda x: 100 * (x < 0).mean()))
s = s.round(1).sort_values("avg_days")
fig, ax = plt.subplots(figsize=(8, 3.5))
ax.bar(s.index, s.avg_days)
ax.set_title("Average days to ship by shipper")
for i, (name, r) in enumerate(s.iterrows()):
    ax.text(i, r.avg_days + 0.1, f"{r.avg_days}d  ({r.late_pct}% late)", ha="center", fontsize=9)
ax.set_ylim(0, 11)
fig.tight_layout(); fig.savefig("../docs/nb_shipping.png", dpi=110)
print(s.to_string())"""),
md("""**Insight:** Federal Shipping is fastest (7.5 days average, 3.6% late) but
carries the fewest orders (249); United Package is slowest (9.2 days, 5.1%
late) and carries the most (315). Overall lateness is low - the operation
rarely misses the required date, the shippers just differ in speed."""),
]

nbf.write(nb, "notebooks/analysis.ipynb")
print("notebook written")
