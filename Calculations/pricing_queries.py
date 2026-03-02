#pricing_queries.py

#toggles for exception reporting
include_vendor_exception = True
vendor_exception_id = 298
vendor_exception_multiplier = 1.05

vendor_exception_cte = f"""
VENDOR_EXCEPTION_ALERT AS (
    SELECT 
        prod,
        vendprod,
        prodline,
        arpvendno,
        avgcost,
        qtyonhand,
        unitbuy,
        original_cost,
        New_Repl,
        baseprice,
        listprice,
        source_file,
        'VENDOR_{vendor_exception_id}_ALERT' AS alert
    FROM PRIMARYQUERY
    WHERE CAST(arpvendno AS INT) = {vendor_exception_id}
      AND CAST(New_Repl AS REAL) > CAST(original_cost AS REAL) * {vendor_exception_multiplier}
)
""" if include_vendor_exception else ""

vendor_exception_union = """
UNION ALL
SELECT * FROM VENDOR_EXCEPTION_ALERT
""" if include_vendor_exception else ""


INITIAL_PRICING_SQL = """
       WITH filtered_vendor AS (
        SELECT 
            Vendor, prod, New_List, New_Repl, Prod_lines, Dat_effect,
            Update_Pricing_On_Decrease, source_file, File_Vendor
        FROM vendorpricing 
        WHERE New_Repl IS NOT NULL
    ),
    csdp_prep AS (
        SELECT 
            arpvendno, prod, vendprod, prodline, unitbuy, avgcost, qtyonhand,
            lookup_prod,
            CAST(replcost AS NUMERIC) AS original_cost,
            CASE 
                WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> ''
                THEN CAST(unitbuy AS NUMERIC)
                ELSE NULL
            END AS unitbuy_num
        FROM csdpdata
    ),
    -- Combine all matches in one pass
    all_matches AS (
        -- Priority 1: lookup_prod
        SELECT
            c.arpvendno, c.prod, c.vendprod, c.prodline,
            c.unitbuy, c.unitbuy_num, c.original_cost, c.avgcost, c.qtyonhand,
            v.New_List, v.New_Repl, v.Prod_lines, v.Dat_effect,
            v.Update_Pricing_On_Decrease, v.source_file, v.File_Vendor,
            1 AS lookup_priority
        FROM filtered_vendor v
        JOIN csdp_prep c ON v.Vendor = c.arpvendno AND v.prod = c.lookup_prod
        UNION ALL
        -- Priority 2: prod (only if not already matched on lookup_prod)
        SELECT
            c.arpvendno, c.prod, c.vendprod, c.prodline,
            c.unitbuy, c.unitbuy_num, c.original_cost, c.avgcost, c.qtyonhand,
            v.New_List, v.New_Repl, v.Prod_lines, v.Dat_effect,
            v.Update_Pricing_On_Decrease, v.source_file, v.File_Vendor,
            2 AS lookup_priority
        FROM filtered_vendor v
        JOIN csdp_prep c ON v.Vendor = c.arpvendno AND v.prod = c.prod
        WHERE NOT EXISTS (
            SELECT 1 FROM csdp_prep c2 
            WHERE c2.arpvendno = c.arpvendno 
            AND c2.lookup_prod = c.prod
        )
        UNION ALL
        -- Priority 3: unmatched 999 vendor items
        SELECT
            NULL, v.prod, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
            v.New_List, v.New_Repl, v.Prod_lines, v.Dat_effect,
            v.Update_Pricing_On_Decrease, v.source_file, v.File_Vendor,
            3 AS lookup_priority
        FROM filtered_vendor v
        WHERE v.File_Vendor = '999'
        AND NOT EXISTS (
            SELECT 1 FROM csdp_prep c 
            WHERE c.arpvendno = v.Vendor AND (c.prod = v.prod OR c.lookup_prod = v.prod)
        )
    ),
    -- Pre-calculate division check and costs
    with_calcs AS (
        SELECT 
            *,
            CASE
                WHEN unitbuy_num IS NOT NULL 
                    AND unitbuy_num > 1
                    AND ABS((New_Repl / unitbuy_num) - original_cost) < ABS(New_Repl - original_cost)
                THEN 1 
                ELSE 0
            END AS should_divide,
            CASE
                WHEN unitbuy_num IS NOT NULL 
                    AND unitbuy_num > 1
                    AND ABS((New_Repl / unitbuy_num) - original_cost) < ABS(New_Repl - original_cost)
                THEN ROUND(New_List / unitbuy_num, 2)
                ELSE ROUND(New_List, 2)
            END AS new_vend_list_per_unit,
            CASE
                WHEN unitbuy_num IS NOT NULL 
                    AND unitbuy_num > 1
                    AND ABS((New_Repl / unitbuy_num) - original_cost) < ABS(New_Repl - original_cost)
                THEN ROUND(New_Repl / unitbuy_num, 2)
                ELSE ROUND(New_Repl, 2)
            END AS new_cost
        FROM all_matches
    ),
    -- Join all reference tables once and calculate standard prices
    pricing_prep AS (
        SELECT 
            w.*,
            -- Standard base price
            CASE
                WHEN w.new_cost < 1.5 THEN ROUND(w.new_cost * p."B-0.01-1.49", 2)
                WHEN w.new_cost < 5 THEN ROUND(w.new_cost * p."B-1.5-4.99", 2)
                WHEN w.new_cost < 50 THEN ROUND(w.new_cost * p."B-5-49.99", 2)
                WHEN w.new_cost < 75 THEN ROUND(w.new_cost * p."B-50-74.99", 2)
                WHEN w.new_cost < 100 THEN ROUND(w.new_cost * p."B-75-99.99", 2)
                WHEN w.new_cost < 500 THEN ROUND(w.new_cost * p."B-100-499.99", 2)
                WHEN w.new_cost < 1000 THEN ROUND(w.new_cost * p."B-500-999.99", 2)
                ELSE ROUND(w.new_cost * p."B-1000-999999", 2)
            END AS std_baseprice,
            -- Standard list price
            CASE
                WHEN w.new_cost < 5 THEN ROUND(w.new_cost * p."L-0.01-4.99", 2)
                WHEN w.new_cost < 50 THEN ROUND(w.new_cost * p."L-5-49.99.1", 2)
                WHEN w.new_cost < 75 THEN ROUND(w.new_cost * p."L-50-74.99.1", 2)
                ELSE ROUND(w.new_cost * p."L-75-99999", 2)
            END AS std_listprice,
            p."Vendor List Handling" AS vendlisthandling,
            r.Exclude AS part_rule_exclude,
            r.Alt_base_mult,
            r.Alt_list_mult,
            r.Min_List,
            r.Update_repl_only,
            CASE WHEN pe.prodline_to_excl_999 IS NOT NULL THEN 1 ELSE 0 END AS is_excluded,
            ROW_NUMBER() OVER (PARTITION BY w.prod, w.arpvendno ORDER BY w.lookup_priority) AS rn
        FROM with_calcs w
        LEFT JOIN pricing_map p ON p.Vendor = w.arpvendno
        LEFT JOIN part_rules r ON r."Internal Prod" = w.prod
        LEFT JOIN prodline_excl pe ON pe.prodline_to_excl_999 = w.prodline
    ),
    -- Calculate final list price with all rules
   listprice_calc AS 
   ( SELECT *, 
        -- Calculate raw listprice 
        CASE 
            WHEN Alt_list_mult IS NOT NULL THEN ROUND(Alt_list_mult * new_cost, 2) 
            WHEN prodline LIKE '%CORE' THEN std_listprice WHEN prodline = 'WPVP' THEN COALESCE(NULLIF(new_vend_list_per_unit, 0), std_listprice) 
            WHEN vendlisthandling IS NULL THEN std_listprice WHEN vendlisthandling = 'list_or_base1.1' THEN 
                CASE 
                    WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = '' THEN std_listprice 
                    WHEN new_vend_list_per_unit < COALESCE( CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END, 0) 
                        THEN ROUND( COALESCE( CASE WHEN Alt_base_mult IS NOT NULL THEN ROUND(new_cost * Alt_base_mult, 2) ELSE std_baseprice END, 0) * 1.1, 2) 
                        ELSE new_vend_list_per_unit 
                        END 
            WHEN vendlisthandling = 'take_min' THEN 
                CASE WHEN new_vend_list_per_unit < std_listprice THEN new_vend_list_per_unit 
                ELSE std_listprice END ELSE std_listprice 
                END 
        AS raw_listprice FROM pricing_prep ),
    -- Apply minimum list price
    listprice_min AS (
        SELECT *,
            CASE
                WHEN Min_List IS NOT NULL AND raw_listprice < Min_List
                    THEN Min_List
                ELSE raw_listprice
            END AS min_applied_listprice
        FROM listprice_calc
    ),
    -- Apply final list price floor (base * 1.1)
    listprice_final AS (
    SELECT *,
        CASE
            -- take_min: only enforce base*1.1 when needed
            WHEN vendlisthandling = 'take_min'
                 AND min_applied_listprice <
                     ROUND(
                         COALESCE(
                             CASE WHEN Alt_base_mult IS NOT NULL 
                                 THEN ROUND(new_cost * Alt_base_mult, 2)
                                 ELSE std_baseprice
                             END, 0) * 1.1, 2)
            THEN ROUND(
                COALESCE(
                    CASE WHEN Alt_base_mult IS NOT NULL 
                        THEN ROUND(new_cost * Alt_base_mult, 2)
                        ELSE std_baseprice
                    END, 0) * 1.1, 2)
                        -- all other vendlisthandling values
            WHEN vendlisthandling <> 'take_min'
                 AND min_applied_listprice <
                     ROUND(
                         COALESCE(
                             CASE WHEN Alt_base_mult IS NOT NULL 
                                 THEN ROUND(new_cost * Alt_base_mult, 2)
                                 ELSE std_baseprice
                             END, 0
                         ) * 1.1, 2
                     )
            THEN ROUND(
                COALESCE(
                    CASE WHEN Alt_base_mult IS NOT NULL 
                        THEN ROUND(new_cost * Alt_base_mult, 2)
                        ELSE std_baseprice
                    END, 0
                ) * 1.1, 2
            )

            ELSE min_applied_listprice
        END AS final_listprice
    FROM listprice_min
    ),
    -- Classify records
    classified AS (
        SELECT 
            p.*,
            CASE
                WHEN p.New_Repl IS NULL THEN 'NO_MATCH'
                WHEN p.arpvendno IS NULL THEN 'NO_MATCH'
                WHEN upper(COALESCE(p.part_rule_exclude, '')) = 'Y' THEN 'PART_RULE_EXCLUDE'
                WHEN ABS(p.new_cost - p.original_cost) <= {tolerance} THEN 'NO_CHANGE'
                WHEN is_excluded = 1 AND p.File_Vendor = '999' THEN 'EXCL_PRODLINE_999'
                WHEN p.Prod_lines IS NOT NULL 
                    AND p.Prod_lines <> '' 
                    AND instr(',' || p.Prod_lines || ',', ',' || p.prodline || ',') = 0
                    THEN 'EXCL_PROD_LINES'
                WHEN (p.Alt_base_mult IS NOT NULL
                    OR p.Alt_list_mult IS NOT NULL
                    OR p.Min_List IS NOT NULL
                    OR p.vendlisthandling IS NOT NULL)
                    THEN 'SPECIAL_PRICING'
                ELSE 'UPDATE'
            END AS classification,
            CASE
                WHEN p.New_Repl IS NULL THEN 'No match'
                WHEN p.arpvendno IS NULL THEN 'No match'
                WHEN upper(p.part_rule_exclude) = 'Y' THEN 'Excluded by part_rules'
                WHEN ABS(p.new_cost - p.original_cost) <= {tolerance} THEN 'No price change (within tolerance)' 
                WHEN is_excluded = 1 AND p.File_Vendor = '999' THEN 'Excluded by Prod_lines- misc specific'
                WHEN p.Prod_lines IS NOT NULL 
                    AND p.Prod_lines <> '' 
                    AND instr(',' || p.Prod_lines || ',', ',' || p.prodline || ',') = 0
                    THEN 'Excluded by Prod_lines'
                WHEN p.Alt_base_mult IS NOT NULL 
                    OR p.Alt_list_mult IS NOT NULL 
                    OR p.Min_List IS NOT NULL 
                    OR upper(COALESCE(p.Update_repl_only, '')) = 'Y'
                    OR p.vendlisthandling IS NOT NULL
                    THEN TRIM(
                        (CASE WHEN p.Alt_base_mult IS NOT NULL OR p.Alt_list_mult IS NOT NULL 
                            OR p.Min_List IS NOT NULL OR upper(p.Update_repl_only) = 'Y'
                        THEN 'part_rules ' ELSE '' END) ||
                        (CASE WHEN p.vendlisthandling IS NOT NULL 
                        THEN 'vendlisthandling(' || p.vendlisthandling || ') ' ELSE '' END))
                ELSE 'Standard update'
            END AS reason
        FROM listprice_final p
        WHERE p.rn = 1
        AND p.lookup_priority < 99
    )
    -- Final output
    SELECT 
        prod,
        vendprod,
        prodline,
        arpvendno,
        File_Vendor,
        avgcost,
        qtyonhand,
        unitbuy,
        original_cost,
        new_cost AS New_Repl,
        -- BASEPRICE calculation
        CASE 
            WHEN classification IN ('UPDATE', 'SPECIAL_PRICING') 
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
            THEN final_listprice
            ELSE NULL
        END AS listprice,
        source_file,
        classification,
        reason,
		 CASE
		    WHEN classification IN ('UPDATE', 'SPECIAL_PRICING') THEN
		        CASE
		            WHEN Dat_effect IS NOT NULL
		                 AND DATE(Dat_effect) > DATE('now')
		            THEN
		                strftime('%m/%d', DATE(Dat_effect))
		                || '/' || substr(strftime('%Y', DATE(Dat_effect)), 3, 2)
		            ELSE
		                strftime('%m/%d', DATE('now'))
		                || '/' || substr(strftime('%Y', DATE('now')), 3, 2)
		        END
		    ELSE NULL
		END AS effective_dt
    FROM classified
    ORDER BY classification, prod;"""


FINAL_PRICING_SQL = """SELECT
    prod,
    '' AS whse,
    strftime(
        '%m/%d/',
        '20' || substr(effective_dt, 7, 2) || '-' ||
        substr(effective_dt, 1, 2) || '-' ||
        substr(effective_dt, 4, 2)
    )
    || substr(
        strftime(
            '%Y',
            '20' || substr(effective_dt, 7, 2) || '-' ||
            substr(effective_dt, 1, 2) || '-' ||
            substr(effective_dt, 4, 2)
        ),
        3, 2
    ) AS effective_date,
    CASE
        WHEN CAST(qtyonhand AS REAL) > 0
         AND CAST(baseprice AS REAL) <= avgcost * 1.25
        THEN NULL 
        WHEN baseprice is NULL THEN NULL
        ELSE 'N'
    END AS base_type,
    CASE
        WHEN CAST(qtyonhand AS REAL) > 0
         AND CAST(baseprice AS REAL) <= avgcost * 1.25
        THEN NULL
        WHEN baseprice is NULL THEN NULL
        ELSE CAST(baseprice AS REAL)
    END AS baseprice,
    CASE
        WHEN CAST(qtyonhand AS REAL) > 0
         AND COALESCE(CAST(baseprice AS REAL), 0) <= avgcost * 1.25
        THEN NULL 
        WHEN listprice is NULL THEN NULL
        ELSE 'N'
    END AS list_type,
    CASE
        WHEN CAST(qtyonhand AS REAL) > 0
         AND COALESCE(CAST(baseprice AS REAL), 0) <= avgcost * 1.25
        THEN NULL 
        WHEN listprice is NULL THEN NULL
        ELSE CAST(listprice AS REAL)
    END AS list_price,
    'N' AS repl_type,
    New_Repl AS replcost,
    '' AS stand_type,
    '' AS stand_price,
    'U' AS method,
    5 AS target,
    arpvendno
FROM initial_pricing ip
WHERE classification IN ('UPDATE','SPECIAL_PRICING');"""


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
    strftime('%m/%d', CURRENT_DATE) || '/' || substr(strftime('%Y', CURRENT_DATE), 3, 2) AS effective_date,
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
    5 AS target,
    arpvendno
FROM parts
LEFT JOIN pricing_map p
    ON p.Vendor = parts.arpvendno
;
"""

EXCEPTION_REPORTING_SQL = f"""WITH 
PRIMARYQUERY AS (select prod, vendprod, prodline, arpvendno, avgcost, qtyonhand, unitbuy, original_cost, New_Repl, source_file, baseprice, listprice, classification from initial_pricing ip where classification in ('UPDATE','SPECIAL_PRICING')),
PRICE_VARIANCE_ALERT AS (select prod, vendprod, prodline, arpvendno, avgcost, qtyonhand, unitbuy, original_cost, New_Repl, baseprice, listprice, source_file, 'PRICE_VARIANCE_ALERT' AS alert from PRIMARYQUERY where 
	((unitbuy IS NOT NULL
	AND CAST(unitbuy AS REAL) > 0)
	AND CAST(New_Repl AS REAL) >= CAST(original_cost AS REAL) * 1.15)  --New_Repl is 15% + or more than original cost on VPs
	--ADD ADDITIONAL PRICE_VARIANCE_ALERT qualifications here, later, if needed
	),
DEFERRED_REPRICE_ALERT AS (SELECT prod, vendprod, prodline, arpvendno, avgcost, qtyonhand, unitbuy, original_cost, New_Repl, baseprice, listprice, source_file, 'DEFERRED_REPRICE_ALERT' AS alert FROM PRIMARYQUERY WHERE 
    classification in ('UPDATE','SPECIAL_PRICING')
    AND
	(CAST(qtyonhand AS REAL) > 0
	AND CAST(baseprice AS REAL) <= avgcost * 1.25)
	--ADD ADDITIONAL DEFERRED_REPRICE_ALERT qualifications here, later, if needed
	),
PREEXISTING_PRICE_RISK_ALERT AS (select prod, vendprod, prodline, arpvendno, avgcost, qtyonhand, unitbuy, replcost AS original_cost, replcost AS New_Repl, baseprice, listprice, NULL AS source_file, 'PREEXISTING_PRICE_RISK_ALERT' AS alert 
	from csdpdata where
	prodline NOT IN ('TRQUOT','RUNQUO','GASCOR')
	AND CAST(arpvendno as int) < 999
	AND NOT (CAST(replcost as REAL)=CAST(baseprice AS REAL) AND CAST(replcost as REAL)=CAST(listprice AS REAL) AND (CAST(replcost as REAL)=60 OR CAST(replcost as REAL)=55)) -- excludes core products
	AND prodline not like '%LK'
	AND
	prod not in (select prod from initial_pricing where classification in ('UPDATE','SPECIAL_PRICING'))
	AND
		(CAST(qtyonhand AS REAL) > 0
		AND CAST(baseprice AS REAL) <= avgcost * 1.25)),
NO_MATCH_ALERT AS (SELECT prod, vendprod, prodline, arpvendno, avgcost, qtyonhand, unitbuy, original_cost, New_Repl, baseprice, listprice, source_file, 'NO_MATCH_ALERT' AS alert from initial_pricing ip where classification = 'NO_MATCH'),
NO_CHANGE_ALERT AS (SELECT prod, vendprod, prodline, arpvendno, avgcost, qtyonhand, unitbuy, original_cost, New_Repl, baseprice, listprice, source_file, 'NO_CHANGE_ALERT' AS alert from initial_pricing ip where File_Vendor = '999' and classification not in ('UPDATE', 'SPECIAL_PRICING', 'NO_MATCH')),
PRODUCT_LINE_ALERT AS (SELECT prod, vendprod, prodline, arpvendno, avgcost, qtyonhand, unitbuy, original_cost, New_Repl, baseprice, listprice, source_file, 'PRODUCT_LINE_ALERT' AS alert from initial_pricing ip where File_Vendor = '999' and classification in ('UPDATE', 'SPECIAL_PRICING') AND prodline IN ('WCELP','WCPROM','WPMLP'))
{"," if include_vendor_exception else ""}
{vendor_exception_cte}
SELECT * from PRICE_VARIANCE_ALERT
UNION ALL
SELECT * FROM DEFERRED_REPRICE_ALERT
UNION ALL
SELECT * FROM PREEXISTING_PRICE_RISK_ALERT
UNION ALL
SELECT * FROM NO_MATCH_ALERT
UNION ALL
SELECT * FROM NO_CHANGE_ALERT
{vendor_exception_union}
Order by source_file, prod;"""