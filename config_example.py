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