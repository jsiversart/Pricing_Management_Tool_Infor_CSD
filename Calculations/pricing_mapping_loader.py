"""
Pricing Mapping Loader
======================
Loads pricing calculation mappings from Excel into SQLite.
"""

import pandas as pd


class PricingMappingLoader:
    """Loads pricing-related mapping tables from Excel"""
    
    def __init__(self, conn, config):
        """
        Initialize loader.
        
        Args:
            conn: SQLite database connection
            config: Configuration class
        """
        self.conn = conn
        self.config = config
    
    def load_pricing_multipliers(self):
        """
        Load pricing multipliers from Excel.
        
        This sheet contains the base price and list price multiplier tiers
        for each vendor. Columns are normalized with B- and L- prefixes.
        """
        sheet_name = self.config.SHEET_PRICING_MULTIPLIERS
        
        try:
            df = pd.read_excel(self.config.MAPPING_FILE, sheet_name=sheet_name)
            
            if df.empty:
                raise ValueError(f"Sheet '{sheet_name}' is empty")
            
            # Normalize column names with prefixes
            df = self._normalize_pricing_columns(df)
            
            # Load to database
            df.to_sql(
                self.config.TABLE_PRICING_MAP,
                self.conn,
                if_exists="replace",
                index=False
            )
            
            # Create index
            self.conn.execute(
                f'CREATE INDEX IF NOT EXISTS idx_{self.config.TABLE_PRICING_MAP}_vendor '
                f'ON {self.config.TABLE_PRICING_MAP}("Vendor")'
            )
            self.conn.commit()
            
            print(f"✅ Loaded {len(df)} pricing multiplier rules")
            
        except Exception as e:
            raise Exception(f"Error loading pricing multipliers: {e}")
        
        # Verify table has data
        if not self._table_has_rows(self.config.TABLE_PRICING_MAP):
            raise SystemExit(f"❌ {self.config.TABLE_PRICING_MAP} missing/empty. Aborting.")
    
    def load_part_rules(self):
        """
        Load part-specific pricing rules from Excel.
        
        This sheet contains special rules for individual parts:
        - Alternative base/list multipliers
        - Minimum list prices
        - Update flags (repl only, exclude, etc.)
        """
        sheet_name = self.config.SHEET_PART_RULES
        
        try:
            df = pd.read_excel(self.config.MAPPING_FILE, sheet_name=sheet_name)
            
            if df.empty:
                print(f"⚠️  Sheet '{sheet_name}' is empty")
                return
            
            # Load to database
            df.to_sql(
                self.config.TABLE_PART_RULES,
                self.conn,
                if_exists="replace",
                index=False
            )
            
            # Create indexes
            self.conn.execute(
                f'CREATE INDEX IF NOT EXISTS idx_{self.config.TABLE_PART_RULES}_internalprod '
                f'ON {self.config.TABLE_PART_RULES}("Internal Prod")'
            )
            self.conn.execute(
                f'CREATE INDEX IF NOT EXISTS idx_{self.config.TABLE_PART_RULES}_exclude '
                f'ON {self.config.TABLE_PART_RULES}("Exclude")'
            )
            self.conn.commit()
            
            print(f"✅ Loaded {len(df)} part-specific rules")
            
        except Exception as e:
            raise Exception(f"Error loading part rules: {e}")
        
        # Verify table has data
        if not self._table_has_rows(self.config.TABLE_PART_RULES):
            raise SystemExit(f"❌ {self.config.TABLE_PART_RULES} missing/empty. Aborting.")
    
    def load_prodline_exclusions(self):
        """
        Load product line exclusions from Excel.
        
        This sheet lists product lines that should NOT be updated
        via vendor 999 (commercial/misc) pricing updates.
        """
        sheet_name = self.config.SHEET_PRODLINE_EXCEPTIONS
        
        try:
            df = pd.read_excel(self.config.MAPPING_FILE, sheet_name=sheet_name)
            
            if df.empty:
                print(f"⚠️  Sheet '{sheet_name}' is empty")
                return
            
            # Load to database
            df.to_sql(
                self.config.TABLE_PRODLINE_EXCL,
                self.conn,
                if_exists="replace",
                index=False
            )
            self.conn.commit()
            
            print(f"✅ Loaded {len(df)} product line exclusions")
            
        except Exception as e:
            raise Exception(f"Error loading product line exclusions: {e}")
        
        # Verify table has data
        if not self._table_has_rows(self.config.TABLE_PRODLINE_EXCL):
            raise SystemExit(f"❌ {self.config.TABLE_PRODLINE_EXCL} missing/empty. Aborting.")
    
    def reindex_all(self):
        """Rebuild all indexes for better query performance"""
        try:
            self.conn.execute("REINDEX")
            self.conn.commit()
            print("✅ All indexes rebuilt")
        except Exception as e:
            print(f"⚠️  Error reindexing: {e}")
    
    def _normalize_pricing_columns(self, df):
        """
        Normalize pricing multiplier column names.
        
        Adds B- prefix to base price columns (1-8)
        Adds L- prefix to list price columns (9-12)
        
        Args:
            df: DataFrame with pricing multipliers
        
        Returns:
            DataFrame: With normalized column names
        """
        cols = ["" if pd.isna(c) else str(c) for c in df.columns]
        
        for idx in range(len(cols)):
            name = cols[idx].strip()
            
            # Base price columns (1-8)
            if self.config.BASE_PRICE_COLUMN_RANGE[0] <= idx <= self.config.BASE_PRICE_COLUMN_RANGE[1]:
                if not name.upper().startswith(self.config.BASE_PRICE_PREFIX):
                    cols[idx] = self.config.BASE_PRICE_PREFIX + name
            
            # List price columns (9-12)
            elif self.config.LIST_PRICE_COLUMN_RANGE[0] <= idx <= self.config.LIST_PRICE_COLUMN_RANGE[1]:
                if not name.upper().startswith(self.config.LIST_PRICE_PREFIX):
                    cols[idx] = self.config.LIST_PRICE_PREFIX + name
            
            else:
                cols[idx] = name
        
        df.columns = cols
        return df
    
    def _table_has_rows(self, table_name):
        """Check if table exists and has rows"""
        try:
            cursor = self.conn.execute(f"SELECT COUNT(1) FROM {table_name}")
            return cursor.fetchone()[0] > 0
        except:
            return False