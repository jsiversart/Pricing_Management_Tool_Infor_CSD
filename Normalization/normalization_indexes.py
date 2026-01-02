import sqlite3
from config import PATHS

def create_vendorpricing_indexes():
    print("\n⚡ Creating / refreshing SQLite indexes...")

    with sqlite3.connect(PATHS["internaldb"]) as conn:
        conn.executescript("""
            CREATE INDEX IF NOT EXISTS idx_vendorpricing_vendor_prod
            ON vendorpricing(Vendor, prod)
            WHERE New_Repl IS NOT NULL;

            CREATE INDEX IF NOT EXISTS idx_csdpdata_vendor_prod
            ON csdpdata(arpvendno, prod);

            CREATE INDEX IF NOT EXISTS idx_csdpdata_vendor_lookup
            ON csdpdata(arpvendno, lookup_prod);

            CREATE INDEX IF NOT EXISTS idx_part_rules_prod
            ON part_rules("Internal Prod");

            CREATE INDEX IF NOT EXISTS idx_pricing_map_vendor
            ON pricing_map(Vendor);

            ANALYZE;
        """)

    print("✅ Indexes ready")
