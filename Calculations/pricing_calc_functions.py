import os
import pandas as pd
from datetime import datetime
import random
import string
from openpyxl import load_workbook
from config import PricingCalculation

def table_has_rows(conn, table_name):
    try:
        cur = conn.execute(f"SELECT COUNT(1) FROM {table_name}")
        return cur.fetchone()[0] > 0
    except Exception:
        return False


def load_pricing_multipliers(conn, filepath, sheet_name="PRICING MULTIPLIERS"):
    """Custom loader for pricing multipliers with column prefix logic."""
    try:
        if os.path.exists(filepath):
            df = pd.read_excel(filepath, sheet_name=sheet_name)

            if df is None or df.empty:
                print(f"⚠️ Pricing sheet '{sheet_name}' in {filepath} is empty.")
                return

            # Normalize column names
            cols = ["" if pd.isna(c) else str(c) for c in df.columns]
            for idx in range(len(cols)):
                name = cols[idx].strip()
                if 1 <= idx <= 8:
                    if not name.upper().startswith("B-"):
                        cols[idx] = "B-" + name
                elif 9 <= idx <= 12:
                    if not name.upper().startswith("L-"):
                        cols[idx] = "L-" + name
                else:
                    cols[idx] = name
            df.columns = cols

            # Replace table
            df.to_sql("pricing_map", conn, if_exists="replace", index=False)
            conn.execute('CREATE INDEX IF NOT EXISTS idx_pricing_map_vendor ON pricing_map("Vendor")')
            conn.commit()
            print("✅ pricing_map table updated.")
        else:
            print(f"⚠️ File not found: {filepath}")
    except Exception as e:
        print(f"⚠️ Error loading pricing_map: {e}")

    if not table_has_rows(conn, "pricing_map"):
        raise SystemExit("❌ ERROR: pricing_map missing/empty. Aborting.")


def load_part_rules(conn, filepath, sheet_name="PART SPECIFIC RULES"):
    """Straight load for part-specific rules."""
    try:
        if os.path.exists(filepath):
            df = pd.read_excel(filepath, sheet_name=sheet_name)
            if df is None or df.empty:
                print(f"⚠️ Rules sheet '{sheet_name}' is empty.")
                return
            df.to_sql("part_rules", conn, if_exists="replace", index=False)
            conn.execute('CREATE INDEX IF NOT EXISTS idx_part_rules_internalprod ON part_rules("Internal Prod")')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_part_rules_exclude ON part_rules("Exclude")')
            conn.commit()
            print("✅ part_rules table updated.")
        else:
            print(f"⚠️ File not found: {filepath}")
    except Exception as e:
        print(f"⚠️ Error loading part_rules: {e}")

    if not table_has_rows(conn, "part_rules"):
        raise SystemExit("❌ ERROR: part_rules missing/empty. Aborting.")
    
def load_prodline_excl(conn, filepath, sheet_name="PRODUCT LINE EXCEPTIONS"):
    """Straight load for product line exceptions  Items on these product lines should NOT be updated via "999" updates."""
    try:
        if os.path.exists(filepath):
            df = pd.read_excel(filepath, sheet_name=sheet_name)
            if df is None or df.empty:
                print(f"⚠️ Rules sheet '{sheet_name}' is empty.")
                return
            df.to_sql("prodline_excl", conn, if_exists="replace", index=False)
            print("✅ prodline_excl table updated.")
        else:
            print(f"⚠️ File not found: {filepath}")
    except Exception as e:
        print(f"⚠️ Error loading prodline_excl: {e}")

    if not table_has_rows(conn, "prodline_excl"):
        raise SystemExit("❌ ERROR: prodline_excl missing/empty. Aborting.")
    
def run_query_to_df(conn, sql, write_excel=False, filename=None):
    df = pd.read_sql_query(sql, conn)
    if write_excel and df is not None and not df.empty and filename:
        path = os.path.join(PricingCalculation.OUTPUT_DIR, filename)
        df.to_excel(path, index=False)
        print(f"✅ {filename} written ({len(df)} rows)")
    return df

def run_query_to_table(
    conn,
    sql,
    table_name,
    index_cols=None,
    write_excel=False,
    filename=None,
    drop_existing=True,
):
    cur = conn.cursor()

    if drop_existing:
        cur.execute(f"DROP TABLE IF EXISTS {table_name}")

    # Materialize query
    cur.execute(f"""
    CREATE TABLE {table_name} AS
    {sql}
    """)

    # Create indexes from column names
    if index_cols:
        for cols in index_cols:
            if isinstance(cols, (list, tuple)):
                col_list = ", ".join(cols)
                idx_suffix = "_".join(cols)
            else:
                col_list = cols
                idx_suffix = cols

            idx_name = f"idx_{table_name}_{idx_suffix}"

            cur.execute(f"""
            CREATE INDEX IF NOT EXISTS {idx_name}
            ON {table_name} ({col_list})
            """)

    conn.commit()

    rowcount = cur.execute(
        f"SELECT COUNT(*) FROM {table_name}"
    ).fetchone()[0]

    print(f"✅ {table_name} created ({rowcount:,} rows)")

    if write_excel and filename and rowcount > 0:
        df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
        path = os.path.join(PricingCalculation.OUTPUT_DIR, filename)
        df.to_excel(path, index=False)
        print(f"📤 {filename} written")

    return rowcount

def normalize_prod(df):
    if 'prod' in df.columns:
        df['prod'] = df['prod'].astype(str).str.strip()
    return df

def append_log(conn, file_name, update_count, notes=""):
    ts = datetime.now().strftime("%m/%d/%Y %H:%M:%S")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pricing_upload_log (
            file_name TEXT,
            file_creation_ts TEXT,
            update_count INTEGER,
            min_effective_date TEXT,
            max_effective_date TEXT,
            notes TEXT
        )
    """)
    conn.execute("""
        INSERT INTO pricing_upload_log
        (file_name, file_creation_ts, update_count, min_effective_date, max_effective_date, notes)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (file_name, ts, update_count, None, None, notes))
    conn.commit()
    print(f"📝 Logged {file_name} ({update_count} rows)")

def export_short_csv(df, export_dir, prefix=""):
    """
    Export DataFrame to CSV with a 12-character filename: YYMM + 4 random + .csv
    """
    os.makedirs(export_dir, exist_ok=True)

    # YYMM
    yymm = datetime.now().strftime("%y%m")

    # 4 random uppercase letters/numbers
    rand4 = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))

    filename = f"{yymm}{rand4}.csv"
    path = os.path.join(export_dir, filename)

    df.to_csv(path, index=False)
    print(f"✅ Exported {len(df)} rows to {path}")
    return path

def reindex_all(conn, tables=None):
    """
    Rebuild indexes in the SQLite database.
    If tables is None -> reindex all tables.
    If tables is a list -> reindex only those tables.
    """
    cursor = conn.cursor()
    try:
        if tables is None:
            cursor.execute("REINDEX")  # rebuilds all indexes in the DB
            print("✅ All indexes reindexed.")
        else:
            for tbl in tables:
                cursor.execute(f"REINDEX {tbl}")
                print(f"✅ Indexes reindexed for table: {tbl}")
        conn.commit()
    except Exception as e:
        print(f"⚠️ Error reindexing: {e}")
    finally:
        cursor.close()

def remove_duplicate_prods_in_excel(file_path, prod_col_name='prod'):
    wb = load_workbook(file_path)
    ws = wb.active

    # Find the column index for 'prod'
    header = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]
    if prod_col_name not in header:
        print(f"⚠️ Column '{prod_col_name}' not found in {file_path}.")
        return
    prod_col_idx = header.index(prod_col_name) + 1 # openpyxl is 1-indexed

    seen = set()
    rows_to_delete = []

    # Iterate from row 2 (after header)
    for row in range(2, ws.max_row + 1):
        prod_value = ws.cell(row=row, column=prod_col_idx).value
        if prod_value in seen:
            rows_to_delete.append(row)
        else:
            seen.add(prod_value)

    # Delete rows from bottom to top to not mess up indexing
    for row in reversed(rows_to_delete):
        ws.delete_rows(row)

    wb.save(file_path)
    print(f"✅ Removed {len(rows_to_delete)} duplicate prod(s) in {file_path}.")
