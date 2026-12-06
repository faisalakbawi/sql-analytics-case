-- Analytics views over the Northwind sample data.
-- Every view is built from CTEs and window functions; nothing is materialized,
-- so they always reflect the base tables.

-- 1. Monthly revenue with month-over-month growth and a 3-month moving average.
CREATE OR REPLACE VIEW v_monthly_revenue AS
WITH monthly AS (
  SELECT date_trunc('month', o.order_date)::date AS month,
         round(sum(od.unit_price * od.quantity * (1 - od.discount))::numeric, 2) AS revenue
  FROM orders o
  JOIN order_details od ON od.order_id = o.order_id
  GROUP BY 1
)
SELECT month,
       revenue,
       round((revenue / lag(revenue) OVER (ORDER BY month) - 1) * 100, 1) AS mom_growth_pct,
       round(avg(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m
FROM monthly;

-- 2. Customer value: lifetime revenue, order count, tenure, rank and revenue quartile.
CREATE OR REPLACE VIEW v_customer_value AS
WITH per_customer AS (
  SELECT c.customer_id, c.company_name, c.country,
         count(DISTINCT o.order_id) AS orders,
         round(sum(od.unit_price * od.quantity * (1 - od.discount))::numeric, 2) AS revenue,
         min(o.order_date)::date AS first_order,
         max(o.order_date)::date AS last_order
  FROM customers c
  JOIN orders o ON o.customer_id = c.customer_id
  JOIN order_details od ON od.order_id = o.order_id
  GROUP BY 1, 2, 3
)
SELECT *,
       rank() OVER (ORDER BY revenue DESC) AS revenue_rank,
       ntile(4) OVER (ORDER BY revenue DESC) AS revenue_quartile,
       round(revenue / sum(revenue) OVER () * 100, 2) AS pct_of_total_revenue
FROM per_customer;

-- 3. Product performance inside its category: revenue, category share, category rank,
--    and a running total down the category's bestseller list.
CREATE OR REPLACE VIEW v_product_performance AS
WITH per_product AS (
  SELECT p.product_id, p.product_name, cat.category_name, p.discontinued,
         round(sum(od.unit_price * od.quantity * (1 - od.discount))::numeric, 2) AS revenue,
         sum(od.quantity) AS units_sold
  FROM products p
  JOIN categories cat ON cat.category_id = p.category_id
  JOIN order_details od ON od.product_id = p.product_id
  GROUP BY 1, 2, 3, 4
)
SELECT *,
       rank() OVER (PARTITION BY category_name ORDER BY revenue DESC) AS rank_in_category,
       round(revenue / sum(revenue) OVER (PARTITION BY category_name) * 100, 1) AS pct_of_category,
       round(sum(revenue) OVER (PARTITION BY category_name ORDER BY revenue DESC
             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_revenue_in_category
FROM per_product;

-- 4. Employee sales per quarter with rank within each quarter.
CREATE OR REPLACE VIEW v_employee_quarterly AS
WITH per_emp_q AS (
  SELECT e.employee_id, e.first_name || ' ' || e.last_name AS employee,
         date_trunc('quarter', o.order_date)::date AS quarter,
         round(sum(od.unit_price * od.quantity * (1 - od.discount))::numeric, 2) AS revenue
  FROM employees e
  JOIN orders o ON o.employee_id = e.employee_id
  JOIN order_details od ON od.order_id = o.order_id
  GROUP BY 1, 2, 3
)
SELECT *,
       rank() OVER (PARTITION BY quarter ORDER BY revenue DESC) AS rank_in_quarter
FROM per_emp_q;

-- 5. Shipping speed: days order -> shipped per order, averages by shipper.
CREATE OR REPLACE VIEW v_shipping_speed AS
WITH per_order AS (
  SELECT o.order_id, s.company_name AS shipper,
         (o.shipped_date - o.order_date) AS days_to_ship,
         (o.required_date - o.shipped_date) AS days_early_late   -- negative = late
  FROM orders o
  JOIN shippers s ON s.shipper_id = o.ship_via
  WHERE o.shipped_date IS NOT NULL
)
SELECT *,
       round(avg(days_to_ship) OVER (PARTITION BY shipper), 1) AS shipper_avg_days,
       rank() OVER (ORDER BY days_to_ship DESC) AS slowest_rank
FROM per_order;
