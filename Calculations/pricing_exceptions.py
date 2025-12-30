"""
Pricing Exceptions Queries
==========================
SQL for generating pricing exception reports.
"""

def get_no_match_sql():
    """
    No match exceptions - items not found in system.
    
    Returns vendor 999 (commercial) items that don't exist
    in csdpdata (neither as prod nor lookup_prod).
    
    Returns:
        str: SQL query
    """
    return """
SELECT 
    prod as prod, 
    null as vendprod, 
    null as prodline, 
    null as arpvendno, 
    null as original_cost, 
    New_Repl, 
    Null as baseprice, 
    New_List as listprice, 
    source_file AS source_file, 
    'No match' as reason 
FROM vendorpricing
WHERE (prod not in (select prod from csdpdata) 
       and prod not in (select lookup_prod from csdpdata))
AND File_Vendor = 999
"""


def get_no_change_sql():
    """
    No change exceptions - price change too small or excluded.
    
    Items where:
    - Price change is within 2 cents (no meaningful change)
    - Product line doesn't match vendor rules
    - Excluded by part rules
    
    Only includes vendor 999 items.
    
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
          v.source_file, v.File_Vendor,
          CASE WHEN v.prod = c.lookup_prod THEN 1 ELSE 2 END AS lookup_priority
      FROM csdp_prep c 
      INNER JOIN filtered_vendor v
        ON v.Vendor = c.arpvendno 
       AND (v.prod = c.lookup_prod OR v.prod = c.prod) 
    ), 
final_calc AS 
    ( SELECT j.*,
             CASE 
                 WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> '' 
                      AND ABS((New_List / unitbuy) - original_cost) < ABS(New_List - original_cost)
                 THEN ROUND(New_List / unitbuy, 2) 
                 ELSE ROUND(New_List, 2) 
             END AS new_vend_list, 
             CASE 
                 WHEN unitbuy IS NOT NULL AND TRIM(unitbuy) <> '' 
                      AND ABS((New_Repl / unitbuy) - original_cost) < ABS(New_Repl - original_cost)
                 THEN ROUND(New_Repl / unitbuy, 2) 
                 ELSE ROUND(New_Repl, 2) 
             END AS new_cost,
             CASE
                 WHEN ((unitbuy IS NOT NULL AND TRIM(unitbuy) <> '' 
                        AND ABS((New_Repl / unitbuy) - original_cost) <= 0.02)
                       OR (unitbuy IS NULL OR TRIM(unitbuy) = '' 
                        AND ABS(New_Repl - original_cost) <= 0.02))
                 THEN 'No price change (within 2¢)'
                 WHEN (Prod_lines IS NOT NULL AND Prod_lines <> '' 
                       AND ',' || Prod_lines || ',' NOT LIKE '%,' || prodline || ',%')
                 THEN 'Excluded by Prod_lines'
                 WHEN prodline in (select * from prodline_excl) AND File_Vendor = '999'
                 THEN 'Excluded by Prod_lines- misc specific'
                 ELSE 'Excluded by part_rules'
             END AS reason
      FROM joined j
      LEFT JOIN part_rules r ON r."Internal Prod" = j.prod
        WHERE upper(r.Exclude) = 'Y' 
        or
          ( (((unitbuy IS NOT NULL AND TRIM(unitbuy) <> '' 
                 AND ABS((New_Repl / unitbuy) - original_cost) <= 0.02)
             OR ((unitbuy IS NULL OR TRIM(unitbuy) = '' )
                 AND ABS(New_Repl - original_cost) <= 0.02))
            OR (Prod_lines IS NOT NULL AND Prod_lines <> '' 
                 AND ',' || Prod_lines || ',' NOT LIKE '%,' || prodline || ',%'))
            OR (prodline in (select * from prodline_excl) AND File_Vendor = '999')
          )
    ) 
SELECT prod, vendprod, prodline, arpvendno, original_cost, New_Repl, 
       '' AS baseprice, '' AS listprice, source_file, reason
FROM (
    SELECT f.prod, f.vendprod, f.prodline, f.arpvendno, original_cost, New_Repl, 
           source_file, reason,
           ROW_NUMBER() OVER (PARTITION BY prod, arpvendno ORDER BY lookup_priority) AS rn
    FROM final_calc f where source_file like '999%'
) 
WHERE rn = 1
"""


def get_special_pricing_sql():
    """
    Special pricing exceptions - vendor-specific rules apply.
    
    Items where special pricing rules prevent standard updates:
    - Alternative base/list multipliers
    - Minimum list prices
    - Vendor-specific list handling rules
    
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
            v.Source_file,
            CASE 
                WHEN v.prod = c.lookup_prod THEN 1 ELSE 2 END AS lookup_priority 
        FROM csdp_prep c 
        LEFT JOIN filtered_vendor v ON v.Vendor = c.arpvendno 
            AND (v.prod = c.lookup_prod OR v.prod = c.prod) 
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
         OR ',' || Prod_lines || ',' LIKE '%,' || prodline || ',%'))
    ,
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
           END AS baseprice,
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
SELECT
    p.prod,
    p.vendprod,
    p.prodline,
    p.arpvendno,
    p.original_cost,
    p.new_cost AS New_Repl,
    CASE WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost
        then ''
        WHEN upper(r.Update_repl_only) = 'Y' THEN ''
        WHEN r.Alt_base_mult is not null THEN new_cost * r.Alt_base_mult
        ELSE p.baseprice 
    END AS baseprice,
    CASE
        WHEN r.Min_List is not null
        AND (
        CASE
            WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost then ''
            WHEN upper(r.Update_repl_only) = 'Y' THEN ''
            WHEN r.Alt_list_mult is not null then r.Alt_list_mult * new_cost
            WHEN PRODLINE like '%CORE' THEN p.listprice
            WHEN p.vendlisthandling is NULL then p.listprice
            WHEN new_vend_list_per_unit = 0  then p.listprice
            WHEN p.vendlisthandling = 'list_or_base1.1' then
                CASE
                    WHEN new_vend_list_per_unit is null or new_vend_list_per_unit = '' THEN p.listprice
                    WHEN new_vend_list_per_unit < p.baseprice THEN p.baseprice*1.1
                    ELSE new_vend_list_per_unit
                END
            WHEN p.vendlisthandling = 'take_min' THEN 
                CASE WHEN new_vend_list_per_unit is null THEN p.listprice
                    ELSE MIN(new_vend_list_per_unit,p.listprice)
                END
            ELSE 'UNKNOWN LIST HANDLING!'
        END) < r.Min_List
        THEN r.Min_List
        ELSE
        CASE
            WHEN Update_Pricing_On_Decrease = 'N' and original_cost > new_cost then ''
            WHEN upper(r.Update_repl_only) = 'Y' THEN ''
            WHEN r.Alt_list_mult is not null then r.Alt_list_mult * new_cost
            WHEN PRODLINE like '%CORE' THEN p.listprice
            WHEN PRODLINE = 'WPVP' THEN
                CASE
                    WHEN new_vend_list_per_unit IS NULL or new_vend_list_per_unit = '' THEN p.listprice
                    ELSE new_vend_list_per_unit
                END   
            WHEN p.vendlisthandling is NULL then p.listprice
            WHEN new_vend_list_per_unit = 0  then p.listprice
            WHEN p.vendlisthandling = 'list_or_base1.1' then
                CASE
                    WHEN new_vend_list_per_unit is null or new_vend_list_per_unit = '' THEN p.listprice
                    WHEN new_vend_list_per_unit < p.baseprice THEN p.baseprice*1.1
                    ELSE new_vend_list_per_unit
                END
            WHEN p.vendlisthandling = 'take_min' THEN 
                CASE WHEN new_vend_list_per_unit is null THEN p.listprice
                    ELSE MIN(new_vend_list_per_unit,p.listprice)
                END
            ELSE 'UNKNOWN LIST HANDLING!'
        END
    END AS listprice,
    p.Source_file as source_file,
    TRIM(
        (CASE 
            WHEN r.Alt_base_mult IS NOT NULL OR r.Alt_list_mult IS NOT NULL 
                 OR r.Min_List IS NOT NULL OR upper(r.Update_repl_only) = 'Y'
            THEN 'part_rules ' ELSE '' END) ||
        (CASE 
            WHEN p.vendlisthandling IS NOT NULL 
            THEN 'vendlisthandling(' || p.vendlisthandling || ') ' ELSE '' END)
    ) AS reason
FROM pricing_calc p
LEFT JOIN part_rules r on r."Internal Prod" = p.prod
WHERE rn = 1 and r.Exclude is null AND (
    r.Alt_base_mult IS NOT NULL
    OR r.Alt_list_mult IS NOT NULL
    OR r.Min_List IS NOT NULL
    OR p.vendlisthandling IS NOT NULL)
"""


def get_failsafe_sql():
    """
    Failsafe exceptions - catch-all for vendor 999.
    
    Returns all vendor 999 items as a safety net.
    These get filtered out if they appear in updates.
    
    Returns:
        str: SQL query
    """
    return """
SELECT 
    prod AS prod, 
    null as vendprod, 
    null as arpvendno, 
    null as original_cost, 
    New_Repl, 
    Null as baseprice, 
    New_List as listprice, 
    source_file AS source_file, 
    'unknown failure' as reason
FROM vendorpricing 
WHERE File_Vendor = 999
"""