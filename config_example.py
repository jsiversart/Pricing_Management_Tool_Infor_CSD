# config_example.py
from pathlib import Path

# === PATHS ===
PATHS = {
    "variable_name": r"C:\Users\path\file.ext",
}

# === JDBC CONFIG ===
#actual variable name to use is "JDBC"
#compass credentials
JDBC = {
    "class": "",
    "url": "",
    "jar": "", #path to jar
    "user": "",
    "password": "",
}

class Config:
    # Existing paths...
    
    # If USE_EXCEL_MAPPINGS is False, use these defaults
    USE_EXCEL_MAPPINGS = True  # Set to False to use code-based rules
    
    # Default mapping rules (when not using Excel)
    DEFAULT_MAPPINGS = {
        '123': {  # Vendor 123
            'part_column': 'A',
            'cost_column': 'B',
            'list_column': 'C',
            'column_type': 'letter',
            'delimiter': ',',
            'product_lines': ['LINE1', 'LINE2'],
            'exclusions': [
                ('D', 'contains:obsolete'),
            ]
        },
        # Add more vendors...
    }

class PricingCalculation:
        """Configuration for pricing calculations and updates"""
        
        # === DATABASE ===
        DB_FILE = #path to database file)
        
        # === INPUT FILES ===
        MAPPING_FILE = #path to mapping file

        # Mapping sheet names
        SHEET_PRICING_MULTIPLIERS = #appropriate sheet name
        SHEET_PART_RULES = #appropriate sheet name
        SHEET_PRODLINE_EXCEPTIONS = #appropriate sheet name

        # === OUTPUT DIRECTORIES ===
        OUTPUT_DIR = #path to output directory
        LOG_FOLDER = #PATH to log folder
        
        # === OUTPUT FILES ===
        LOG_FILE_NAME = "pricing upload log.xlsx"
        
        # === PROCESSING SETTINGS ===
        
        # Filename format for exports
        FILENAME_FORMAT = "{yymm}{rand}.csv"  # e.g., "250112AB.csv"
        EXCEPTIONS_FORMAT = "Pricing_Exceptions_{yymm}{rand}.xlsx"
        
        # Random suffix length for filenames
        RANDOM_SUFFIX_LENGTH = 4
        
        # Price threshold for "no change"
        PRICE_CHANGE_THRESHOLD = 0.02  # 2 cents
        
        # === PRICING MULTIPLIER COLUMN LOGIC ===
        
        # Columns 1-8 should have "B-" prefix (base price tiers)
        BASE_PRICE_COLUMN_RANGE = (1, 8)
        BASE_PRICE_PREFIX = "B-"
        
        # Columns 9-12 should have "L-" prefix (list price tiers)
        LIST_PRICE_COLUMN_RANGE = (9, 12)
        LIST_PRICE_PREFIX = "L-"
        
        # === DATABASE TABLES ===
        
        # Source tables (from normalization)
        TABLE_VENDORPRICING = "vendorpricing"
        TABLE_CSDPDATA = "csdpdata"
        
        # Mapping tables (loaded from Excel)
        TABLE_PRICING_MAP = "pricing_map"
        TABLE_PART_RULES = "part_rules"
        TABLE_PRODLINE_EXCL = "prodline_excl"
        
        # === VENDOR SETTINGS ===
        
        # Special vendor number for commercial/misc items
        MISC_VENDOR = "999"
        
        # === AVGCOST SETTINGS ===
        
        # Tolerance for avgcost close to replcost (2.5%)
        AVGCOST_TOLERANCE_PERCENT = 0.025
        
        @classmethod
        def ensure_directories(cls):
            """Create all required directories"""
            cls.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            cls.LOG_FOLDER.mkdir(parents=True, exist_ok=True)