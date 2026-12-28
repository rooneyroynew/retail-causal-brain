import duckdb

INPUT_PATH = "data/hm_90d_slice.parquet"
OUTPUT_PATH = "data/l2_weekly_facts.parquet"

query = f"""
COPY (
    WITH base AS (
        SELECT
            product_group_name,
            DATE_TRUNC('week', t_dat) AS week_start,
            t_dat,
            customer_hash,
            article_id,
            price,
            sales_channel_id
        FROM read_parquet('{INPUT_PATH}')
    ),
    weekly AS (
        SELECT
            product_group_name,
            week_start,
            COUNT(*) AS units,
            SUM(price) AS revenue,
            AVG(price) AS asp,
            COUNT(DISTINCT customer_hash) AS active_buyers,
            AVG(CASE WHEN sales_channel_id = 2 THEN 1.0 ELSE 0.0 END) AS online_share
        FROM base
        GROUP BY 1, 2
        HAVING COUNT(DISTINCT t_dat) = 7
    ),
    sku_weekly AS (
        SELECT
            product_group_name,
            week_start,
            article_id,
            COUNT(*) AS sku_units,
            AVG(price) AS sku_asp,
            ROW_NUMBER() OVER (PARTITION BY product_group_name, week_start ORDER BY COUNT(*) DESC) AS rk
        FROM base
        GROUP BY 1, 2, 3
    ),
    price_index_weekly AS (
        SELECT
            curr.product_group_name,
            curr.week_start,
            ROUND(
                (SUM(curr.sku_asp * prev.sku_units) - SUM(prev.sku_asp * prev.sku_units))
                / NULLIF(SUM(prev.sku_asp * prev.sku_units), 0) * 100,
                2
            ) AS price_index_wow_pct
        FROM sku_weekly curr
        JOIN sku_weekly prev
          ON curr.product_group_name = prev.product_group_name
         AND curr.article_id = prev.article_id
         AND curr.week_start = prev.week_start + INTERVAL 7 DAY
        GROUP BY 1, 2
    ),
    hero_sku_delta AS (
        SELECT
            prev.product_group_name,
            prev.week_start + INTERVAL 7 DAY AS week_start,
            SUM(prev.sku_units) AS prev_hero_units,
            SUM(COALESCE(curr.sku_units, 0)) AS curr_hero_units,
            ROUND((SUM(COALESCE(curr.sku_units, 0)) - SUM(prev.sku_units)) * 100.0 / NULLIF(SUM(prev.sku_units), 0), 2) AS hero_sku_vol_wow_pct
        FROM sku_weekly prev
        LEFT JOIN sku_weekly curr
          ON prev.product_group_name = curr.product_group_name
         AND prev.article_id = curr.article_id
         AND curr.week_start = prev.week_start + INTERVAL 7 DAY
        WHERE prev.rk <= 10
        GROUP BY 1, 2
    ),
    with_lags AS (
        SELECT
            w.*,
            p.price_index_wow_pct,
            LAG(p.price_index_wow_pct, 1) OVER (PARTITION BY w.product_group_name ORDER BY w.week_start) AS lag1_price_index_wow_pct,
            LAG(w.revenue, 1) OVER (PARTITION BY w.product_group_name ORDER BY w.week_start) AS prev_rev,
            LAG(w.units, 1) OVER (PARTITION BY w.product_group_name ORDER BY w.week_start) AS prev_units,
            LAG(w.units, 2) OVER (PARTITION BY w.product_group_name ORDER BY w.week_start) AS prev2_units,
            LAG(w.asp, 1) OVER (PARTITION BY w.product_group_name ORDER BY w.week_start) AS prev_asp,
            LAG(w.asp, 2) OVER (PARTITION BY w.product_group_name ORDER BY w.week_start) AS prev2_asp,
            LAG(w.active_buyers, 1) OVER (PARTITION BY w.product_group_name ORDER BY w.week_start) AS prev_buyers,
            LAG(w.online_share, 1) OVER (PARTITION BY w.product_group_name ORDER BY w.week_start) AS prev_online_share
        FROM weekly w
        LEFT JOIN price_index_weekly p
          ON w.product_group_name = p.product_group_name
         AND w.week_start = p.week_start
    )
    SELECT
        l.product_group_name,
        CAST(l.week_start AS VARCHAR) AS week_start,
        l.prev_units,
        l.units,
        ROUND((l.revenue - l.prev_rev) / NULLIF(l.prev_rev, 0) * 100, 2) AS rev_wow_pct,
        ROUND((l.units - l.prev_units) / NULLIF(l.prev_units, 0) * 100, 2) AS units_wow_pct,
        ROUND((l.prev_units - l.prev2_units) / NULLIF(l.prev2_units, 0) * 100, 2) AS lag1_units_wow_pct,
        ROUND((l.asp - l.prev_asp) / NULLIF(l.prev_asp, 0) * 100, 2) AS asp_wow_pct,
        ROUND((l.prev_asp - l.prev2_asp) / NULLIF(l.prev2_asp, 0) * 100, 2) AS lag1_asp_wow_pct,
        l.price_index_wow_pct,
        l.lag1_price_index_wow_pct,
        ROUND((l.active_buyers - l.prev_buyers) / NULLIF(l.prev_buyers, 0) * 100, 2) AS buyers_wow_pct,
        ROUND((l.online_share - l.prev_online_share) * 100, 2) AS online_share_pts,
        h.hero_sku_vol_wow_pct,
        ROUND(h.hero_sku_vol_wow_pct - ((l.units - l.prev_units) / NULLIF(l.prev_units, 0) * 100), 2) AS hero_sku_excess_drop_pts
    FROM with_lags l
    LEFT JOIN hero_sku_delta h
      ON l.product_group_name = h.product_group_name
     AND l.week_start = h.week_start
    WHERE l.prev_units IS NOT NULL
    ORDER BY l.product_group_name, l.week_start
) TO '{OUTPUT_PATH}' (FORMAT PARQUET);
"""

if __name__ == "__main__":
    duckdb.query(query)
    print(f"Built L2 Knowledge Graph -> {OUTPUT_PATH}")
