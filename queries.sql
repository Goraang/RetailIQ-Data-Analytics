-- SQLite | run against output/retail.sqlite
-- 1. KPI reconciliation
SELECT kind, COUNT(*) AS lines, SUM(amount) AS value FROM transactions GROUP BY kind;
-- 2. Monthly revenue and month-on-month movement
WITH m AS (SELECT month,SUM(amount) AS gross FROM transactions WHERE kind='sale' GROUP BY month), x AS (SELECT *,LAG(gross) OVER(ORDER BY month) AS previous FROM m) SELECT *,ROUND(100.0*(gross-previous)/NULLIF(previous,0),2) AS mom_pct FROM x;
-- 3. Country revenue and contribution
WITH c AS (SELECT Country,SUM(amount) AS revenue FROM transactions WHERE kind='sale' GROUP BY Country) SELECT *,ROUND(100.0*revenue/SUM(revenue) OVER(),2) AS share_pct FROM c ORDER BY revenue DESC;
-- 4. Product concentration
WITH p AS (SELECT StockCode,MAX(Description) AS product,SUM(amount) AS revenue FROM transactions WHERE kind='sale' GROUP BY StockCode) SELECT *,SUM(revenue) OVER(ORDER BY revenue DESC,StockCode ROWS UNBOUNDED PRECEDING)/SUM(revenue) OVER() AS cumulative_share FROM p ORDER BY revenue DESC,StockCode;
-- 5. Repeat customer rate (known customers only)
WITH c AS (SELECT CustomerID,COUNT(DISTINCT InvoiceNo) AS orders FROM transactions WHERE kind='sale' AND CustomerID IS NOT NULL GROUP BY CustomerID) SELECT AVG(CASE WHEN orders>1 THEN 1.0 ELSE 0 END) AS repeat_customer_rate FROM c;
-- 6. Cancellation exposure by product (not a matched return rate)
SELECT StockCode,SUM(CASE WHEN kind='sale' THEN amount ELSE 0 END) AS gross,SUM(CASE WHEN kind='cancellation' THEN -amount ELSE 0 END) AS cancelled FROM transactions GROUP BY StockCode ORDER BY cancelled DESC;
-- 7. RFM inputs
SELECT CustomerID,MAX(InvoiceDate) AS last_purchase,COUNT(DISTINCT InvoiceNo) AS frequency,SUM(amount) AS monetary FROM transactions WHERE kind='sale' AND CustomerID IS NOT NULL GROUP BY CustomerID;
