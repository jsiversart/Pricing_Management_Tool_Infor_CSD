def run_pricing_calculation():

    import os
    import sqlite3
    import pandas as pd
    from datetime import datetime
    import random
    import string
    from openpyxl import load_workbook
    from config import PricingCalculation
    from Calculations.pricing_calc_functions import (load_pricing_multipliers, load_part_rules, load_prodline_excl, reindex_all, run_query_to_table, run_query_to_df)
    from Calculations.pricing_queries import INITIAL_PRICING_SQL, FINAL_PRICING_SQL, AVGCOST_CLOSE_TO_REPL_SQL


    # ==================================================
    # MAIN PROCESS
    # ==================================================
    os.makedirs(PricingCalculation.OUTPUT_DIR, exist_ok=True)

    log_file = os.path.join(PricingCalculation.OUTPUT_DIR, "pricing upload log.xlsx")

    # Ensure output directory exists
    os.makedirs(PricingCalculation.OUTPUT_DIR, exist_ok=True)

    conn = sqlite3.connect(PricingCalculation.DB_FILE)

    # 1) Load mapping file sheets
    load_pricing_multipliers(conn, PricingCalculation.MAPPING_FILE, "PRICING MULTIPLIERS")
    load_part_rules(conn, PricingCalculation.MAPPING_FILE, "PART SPECIFIC RULES")
    load_prodline_excl(conn, PricingCalculation.MAPPING_FILE, "PRODUCT LINE EXCEPTIONS")
    reindex_all(conn)



    run_query_to_table(conn, INITIAL_PRICING_SQL, "initial_pricing", index_cols=[["prod", "arpvendno"]])

    final_df = run_query_to_df(conn, FINAL_PRICING_SQL)

    # Optionally add a timestamp column for this batch
    final_df['Run_TS'] = datetime.now().strftime("%m/%d/%Y %H:%M:%S")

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
    min_eff = (
        final_df['effective_dt']
        .dropna()
        .min()
        if 'effective_dt' in final_df.columns
        else ''
        )

    max_eff = (
        final_df['effective_dt']
        .dropna()
        .max()
        if 'effective_dt' in final_df.columns
        else ''
        )

    # Generate log entry
    log_entry = {
        "File_Name": filename,
        "File_Creation_TS": datetime.now().strftime("%m/%d/%Y %H:%M:%S"),
        "ARP_Vendnos": arpvendnos_str,
        "Update_Count": len(final_df),
        "Min_Effective_Date": min_eff,
        "Max_Effective_Date": max_eff,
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

        

    print("🎯 Query complete.")
    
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


    # # REWRRITE TO PUSH EXCEPTION REPORTS HERE!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
    # # ==================================================
    # # Exceptions export (with failsafe added)
    # # ==================================================

    # # Load all exception sources
    # no_match_df = run_query_to_df(conn, NO_MATCH_999_MISC_SQL)
    # no_change_df = run_query_to_df(conn, NO_CHANGE_SQL)
    # special_pricing_df = run_query_to_df(conn, SPECIAL_PRICING_APPLIES_SQL)
    # failsafe_df = run_query_to_df(conn, FAILSAFE_SQL)

    # # Combine exceptions
    # combined_df = pd.concat([no_match_df, no_change_df, special_pricing_df], ignore_index=True)

    # # Normalize
    # combined_df = normalize_prod(combined_df)
    # final_df    = normalize_prod(final_df)
    # failsafe_df = normalize_prod(failsafe_df) if failsafe_df is not None else None

    # # Anti-join on 'prod' only
    # if not final_df.empty and not combined_df.empty:
    #     combined_df = combined_df.merge(
    #         final_df[['prod']].drop_duplicates(),
    #         on='prod',
    #         how='left',
    #         indicator=True
    #     )
    #     combined_df = combined_df[combined_df['_merge'] == 'left_only'].drop(columns=['_merge'])

    # # ==========================================================
    # # EXPORT 1: PRICING UPDATES
    # #
    # # Feed: updates_df (cleaned + deduped)
    # # Destination: Excel Pricing_Updates sheet
    # #
    # # If a part is in this file, its price WILL CHANGE.
    # # Downstream systems consume this as authoritative.
    # # ==========================================================
    # if failsafe_df is not None and not final_df.empty:
    #     failsafe_df = failsafe_df.merge(
    #         final_df[['prod']].drop_duplicates(),
    #         on='prod',
    #         how='left',
    #         indicator=True
    #     )
    #     failsafe_df = failsafe_df[failsafe_df['_merge'] == 'left_only'].drop(columns=['_merge'])

    # # Combine exceptions
    # combined_exceptions = pd.concat([combined_df, failsafe_df], ignore_index=True) if failsafe_df is not None else combined_df
    # # exceptions end

    # # ==========================================================
    # # EXPORT 2: PRICING EXCEPTIONS
    # #
    # # Export Source:
    # #   combined_df
    # #       MINUS any prod/vendor combos that appear in updates_df
    # #
    # # Logic Summary:
    # #   • If UPDATE applies → row belongs ONLY in Pricing_Updates
    # #   • Otherwise → row belongs in Pricing_Exceptions
    # #
    # # Exceptions file is diagnostic—explains WHY there is no update.
    # # ==========================================================
    # exceptions_filename = f"Pricing_Exceptions_{date_str}{rand_str}.xlsx"
    # exceptions_path = os.path.join(PricingCalculation.OUTPUT_DIR, exceptions_filename)
    # combined_exceptions.to_excel(exceptions_path, index=False, sheet_name="Pricing Exceptions")
    # print(f"✅ Combined exceptions export written: {exceptions_path}")


    # conn.close()


    # # Remove duplicate prod values
    # remove_duplicate_prods_in_excel(exceptions_path, prod_col_name='prod')
    ##!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

    print("🎯 Done.")
    conn.close()
    
    return final_df
