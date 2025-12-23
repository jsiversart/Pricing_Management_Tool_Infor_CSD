import jaydebeapi
import sqlite3
from datetime import datetime, timedelta


def refresh_csdpdata(
    sqlite_db_path,
    jdbc,
    sql_query,
    max_age_hours=None,
    force=False
) -> bool:
    """
    Returns True if refresh occurred, False if skipped.
    """
    """
    Rebuilds the csdpdata table from the remote DB
    and tags each row with a load timestamp.
    """
    last_ts = None

    def get_last_load_ts(sqlite_db_path):
        try:
            conn = sqlite3.connect(sqlite_db_path)
            cur = conn.cursor()
            cur.execute("SELECT MAX(load_ts) FROM csdpdata")
            row = cur.fetchone()
            return row[0] if row and row[0] else None
        except sqlite3.Error:
            return None
        finally:
            try:
                conn.close()
            except Exception:
                pass

    if not force and max_age_hours is not None:

        last_ts = get_last_load_ts(sqlite_db_path)

    if last_ts:
        last_dt = datetime.strptime(last_ts, "%Y-%m-%d %H:%M:%S")
        age = datetime.now() - last_dt

        if age < timedelta(hours=max_age_hours):
            print(
                f"csdpdata is up to date "
                f"(last load {age.total_seconds()/3600:.2f} hours ago)"
            )
            return False   # nothing done

    # === Required JDBC creds ===

    REQUIRED_JDBC_KEYS = {"class", "url", "user", "password", "jar"}

    missing = REQUIRED_JDBC_KEYS - jdbc.keys()
    if missing:
            raise ValueError(f"Missing JDBC config keys: {missing}")



    # === Step 1: Connect to remote DB via JDBC ===
    conn_remote = jaydebeapi.connect(
        jdbc["class"],
        jdbc["url"],
        [jdbc["user"], jdbc["password"]],
        jdbc["jar"]
    )
    cursor_remote = conn_remote.cursor()

    # === Step 2: Read and run SQL query ===

    cursor_remote.execute(sql_query)
    results = cursor_remote.fetchall()
    columns = [desc[0] for desc in cursor_remote.description]

    # === Step 3: Connect to SQLite and prepare csdpdata table ===
    conn_sqlite = sqlite3.connect(sqlite_db_path)
    cursor_sqlite = conn_sqlite.cursor()

    # Drop existing csdpdata table if it exists
    cursor_sqlite.execute("DROP TABLE IF EXISTS csdpdata")

    # Dynamically create csdpdata table based on remote result columns
    load_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    column_defs = ", ".join([f'"{col}" TEXT' for col in columns])
    column_defs += ', "load_ts" TEXT'
    create_table_sql = f'CREATE TABLE csdpdata ({column_defs})'
    cursor_sqlite.execute(create_table_sql)

    # Insert all rows into csdpdata
    insert_sql = f'''
    INSERT INTO csdpdata (
        {", ".join(columns)}, load_ts
    ) VALUES (
        {", ".join(["?"] * len(columns))}, ?
    )
    '''
    results_with_ts = [row + (load_ts,) for row in results]
    cursor_sqlite.executemany(insert_sql, results_with_ts)

    conn_sqlite.commit()

    # Index maintenance

    indexes = [
        'CREATE INDEX IF NOT EXISTS idx_csdpdata_prod ON csdpdata("prod")',
        'CREATE INDEX IF NOT EXISTS idx_csdpdata_lookup_prod ON csdpdata("lookup_prod")',
        'CREATE INDEX IF NOT EXISTS idx_csdpdata_arpvendno ON csdpdata("arpvendno")',
        'CREATE INDEX IF NOT EXISTS idx_csdpdata_partition ON csdpdata("prod","arpvendno")'
    ]

    for sql in indexes:
        cursor_sqlite.execute(sql)

    conn_sqlite.commit()

    #  End index maintenance


    # === Step 4: Cleanup ===
    cursor_remote.close()
    conn_remote.close()
    cursor_sqlite.close()
    conn_sqlite.close()

    print("Query executed and csdpdata table updated in SQLite.")
    return True  # refresh occurred


