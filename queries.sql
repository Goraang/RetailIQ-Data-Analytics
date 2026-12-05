-- Run against output/retail.sqlite. Every statement is executed by pipeline.py.
-- 1. KPI reconciliation: mutually exclusive line classifications.
SELECT kind, COUNT(*) AS lines, ROUND(SUM(amount), 2) AS value
FROM transactions GROUP BY kind ORDER BY kind;

-- 2. Monthly gross sales and month-on-month movement.
WITH monthly_sales AS (
  SELECT month, SUM(amount) AS gross_sales
  FROM transactions WHERE kind = 'sale' GROUP BY month
), movement AS (
  SELECT *, LAG(gross_sales) OVER (ORDER BY month) AS prior_month_sales FROM monthly_sales
)
SELECT month, ROUND(gross_sales, 2) AS gross_sales,
       ROUND(100.0 * (gross_sales - prior_month_sales) / NULLIF(prior_month_sales, 0), 2) AS mom_pct
FROM movement ORDER BY month;

-- 3. Country contribution to gross sales.
WITH country_sales AS (
  SELECT Country, SUM(amount) AS gross_sales
  FROM transactions WHERE kind = 'sale' GROUP BY Country
)
SELECT Country, ROUND(gross_sales, 2) AS gross_sales,
       ROUND(100.0 * gross_sales / SUM(gross_sales) OVER (), 2) AS share_pct
FROM country_sales ORDER BY gross_sales DESC;

-- 4. Product-code concentration. Product codes may include non-merchandise charges.
WITH product_sales AS (
  SELECT StockCode, MAX(Description) AS product, SUM(amount) AS gross_sales
  FROM transactions WHERE kind = 'sale' GROUP BY StockCode
)
SELECT StockCode, product, ROUND(gross_sales, 2) AS gross_sales,
       ROUND(SUM(gross_sales) OVER (ORDER BY gross_sales DESC, StockCode ROWS UNBOUNDED PRECEDING)
       / SUM(gross_sales) OVER (), 6) AS cumulative_share
FROM product_sales ORDER BY gross_sales DESC, StockCode;

-- 5. Repeat customer rate: known customers with more than one sale invoice.
WITH customer_orders AS (
  SELECT CustomerID, COUNT(DISTINCT InvoiceNo) AS orders
  FROM transactions WHERE kind = 'sale' AND CustomerID IS NOT NULL GROUP BY CustomerID
)
SELECT ROUND(AVG(CASE WHEN orders > 1 THEN 1.0 ELSE 0 END), 6) AS repeat_customer_rate
FROM customer_orders;

-- 6. Cancellation value by product. This is exposure, not a matched return rate.
SELECT StockCode,
       ROUND(SUM(CASE WHEN kind = 'sale' THEN amount ELSE 0 END), 2) AS gross_sales,
       ROUND(SUM(CASE WHEN kind = 'cancellation' THEN -amount ELSE 0 END), 2) AS cancellation_value
FROM transactions
WHERE kind IN ('sale', 'cancellation')
GROUP BY StockCode ORDER BY cancellation_value DESC, StockCode;

-- 7. RFM inputs at known-customer grain.
SELECT CustomerID, MAX(InvoiceDate) AS last_purchase,
       COUNT(DISTINCT InvoiceNo) AS frequency, ROUND(SUM(amount), 2) AS monetary
FROM transactions WHERE kind = 'sale' AND CustomerID IS NOT NULL
GROUP BY CustomerID ORDER BY monetary DESC;
