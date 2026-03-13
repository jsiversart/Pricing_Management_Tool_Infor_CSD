# config_example.py
from pathlib import Path

# ==================================================
# TOGGLES
# ==================================================
# When True: if CSDPDATA was NOT refreshed this run,
# suppress PREEXISTING_PRICE_RISK_ALERT rows
FILTER_PREEXISTING_IF_NO_CSDP_REFRESH = True
    
# Price change tolerance
# 0.01 = ignore 1 cent changes
# 0.00 = update EVERYTHING
PRICE_CHANGE_TOLERANCE = 0.01

# === PATHS ===
PATHS = {
    "internaldb": Path(r"Path\to\your\local\database.sqlite"),
    "pricemap": Path(r"Path\to\your\Price update mapping rules.xlsx"),
    "prodadds": Path(r"Path\to\your\Product Adds"),
    "pricefiles_in": Path(r"Path\to\your\Pricing Files In"),
    "updatefiles_out": Path(r"Path\to\your\Update Files Out"),
}

# === JDBC CONFIG ===
JDBC = {
    "class": "classpath.to.jdbc.Driver",
    "url": "url:jdbc:your_database_url",
    "jar": r"path\to\your\jdbc\driver.jar",
    "user": "username",
    "password": "password",
}

class config:
    MAPPING_FILE = PATHS["pricemap"]
    MAPPING_SHEET_NAME = "MAPPING" 
    REQUIRED_MAPPING_COLUMNS = ["PART # COLUMN", "REPLACEMENT COST COLUMN"]
    OPTIONAL_MAPPING_COLUMNS = ["LIST COST COLUMN", "PRODUCT LINES", "EXCLUSIONS", "DESCRIPTION COLUMN"]
    PRICE_FILES_FOLDER = PATHS["pricefiles_in"]
    SUPPORTED_EXTENSIONS = [".xlsx", ".xls",".csv",".txt",".prn"]
    FILE_NAME_PATTERN = r"^(\d+)[ _-](\d{6})\.(?:xlsx|xls|csv|txt|prn)$"
    DATE_FORMAT = "%m%d%y"
    SQLITE_PATH = PATHS["internaldb"]
    TABLE_NAME = "vendorpricing"
    ENCODING_FALLBACK = [
    "utf-8",
    "utf-8-sig",
    "cp1252",
    "latin1",]
    TABLE_INDEXES = {
    "vendorpricing": [
        ("Prod",),
        ("Vendor",),
        ("Vendor", "Prod"),
    ],
    }
    

   

class PricingCalculation:
    """Configuration for pricing calculations and updates"""
    
    # ===========================================
    # DATABASE CONNECTION
    # ===========================================
    DB_FILE = PATHS["internaldb"]
    
    
    # ===========================================
    # INPUT FILES - MAPPING RULES
    # ===========================================
    MAPPING_FILE = PATHS["pricemap"]
    
    # Mapping sheet names in Excel file
    SHEET_PRICING_MULTIPLIERS = "PRICING MULTIPLIERS"
    SHEET_PART_RULES = "PART SPECIFIC RULES"
    SHEET_PRODLINE_EXCEPTIONS = "PRODUCT LINE EXCEPTIONS"
    
    
    # ===========================================
    # OUTPUT DIRECTORIES
    # ===========================================
    #normal output dir:
    OUTPUT_DIR = PATHS["updatefiles_out"]
    #one w/out network dependency:
    # OUTPUT_DIR = Path(r"C:\Users\jsivers\Desktop")
    LOG_FOLDER = OUTPUT_DIR  # Log file goes in same directory as exports
    
    
    # ===========================================
    # OUTPUT FILE SETTINGS
    # ===========================================
    
    # Export log filename
    LOG_FILE_NAME = "pricing upload log.xlsx"
    
    # Main export filename format: YYMM + 4 random chars
    # Example: "2501AB12.csv"
    FILENAME_FORMAT = "{yymm}{rand}.csv"
    
    # Exceptions filename format
    # Example: "Pricing_Exceptions_2501AB12.xlsx"
    EXCEPTIONS_FORMAT = "Pricing_Exceptions_{yymm}{rand}.xlsx"
    
    # Length of random suffix in filenames
    RANDOM_SUFFIX_LENGTH = 4
    
    
    # ===========================================
    # PROCESSING SETTINGS
    # ===========================================
 
    
    
    # ===========================================
    # PRICING MULTIPLIER COLUMN LOGIC
    # ===========================================
    # These settings control how Excel column headers are normalized
    # in the PRICING MULTIPLIERS sheet
    
    # Base price columns (tier multipliers for base pricing)
    # Columns at these indices get "B-" prefix if not present
    # Example: Column 1 with header "0.01-1.49" becomes "B-0.01-1.49"
    BASE_PRICE_COLUMN_RANGE = (1, 8)  # Columns 1-8
    BASE_PRICE_PREFIX = "B-"
    
    # List price columns (tier multipliers for list pricing)
    # Columns at these indices get "L-" prefix if not present
    # Example: Column 9 with header "0.01-4.99" becomes "L-0.01-4.99"
    LIST_PRICE_COLUMN_RANGE = (9, 12)  # Columns 9-12
    LIST_PRICE_PREFIX = "L-"
    
    
    # ===========================================
    # DATABASE TABLE NAMES
    # ===========================================
    
    # Source tables (created by normalization)
    TABLE_VENDORPRICING = "vendorpricing"  # Normalized vendor pricing data
    TABLE_CSDPDATA = "csdpdata"            # Current system pricing data
    
    # Mapping tables (created from Excel sheets)
    TABLE_PRICING_MAP = "pricing_map"      # Pricing multiplier tiers
    TABLE_PART_RULES = "part_rules"        # Part-specific override rules
    TABLE_PRODLINE_EXCL = "prodline_excl"  # Product line exclusions for vendor 999
    
    
    # ===========================================
    # TIMESTAMP FORMATS
    # ===========================================
    TIMESTAMP_FORMAT = "%m/%d/%Y %H:%M:%S"  # For log entries
    DATE_FORMAT_SHORT = "%y%m"              # For filenames (YYMM)
    DATE_FORMAT_FULL = "%m%d%y"             # For some reports (MMDDYY)
    
    
    # ===========================================
    # HELPER METHODS
    # ===========================================
    
    @classmethod
    def ensure_directories(cls):
        """
        Create all required output directories if they don't exist.
        
        Call this at the start of processing to ensure all paths are valid.
        """
        cls.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        cls.LOG_FOLDER.mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def get_log_file_path(cls):
        """
        Get full path to the export log file.
        
        Returns:
            Path: Full path to pricing upload log
        """
        return cls.LOG_FOLDER / cls.LOG_FILE_NAME
    
    @classmethod
    def validate_paths(cls):
        """
        Validate that all required paths exist.
        
        Raises:
            FileNotFoundError: If critical files/directories are missing
        """
        if not cls.DB_FILE.exists():
            raise FileNotFoundError(f"Database file not found: {cls.DB_FILE}")
        
        if not cls.MAPPING_FILE.exists():
            raise FileNotFoundError(f"Mapping file not found: {cls.MAPPING_FILE}")

