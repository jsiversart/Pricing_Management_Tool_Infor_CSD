INITIAL_PRICING_SQL = """WITH filtered_vendor AS (
    SELECT * FROM vendorpricing WHERE New_Repl IS NOT NULL
),
csdp_prep AS (
    SELECT *, CAST(replcost AS NUMERIC) AS original_cost FROM csdpdata
),
joined AS (
    SELECT 
        c.arpvendno, c.prod, c.vendprod, c.prodline, c.unitbuy, c.original_cost, c.avgcost, c.qtyonhand,
        v.New_List, v.New_Repl, v.Prod_lines, v.Dat_effect, 
        v.Update_Pricing_On_Decrease, v.source_file, v.File_Vendor,
        CASE WHEN v.prod = c.lookup_prod THEN 1 WHEN New_Repl is not null THEN 2 when File_Vendor = '999' THEN 3 else 99 END AS lookup_priority
    FROM filtered_vendor v 
    JOIN csdp_prep c
        ON v.Vendor = c.arpvendno 
        AND (v.prod = c.lookup_prod OR v.prod = c.prod)
        UNION ALL
          -- FILE_VENDOR = 999 with NO csdp match
    SELECT
        NULL        AS arpvendno,
        v.prod      AS prod,
        NULL  AS vendprod,
        NULL        AS prodline,
        NULL        AS unitbuy,
        NULL        AS original_cost,
        NULL        AS avgcost,
        NULL        AS qtyonhand,
        v.New_List,
        v.New_Repl,
        v.Prod_lines,
        v.Dat_effect,
        v.Update_Pricing_On_Decrease,
        v.source_file,
        v.File_Vendor,
        3 AS lookup_priority
    FROM filtered_vendor v
    WHERE v.File_Vendor = '999'
      AND NOT EXISTS (
          SELECT 1
          FROM csdp_prep c
          WHERE v.Vendor = c.arpvendno
            AND (v.prod = c.lookup_prod OR v.prod = c.prod)
      )
),
repl_calc AS (
    SELECT *,
        CASE
            WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> ''
                 AND CAST(unitbuy AS NUMERIC) > 1
                 AND ABS((New_Repl / CAST(unitbuy AS NUMERIC)) - original_cost)
                     < ABS(New_Repl - original_cost)
            THEN 1
            ELSE 0
        END AS should_divide,
        CASE
            WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> ''
                 AND CAST(unitbuy AS NUMERIC) > 1
                 AND ABS((New_Repl / CAST(unitbuy AS NUMERIC)) - original_cost)
                     < ABS(New_Repl - original_cost)
            THEN ROUND(New_List / CAST(unitbuy AS NUMERIC), 2)
            ELSE ROUND(New_List, 2)
        END AS new_vend_list_per_unit,
        CASE
            WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> ''
                 AND CAST(unitbuy AS NUMERIC) > 1
                 AND ABS((New_Repl / CAST(unitbuy AS NUMERIC)) - original_cost)
                     < ABS(New_Repl - original_cost)
            THEN ROUND(New_Repl / CAST(unitbuy AS NUMERIC), 2)
            ELSE ROUND(New_Repl, 2)
        END AS new_cost
    FROM joined
),
pricing_calc AS (
    SELECT r.*,
           CASE
               WHEN new_cost < 1.5 THEN ROUND(new_cost*p."B-0.01-1.49",2)
               WHEN new_cost < 5 THEN ROUND(new_cost*p."B-1.5-4.99",2)
               WHEN new_cost < 50 THEN ROUND(new_cost*p."B-5-49.99",2)
               WHEN new_cost < 75 THEN ROUND(new_cost*p."B-50-74.99",2)
               WHEN new_cost < 100 THEN ROUND(new_cost*p."B-75-99.99",2)
               WHEN new_cost < 500 THEN ROUND(new_cost*p."B-100-499.99",2)
               WHEN new_cost < 1000 THEN ROUND(new_cost*p."B-500-999.99",2)
               ELSE ROUND(new_cost*p."B-1000-999999",2)
           END AS std_baseprice,
           CASE
               WHEN new_cost < 5 THEN ROUND(new_cost*p."L-0.01-4.99",2)
               WHEN new_cost < 50 THEN ROUND(new_cost*p."L-5-49.99.1",2)
               WHEN new_cost < 75 THEN ROUND(new_cost*p."L-50-74.99.1",2)
               ELSE ROUND(new_cost*p."L-75-99999",2)
           END AS std_listprice,
           "Vendor List Handling" AS vendlisthandling,
           ROW_NUMBER() OVER (PARTITION BY r.prod, r.arpvendno ORDER BY r.lookup_priority) AS rn
    FROM repl_calc r
    LEFT JOIN pricing_map p ON p.Vendor = r.arpvendno
),
classified AS (
    SELECT 
        p.*,
        r.Exclude AS part_rule_exclude,
        r.Alt_base_mult,
        r.Alt_list_mult,
        r.Min_List,
        r.Update_repl_only,
        CASE
            WHEN p.New_Repl IS NULL THEN 'NO_MATCH'
            WHEN upper(r.Exclude) = 'Y' THEN 'PART_RULE_EXCLUDE'
            WHEN ABS(p.new_cost - p.original_cost) <= 0.02 THEN 'NO_CHANGE'
            WHEN p.prodline IN (SELECT * FROM prodline_excl) 
                 AND p.File_Vendor = '999' THEN 'EXCL_PRODLINE_999'
            WHEN p.Prod_lines IS NOT NULL 
                 AND p.Prod_lines <> '' 
                 AND ',' || p.Prod_lines || ',' NOT LIKE '%,' || p.prodline || ',%' 
                 THEN 'EXCL_PROD_LINES'
            WHEN (r.Alt_base_mult IS NOT NULL
                  OR r.Alt_list_mult IS NOT NULL
                  OR r.Min_List IS NOT NULL
                  OR p.vendlisthandling IS NOT NULL)
                 THEN 'SPECIAL_PRICING'
            ELSE 'UPDATE'
        END AS classification,
        CASE
            WHEN p.New_Repl IS NULL THEN 'No match'
            WHEN upper(r.Exclude) = 'Y' THEN 'Excluded by part_rules'
            WHEN ABS(p.new_cost - p.original_cost) <= 0.02 THEN 'No price change (within 2¢)'
            WHEN p.prodline IN (SELECT * FROM prodline_excl) 
                 AND p.File_Vendor = '999' THEN 'Excluded by Prod_lines- misc specific'
            WHEN p.Prod_lines IS NOT NULL 
                 AND p.Prod_lines <> '' 
                 AND ',' || p.Prod_lines || ',' NOT LIKE '%,' || p.prodline || ',%' 
                 THEN 'Excluded by Prod_lines'
            WHEN r.Alt_base_mult IS NOT NULL 
                 OR r.Alt_list_mult IS NOT NULL 
                 OR r.Min_List IS NOT NULL 
                 OR upper(r.Update_repl_only) = 'Y'
                 OR p.vendlisthandling IS NOT NULL
                 THEN TRIM(
                     (CASE WHEN r.Alt_base_mult IS NOT NULL OR r.Alt_list_mult IS NOT NULL 
                           OR r.Min_List IS NOT NULL OR upper(r.Update_repl_only) = 'Y'
                      THEN 'part_rules ' ELSE '' END) ||
                     (CASE WHEN p.vendlisthandling IS NOT NULL 
                      THEN 'vendlisthandling(' || p.vendlisthandling || ') ' ELSE '' END)
                 )
            ELSE 'Standard update'
        END AS reason
    FROM pricing_calc p
    LEFT JOIN part_rules r ON r."Internal Prod" = p.prod
    WHERE p.rn = 1 AND p.lookup_priority < 99
)
SELECT 
    prod,
    vendprod,
    prodline,
    arpvendno,
    avgcost,
    qtyonhand,
    unitbuy,
    original_cost,
    new_cost AS New_Repl,
    -- BASEPRICE calculation
    CASE 
        WHEN classification IN ('UPDATE', 'SPECIAL_PRICING') 
             -- Fixed: Only skip if BOTH conditions are true
             AND NOT (Update_Pricing_On_Decrease = 'N' AND original_cost > new_cost)
             AND upper(COALESCE(Update_repl_only, '')) <> 'Y'
        THEN 
            CASE 
                WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2)
                ELSE std_baseprice
            END
        ELSE NULL
    END AS baseprice,
    -- LISTPRICE calculation
    CASE 
        WHEN classification IN ('UPDATE', 'SPECIAL_PRICING')
             AND NOT (Update_Pricing_On_Decrease = 'N' AND original_cost > new_cost)
             AND upper(COALESCE(Update_repl_only, '')) <> 'Y'
        THEN 
            -- First calculate the base list price
            CASE 
                WHEN Alt_list_mult IS NOT NULL THEN ROUND(Alt_list_mult * new_cost, 2)
                WHEN PRODLINE LIKE '%CORE' THEN std_listprice
                WHEN PRODLINE = 'WPVP' THEN
                    CASE
                        WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice
                        ELSE new_vend_list_per_unit
                    END
                WHEN vendlisthandling IS NULL THEN std_listprice
                WHEN new_vend_list_per_unit = 0 THEN std_listprice
                WHEN vendlisthandling = 'list_or_base1.1' THEN
                    CASE
                        WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice
                        WHEN new_vend_list_per_unit < COALESCE(
                            CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                        , 0) THEN 
                            ROUND(COALESCE(
                                CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                            , 0) * 1.1, 2)
                        ELSE new_vend_list_per_unit
                    END
                WHEN vendlisthandling = 'take_min' THEN
                    CASE 
                        WHEN new_vend_list_per_unit IS NULL THEN std_listprice
                        WHEN new_vend_list_per_unit < std_listprice THEN new_vend_list_per_unit
                        ELSE std_listprice
                    END
                ELSE std_listprice
            END
        ELSE NULL
    END AS pre_floor_listprice,
    -- Apply Min_List floor and baseprice*1.1 floor
    CASE 
        WHEN classification IN ('UPDATE', 'SPECIAL_PRICING')
             AND NOT (Update_Pricing_On_Decrease = 'N' AND original_cost > new_cost)
             AND upper(COALESCE(Update_repl_only, '')) <> 'Y'
        THEN 
            CASE
                -- Apply both Min_List and baseprice*1.1 floors
                WHEN Min_List IS NOT NULL AND 
                     CASE 
                        WHEN Alt_list_mult IS NOT NULL THEN ROUND(Alt_list_mult * new_cost, 2)
                        WHEN PRODLINE LIKE '%CORE' THEN std_listprice
                        WHEN PRODLINE = 'WPVP' THEN
                            CASE
                                WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice
                                ELSE new_vend_list_per_unit
                            END
                        WHEN vendlisthandling IS NULL THEN std_listprice
                        WHEN new_vend_list_per_unit = 0 THEN std_listprice
                        WHEN vendlisthandling = 'list_or_base1.1' THEN
                            CASE
                                WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice
                                WHEN new_vend_list_per_unit < COALESCE(
                                    CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                                , 0) THEN 
                                    ROUND(COALESCE(
                                        CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                                    , 0) * 1.1, 2)
                                ELSE new_vend_list_per_unit
                            END
                        WHEN vendlisthandling = 'take_min' THEN
                            CASE 
                                WHEN new_vend_list_per_unit IS NULL THEN std_listprice
                                WHEN new_vend_list_per_unit < std_listprice THEN new_vend_list_per_unit
                                ELSE std_listprice
                            END
                        ELSE std_listprice
                    END < Min_List
                THEN Min_List
                -- Check baseprice * 1.1 floor
                WHEN CASE 
                        WHEN Alt_list_mult IS NOT NULL THEN ROUND(Alt_list_mult * new_cost, 2)
                        WHEN PRODLINE LIKE '%CORE' THEN std_listprice
                        WHEN PRODLINE = 'WPVP' THEN
                            CASE
                                WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice
                                ELSE new_vend_list_per_unit
                            END
                        WHEN vendlisthandling IS NULL THEN std_listprice
                        WHEN new_vend_list_per_unit = 0 THEN std_listprice
                        WHEN vendlisthandling = 'list_or_base1.1' THEN
                            CASE
                                WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice
                                WHEN new_vend_list_per_unit < COALESCE(
                                    CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                                , 0) THEN 
                                    ROUND(COALESCE(
                                        CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                                    , 0) * 1.1, 2)
                                ELSE new_vend_list_per_unit
                            END
                        WHEN vendlisthandling = 'take_min' THEN
                            CASE 
                                WHEN new_vend_list_per_unit IS NULL THEN std_listprice
                                WHEN new_vend_list_per_unit < std_listprice THEN new_vend_list_per_unit
                                ELSE std_listprice
                            END
                        ELSE std_listprice
                    END < 
                    ROUND(COALESCE(
                        CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                    , 0) * 1.1, 2)
                THEN ROUND(COALESCE(
                        CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                    , 0) * 1.1, 2)
                ELSE 
                    CASE 
                        WHEN Alt_list_mult IS NOT NULL THEN ROUND(Alt_list_mult * new_cost, 2)
                        WHEN PRODLINE LIKE '%CORE' THEN std_listprice
                        WHEN PRODLINE = 'WPVP' THEN
                            CASE
                                WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice
                                ELSE new_vend_list_per_unit
                            END
                        WHEN vendlisthandling IS NULL THEN std_listprice
                        WHEN new_vend_list_per_unit = 0 THEN std_listprice
                        WHEN vendlisthandling = 'list_or_base1.1' THEN
                            CASE
                                WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice
                                WHEN new_vend_list_per_unit < COALESCE(
                                    CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                                , 0) THEN 
                                    ROUND(COALESCE(
                                        CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END
                                    , 0) * 1.1, 2)
                                ELSE new_vend_list_per_unit
                            END
                        WHEN vendlisthandling = 'take_min' THEN
                            CASE 
                                WHEN new_vend_list_per_unit IS NULL THEN std_listprice
                                WHEN new_vend_list_per_unit < std_listprice THEN new_vend_list_per_unit
                                ELSE std_listprice
                            END
                        ELSE std_listprice
                    END
            END
        ELSE NULL
    END AS listprice,
    source_file,
    classification,
    reason,
    CASE 
        WHEN classification = 'UPDATE' 
        THEN strftime('%m/%d', CURRENT_DATE) || '/' || substr(strftime('%Y', CURRENT_DATE), 3, 2)
        ELSE NULL
    END AS effective_dt
FROM classified
ORDER BY classification, prod;"""

#below is placeholder
FINAL_PRICING_SQL = """SELECT * FROM initial_pricing
WHERE reason in ('Standard update', 'vendlisthandling(take_min)', 'vendlisthandling(list_or_base1.1)')"""


AVGCOST_CLOSE_TO_REPL_SQL = """
-- This SQL IDS PARTS WHERE REPLCOST = AVGCOST AND PRICING IS ON HOLD FOR THIS, REPRICES IN FINAL EXPORT
WITH filtered_vendor AS (
    SELECT *
    FROM vendorpricing
    WHERE New_Repl IS NOT NULL
),
csdp_prep AS (
    SELECT *,
           CAST(replcost AS NUMERIC) AS original_cost
    FROM csdpdata
),
-- ------------------------------------------------------------
-- 1. Match each CSDP part to the correct vendorpricing row
--    using same logic as main pricing script
-- ------------------------------------------------------------
joined AS (
    SELECT 
        c.prod,
        c.arpvendno,
        c.replcost,
        c.avgcost,
        c.lookup_prod,
        c.prodline,
        c.unitbuy,
        v.New_Repl,
        v.New_List,
        v.Prod_lines,
        v.Update_Pricing_On_Decrease,
        v.File_Vendor,
        CASE WHEN v.prod = c.lookup_prod THEN 1 ELSE 2 END AS lookup_priority
    FROM csdp_prep c
    LEFT JOIN filtered_vendor v
      ON v.Vendor = c.arpvendno
     AND (v.prod = c.lookup_prod OR v.prod = c.prod)
),
-- ------------------------------------------------------------
-- 2. Apply product-line filtering (same as UPDATES/NO_CHANGE)
-- ------------------------------------------------------------
validated AS (
    SELECT 
        j.*,
        CASE 
            WHEN j.Prod_lines IS NULL OR j.Prod_lines = '' THEN 1
            WHEN ',' || j.Prod_lines || ',' LIKE '%,' || j.prodline || ',%' THEN 1
            ELSE 0
        END AS valid_vendor_match
    FROM joined j
),
-- ------------------------------------------------------------
-- 3. Compute new_cost using same logic as main script
-- ------------------------------------------------------------
parts AS (
    SELECT 
        j.prod,
        j.arpvendno,
        j.replcost,
        j.avgcost,
        j.prodline,
        j.New_Repl,
        j.unitbuy,
        CASE
            WHEN j.valid_vendor_match = 0 THEN replcost   -- force fallback
            WHEN j.New_Repl IS NULL THEN replcost
            WHEN unitbuy IS NOT NULL
                 AND TRIM(unitbuy) <> ''
                 AND ABS((New_Repl / unitbuy) - replcost) < ABS(New_Repl - replcost)
            THEN ROUND(New_Repl / unitbuy, 2)
            ELSE ROUND(New_Repl, 2)
        END AS new_cost
    FROM validated j
    INNER JOIN part_rules r ON r."Internal Prod" = j.prod
    WHERE UPPER(r.Avg_cost_hold) = 'Y'
      AND ABS(j.replcost - j.avgcost) <= (0.025 * j.avgcost)
      AND (j.New_Repl is null or j.New_Repl = j.replcost
))
-- ------------------------------------------------------------
-- 4. Final price computation (your existing logic)
-- ------------------------------------------------------------
SELECT
    prod,
    '' AS whse,
    strftime('%m/%d', CURRENT_DATE) || '/' || substr(strftime('%Y', CURRENT_DATE), 3, 2) AS effective_dt,
    'N' AS base_type,
    CASE
        WHEN replcost < 1.5 THEN ROUND(replcost*p."B-0.01-1.49",2)
        WHEN replcost < 5 THEN ROUND(replcost*p."B-1.5-4.99",2)
        WHEN replcost < 50 THEN ROUND(replcost*p."B-5-49.99",2)
        WHEN replcost < 75 THEN ROUND(replcost*p."B-50-74.99",2)
        WHEN replcost < 100 THEN ROUND(replcost*p."B-75-99.99",2)
        WHEN replcost < 500 THEN ROUND(replcost*p."B-100-499.99",2)
        WHEN replcost < 1000 THEN ROUND(replcost*p."B-500-999.99",2)
        ELSE ROUND(replcost*p."B-1000-999999",2)
    END AS baseprice,
    'N' AS list_type,
    CASE
        WHEN replcost < 5 THEN ROUND(replcost*p."L-0.01-4.99",2)
        WHEN replcost < 50 THEN ROUND(replcost*p."L-5-49.99.1",2)
        WHEN replcost < 75 THEN ROUND(replcost*p."L-50-74.99.1",2)
        ELSE ROUND(replcost*p."L-75-99999",2)
    END AS listprice,
    '' AS repl_type,
    '' AS replcost,
    '' AS stand_type,
    '' AS stand_price,
    'U' AS method,
    5 AS target
FROM parts
LEFT JOIN pricing_map p
    ON p.Vendor = parts.arpvendno
;
"""