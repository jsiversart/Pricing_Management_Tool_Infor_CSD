def catalog_adds():
    from Calculations.catalog_adds_icsp import icsp_adds
    from Calculations.catalog_adds_icsw import icsw_adds
    from config import PATHS
    from Notifications.notifier import send_email
    from Notifications.email_variables import DEFAULT_TO
    from Data_Handling.sql_queries import CATALOG_QUERY
    import sqlite3
    import pandas as pd
    from datetime import datetime
    from pathlib import Path
    

    print("running product additions process")
    print("checking for new products to add to CSD")

    db_path = PATHS["internaldb"]
    export_dir = Path(PATHS["prodadds"])
    export_dir.mkdir(parents=True, exist_ok=True)

    date_str = datetime.now().strftime("%m%d%y")
    export_file = export_dir / f"PROD ADDS {date_str}.xlsx"

    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query(CATALOG_QUERY, conn)
    finally:
        conn.close()

    if df.empty:
        print("no new catalog products found — skipping ICSP / ICSW adds")
        return

    print(f"found {len(df)} new catalog products")
    print(f"exporting to {export_file}")

    df.to_excel(export_file, index=False)

    print("checking for new products to add to ICSP")
    icsp_adds()

    print("checking for new products to add to ICSW")
    icsw_adds()

    print("Preparing to send email notification")

    send_email(
    "Price File Product Additions",
    "ICSP and ICSW product additions have been processed, please load the new files into the respective systems.",
    DEFAULT_TO)