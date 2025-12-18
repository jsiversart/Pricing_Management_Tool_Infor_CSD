"""
Exclusion Filter
===============
Applies exclusion rules to filter out unwanted rows.
"""

import pandas as pd
import re


class ExclusionFilter:
    """Handles row-level exclusion filtering based on mapping rules"""
    
    def apply_filters(self, df, mapping):
        """
        Apply all exclusion filters defined in mapping.
        
        Args:
            df: DataFrame to filter
            mapping: Mapping rules (Series) with exclusion columns
        
        Returns:
            DataFrame: Filtered dataframe
        """
        exclusion_rules = self._extract_exclusion_rules(mapping)
        
        if not exclusion_rules:
            return df
        
        print(f"\n🔍 Applying {len(exclusion_rules)} exclusion rules...")
        original_len = len(df)
        
        col_type = mapping.get('Column Type Definition', '').strip().lower()
        
        for excl_col, excl_crit in exclusion_rules:
            df = self._apply_single_filter(df, excl_col, excl_crit, col_type)
        
        filtered_len = len(df)
        excluded_count = original_len - filtered_len
        
        if excluded_count > 0:
            print(f"   Excluded {excluded_count} rows ({filtered_len} remaining)")
        else:
            print(f"   No rows excluded")
        
        return df
    
    def _extract_exclusion_rules(self, mapping):
        """
        Extract exclusion rules from mapping.
        
        Returns:
            list: [(column, criteria), ...]
        """
        rules = []
        
        for col_name in mapping.index:
            col_clean = str(col_name).strip().lower()
            
            if col_clean.startswith("exclusion column"):
                # Extract suffix (e.g., "Exclusion Column 1" -> " 1")
                suffix = col_clean.split("exclusion column", 1)[-1].strip()
                
                # Find matching criteria column
                crit_col = f"Exclusion Criteria {suffix}"
                
                col_val = mapping.get(col_name)
                crit_val = mapping.get(crit_col)
                
                if pd.notna(col_val) and pd.notna(crit_val):
                    col_val_str = str(col_val).strip()
                    crit_val_str = str(crit_val).strip()
                    
                    if col_val_str and crit_val_str:
                        rules.append((col_val_str, crit_val_str))
        
        return rules
    
    def _apply_single_filter(self, df, excl_col, excl_crit, col_type):
        """
        Apply a single exclusion filter.
        
        Args:
            df: DataFrame to filter
            excl_col: Column identifier (letter or name)
            excl_crit: Exclusion criteria
            col_type: 'letter' or 'named'
        
        Returns:
            DataFrame: Filtered dataframe
        """
        try:
            # Get column data
            if col_type == 'letter':
                col_idx = ord(excl_col.upper()) - ord('A')
                if col_idx >= df.shape[1]:
                    print(f"   ⚠️  Column '{excl_col}' out of bounds, skipping")
                    return df
                col_data = df.iloc[:, col_idx]
            else:
                if excl_col not in df.columns:
                    print(f"   ⚠️  Column '{excl_col}' not found, skipping")
                    return df
                col_data = df[excl_col]
            
            # Apply exclusion match
            before = len(df)
            mask = ~col_data.fillna("").astype(str).apply(
                lambda v: self._exclusion_match(v, excl_crit)
            )
            df = df[mask]
            after = len(df)
            
            if after < before:
                print(f"   → '{excl_col}' with '{excl_crit}': kept {after}/{before} rows")
            
            return df
            
        except Exception as e:
            print(f"   ⚠️  Error applying filter on '{excl_col}': {e}")
            return df
    
    def _exclusion_match(self, value, rule):
        """
        Check if value matches exclusion rule.
        
        Supported rule formats:
            =value              : Exact match
            !=value             : Not equal
            contains:a|b        : Contains any of a or b
            not contains:a|b    : Does not contain any of a or b
            in:a|b|c            : Value is in list
            not in:a|b|c        : Value is not in list
            regex:pattern       : Matches regex pattern
        
        Args:
            value: Value to check
            rule: Rule string
        
        Returns:
            bool: True if value should be EXCLUDED
        """
        value = str(value).strip()
        rule = rule.strip()
        
        if rule.startswith('='):
            return value == rule[1:].strip()
        
        elif rule.startswith('!='):
            return value != rule[2:].strip()
        
        elif rule.lower().startswith('contains:'):
            search_terms = [t.strip().lower() for t in rule[9:].split('|')]
            return any(term in value.lower() for term in search_terms)
        
        elif rule.lower().startswith('not contains:'):
            search_terms = [t.strip().lower() for t in rule[13:].split('|')]
            return all(term not in value.lower() for term in search_terms)
        
        elif rule.lower().startswith('in:'):
            options = [x.strip() for x in rule[3:].split('|')]
            return value in options
        
        elif rule.lower().startswith('not in:'):
            options = [x.strip() for x in rule[7:].split('|')]
            return value not in options
        
        elif rule.lower().startswith('regex:'):
            pattern = rule[6:].strip()
            return bool(re.search(pattern, value))
        
        else:
            # Fallback to exact match
            return value == rule