def load_pricing_map():

    import pandas as pd
    import os
    from config import PATHS
    import sqlite3

    conn = sqlite3.connect(PATHS["internaldb"])


    pricing_file = PATHS["pricemap"]
    pricing_tab = "PRICING MULTIPLIERS"

    def table_has_rows(conn, table_name):
            try:
                cur = conn.execute(f"SELECT COUNT(1) FROM {table_name}")
                return cur.fetchone()[0] > 0
            except Exception:
                return False
        
    try:
            if os.path.exists(pricing_file):
                pricing_df = pd.read_excel(pricing_file, sheet_name=pricing_tab)

                if pricing_df is None or pricing_df.empty:
                    print(f"⚠️ Pricing sheet '{pricing_tab}' in {pricing_file} is empty. pricing_map not updated.")
                    # fall through to check whether an existing pricing_map is available
                else:
                    # Normalize column names to strings
                    cols = ["" if pd.isna(c) else str(c) for c in pricing_df.columns]

                    # Excel column B=idx1 through I=idx8 (0-based indices 1..8)
                    # Excel column J=idx9 through M=idx12 (0-based indices 9..12)
                    for idx in range(len(cols)):
                        name = cols[idx].strip()
                        # Add B- prefix for columns B:I (idx 1..8)
                        if 1 <= idx <= 8:
                            if not name.upper().startswith("B-"):
                                cols[idx] = "B-" + name
                            else:
                                cols[idx] = name
                        # Add L- prefix for columns J:M (idx 9..12)
                        elif 9 <= idx <= 12:
                            if not name.upper().startswith("L-"):
                                cols[idx] = "L-" + name
                            else:
                                cols[idx] = name
                        else:
                            cols[idx] = name

                    pricing_df.columns = cols

                    # write/replace pricing_map table
                    pricing_df.to_sql("pricing_map", conn, if_exists="replace", index=False)
                    print("pricing_map table updated from workbook.")
            else:
                print(f"⚠️ Pricing file not found at: {pricing_file}. pricing_map not updated.")
    except Exception as e:
            print(f"⚠️ Error loading pricing_map: {e}")

        # After attempt to update, check that pricing_map exists and is non-empty OR else abort
    if not table_has_rows(conn, "pricing_map"):
        # If pricing_map missing/empty, warn & abort because downstream SQL may require it
        raise SystemExit("ERROR: pricing_map table does not exist or is empty. Please provide the pricing workbook or ensure pricing_map is present in DB.")
    else:
        print("pricing_map table present and non-empty — continuing.")