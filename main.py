from config import PATHS, JDBC
from Data_Handling.sql_queries import CSDPDATA_SQL
from Normalization.normalization_main import normalization_main
from Normalization.normalization_indexes import create_vendorpricing_indexes
from Data_Handling.pricing_map_loader import load_pricing_map
from Data_Handling.datalake_getter import refresh_csdpdata
from Calculations.catalog_adds_main import catalog_adds
from Calculations.pricing_main import run_pricing_calculation

import sys
if ".venv" not in sys.executable:
    raise RuntimeError("Virtual environment not active")


def main():
    #check if virtual environment is active
    if ".venv" not in sys.executable:
        raise RuntimeError("Virtual environment not active")

    #csdpdata refresh -- later, use threads to run in parallel with loading pricing rules

    # print("Starting csdpdata refresh...")

    # refreshed = refresh_csdpdata(
    #     PATHS["internaldb"],
    #     JDBC,
    #     CSDPDATA_SQL,
    #     max_age_hours=48,
    #     force=False
    # )
    # if refreshed:
    #     print("csdpdata refreshed")
    # else:
    #     print("csdpdata already up to date")
    
    #load pricing rules
    print("Loading pricing rules...")
    load_pricing_map()

    #normalization
    normalization_main()
    create_vendorpricing_indexes()

    # #nla processing - add later- csdpdata already has a sup_status column - condsider integration of WCNLAS
    # #move files? - add later

    # #catalog adds
    
    # catalog_adds()

    #pricing calculations
    
    run_pricing_calculation()

    #pricing alerts / other reports
    




if __name__ == "__main__":
    main()
