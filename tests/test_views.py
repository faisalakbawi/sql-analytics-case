"""View correctness tests against the real loaded Northwind database."""
import asyncio
import unittest

import asyncpg

from src import db


def q(sql, *args):
    async def go():
        conn = await asyncpg.connect(user="postgres", host="127.0.0.1", port=db.PORT, database=db.DBNAME)
        try:
            return await conn.fetch(sql, *args)
        finally:
            await conn.close()
    return asyncio.run(go())


class TestViews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.ensure()

    def test_base_data_loaded(self):
        assert q("SELECT count(*) c FROM orders")[0]["c"] == 830
        assert q("SELECT count(*) c FROM products")[0]["c"] == 77
        assert q("SELECT count(*) c FROM customers")[0]["c"] == 91

    def test_monthly_revenue_window_functions(self):
        rows = q("SELECT * FROM v_monthly_revenue ORDER BY month")
        assert len(rows) == 23
        assert rows[0]["mom_growth_pct"] is None            # first month has no LAG
        # MoM growth recomputed by hand for month 2
        r0, r1 = float(rows[0]["revenue"]), float(rows[1]["revenue"])
        assert abs(float(rows[1]["mom_growth_pct"]) - round((r1 / r0 - 1) * 100, 1)) < 0.05
        # 3-month moving average of month 3 = mean of months 1-3
        r2 = float(rows[2]["revenue"])
        assert abs(float(rows[2]["moving_avg_3m"]) - round((r0 + r1 + r2) / 3, 2)) < 0.01

    def test_customer_value_covers_all_revenue(self):
        # pct_of_total_revenue must sum to ~100 and quartiles split the ranking
        s = q("SELECT round(sum(pct_of_total_revenue)) AS s FROM v_customer_value")[0]["s"]
        assert s in (99, 100, 101)
        counts = q("SELECT revenue_quartile, count(*) c FROM v_customer_value GROUP BY 1 ORDER BY 1")
        assert len(counts) == 4 and max(c["c"] for c in counts) - min(c["c"] for c in counts) <= 1

    def test_product_running_total_ends_at_category_sum(self):
        rows = q("""SELECT category_name, max(running_revenue_in_category) AS last,
                           round(sum(revenue), 2) AS total
                    FROM v_product_performance GROUP BY 1""")
        for r in rows:
            assert abs(float(r["last"]) - float(r["total"])) < 0.01

    def test_employee_quarterly_ranks_dense_within_quarter(self):
        rows = q("""SELECT quarter, count(DISTINCT rank_in_quarter) AS ranks, count(*) AS n
                    FROM v_employee_quarterly GROUP BY 1""")
        for r in rows:
            assert r["ranks"] == r["n"]        # no ties expected in this dataset

    def test_shipping_speed_no_negative_days(self):
        bad = q("SELECT count(*) c FROM v_shipping_speed WHERE days_to_ship < 0")[0]["c"]
        assert bad == 0


if __name__ == "__main__":
    unittest.main()
