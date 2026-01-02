"""
Pricing File Processor
=====================
Main orchestrator for reading, mapping, and loading vendor pricing files.
"""

import pandas as pd
import os
from datetime import datetime
import sqlite3

from Normalization.file_reader import FileReaderFactory
from Normalization.mapping_loader import MappingRuleLoader
from Normalization.column_extractor import ColumnExtractor
from Normalization.data_normalizer import DataNormalizer
from Normalization.exclusion_filter import ExclusionFilter
from Data_Handling.database_handler import DatabaseHandler


class PricingFileProcessor:
    """
    Main processor that orchestrates the pricing file ingestion workflow.
    
    Workflow:
        1. Load mapping rules from Excel
        2. Find and iterate through price files
        3. For each file:
           a. Parse vendor # and date from filename
           b. Load appropriate mapping rules
           c. Read file based on mapping specs
           d. Apply exclusion filters
           e. Extract required columns
           f. Normalize data
        4. Load all normalized data into SQLite
        5. Create indexes
    """
    
    def __init__(self, config):
        """
        Initialize processor with configuration.
        
        Args:
            config: Configuration class with all settings
        """
        self.config = config
        self.mapping_loader = MappingRuleLoader(config)
        self.file_reader_factory = FileReaderFactory(config)
        self.exclusion_filter = ExclusionFilter()
        self.column_extractor = ColumnExtractor(config)
        self.normalizer = DataNormalizer(config)
        self.db_handler = DatabaseHandler(config)
        
        self.normalized_data = []
        self.stats = {
            'files_processed': 0,
            'files_skipped': 0,
            'total_records': 0,
            'records_loaded': 0,
            'errors': 0
        }
    
    def process_all_files(self):
        """
        Process all pricing files in the configured folder.
        
        Returns:
            dict: Processing statistics
        """
        # Load mapping rules
        print("\n📂 Loading mapping rules...")
        mapping_df = self.mapping_loader.load_mappings()
        print(f"✅ Loaded mappings for {len(mapping_df)} vendors")
        
        # Get list of files to process
        files = self._get_price_files()
        print(f"\n📁 Found {len(files)} files to process")
        
        # Process each file
        for file_path in files:
            try:
                self._process_single_file(file_path, mapping_df)
            except Exception as e:
                print(f"\n❌ Error processing {file_path.name}: {e}")
                self.stats['errors'] += 1
                continue
        
        # Load data into database
        if self.normalized_data:
            print(f"\n💾 Loading {len(self.normalized_data)} records into database...")
            self.db_handler.load_data(self.normalized_data)
            self.stats['records_loaded'] = len(self.normalized_data)
            print("✅ Data loaded successfully")

            # print("\n⚡ Creating / refreshing indexes...")
            # with sqlite3.connect(self.config.DB_FILE) as conn:
            #     cur = conn.cursor()

            #     cur.execute("""
            #         CREATE INDEX IF NOT EXISTS idx_vendorpricing_vendor_prod
            #         ON vendorpricing(Vendor, prod)
            #         WHERE New_Repl IS NOT NULL
            #     """)

            #     cur.execute("""
            #         CREATE INDEX IF NOT EXISTS idx_csdpdata_vendor_prod
            #         ON csdpdata(arpvendno, prod)
            #     """)

            #     cur.execute("""
            #         CREATE INDEX IF NOT EXISTS idx_csdpdata_vendor_lookup
            #         ON csdpdata(arpvendno, lookup_prod)
            #     """)

            #     conn.execute("ANALYZE")

            # print("✅ Indexes ready")
        else:
            print("\n⚠️  No data to load")
        
        return self.stats
    
    def _get_price_files(self):
        """Get list of pricing files from configured folder"""
        folder = self.config.PRICE_FILES_FOLDER
        
        if not folder.exists():
            raise FileNotFoundError(f"Price files folder not found: {folder}")
        
        files = []
        for file_path in folder.iterdir():
            if file_path.is_file() and file_path.suffix in self.config.SUPPORTED_EXTENSIONS:
                files.append(file_path)
        
        return sorted(files)
    
    def _process_single_file(self, file_path, mapping_df):
        """
        Process a single pricing file.
        
        Args:
            file_path: Path to the file
            mapping_df: DataFrame with mapping rules
        """
        print(f"\n{'='*60}")
        print(f"Processing: {file_path.name}")
        print(f"{'='*60}")
        
        # Parse vendor number and date from filename
        file_info = self._parse_filename(file_path.name)
        if not file_info:
            print(f"⚠️  Skipping {file_path.name}: Invalid filename format")
            self.stats['files_skipped'] += 1
            return
        
        vendor_num = file_info['vendor_num']
        effective_date = file_info['effective_date']
        
        print(f"Vendor: {vendor_num}")
        print(f"Effective Date: {effective_date}")
        
        # Get mapping rules for this vendor
        mapping = self._get_vendor_mapping(mapping_df, vendor_num)
        if mapping is None:
            print(f"⚠️  No mapping found for vendor {vendor_num}, skipping")
            self.stats['files_skipped'] += 1
            return
        
        print(f"\n📋 Mapping rules:")
        print(mapping.to_string())
        
        # Read the file using appropriate reader
        df = self.file_reader_factory.read_file(file_path, mapping)
        if df is None or df.empty:
            print(f"⚠️  No data read from file")
            self.stats['files_skipped'] += 1
            return
        
        print(f"\n📊 Read {len(df)} rows, {len(df.columns)} columns")
        print(f"Columns: {list(df.columns)[:10]}...")  # Show first 10 columns
        
        # Apply exclusion filters
        original_count = len(df)
        df = self.exclusion_filter.apply_filters(df, mapping)
        filtered_count = len(df)
        
        if filtered_count < original_count:
            print(f"🔍 Filtered: {original_count} → {filtered_count} rows ({original_count - filtered_count} excluded)")
        
        if df.empty:
            print(f"⚠️  All rows filtered out")
            self.stats['files_skipped'] += 1
            return
        
        # Extract required columns
        extracted_data = self.column_extractor.extract_columns(df, mapping)
        if not extracted_data:
            print(f"⚠️  Failed to extract columns")
            self.stats['files_skipped'] += 1
            return
        
        # Determine effective dates (file-level or row-level)
        effective_dates = self._get_effective_dates(df, mapping, effective_date)
        
        # Normalize data into standard format
        records = self.normalizer.normalize_records(
            extracted_data=extracted_data,
            effective_dates=effective_dates,
            vendor_num=vendor_num,
            mapping=mapping,
            source_file=file_path.name
        )
        
        print(f"✅ Extracted {len(records)} records")
        
        self.normalized_data.extend(records)
        self.stats['files_processed'] += 1
        self.stats['total_records'] += len(records)
    
    def _parse_filename(self, filename):
        """
        Parse vendor number and date from filename.
        
        Args:
            filename: Name of the file (e.g., "123 010125.csv")
        
        Returns:
            dict: {'vendor_num': str, 'effective_date': date} or None
        """
        import re
        
        match = re.match(self.config.FILE_NAME_PATTERN, filename)
        if not match:
            return None
        
        vendor_num, raw_date = match.groups()
        
        try:
            effective_date = datetime.strptime(raw_date, self.config.DATE_FORMAT).date()
        except ValueError:
            print(f"⚠️  Invalid date in filename: {raw_date}")
            return None
        
        return {
            'vendor_num': vendor_num,
            'effective_date': effective_date
        }
    
    def _get_vendor_mapping(self, mapping_df, vendor_num):
        """
        Get mapping rules for a specific vendor.
        
        Args:
            mapping_df: DataFrame with all mappings
            vendor_num: Vendor number as string
        
        Returns:
            Series: Mapping row for the vendor, or None
        """
        mapping = mapping_df[mapping_df['Vendor #'] == vendor_num]
        
        if mapping.empty:
            return None
        
        return mapping.iloc[0]
    
    def _get_effective_dates(self, df, mapping, default_date):
        """
        Get effective dates for each row (file-level or row-level).
        
        Args:
            df: DataFrame with file data
            mapping: Mapping rules for this vendor
            default_date: Default date from filename
        
        Returns:
            Series: Effective date for each row
        """
        date_col = mapping.get('Effective Date Column')
        
        # Check if date column specified and exists
        if pd.notna(date_col) and str(date_col).strip() and str(date_col).strip() in df.columns:
            date_col_name = str(date_col).strip()
            print(f"📅 Using row-level dates from column: {date_col_name}")
            
            dates = pd.to_datetime(df[date_col_name], errors='coerce').dt.date
            dates = dates.fillna(default_date)
            return dates
        else:
            # Use file-level date for all rows
            print(f"📅 Using file-level date: {default_date}")
            return pd.Series([default_date] * len(df))