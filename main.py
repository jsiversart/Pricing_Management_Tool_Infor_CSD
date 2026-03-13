#main.py
#==NOTES==
#add: moving files after loading
#rewrite: NLA processing- this module is Q&D, fix to use CSDPDATA and price file mapping
#rehook to postgres db once available, and plan containorization

from config import PATHS, JDBC, FILTER_PREEXISTING_IF_NO_CSDP_REFRESH, PRICE_CHANGE_TOLERANCE
from Data_Handling.sql_queries import CSDPDATA_SQL
from Normalization.normalization_main import normalization_main
from Normalization.normalization_indexes import create_vendorpricing_indexes
from Data_Handling.pricing_map_loader import load_pricing_map
from Data_Handling.datalake_getter import refresh_csdpdata
from Calculations.pricing_main import run_pricing_calculation

import sys
if ".venv" not in sys.executable:
    print("⚠️ Virtual environment not active")

def main():

    print("Starting csdpdata refresh...")

    refreshed = refresh_csdpdata(
        PATHS["internaldb"],
        JDBC,
        CSDPDATA_SQL,
        max_age_hours=48,
        force=False
    )
    if refreshed:
        print("csdpdata refreshed")
    else:
        print("csdpdata already up to date")
    
    ## load pricing rules
    print("Loading pricing rules...")
    load_pricing_map()

    #normalization
    normalization_main()
    create_vendorpricing_indexes()

    #pricing calculations & alerts  
    run_pricing_calculation(
        csdp_refreshed=refreshed,
        filter_preexisting_if_no_refresh=FILTER_PREEXISTING_IF_NO_CSDP_REFRESH,
        price_change_tolerance=PRICE_CHANGE_TOLERANCE
    )

    




if __name__ == "__main__":
    main()
