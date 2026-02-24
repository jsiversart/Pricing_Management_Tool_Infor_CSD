# ==================================================
# SQL QUERIES MODULE (sql_queries.py)
# ==================================================

#datalake getter to update csdpdata 
CSDPDATA_SQL = """
                WITH RankedRows AS (
                    SELECT
                        rr.whse,
                        CAST (rr.arpvendno AS INTEGER) as arpvendno,
                        rr.prod,
                        ic.descrip_1,
                        round(rr.baseprice,2) as baseprice,
                        round (rr.listprice,2) as listprice,
                        round(rr.replcost,2) as replcost,
                        rr.replcostdt,
                        rr.avgcost,
                        rr.vendprod,
                        CASE 
                            WHEN rr.vendprod is null or rr.vendprod in ('',' ','!999!') 
                            THEN rr.prod ELSE rr.vendprod 
                        END AS lookup_prod,
                        rr.qtyonhand,
                        rr.qtyonorder,
                        rr.prodline,
                        rr.usagerate,
                        rr.unitbuy,
                        ic.user1 AS WP_wise,
                        ic.user2 AS TR_returnable,
                        ic.brandcode,
                        ic.altprodgrp as Web_Cat,
                        Case when ic.descrip_2 like '%NO LONGER AVAILABLE%' THEN 'NLA'
                        	when ic.descrip_2 like '%REPLD BY' THEN 'SUPERSEDED'
                        	ELSE NULL
                        	END AS sup_status,
                        CASE when ic.prodtype in ('r','R') THEN 'Y'
                            ELSE 'N'
                            END AS Core_Flag,
                        ROW_NUMBER() OVER (
                            PARTITION BY rr.prod
                            ORDER BY CASE WHEN rr.whse = '25' THEN 1
                                    WHEN rr.whse = '50' THEN 2
                                    WHEN rr.whse = '13' THEN 3
                                    ELSE 4  END
                        ) AS RowNum
                    FROM
                        default.icsw rr
                    LEFT JOIN
                        default.icsp ic ON rr.prod = ic.prod
                    WHERE
                        rr.cono = 1
                ),
                CoWide AS (
                    SELECT
                        prod,
                        AVG(avgcost) AS cowide_avgcost,
                        SUM(qtyonhand) AS cowide_qtyonhand,
                        SUM(qtyonorder) AS cowide_qtyonord,
                        CASE 
                        WHEN COUNT(DISTINCT baseprice) = 1 
                        AND COUNT(DISTINCT listprice) = 1 
                        AND COUNT(DISTINCT replcost) = 1 
                        THEN 'yes'
                        ELSE 'no'
                    END AS consistent_pricing,
                    MAX(CASE WHEN whse = '25' THEN 'yes' ELSE 'no' END) AS in_whse_25,
                    MAX(CASE WHEN whse = '50' THEN 'yes' ELSE 'no' END) AS in_whse_50,
                    MAX(CASE WHEN whse = '13' THEN 'yes' ELSE 'no' END) AS in_whse_13
                    FROM
                        default.icsw
                    WHERE
                        whse NOT IN ('00', '01') and cono = 1
                    GROUP BY
                        prod
                ),
                ReturnableMetrics AS (
                    SELECT 
                    w.prod,
                    MAX(CASE WHEN w.whse = '25' THEN qtyonorder ELSE 0 END) AS "25_QOO",
                    MAX(CASE
                        WHEN w.whse = '25' AND w.prodline LIKE '%LK' AND w.qtyonhand <= 0 THEN 0
                        WHEN w.whse = '25' AND qtybo > 0 THEN qtybo + (usagerate * 6) - qtyonorder
                        WHEN w.whse = '25' AND ((usagerate * 6) - qtyonorder) < 1 THEN 0
                        WHEN w.whse = '25' THEN ((usagerate * 6) - qtyonorder)
                        ELSE 0
                    END) AS "returnable_qty_25",
                    MAX(CASE 
                        WHEN w.whse = '50' AND w.prodline LIKE '%LK' AND w.qtyonhand <= 0 THEN 0
                        WHEN w.whse = '50' AND qtybo > 0 THEN qtybo + (usagerate * 6) - qtyonorder
                        WHEN w.whse = '50' AND ((usagerate * 6) - qtyonorder + qtybo) < 1 THEN 0
                        WHEN w.whse = '50' THEN ((usagerate * 6) - qtyonorder + qtybo)
                        ELSE 0
                    END) AS "returnable_qty_50"
                FROM default.icsw w
                WHERE w.cono = 1
                GROUP BY 
                    w.prod
            ),
                Amz AS (SELECT
                    w.prod,
                    MAX(x.prod) AS Amazon_ID,
                    MAX(ao.avg_actfreight) AS Amz_avg_frt
                FROM
                    default.icsw w
                LEFT JOIN (
                    SELECT
                        l.shipprod, 
                        ROUND(AVG((h.totinvamt - h.totlineamt) / NULLIF(h.totqtyord, 0)), 2) AS avg_actfreight
                    FROM 
                        default.oeel l
                    LEFT JOIN 
                        default.oeeh h ON l.orderno = h.orderno AND l.cono = h.cono
                    WHERE 
                        l.cono = 1 
                        AND l.custno = 80000 
                        AND h.stagecd BETWEEN 2 AND 7
                        AND ((l.replcost = l.price AND l.replcost <> 60) OR l.replcost <> l.price)
                        AND h.orderno NOT IN (2571486)
                    GROUP BY 
                        l.shipprod
                ) ao ON w.prod = ao.shipprod
                LEFT JOIN default.icsec x 
                    ON w.prod = x.altprod 
                    AND w.cono = x.cono 
                    AND x.custno = 80000
                WHERE
                    w.cono = 1
                    AND LEFT(w.prod, 2) NOT IN ('IC', 'DC')
                    AND (x.prod IS NOT NULL OR ao.avg_actfreight IS NOT NULL)
                GROUP BY
                    w.prod)
                SELECT
                    RankedRows.*,
                    r.returnable_qty_25,
                    r.returnable_qty_50,
                    CoWide.cowide_avgcost, 
                    CoWide.cowide_qtyonhand,
                    CoWide.cowide_qtyonord,
                    CoWide.consistent_pricing,
                    CoWide.in_whse_25,
                    CoWide.in_whse_50,
                    CoWide.in_whse_13,
                    Amz.Amazon_ID,
                    Amz.Amz_avg_frt
                FROM
                    RankedRows
                LEFT JOIN
                    CoWide ON RankedRows.prod = CoWide.prod
                LEFT JOIN
                    Amz on RankedRows.prod = Amz.prod
                LEFT JOIN
                    ReturnableMetrics r on RankedRows.prod = r.prod
                WHERE
                    RowNum = 1
                ORDER BY
                    RankedRows.prod"""

CATALOG_QUERY = """
    select 
    prod AS PRODUCT,
    Description AS DESCRIPTION,
    '' AS LENGTH,
    '' AS WIDTH,
    '' AS HEIGHT,
    '' AS WEIGHT,
    Vendor AS "VENDOR NO",
    '' AS "BRAND CODE",
    '' AS "PRODUCT CAT",
    '' AS "WEBSITE CAT",
    WP_Wise AS "WP WISE",
    TR_Returnable AS "TR RETURNABLE",
    New_Repl AS "REPL COST",
    '' AS BASEPRICE,
    New_List AS LISTPRICE, 
    CASE WHEN
        cast(trim(Core_Value) as REAL) > 0 THEN 'Y' else ''
        END AS "CORE FLAG (Y)"
    FROM vendorpricing v
    WHERE 
        File_Vendor <> '999'
        AND cast(New_Repl as REAL) <> 0
        AND (Vendor in ('360','797','825')
            OR (Vendor = '775'
                    AND (
                            prod LIKE 'BAY%'
                        OR prod LIKE 'BLW%'
                        OR prod LIKE 'BNR%'
                        OR prod LIKE 'BRD%'
                        OR prod LIKE 'BRK%'
                        OR prod LIKE 'CHM%'
                        OR prod LIKE 'CNT%'
                        OR prod LIKE 'COL%'
                        OR prod LIKE 'COM%'
                        OR prod LIKE 'CPL%'
                        OR prod LIKE 'CPT%'
                        OR prod LIKE 'CTR%'
                        OR prod LIKE 'DHY%'
                        OR prod LIKE 'EXC%'
                        OR prod LIKE 'FAN%'
                        OR prod LIKE 'FUS%'
                        OR prod LIKE 'IGN%'
                        OR prod LIKE 'KIT%'
                        OR prod LIKE 'MOD%'
                        OR prod LIKE 'MOT%'
                        OR prod LIKE 'PNL%'
                        OR prod LIKE 'RLY%'
                        OR prod LIKE 'SEN%'
                        OR prod LIKE 'SFC%'
                        OR prod LIKE 'SFM%'
                        OR prod LIKE 'SWT%'
                        OR prod LIKE 'THT%'
                        OR prod LIKE 'VAL%'
                        OR prod LIKE 'WHL%'
                        OR prod LIKE 'WIR%'
                        )))
            AND prod not in (select lookup_prod from csdpdata)
            AND prod not in (select prod from csdpdata)
            AND prod not like '%VP'
            AND prod not like '%PK'
            AND (
                "VENDOR NO" <> '360'
                OR prod NOT LIKE '%B'
            )"""