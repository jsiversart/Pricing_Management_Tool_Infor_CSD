from config import PATHS, JDBC
from sql_queries import CSDPDATA_SQL
from datalake_getter import refresh_csdpdata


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

    #normalization
    #email reports
    #catalog adds
    #pricing calculations
    #pricing alerts
    




if __name__ == "__main__":
    main()
