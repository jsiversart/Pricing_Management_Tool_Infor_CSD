from config import PATHS, JDBC
from sql_queries import *
from datalake_getter import refresh_csdpdata

refresh_csdpdata(
    PATHS["internaldb"],
    JDBC,
    CSDPDATA_SQL,
    max_age_hours=48,
    force=False)