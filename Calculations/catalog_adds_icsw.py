

#later- clean up , bake in whse info


def icsw_adds():
    import sqlite3
    import pandas as pd
    from datetime import datetime
    import os
    import shutil
    from config import PATHS

    # === SETTINGS ===
    base_dir = PATHS["prodadds"]
    db_path = PATHS["internaldb"]
    archive_dir = os.path.join(base_dir, "Archive")
                 
    # === LOGGING CONFIG ===
    export_folder = PATHS["prodadds"]
    log_path = os.path.join(r"P:\Analyst Files\Working directory\Data Conversion Automations\Product Adds", "upload log.xlsx")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)



    file1 = os.path.join(base_dir, "whseinfo.csv")
    file2 = os.path.join(base_dir, "rawicswdata.csv")

    # === MAKE HASHED OUTPUT NAME ===
    day_of_year = datetime.today().timetuple().tm_yday
    seconds = datetime.today().second + datetime.today().minute * 60
    hash_part = format(seconds % (36**3), '03x')
    output_filename = f"cw{day_of_year:03}{hash_part}.csv"
    output_path = os.path.join(export_folder, output_filename)

    # === CONNECT TO SQLITE ===
    conn = sqlite3.connect(db_path)


    # === LOAD CSVs INTO TABLES ===
    df1 = pd.read_csv(file1)
    df2 = pd.read_csv(file2)

    df1.to_sql("whseinfo", conn, if_exists="replace", index=False)
    df2.to_sql("rawicswdata", conn, if_exists="replace", index=False)

    print("Tables loaded into SQLite.")

    # === RUN QUERY ===
    query = """
        WITH PRICING AS 
        (SELECT PRODUCT as prod, 
        CASE
            WHEN PRODLINE like '%CORE' THEN "REPL COST"
            WHEN "REPL COST" < 1.5 THEN ROUND("REPL COST"*p."B-0.01-1.49",2)
            WHEN "REPL COST" < 5 THEN ROUND("REPL COST"*p."B-1.5-4.99",2)
            WHEN "REPL COST" < 50 THEN ROUND("REPL COST"*p."B-5-49.99",2)
            WHEN "REPL COST" < 75 THEN ROUND("REPL COST"*p."B-50-74.99",2)
            WHEN "REPL COST" < 100 THEN ROUND("REPL COST"*p."B-75-99.99",2)
            WHEN "REPL COST" < 500 THEN ROUND("REPL COST"*p."B-100-499.99",2)
            WHEN "REPL COST" < 1000 THEN ROUND("REPL COST"*p."B-500-999.99",2)
            ELSE ROUND("REPL COST"*p."B-1000-999999",2)
        END AS baseprice,
        CASE
            WHEN PRODLINE like '%CORE' THEN "REPL COST"
            WHEN "REPL COST" < 5 THEN ROUND("REPL COST"*p."L-0.01-4.99",2)
            WHEN "REPL COST" < 50 THEN ROUND("REPL COST"*p."L-5-49.99.1",2)
            WHEN "REPL COST" < 75 THEN ROUND("REPL COST"*p."L-50-74.99.1",2)
            ELSE ROUND("REPL COST"*p."L-75-99999",2)
            END AS listprice,
            "Vendor List Handling" as vendlisthandling
            from rawicswdata r 
            LEFT JOIN pricing_map p ON 
                CASE WHEN r."VENDOR NO" in (select distinct vendor from pricing_map) THEN p.Vendor = r."VENDOR NO"
                ELSE p.Vendor = 'Standard' END)
        SELECT
        PRODUCT AS prod,
        printf('%02d', warehouse) AS whse,
        strftime('%m/%d', CURRENT_DATE) || '/' || substr(strftime('%Y', CURRENT_DATE), 3, 2) AS enterdt,
        'O' AS statustype,
        '' AS serlottype,
        '' AS snpocd,
        '' AS reservety,
        '' AS reservedays,
        '' AS prodpreference,
        'DEAL' AS pricetype,
        p.baseprice AS baseprice,
        CASE
            WHEN PRODLINE like '%CORE' THEN p.listprice
            WHEN p.vendlisthandling is NULL then p.listprice
            WHEN p.vendlisthandling = 'list_or_base1.1' then
                CASE
                    WHEN r."LIST PRICE" is null THEN p.listprice
                    WHEN r."LIST PRICE" < p.baseprice THEN p.baseprice*1.1
                    ELSE r."LIST PRICE"
                END
            WHEN p.vendlisthandling = 'take_min' THEN 
                CASE WHEN r."LIST PRICE" is null THEN p.listprice
                    ELSE MIN(r."LIST PRICE",p.listprice)
                END
            ELSE 'UNKNOWN LIST HANDLING!'
        END AS listprice,
        '' AS smanalfl,
        '' AS autofillfl,
        '' AS boshortfl,
        '' AS countfl,
        CASE 
            WHEN w.Type = 'D' THEN 'V'
            ELSE 'W'
        END AS arptype,--V for DCs, C for branches
        '' AS arppushfl,
        r."VENDOR NO" AS arpvendno,
        CAST(
            CASE 
                WHEN w.Arpwhse IS NULL OR TRIM(w.Arpwhse) = '' THEN NULL
                ELSE w.Arpwhse
            END 
        AS INT) AS arpwhse,
        r.PRODLINE AS prodline,
        '' AS vendprod,--not applicable for one-off adds
        '' AS famgrptype,
        '' AS ncnr,
        '' AS rebatety,
        '' AS rebsubty,
        '' AS autoesrcbofl,
        '' AS binloc1,
        '' AS binloc2,
        '' AS wmfl,
        '' AS wmallocty,
        '' AS bintype,
        '' AS wmpriority,
        '' AS wmrestrict,
        '' AS frtfreefl,
        '' AS frtextra1,
        '' AS frtextra2,
        '' AS unitbuy,
        '' AS unitconv1,
        '' AS unitediuom1,
        '' AS unitstnd,
        '' AS unitconv2,
        '' AS unitediuom2,
        '' AS unitwt,
        '' AS unitconv3,
        '' AS unitediuom3,
        'D' AS safeallty,
        0 AS safeallamt,
        '' AS safetyfrzfl,
        '' AS usagerate,
        CASE WHEN r.SEASONAL = 'y' THEN 3
            ELSE 6
        END AS usgmths,--3 for hvac, 6 for appliance (will generalize based on vendor)
        'yes' AS usmthsfrzfl,--"yes" for frozen
        CASE WHEN r.SEASONAL = 'y' THEN 'f'
            ELSE 'b'
        END AS usagectrl,--f for hvac, b for appliance (will generalize based on vendor)
        '' AS excludemovefl,
        '' AS orderpt,
        '' AS linept,
        '' AS ordqtyin,
        CASE 
            WHEN w.Type = 'D' THEN 'E'
            ELSE 'M'
        END AS ordcalcty,--E for DCs, M for branches
        '' AS ordptadjty,
        '' AS overreasin,
        '' AS surplusty,
        '' AS inclunavqty,
        '' AS rolloanusagefl,
        '' AS companyrank,
        '' AS whserank,
        '' AS rankfreezefl,
        '' AS threshrefer,
        '' AS minthreshold,
        '' AS minthreshexpdt,
        '' AS asqfl,
        '' AS asqdifffl,
        '' AS asqdiff,
        '' AS hi5fl,
        '' AS hi5difffl,
        '' AS hi5diff,
        CASE 
            WHEN w.Type = 'D' THEN 21
            ELSE 2
        END AS leadtmavg,--2 for branches, 21 for DCs
        '' AS avgltdt,
        '' AS leadtmlast,
        '' AS lastltdt,
        '' AS leadtmprio,
        '' AS priorltdt,
        999 AS frozenltty,--999
        '' AS class,
        '' AS classfrzfl,
        '' AS abcgmroiclass,
        '' AS abcsalesclass,
        '' AS abcqtyclass,
        '' AS abccustclass,
        '' AS abcoverexpdt,
        '' AS abcfinalclass,
        '' AS abcclassdt,
        '' AS seasbegmm,
        '' AS seasendmm,
        '' AS nodaysseas,
        '' AS ordqtyout,
        '' AS overreasout,
        '' AS seastrendmax,
        '' AS seastrendmin,
        '' AS seastrendexpdt,
        '' AS seastrendtyu,
        '' AS seastrendlyu,
        '' AS seasonfrzfl,
        '' AS taxtype,
        1 AS taxgroup,--1
        'V' AS taxablety,--V
        '' AS nontaxtype,
        '' AS tariffcd,
        '' AS countryoforigin,
        '' AS gststatus,
        '' AS frozenmmyy,
        '' AS frozentype,
        '' AS frozenmos,
        '' AS acquiredt,
        '' AS so15fl,
        '' AS lastsodt,
        '' AS nodaysso,
        '' AS notimesso,
        '' AS availsodt,
        "REPL COST" AS avgcost,
        '' AS lastcost,
        "REPL COST" AS replcost,
        strftime('%m/%d', CURRENT_DATE) || '/' || substr(strftime('%Y', CURRENT_DATE), 3, 2) AS replcostdt,
        '' AS stndcost,
        '' AS stndcostdt,
        '' AS rebatecost,
        '' AS addoncost,
        '' AS datccost,
        '' AS baseyrcost,
        '' AS lastcostfor,
        '' AS replcostfor,
        '' AS qtyonhand,
        '' AS qtyunavail,
        '' AS reasunavty ,
        '' AS custavgcost,
        '' AS custlastcost,
        '' AS custfixedcost,
        '' AS custqtyonhand,
        '' AS custqtyonorder,
        '' AS custqtyunavail,
        '' AS custqtyrcvd,
        '' AS custqtyburnoff,
        '' AS custavgcostburnoff,
        '' AS issueunytd,
        '' AS rcptunytd,
        '' AS retinunytd,
        '' AS retouunytd,
        '' AS rpt852dt,
        '' AS lastinvdt,
        '' AS lastrcptdt,
        '' AS lastpowtdt,
        '' AS priceupddt,
        '' AS lastcntdt,
        '' AS slchgdt,
        '' AS buyer,
        '' AS user1,
        '' AS user2,
        '' AS user3,
        '' AS user4,
        '' AS user5,
        '' AS user6,
        '' AS user7,
        '' AS user8,
        '' AS user9,
        '' AS user10,
        '' AS user11,
        '' AS user12,
        '' AS user13,
        '' AS user14,
        '' AS user15,
        '' AS user16,
        '' AS user17,
        '' AS user18,
        '' AS user19,
        '' AS user20,
        '' AS user21,
        '' AS user22,
        '' AS user23,
        '' AS user24,
        '' AS boxqty,
        '' AS caseqty,
        '' AS palletqty,
        '' AS whzone,
        '' AS bincntr,
        '' AS kitbuild,
        '' AS srcommcode1,
        '' AS srcommcode2,
        '' AS srmachine,
        '' AS srunitcnt,
        '' AS unitconv4,
        '' AS unitediuom4,
        '' AS regrindfl,
        '' AS laborprod,
        '' AS linkedprod,
        '' AS billonrcptfl,
        '' AS custonlyfl,
        '' AS rcvunavailfl,
        '' AS criticalfl,
        '' AS shelflifefl,
        '' AS edi852statuschgfl,
        '' AS suppwarrallowfl,
        '' AS recalcprodcostinv,
        '' AS recalcommcostinv,
        '' AS cutminlength,
        '' AS cutminty,
        '' AS cutminoutput
        from rawicswdata r
        cross join whseinfo w
        left join PRICING p on p.prod = r.PRODUCT
        WHERE warehouse in (25, 50, 13)
            ORDER BY
            CASE warehouse
                WHEN 25 THEN 1
                WHEN 50 THEN 2
                ELSE 3
            END,
            CASE 
                WHEN PRODUCT LIKE 'IC%' THEN 1
                WHEN PRODUCT LIKE 'DC%' THEN 2
                ELSE 3
            END;
        """

    result_df = pd.read_sql_query(query, conn)

    int_cols = [
        "arpwhse",
        "arpvendno",
        "leadtmavg",
        "usgmths"
    ]

    for c in int_cols:
        if c in result_df.columns:
            result_df[c] = result_df[c].astype("Int64")



    # === EXPORT TO CSV ===
    result_df.to_csv(output_path, index=False)
    print(f"Exported results to {output_path}")

    # === CLEANUP ===
    conn.close()

    # === MOVE rawicswdata.csv TO ARCHIVE WITH TIMESTAMP ===
    if os.path.exists(file2):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base, ext = os.path.splitext(os.path.basename(file2))
        archived_name = f"{base}_{timestamp}{ext}"
        shutil.move(file2, os.path.join(archive_dir, archived_name))
        print(f"Moved {file2} to {os.path.join(archive_dir, archived_name)}")

    # === LOG FILE ENTRY ===
    try:
        # Count lines excluding header
        with open(output_path, 'r', encoding='utf-8') as f:
            line_count = sum(1 for _ in f) - 1  # subtract header

        # Get current timestamp
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Prompt user for optional notes
        notes = "ICSW product adds from price files"
        # notes = input("\nAdd a note for upload log (or press Enter to skip): ").strip()
        # if not notes:
        #     notes = ""

        # Load or create log file
        if os.path.exists(log_path):
            log_df = pd.read_excel(log_path)
        else:
            log_df = pd.DataFrame(columns=["File_Name", "File_Creation_TS", "Update_Count", "Notes"])

        # Append new record
        new_entry = {
            "File_Name": output_filename,
            "File_Creation_TS": now_str,
            "Update_Count": line_count,
            "Notes": notes
        }
        log_df = pd.concat([log_df, pd.DataFrame([new_entry])], ignore_index=True)

        # Save back
        log_df.to_excel(log_path, index=False)

        print(f"✅ Log updated: {log_path}")

    except Exception as e:
        print(f"⚠️ Could not update log: {e}")

    result_df.to_csv(output_path, index=False)
    print(f"Exported results to {output_path}")
