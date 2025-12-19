"""
Column Extractor
===============
Extracts required data columns from files based on mapping rules.
"""

import pandas as pd


class ColumnExtractor:
    """Extracts columns using letter-based or name-based indexing"""
    
    # Define all possible columns to extract
    COLUMN_DEFINITIONS = [
        ('Part # Column', 'part_numbers', True),
        ('Replacement Cost Column', 'costs', True),
        ('List Price Column', 'list_prices', False),
        ('Previous Price Column', 'prev_prices', False),
        ('WP Wise Column', 'wp_wise', False),
        ('TR Returnable Column', 'tr_returnable', False),
        ('Core Column', 'core', False),
        ('GE Net Column', 'ge_net', False),
        ('Vendor # Column', 'vendor_override', False),
        ('Description Column', 'description', False),
    ]
    
    def __init__(self, config):
        """
        Initialize extractor with configuration.
        
        Args:
            config: Configuration class
        """
        self.config = config
    
    def extract_columns(self, df, mapping):
        """
        Extract all required columns from dataframe.
        
        Args:
            df: DataFrame with file data
            mapping: Mapping rules (Series)
        
        Returns:
            dict: {column_name: Series} or None if extraction fails
        """
        col_type = mapping.get('Column Type Definition', '').strip().lower()
        
        if col_type == 'letter':
            return self._extract_by_letter(df, mapping)
        else:
            return self._extract_by_name(df, mapping)
    
    def _extract_by_letter(self, df, mapping):
        """Extract columns using letter-based indexing (A, B, C, ...)"""
        extracted = {}
        
        for mapping_col, result_key, required in self.COLUMN_DEFINITIONS:
            col_value = mapping.get(mapping_col)
            
            # Skip if not specified
            if pd.isna(col_value) or str(col_value).strip() == '':
                if required:
                    print(f"⚠️  Required column '{mapping_col}' not specified")
                    return None
                extracted[result_key] = pd.Series([''] * len(df))
                continue
            
            # Convert letter to index
            try:
                col_idx = self._letter_to_index(str(col_value).strip())
                
                if col_idx >= df.shape[1]:
                    print(f"⚠️  Column '{col_value}' (index {col_idx}) out of bounds (max {df.shape[1]-1})")
                    if required:
                        return None
                    extracted[result_key] = pd.Series([''] * len(df))
                    continue
                
                extracted[result_key] = df.iloc[:, col_idx]
                
            except Exception as e:
                print(f"⚠️  Error extracting column '{mapping_col}' with value '{col_value}': {e}")
                if required:
                    return None
                extracted[result_key] = pd.Series([''] * len(df))
        
        return extracted
    
    def _extract_by_name(self, df, mapping):
        """Extract columns using column names"""
        extracted = {}
        
        for mapping_col, result_key, required in self.COLUMN_DEFINITIONS:
            col_name = mapping.get(mapping_col)
            
            # Skip if not specified
            if pd.isna(col_name) or str(col_name).strip() == '':
                if required:
                    print(f"⚠️  Required column '{mapping_col}' not specified")
                    return None
                extracted[result_key] = pd.Series([''] * len(df))
                continue
            
            col_name = str(col_name).strip()
            
            # Check if column exists
            if col_name not in df.columns:
                print(f"⚠️  Column '{col_name}' not found in file")
                if required:
                    return None
                extracted[result_key] = pd.Series([''] * len(df))
                continue
            
            extracted[result_key] = df[col_name]
        
        return extracted
    
    def _letter_to_index(self, letter):
        """
        Convert column letter to zero-based index.
        
        Args:
            letter: Column letter (e.g., 'A', 'B', 'AA')
        
        Returns:
            int: Zero-based column index
        """
        letter = letter.upper()
        
        # Handle direct integer input
        if letter.isdigit():
            return int(letter)
        
        # Single letter (A-Z)
        if len(letter) == 1:
            return ord(letter) - ord('A')
        
        # Multiple letters (AA, AB, etc.)
        index = 0
        for char in letter:
            index = index * 26 + (ord(char) - ord('A') + 1)
        return index - 1