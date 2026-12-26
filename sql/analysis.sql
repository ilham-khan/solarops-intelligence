-- Run against data/solarops.sqlite3 after generating the dataset.
-- 1. Holdout performance by site
SELECT s.site_name, COUNT(*) AS site_days,
       ROUND(SUM(r.actual_kwh), 2) AS actual_kwh,
       ROUND(SUM(p.expected_kwh), 2) AS expected_kwh,
       ROUND(100.0 * SUM(r.actual_kwh) / NULLIF(SUM(p.expected_kwh), 0), 1) AS attainment_pct,
       SUM(p.alert) AS alerts
FROM daily_readings r
JOIN sites s ON s.site_id=r.site_id
JOIN test_predictions p ON p.date=r.date AND p.site_id=r.site_id
GROUP BY s.site_id ORDER BY attainment_pct;

-- 2. Worst shortfalls first
SELECT r.date, s.site_name, r.actual_kwh, p.expected_kwh, p.shortfall_pct,
       r.synthetic_fault
FROM test_predictions p
JOIN daily_readings r ON r.date=p.date AND r.site_id=p.site_id
JOIN sites s ON s.site_id=r.site_id
WHERE p.alert=1 ORDER BY p.shortfall_pct DESC;

-- 3. Monthly aggregate generation across all systems
SELECT substr(date, 1, 7) AS month, ROUND(SUM(actual_kwh), 2) AS actual_kwh
FROM daily_readings GROUP BY month ORDER BY month;
