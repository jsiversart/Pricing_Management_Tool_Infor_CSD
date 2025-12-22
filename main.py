from config import PATHS, JDBC
from sql_queries import CSDPDATA_SQL
from Normalization.normalization_main import normalization_main
from datalake_getter import refresh_csdpdata
import sys
if ".venv" not in sys.executable:
    raise RuntimeError("Virtual environment not active")


def main():
    if ".venv" not in sys.executable:
        raise RuntimeError("Virtual environment not active")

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

    normalization_main()

    
    #email reports
    #catalog adds
    #pricing calculations
    #pricing alerts
    




if __name__ == "__main__":
    main()
