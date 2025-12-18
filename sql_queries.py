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
                WHERE
                    RowNum = 1
                ORDER BY
                    RankedRows.prod"""