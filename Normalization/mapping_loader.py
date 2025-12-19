"""
Mapping Rule Loader
==================
Loads and validates mapping rules from Excel file.
"""

import pandas as pd


class MappingRuleLoader:
    """Loads vendor mapping rules from Excel"""
    
    def __init__(self, config):
        """
        Initialize loader with configuration.
        
        Args:
            config: Configuration class
        """
        self.config = config
    
    def load_mappings(self):
        """
        Load mapping rules from Excel file.
        
        Returns:
            DataFrame: Mapping rules with validated columns
        """
        # Load Excel sheet
        df = pd.read_excel(
            self.config.MAPPING_FILE,
            sheet_name=self.config.MAPPING_SHEET_NAME
        )
        
        # Ensure required columns exist
        for col in self.config.REQUIRED_MAPPING_COLUMNS:
            if col not in df.columns:
                df[col] = ''
        
        # Normalize all mapping columns
        all_cols = self.config.REQUIRED_MAPPING_COLUMNS + self.config.OPTIONAL_MAPPING_COLUMNS
        
        for col in all_cols:
            if col in df.columns:
                df[col] = df[col].fillna('').astype(str).str.strip()
        
        # Validate at least one vendor exists
        df['Vendor #'] = (
                df['Vendor #']
                .fillna('')
                .astype(str)
                .str.strip()
                .str.replace(r'\.0$', '', regex=True)
            )

            # Validate at least one vendor exists
        if df.empty or df['Vendor #'].eq('').all():
            raise ValueError("No vendors found in mapping file")
        
        return df