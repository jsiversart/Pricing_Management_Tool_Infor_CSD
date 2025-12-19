import sqlite3
import pandas as pd
from pathlib import Path
from Notifications.notifier import send_email
from config import PATHS
from tempfile import NamedTemporaryFile

# === CONFIGURATION ===
DB_PATH = PATHS["internaldb"]
EMAIL_SUBJECT = "Price File Mass Maint and Cores"
RECIPIENTS = ["julian.sivers@dlpartsco.com"]

# === DEFINE YOUR QUERIES ===
QUERIES = [
    # 1️⃣ WP_WISE TO Y
    ("-- WP_WISE TO Y [SAAMM WP WISE TEMPLATE]", "select c.prod from vendorpricing v inner join csdpdata c on v.Prod = c.lookup_prod and v.Vendor = c.arpvendno where c.arpvendno = '825' and v.WP_Wise = 'Y' and c.WP_Wise <> 'Y';"),

    # 2️⃣ WP_WISE TO N
    ("-- WP_WISE TO N [SAAMM WP WISE TEMPLATE]", "select c.prod from vendorpricing v inner join csdpdata c on v.Prod = c.lookup_prod and v.Vendor = c.arpvendno where c.arpvendno = '825' and v.WP_Wise = 'N' and c.WP_Wise <> 'N';"),

    # 3️⃣ TR_RETURNABLE TO Y
    ("-- TR_RETURNABLE TO Y [SAAMM TR RETURNABLE TEMPLATE]", "select c.prod from vendorpricing v inner join csdpdata c on v.Prod = c.lookup_prod and v.Vendor = c.arpvendno where c.arpvendno = '775' and v.TR_Returnable <> c.TR_returnable and v.TR_Returnable = 'Y'"),

    # 4️⃣ TR_RETURNABLE TO N
    ("-- TR_RETURNABLE TO N [SAAMM TR RETURNABLE TEMPLATE]", "select c.prod from vendorpricing v inner join csdpdata c on v.Prod = c.lookup_prod and v.Vendor = c.arpvendno where c.arpvendno = '775' and v.TR_Returnable <> c.TR_returnable and v.TR_Returnable = 'N';"),

    # 5️⃣ PRODUCT MISSING CORE
    ("-- PRODUCT MISSING CORE", "select c.prod from vendorpricing v inner join csdpdata c on v.Prod = c.lookup_prod and v.Vendor = c.arpvendno where Core_Flag = 'N' and Core_Value is not null and trim(Core_Value) <> ''  AND cast(Core_Value AS REAL) > 0;"),

    # PRODUCT TO GENET PRODLINE
    ("-- PRODLINE TO GENET [PRODLINE FIX TEMPLATE]", "select c.prod from vendorpricing v inner join csdpdata c on v.Prod = c.lookup_prod and v.Vendor = c.arpvendno where c.arpvendno = '360' and v.GE_Net = 'N' and c.prodline = 'GEEP';"),

    # PRODUCT TO GEEP PRODLINE
    ("-- PRODLINE TO GEEP [PRODLINE FIX TEMPLATE]", "select c.prod from vendorpricing v inner join csdpdata c on v.Prod = c.lookup_prod and v.Vendor = c.arpvendno where c.arpvendno = '360' and v.GE_Net <> 'N' and c.prodline = 'GENET';")
]



def run_queries_and_email():
    """Run SQL queries, write results to file, and email safely."""
    print(f"🔗 Connecting to database: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    body_parts = []

    for comment, query in QUERIES:
        try:
            df = pd.read_sql_query(query, conn)
            if not df.empty:
                # Flatten results into a comma-separated string
                flat_results = ",".join(df.iloc[:, 0].astype(str).tolist())
                csv_text = flat_results
            else:
                csv_text = "(no results)"
            section = f"{comment}\n{csv_text}\n"
            body_parts.append(section)
            print(f"✅ Ran query: {comment}")
        except Exception as e:
            body_parts.append(f"{comment}\n⚠️ Error running query: {e}\n")
            print(f"❌ Error in query {comment}: {e}")

    conn.close()

    # --- Write results to temp file ---
    tmpfile = NamedTemporaryFile(delete=False, suffix=".txt", mode="w", encoding="utf-8")
    tmpfile.write("\n\n".join(body_parts))
    tmpfile.close()

    # --- Compose short, safe email body ---
    body_text = (
        "Hello,\n\n"
        "Attached are the results from today's Vendor Pricing Maintenance checks.\n"
        "Each section includes the query label and any product codes returned.\n\n"
        "If a section says '(no results)', that means no discrepancies were found.\n\n"
        "— Purchasing Automation Bot"
    )

    # --- Send the email ---
    send_email(
        subject=EMAIL_SUBJECT,
        body=body_text,
        to_addrs=RECIPIENTS,
        attachments=[tmpfile.name]
    )

    print(f"📧 Email sent successfully with attachment: {tmpfile.name}")


if __name__ == "__main__":
    run_queries_and_email()