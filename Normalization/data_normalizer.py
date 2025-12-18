"""
Data Normalizer
==============
Normalizes extracted data into standard format for database loading.
"""

import pandas as pd


class DataNormalizer:
    """Normalizes extracted data into standard records"""
    
    def __init__(self, config):
        """
        Initialize normalizer with configuration.
        
        Args:
            config: Configuration class
        """
        self.config = config
    
    def normalize_records(self, extracted_data, effective_dates, vendor_num, mapping, source_file):
        """
        Normalize extracted data into standard record format.
        
        Args:
            extracted_data: Dict of {column_name: Series}
            effective_dates: Series of effective dates
            vendor_num: Vendor number from filename
            mapping: Mapping rules (Series)
            source_file: Source filename
        
        Returns:
            list: List of normalized record dicts
        """
        # Get configuration from mapping
        product_lines = self._get_product_lines(mapping)
        update_on_decrease = self._get_update_on_decrease(mapping)
        
        # Extract series
        part_numbers = extracted_data['part_numbers']
        costs = extracted_data['costs']
        list_prices = extracted_data.get('list_prices', pd.Series([''] * len(part_numbers)))
        prev_prices = extracted_data.get('prev_prices', pd.Series([''] * len(part_numbers)))
        wp_wise = extracted_data.get('wp_wise', pd.Series([''] * len(part_numbers)))
        tr_returnable = extracted_data.get('tr_returnable', pd.Series([''] * len(part_numbers)))
        core = extracted_data.get('core', pd.Series([''] * len(part_numbers)))
        ge_net = extracted_data.get('ge_net', pd.Series([''] * len(part_numbers)))
        vendor_override = extracted_data.get('vendor_override', pd.Series([''] * len(part_numbers)))
        
        # Normalize WP Wise values
        wp_wise = self._normalize_wp_wise(wp_wise)
        
        # Build records
        records = []
        
        for i, (part, cost) in enumerate(zip(part_numbers, costs)):
            # Skip rows with missing required data
            if pd.isna(part) or pd.isna(cost):
                continue
            
            # Determine vendor (override if specified)
            row_vendor = vendor_num
            if pd.notna(vendor_override.iloc[i]):
                override_val = str(vendor_override.iloc[i]).strip()
                if override_val:
                    row_vendor = override_val
            
            # Build record
            record = {
                "Dat_effect": effective_dates.iloc[i],
                "Vendor": row_vendor,
                "Prod_lines": product_lines,
                "Prod": str(part).strip(),
                "New_Repl": cost,
                "New_List": list_prices.iloc[i] if pd.notna(list_prices.iloc[i]) else '',
                "Previous_Repl": prev_prices.iloc[i] if pd.notna(prev_prices.iloc[i]) else '',
                "WP_Wise": wp_wise.iloc[i] if pd.notna(wp_wise.iloc[i]) else '',
                "TR_Returnable": tr_returnable.iloc[i] if pd.notna(tr_returnable.iloc[i]) else '',
                "Core_Value": core.iloc[i] if pd.notna(core.iloc[i]) else '',
                "GE_Net": ge_net.iloc[i] if pd.notna(ge_net.iloc[i]) else '',
                "Source_file": source_file,
                "File_Vendor": vendor_num,  # Always from filename
                "Update_Pricing_On_Decrease": update_on_decrease
            }
            
            records.append(record)
        
        return records
    
    def _get_product_lines(self, mapping):
        """Extract product lines from mapping"""
        product_lines_raw = mapping.get('Updatable Product Lines')
        
        if pd.isna(product_lines_raw) or str(product_lines_raw).strip() == '':
            return ''
        
        # Parse comma-separated list
        product_lines = [pl.strip() for pl in str(product_lines_raw).split(',') if pl.strip()]
        return ",".join(product_lines)
    
    def _get_update_on_decrease(self, mapping):
        """Extract Update Pricing On Decrease setting"""
        value = mapping.get('Update Pricing On Decrease', '')
        
        if pd.isna(value):
            return ''
        
        return str(value).strip().upper()
    
    def _normalize_wp_wise(self, wp_wise_series):
        """
        Normalize WP Wise values according to config rules.
        
        Rules (from config):
            - 'M' → 'N' (Non-Wise)
            - '' → 'Y' (Wise)
            - None → 'Y' (Wise)
            - Anything else → 'Y' (Wise)
        
        Args:
            wp_wise_series: Series of WP Wise values
        
        Returns:
            Series: Normalized WP Wise values
        """
        def normalize_value(val):
            if pd.isna(val):
                return self.config.DEFAULT_WP_WISE
            
            # Clean the value
            v = str(val).strip().upper().replace('\xa0', '')
            
            # Apply mapping rules
            if v in self.config.WP_WISE_MAPPING:
                return self.config.WP_WISE_MAPPING[v]
            
            # Default to Wise
            return self.config.DEFAULT_WP_WISE
        
        return wp_wise_series.apply(normalize_value)