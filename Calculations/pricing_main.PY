import os
import sqlite3
import pandas as pd
from datetime import datetime
import random
import string
from openpyxl import load_workbook
from config import PricingCalculation
from pricing_calc_functions import *
from pricing_queries import INITIAL_PRICING_SQL


# ==================================================
# Queries - combine / simplify and move to queries file later
# ==================================================


NO_MATCH_999_MISC_SQL = """
SELECT prod as prod, null as vendprod, null as prodline, null as arpvendno, null as original_cost, New_Repl, Null as baseprice, New_List as listprice, source_file AS source_file, 'No match' as reason from vendorpricing
WHERE (prod not in (select prod from csdpdata) and prod not in (select lookup_prod from csdpdata))
AND File_Vendor = 999
"""
# No_Change query may be problematic

NO_CHANGE_SQL = """
    -- ==========================================================
    -- STAGE 1: PREP CSD + VENDOR DATA
    -- filtered_vendor = vendor rows with valid New_Repl (ignore blank vendor updates)
    -- csdp_prep = normalize CSD data and cast replcost as numeric
    -- ==========================================================
WITH filtered_vendor AS 
    ( SELECT * FROM vendorpricing WHERE New_Repl IS NOT NULL ), 
csdp_prep AS 
    ( SELECT *, CAST(replcost AS NUMERIC) AS original_cost FROM csdpdata ), 
joined AS 
    -- ==========================================================
    -- STAGE 2: KEY JOIN BETWEEN CSD DATA AND VENDOR PRICING
    --
    -- Purpose:
    --   - Match each CSD item to the relevant vendor pricing row
    --   - Allow vendor matches by lookup_prod OR prod
    --   - Attach new list / new cost / prod line rules / vendor exclusions
    --
    -- lookup_priority:
    --   1 = lookup_prod match (preferred)
    --   2 = direct prod match (fallback)
    --   The UPDATE and EXCEPTIONS outputs use this to pick best row
    --
    -- IMPORTANT:
    --   Changing join logic affects ALL downstream buckets:
    --   - NO_MATCH
    --   - NO_CHANGE
    --   - SPECIAL_PRICING_APPLIES
    --   - UPDATES
    --   - PRICING_EXCEPTIONS
    -- ==========================================================
    ( SELECT 
          c.arpvendno, c.prod, c.vendprod, c.prodline, c.unitbuy, c.original_cost,
          v.New_List, v.New_Repl, v.Prod_lines, v.Dat_effect, v.Update_Pricing_On_Decrease, v.source_file, v.File_Vendor,
          CASE WHEN v.prod = c.lookup_prod THEN 1 ELSE 2 END AS lookup_priority
      FROM csdp_prep c 
      INNER JOIN filtered_vendor v  --edited here to attempt to fix issue
        ON v.Vendor = c.arpvendno 
       AND (v.prod = c.lookup_prod OR v.prod = c.prod) 
    ), 
final_calc AS 
    -- ==========================================================
    -- STAGE 3: PRICE CALCULATIONS + REASONS
    --
    -- Purpose:
    --   - Compute new vendor list + new cost with unitbuy fallback logic
    --   - Determine exclusion reason:
    --       • Within 2¢ (no real change)
    --       • Excluded by Prod_lines rules
    --       • Excluded by prodline_excl (special 999 vendor logic)
    --       • Excluded by part_rules table
    --
    -- NOTE:
    --   Everything in this CTE is a CANDIDATE for the EXCEPTIONS export
    --   unless it later qualifies for UPDATES.
    -- ==========================================================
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
                -- REASON LOGIC NOTES:
                --   The reason assigned here explains WHY an item is not eligible for UPDATE.
                --   EXCEPTION rows use this reasoning directly when exported.
                --
                --   If this logic becomes too broad, parts can be incorrectly excluded.
                --   If it is too narrow, parts will move into UPDATE when they shouldn't.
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
    -- ==========================================================
    -- STAGE 4: PICK BEST LOOKUP MATCH
    --
    -- Purpose:
    --   - If both lookup_prod and prod matches exist, choose the best using
    --     lookup_priority (ROW_NUMBER window function).
    --   - Only commercial vendor '999' data is used for this export.
    --
    -- Output:
    --   Special Pricing / Exceptions rows for vendor 999 only.
    -- ==========================================================
SELECT prod, vendprod, prodline, arpvendno, original_cost, New_Repl, '' AS baseprice, '' AS listprice, source_file, reason
FROM (
    SELECT f.prod, f.vendprod, f.prodline, f.arpvendno, original_cost, New_Repl, source_file, reason,
           ROW_NUMBER() OVER (PARTITION BY prod, arpvendno ORDER BY lookup_priority) AS rn
    FROM final_calc f where source_file like '999%'
) 
WHERE rn = 1
"""

SPECIAL_PRICING_APPLIES_SQL = """
WITH filtered_vendor AS 
        ( SELECT * FROM vendorpricing WHERE New_Repl IS NOT NULL ), 
    csdp_prep AS 
        ( SELECT *, CAST(replcost AS NUMERIC) AS original_cost FROM csdpdata ), 
    joined AS 
        ( SELECT 
            c.arpvendno, c.prod, c.vendprod, c.prodline, c.unitbuy, c.original_cost, v.New_List, v.New_Repl, v.Prod_lines, v.Dat_effect, v.Update_Pricing_On_Decrease,  v.Source_file,
            CASE 
                WHEN v.prod = c.lookup_prod THEN 1 ELSE 2 END AS lookup_priority FROM csdp_prep c 
        LEFT JOIN filtered_vendor v ON v.Vendor = c.arpvendno AND (v.prod = c.lookup_prod OR v.prod = c.prod) ), 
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
         OR ',' || Prod_lines || ',' LIKE '%,' || prodline || ',%'))
    ,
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
            WHEN r.Alt_base_mult IS NOT NULL OR r.Alt_list_mult IS NOT NULL OR r.Min_List IS NOT NULL OR upper(r.Update_repl_only) = 'Y'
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

UPDATES_SQL = """
WITH filtered_vendor AS 
        ( SELECT * FROM vendorpricing WHERE New_Repl IS NOT NULL ), 
    csdp_prep AS 
        ( SELECT *, CAST(replcost AS NUMERIC) AS original_cost FROM csdpdata ), 
    joined AS 
        ( SELECT 
            c.arpvendno, c.prod, c.vendprod, c.prodline, c.unitbuy, c.original_cost, v.New_List, v.New_Repl, v.Prod_lines, v.Dat_effect, v.Update_Pricing_On_Decrease, v.File_Vendor,
            CASE 
                WHEN v.prod = c.lookup_prod THEN 1 ELSE 2 END AS lookup_priority FROM csdp_prep c 
        LEFT JOIN filtered_vendor v ON v.Vendor = c.arpvendno AND (v.prod = c.lookup_prod OR v.prod = c.prod) ), 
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

FAILSAFE_SQL = """
 SELECT prod AS prod, null as vendprod, null as arpvendno, null as original_cost, New_Repl, Null as baseprice, New_List as listprice, source_file AS source_file, 'unknown failure' as reason
            FROM vendorpricing 
            WHERE File_Vendor = 999
"""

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




# ==================================================
# MAIN PROCESS
# ==================================================
def main():
    os.makedirs(PricingCalculation.OUTPUT_DIR, exist_ok=True)

    log_file = os.path.join(PricingCalculation.OUTPUT_DIR, "pricing upload log.xlsx")

    # Ensure output directory exists
    os.makedirs(PricingCalculation.OUTPUT_DIR, exist_ok=True)

    conn = sqlite3.connect(PricingCalculation.PricingCalculation.DB_FILE)

    # 1) Load mapping file sheets
    load_pricing_multipliers(conn, PricingCalculation.MAPPING_FILE, "PRICING MULTIPLIERS")
    load_part_rules(conn, PricingCalculation.MAPPING_FILE, "PART SPECIFIC RULES")
    load_prodline_excl(conn, PricingCalculation.MAPPING_FILE, "PRODUCT LINE EXCEPTIONS")
    reindex_all(conn)


     # 2) Run SQL queries + export
    results = {}

    run_query_to_table(conn, INITIAL_PRICING_SQL, "initial_pricing", index_cols=[["prod", "arpvendno"]])

    no_match_df = run_query_to_df(conn, NO_MATCH_999_MISC_SQL)  # get as DataFrame
    no_change_df = run_query_to_df(conn, NO_CHANGE_SQL)
    special_pricing_df = run_query_to_df(conn, SPECIAL_PRICING_APPLIES_SQL)
    
    # ==========================================================
    # PRICE UPDATES – DEFINITIVE PRICE CHANGES
    #
    # Any item appearing here will NOT appear in Pricing_Exceptions.
    # This is enforced by excluding all prod/vendor combos in this dataframe
    # from the exceptions export.
    #
    # If something appears in updates_df, it is considered a GOOD UPDATE
    # and overrides all other buckets.
    # ==========================================================
    results["updates"] = run_query_to_df(conn, UPDATES_SQL)
    if results["updates"] is not None:
    
        final_df = results["updates"]
    
     # Combine into one DataFrame
     # ==========================================================
    # EXCEPTIONS ASSEMBLY
    #
    # Rules:
    #   - NO_MATCH = item had no vendor pricing row at all
    #   - NO_CHANGE = vendor update exists but results in no meaningful price change
    #   - SPECIAL_PRICING = vendor 999 special rules prevent update
    #
    # IMPORTANT:
    #   Items that qualify for UPDATE do NOT appear here.
    #   This is enforced later by an anti-join against updates_df
    #   before exporting Pricing_Exceptions.
    # ==========================================================
    combined_df = pd.concat(
        [no_match_df, no_change_df, special_pricing_df], ignore_index=True
    )

    # Optionally add a timestamp column for this batch
    combined_df['Run_TS'] = datetime.now().strftime("%m/%d/%Y %H:%M:%S")

    # Export to one Excel file (single sheet)
    # date_str = datetime.now().strftime("%y%m%d_%H%M%S")
    # filename = f"Pricing_Exceptions_{date_str}.xlsx"
    # export_path = os.path.join(PricingCalculation.OUTPUT_DIR, filename)
    # combined_df.to_excel(export_path, index=False, sheet_name="Pricing Exceptions")
    # print(f"✅ Combined export written to {export_path}")
    # l@@K above

    # Unique 12-char filename
    date_str = datetime.now().strftime("%y%m")  # YYMM
    rand_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    filename = f"{date_str}{rand_str}.csv"
    export_path = os.path.join(PricingCalculation.OUTPUT_DIR, filename)



    # ==================================================
    # Logging / Excel-based export log
    # ==================================================

    # Ensure log folder exists
    os.makedirs(PricingCalculation.OUTPUT_DIR, exist_ok=True)

    # Collect all ARP vendnos impacted in this run
    arpvendnos_impacted = final_df['arpvendno'].dropna().unique().tolist() if 'arpvendno' in final_df.columns else []
    arpvendnos_str = ", ".join(map(str, sorted(arpvendnos_impacted)))

    # Generate log entry
    log_entry = {
        "File_Name": filename,
        "File_Creation_TS": datetime.now().strftime("%m/%d/%Y %H:%M:%S"),
        "ARP_Vendnos": arpvendnos_str,
        "Update_Count": len(final_df),
        "Min_Effective_Date": final_df['effective_dt'].min() if 'effective_dt' in final_df.columns else '',
        "Max_Effective_Date": final_df['effective_dt'].max() if 'effective_dt' in final_df.columns else '',
        "Notes": ""
    }

    # Append or create Excel log
    if os.path.exists(log_file):
        log_df = pd.read_excel(log_file)
        log_df = pd.concat([log_df, pd.DataFrame([log_entry])], ignore_index=True)
    else:
        log_df = pd.DataFrame([log_entry])

    # Save log
    log_df.to_excel(log_file, index=False)

    # Optional: Auto-fit columns using openpyxl
    try:
        from openpyxl import load_workbook
        from openpyxl.utils import get_column_letter

        wb = load_workbook(log_file)
        ws = wb.active

        for col in ws.columns:
            max_length = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                try:
                    max_length = max(max_length, len(str(cell.value)))
                except:
                    pass
            ws.column_dimensions[col_letter].width = max_length + 2  # padding

        wb.save(log_file)
    except Exception as e:
        print(f"Could not auto-fit columns: {e}")

        
        conn.close()
        print("🎯 Done.")
        return final_df
    
    final_dfexp = final_df.drop(columns=['arpvendno'], errors='ignore')
    # ============================================================
    # Supplemental Export: AvgCost Close to ReplCost Items
    # ============================================================

    # Run supplemental query (uses same SQLite connection "conn")
    avgcost_df = pd.read_sql_query(AVGCOST_CLOSE_TO_REPL_SQL, conn)

    if not avgcost_df.empty:

        # ---------------------------------------------
        # 1. Create randomized file name
        # ---------------------------------------------
        supplemental_date = datetime.now().strftime("%y%m")
        supplemental_rand = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
        supplemental_filename = f"{supplemental_date}{supplemental_rand}.csv"
        supplemental_path = os.path.join(PricingCalculation.OUTPUT_DIR, supplemental_filename)

        # ---------------------------------------------
        # 2. Export CSV
        # ---------------------------------------------
        avgcost_df.to_csv(supplemental_path, index=False)
        print(f"📄 Supplemental export written to {supplemental_path}")

        # ---------------------------------------------
        # 3. Log entry (same structure as main log)
        # ---------------------------------------------
        # Try to capture vendor numbers if present
        if "arpvendno" in avgcost_df.columns:
            vendnos = sorted(avgcost_df["arpvendno"].dropna().unique())
            vendno_str = ", ".join(map(str, vendnos))
        else:
            vendno_str = ""

        supplemental_log = {
            "File_Name": supplemental_filename,
            "File_Creation_TS": datetime.now().strftime("%m/%d/%Y %H:%M:%S"),
            "ARP_Vendnos": vendno_str,
            "Update_Count": len(avgcost_df),
            "Min_Effective_Date": avgcost_df["effective_dt"].min() if "effective_dt" in avgcost_df.columns else "",
            "Max_Effective_Date": avgcost_df["effective_dt"].max() if "effective_dt" in avgcost_df.columns else "",
            "Notes": "Automatically generated: items with avg cost close to repl cost"
        }

        # Append to log file
        if os.path.exists(log_file):
            log_df = pd.read_excel(log_file)
            log_df = pd.concat([log_df, pd.DataFrame([supplemental_log])], ignore_index=True)
        else:
            log_df = pd.DataFrame([supplemental_log])

        log_df.to_excel(log_file, index=False)

        # ---------------------------------------------
        # 4. Write text summary file
        # ---------------------------------------------
        txt_filename = f"cost_adj_for_replcost_equal_avgcost_{datetime.now().strftime('%m%d%y')}.txt"
        txt_path = os.path.join(PricingCalculation.OUTPUT_DIR, txt_filename)

        with open(txt_path, "w") as f:
            f.write(f"Supplemental Cost Adjustment Export\n")
            f.write(f"Generated: {datetime.now().strftime('%m/%d/%Y %H:%M:%S')}\n")
            f.write(f"Export File: {supplemental_filename}\n")
            f.write(f"Item Count: {len(avgcost_df)}\n\n")
            f.write("Updated Items:\n")
            for prod in avgcost_df["prod"].tolist():
                f.write(f"{prod}\n")

        print(f"📝 Summary text file written: {txt_path}")

    # Export CSV
    final_dfexp.to_csv(export_path, index=False)
    print(f"✅ Main export written to {export_path}")

    # ==================================================
    # Exceptions export (with failsafe added)
    # ==================================================

    # Load all exception sources
    no_match_df = run_query_to_df(conn, NO_MATCH_999_MISC_SQL)
    no_change_df = run_query_to_df(conn, NO_CHANGE_SQL)
    special_pricing_df = run_query_to_df(conn, SPECIAL_PRICING_APPLIES_SQL)
    failsafe_df = run_query_to_df(conn, FAILSAFE_SQL)

    # Combine exceptions
    combined_df = pd.concat([no_match_df, no_change_df, special_pricing_df], ignore_index=True)

    # Normalize
    combined_df = normalize_prod(combined_df)
    final_df    = normalize_prod(final_df)
    failsafe_df = normalize_prod(failsafe_df) if failsafe_df is not None else None

    # Anti-join on 'prod' only
    if not final_df.empty and not combined_df.empty:
        combined_df = combined_df.merge(
            final_df[['prod']].drop_duplicates(),
            on='prod',
            how='left',
            indicator=True
        )
        combined_df = combined_df[combined_df['_merge'] == 'left_only'].drop(columns=['_merge'])

    # ==========================================================
    # EXPORT 1: PRICING UPDATES
    #
    # Feed: updates_df (cleaned + deduped)
    # Destination: Excel Pricing_Updates sheet
    #
    # If a part is in this file, its price WILL CHANGE.
    # Downstream systems consume this as authoritative.
    # ==========================================================
    if failsafe_df is not None and not final_df.empty:
        failsafe_df = failsafe_df.merge(
            final_df[['prod']].drop_duplicates(),
            on='prod',
            how='left',
            indicator=True
        )
        failsafe_df = failsafe_df[failsafe_df['_merge'] == 'left_only'].drop(columns=['_merge'])

    # Combine exceptions
    combined_exceptions = pd.concat([combined_df, failsafe_df], ignore_index=True) if failsafe_df is not None else combined_df
    # exceptions end

    # ==========================================================
    # EXPORT 2: PRICING EXCEPTIONS
    #
    # Export Source:
    #   combined_df
    #       MINUS any prod/vendor combos that appear in updates_df
    #
    # Logic Summary:
    #   • If UPDATE applies → row belongs ONLY in Pricing_Updates
    #   • Otherwise → row belongs in Pricing_Exceptions
    #
    # Exceptions file is diagnostic—explains WHY there is no update.
    # ==========================================================
    exceptions_filename = f"Pricing_Exceptions_{date_str}{rand_str}.xlsx"
    exceptions_path = os.path.join(PricingCalculation.OUTPUT_DIR, exceptions_filename)
    combined_exceptions.to_excel(exceptions_path, index=False, sheet_name="Pricing Exceptions")
    print(f"✅ Combined exceptions export written: {exceptions_path}")


    conn.close()


    # Remove duplicate prod values
    remove_duplicate_prods_in_excel(exceptions_path, prod_col_name='prod')


    print("🎯 Done.")
    
    return final_df



if __name__ == "__main__":
    main()

