"""
Pricing Updates Query
====================
SQL for generating main pricing updates.
"""

def get_updates_sql():
    """
    Main pricing updates query.
    
    Returns items that qualify for price updates:
    - Price change > 2 cents
    - Product line matches vendor rules
    - Not excluded by part rules or product line exclusions
    - Applies vendor list handling rules
    - Calculates base price, list price, and replacement cost
    
    Returns:
        str: SQL query
    """
    return """
WITH filtered_vendor AS 
        ( SELECT * FROM vendorpricing WHERE New_Repl IS NOT NULL ), 
    csdp_prep AS 
        ( SELECT *, CAST(replcost AS NUMERIC) AS original_cost FROM csdpdata ), 
    joined AS 
        ( SELECT 
            c.arpvendno, c.prod, c.vendprod, c.prodline, c.unitbuy, c.original_cost, 
            v.New_List, v.New_Repl, v.Prod_lines, v.Dat_effect, v.Update_Pricing_On_Decrease, 
            v.File_Vendor,
            CASE 
                WHEN v.prod = c.lookup_prod THEN 1 ELSE 2 END AS lookup_priority 
        FROM csdp_prep c 
        LEFT JOIN filtered_vendor v ON v.Vendor = c.arpvendno 
            AND (v.prod = c.lookup_prod OR v.prod = c.prod) 
        ), 
repl_calc AS (
    SELECT *,
        -- Unified division rule (based on cost logic only)
        CASE
            WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> ''
                 AND CAST(unitbuy AS NUMERIC) > 1
                 AND ABS((New_Repl / CAST(unitbuy AS NUMERIC)) - original_cost)
                     < ABS(New_Repl - original_cost)
            THEN 1
            ELSE 0
        END AS should_divide,
        -- List price: follow the same rule as cost
        CASE
            WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> ''
                 AND CAST(unitbuy AS NUMERIC) > 1
                 AND ABS((New_Repl / CAST(unitbuy AS NUMERIC)) - original_cost)
                     < ABS(New_Repl - original_cost)
            THEN ROUND(New_List / CAST(unitbuy AS NUMERIC), 2)
            ELSE ROUND(New_List, 2)
        END AS new_vend_list_per_unit,
        -- Cost: same division rule
        CASE
            WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> ''
                 AND CAST(unitbuy AS NUMERIC) > 1
                 AND ABS((New_Repl / CAST(unitbuy AS NUMERIC)) - original_cost)
                     < ABS(New_Repl - original_cost)
            THEN ROUND(New_Repl / CAST(unitbuy AS NUMERIC), 2)
            ELSE ROUND(New_Repl, 2)
        END AS new_cost
    FROM joined
    WHERE 
    CASE
            WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> ''
                 AND CAST(unitbuy AS NUMERIC) > 1
                 AND ABS((New_Repl / CAST(unitbuy AS NUMERIC)) - original_cost)
                     < ABS(New_Repl - original_cost)
            THEN ABS(ROUND(New_Repl / CAST(unitbuy AS NUMERIC), 2) - original_cost)
            ELSE ABS(ROUND(New_Repl, 2) - original_cost)
        END > 0.02
    AND (Prod_lines IS NULL OR Prod_lines = '' 
         OR ',' || Prod_lines || ',' LIKE '%,' || prodline || ',%')
    AND NOT (prodline in (select * from prodline_excl) AND File_Vendor = '999')
),
pricing_calc AS (
    SELECT r.*,
           -- Base Price Mapping
           CASE
               WHEN new_cost < 1.5 THEN ROUND(new_cost*p."B-0.01-1.49",2)
               WHEN new_cost < 5 THEN ROUND(new_cost*p."B-1.5-4.99",2)
               WHEN new_cost < 50 THEN ROUND(new_cost*p."B-5-49.99",2)
               WHEN new_cost < 75 THEN ROUND(new_cost*p."B-50-74.99",2)
               WHEN new_cost < 100 THEN ROUND(new_cost*p."B-75-99.99",2)
               WHEN new_cost < 500 THEN ROUND(new_cost*p."B-100-499.99",2)
               WHEN new_cost < 1000 THEN ROUND(new_cost*p."B-500-999.99",2)
               ELSE ROUND(new_cost*p."B-1000-999999",2)
           END AS baseprice,
           -- List Price Mapping
           CASE
               WHEN new_cost < 5 THEN ROUND(new_cost*p."L-0.01-4.99",2)
               WHEN new_cost < 50 THEN ROUND(new_cost*p."L-5-49.99.1",2)
               WHEN new_cost < 75 THEN ROUND(new_cost*p."L-50-74.99.1",2)
               ELSE ROUND(new_cost*p."L-75-99999",2)
           END AS listprice,
           "Vendor List Handling" AS vendlisthandling,
           ROW_NUMBER() OVER (PARTITION BY r.prod, r.arpvendno ORDER BY r.lookup_priority) AS rn
    FROM repl_calc r
    LEFT JOIN pricing_map p ON p.Vendor = r.arpvendno
)
SELECT p.prod,
'' AS whse,
strftime('%m/%d', CURRENT_DATE) || '/' || substr(strftime('%Y', CURRENT_DATE), 3, 2) AS effective_dt,
CASE WHEN baseprice is null then ''
	WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost then ''
	WHEN upper(r.Update_repl_only) = 'Y' THEN ''
	ELSE 'N'
END as base_type,
CASE WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost
	then ''
	WHEN upper(r.Update_repl_only) = 'Y' THEN ''
	WHEN r.Alt_base_mult is not null THEN new_cost * r.Alt_base_mult
	ELSE p.baseprice 
END AS baseprice,
CASE WHEN listprice is null then ''
	WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost then ''
	WHEN upper(r.Update_repl_only) = 'Y' THEN ''
	ELSE 'N'
END as list_type,
CASE 
    WHEN
        (
            CASE
                WHEN r.Min_List is not null
                     AND (
                        CASE
                            WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost THEN ''
                            WHEN upper(r.Update_repl_only) = 'Y' THEN ''
                            WHEN r.Alt_list_mult is not null THEN r.Alt_list_mult * new_cost
                            WHEN PRODLINE like '%CORE' THEN p.listprice
                            WHEN p.vendlisthandling IS NULL THEN p.listprice
                            WHEN new_vend_list_per_unit = 0 THEN p.listprice
                            WHEN p.vendlisthandling = 'list_or_base1.1' THEN
                                CASE
                                    WHEN new_vend_list_per_unit IS NULL or new_vend_list_per_unit = '' THEN p.listprice
                                    WHEN new_vend_list_per_unit < p.baseprice THEN p.baseprice * 1.1
                                    ELSE new_vend_list_per_unit
                                END
                            WHEN p.vendlisthandling = 'take_min' THEN
                                CASE 
                                    WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = 0 THEN p.listprice
                                    WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> '' AND CAST(unitbuy AS NUMERIC) > 1 THEN 
                                        MIN(
                                            new_vend_list_per_unit * CAST(unitbuy AS NUMERIC),
                                            p.listprice * CAST(unitbuy AS NUMERIC)
                                        ) / CAST(unitbuy AS NUMERIC)
                                    ELSE 
                                        MIN(new_vend_list_per_unit, p.listprice)
                                END
                            ELSE 'UNKNOWN LIST HANDLING!'
                        END
                     ) < r.Min_List
                THEN r.Min_List
                ELSE
                    CASE
                        WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost THEN ''
                        WHEN upper(r.Update_repl_only) = 'Y' THEN ''
                        WHEN r.Alt_list_mult IS NOT NULL THEN r.Alt_list_mult * new_cost
                        WHEN PRODLINE like '%CORE' THEN p.listprice
                        WHEN p.vendlisthandling IS NULL THEN p.listprice
                        WHEN new_vend_list_per_unit = 0 THEN p.listprice
                        WHEN p.vendlisthandling = 'list_or_base1.1' THEN
                            CASE
                                WHEN new_vend_list_per_unit IS NULL or new_vend_list_per_unit = '' THEN p.listprice
                                WHEN new_vend_list_per_unit < p.baseprice THEN p.baseprice * 1.1
                                ELSE new_vend_list_per_unit
                            END
                        WHEN p.vendlisthandling = 'take_min' THEN
                            CASE 
                                WHEN new_vend_list_per_unit IS NULL THEN p.listprice
                                ELSE MIN(new_vend_list_per_unit, p.listprice)
                            END
                        ELSE 'UNKNOWN LIST HANDLING!'
                    END
            END
        ) < p.baseprice
    THEN ROUND(p.baseprice * 1.1,2)
    ELSE
        CASE
            WHEN r.Min_List is not null
                 AND (
                    CASE
                        WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost THEN ''
                        WHEN upper(r.Update_repl_only) = 'Y' THEN ''
                        WHEN r.Alt_list_mult is not null THEN r.Alt_list_mult * new_cost
                        WHEN PRODLINE like '%CORE' THEN p.listprice
                        WHEN p.vendlisthandling IS NULL THEN p.listprice
                        WHEN new_vend_list_per_unit = 0 THEN p.listprice
                        WHEN p.vendlisthandling = 'list_or_base1.1' THEN
                            CASE
                                WHEN new_vend_list_per_unit IS NULL or new_vend_list_per_unit = '' THEN p.listprice
                                WHEN new_vend_list_per_unit < p.baseprice THEN p.baseprice * 1.1
                                ELSE new_vend_list_per_unit
                            END
                        WHEN p.vendlisthandling = 'take_min' THEN
                            CASE 
                                WHEN new_vend_list_per_unit IS NULL OR new_vend_list_per_unit = 0 THEN p.listprice
                                WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> '' AND CAST(unitbuy AS NUMERIC) > 1 THEN 
                                    MIN(
                                        new_vend_list_per_unit * CAST(unitbuy AS NUMERIC),
                                        p.listprice * CAST(unitbuy AS NUMERIC)
                                    ) / CAST(unitbuy AS NUMERIC)
                                ELSE 
                                    MIN(new_vend_list_per_unit, p.listprice)
                            END
                        ELSE 'UNKNOWN LIST HANDLING!'
                    END
                 ) < r.Min_List
            THEN r.Min_List
            ELSE
                CASE
                    WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost THEN ''
                    WHEN upper(r.Update_repl_only) = 'Y' THEN ''
                    WHEN r.Alt_list_mult IS NOT NULL THEN r.Alt_list_mult * new_cost
                    WHEN PRODLINE like '%CORE' THEN p.listprice
                    WHEN PRODLINE = 'WPVP' THEN
                        CASE
                            WHEN new_vend_list_per_unit IS NULL or new_vend_list_per_unit = '' THEN p.listprice
                            ELSE new_vend_list_per_unit
                        END   
                    WHEN p.vendlisthandling IS NULL THEN p.listprice
                    WHEN new_vend_list_per_unit = 0 THEN p.listprice
                    WHEN p.vendlisthandling = 'list_or_base1.1' THEN
                        CASE
                            WHEN new_vend_list_per_unit IS NULL or new_vend_list_per_unit = '' THEN p.listprice
                            WHEN new_vend_list_per_unit < p.baseprice THEN p.baseprice * 1.1
                            ELSE new_vend_list_per_unit
                        END
                    WHEN p.vendlisthandling = 'take_min' THEN
                        CASE 
                            WHEN new_vend_list_per_unit IS NULL THEN p.listprice
                            ELSE MIN(new_vend_list_per_unit, p.listprice)
                        END
                    ELSE 'UNKNOWN LIST HANDLING!'
                END
        END
END AS listprice,
CASE WHEN new_cost is null then ''
	ELSE 'N'
END as repl_type,
p.new_cost AS replcost,
'' AS stand_type,
'' AS stand_price,
'U' AS method,
5 as target, arpvendno
FROM pricing_calc p
LEFT JOIN part_rules r on r."Internal Prod" = p.prod
WHERE rn = 1 and r.Exclude is null
"""

def get_avgcost_sql():
    """
    Average cost close to replacement cost adjustments.
    
    Identifies parts where:
    - avgcost is within 2.5% of replcost
    - Part has Avg_cost_hold flag set in part_rules
    - New vendor pricing equals current replcost (no change)
    
    Generates price updates based on current replcost to maintain
    proper pricing when avgcost catches up to replcost.
    
    Returns:
        str: SQL query
    """
    return """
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
            WHEN j.valid_vendor_match = 0 THEN replcost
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
      AND (j.New_Repl is null or j.New_Repl = j.replcost)
)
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
    5 AS target,
    parts.arpvendno
FROM parts
LEFT JOIN pricing_map p
    ON p.Vendor = parts.arpvendno
"""