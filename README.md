# sql-analytics-case

A SQL-first analytics case study on the public **Northwind** sample sales
database: the analysis lives in **PostgreSQL views built from CTEs and window
functions**, and pandas + Streamlit sit on top only for presentation. Built
with AI assistance.

## Stack and layout

```
data/northwind.sql      the classic Northwind sample dump (Microsoft sample data,
                        mirror: github.com/pthom/northwind_psql) - 830 orders,
                        77 products, 91 customers, Jul 1996 - May 1998
sql/views.sql           5 analytics views: CTEs, LAG, windowed AVG/SUM, RANK,
                        NTILE, partitioned running totals
src/db.py               embedded PostgreSQL bring-up (initdb/pg_ctl from a local
                        install; no Docker), loads the dump + views on first run
notebooks/analysis.ipynb  executed pandas notebook (outputs committed), charts in docs/
dashboard/app.py        Streamlit dashboard reading the same views
tests/test_views.py     6 tests checking the views against the real database
```

## The views (all logic in SQL)

| View | What it computes | Window functions used |
|---|---|---|
| `v_monthly_revenue` | monthly revenue, MoM growth %, 3-month moving average | `LAG`, `AVG OVER (ROWS 2 PRECEDING)` |
| `v_customer_value` | per-customer lifetime revenue, rank, revenue quartile, share of total | `RANK`, `NTILE(4)`, windowed `SUM` |
| `v_product_performance` | per-product revenue, rank inside category, % of category, running total down the category | `RANK`, partitioned `SUM OVER (ORDER BY ... ROWS UNBOUNDED PRECEDING)` |
| `v_employee_quarterly` | sales rep revenue per quarter, rank within quarter | `RANK` partitioned by quarter |
| `v_shipping_speed` | days to ship per order, shipper averages, lateness vs required date | windowed `AVG`, `RANK` |

## What the data says (measured, not vibes)

- **Growth:** revenue climbs through 1997 into 1998; best full month is
  **April 1998 at $123.8k**, with the 3-month average ~3x its July-1996 level.
  May 1998 shows -85% only because the data ends in its first week - the
  notebook and dashboard exclude it from trend claims.
- **Concentration:** the top 10 of 89 buying customers bring **45.0%** of
  revenue; the top quartile brings 67.4%. USA ($245.6k) and Germany ($230.3k)
  are the biggest countries of 21.
- **Hero products:** Beverages ($267.9k) and Dairy ($234.5k) lead, but
  **Côte de Blaye alone is 52.8% of Beverages** and Thüringer Rostbratwurst
  49.3% of Meat/Poultry - two categories depend on a single product.
- **Team:** Margaret Peacock leads lifetime revenue ($232.9k) but shares
  quarter wins 3-3 with Janet Leverling over the 8 quarters of data.
- **Shipping:** Federal Shipping is fastest (7.5 days avg, 3.6% late) with the
  fewest orders; United Package is slowest (9.2 days, 5.1% late) with the most.

Full reasoning: `notebooks/analysis.ipynb` (executed, outputs committed).

## Run it

```bash
pip install -r requirements.txt
python -m src.db                          # brings up embedded Postgres, loads dump + views
python -m pytest tests/ -q                # 6 tests against the real database
jupyter nbconvert --to notebook --execute --inplace notebooks/analysis.ipynb
streamlit run dashboard/app.py            # dashboard on :8501
```

Requirements: Python 3.10+, PostgreSQL server binaries with `initdb`/`pg_ctl`
(set `SQLCASE_PGBIN` if they are not found automatically), no Docker needed.
The embedded database listens on 127.0.0.1:5545 only; delete
`~/.sql-analytics-case/pgdata` to reload from scratch.

## Screenshots

| Streamlit dashboard | Notebook charts |
|---|---|
| ![dashboard](docs/dashboard.png) | ![monthly revenue](docs/nb_monthly_revenue.png) |
| ![top customers](docs/nb_top_customers.png) | ![categories](docs/nb_categories.png) |

## Honest limits

- Northwind is a small, clean, old (1996-1998) sample dataset - good for
  showing SQL, not for surprising business conclusions.
- `v_shipping_speed` treats "late" as shipped after the required date; only
  21 of 830 orders have no shipped date (they are excluded there).
- Discount is applied per order line (`unit_price * quantity * (1 -
  discount)`); Northwind discounts are stored as floats, so totals carry the
  usual floating-point noise (rounded to cents in the views).
