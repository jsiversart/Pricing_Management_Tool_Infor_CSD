"""
Pricing Calculation Processor
=============================
Orchestrates the complete pricing calculation workflow.
"""

import sqlite3
import pandas as pd
from datetime import datetime
import random
import string

from pricing_mapping_loader import PricingMappingLoader
from pricing_query_engine import PricingQueryEngine
from pricing_exporter import PricingExporter
from pricing_logger import PricingLogger


class PricingCalculationProcessor:
    """
    Main processor for pricing calculations.
    
    Workflow:
        1. Load mapping files (pricing multipliers, part rules, exclusions)
        2. Execute pricing queries (updates, exceptions, supplemental)
        3. Process and normalize results
        4. Export files (updates CSV, exceptions Excel, supplemental reports)
        5. Log all exports
    """
    
    def __init__(self, config):
        """
        Initialize processor with configuration.
        
        Args:
            config: Configuration class (PricingCalculation)
        """
        self.config = config
        self.conn = None
        
        # Initialize components
        self.mapping_loader = None
        self.query_engine = None
        self.exporter = None
        self.logger = None
        
        # Results tracking
        self.results = {
            'update_count': 0,
            'exception_count': 0,
            'supplemental_count': 0,
            'file_count': 0,
            'files_created': []
        }
    
    def process(self):
        """
        Execute complete pricing calculation workflow.
        
        Returns:
            dict: Processing results with counts and file paths
        """
        try:
            self._initialize()
            self._load_mappings()
            self._execute_queries()
            self._export_results()
            return self.results
        
        except Exception as e:
            print(f"❌ Error in pricing calculation: {e}")
            raise
        
        finally:
            self._cleanup()
    
    def _initialize(self):
        """Initialize database connection and components"""
        print("\n📥 Initializing components...")
        
        # Ensure directories exist
        self.config.ensure_directories()
        
        # Connect to database
        self.conn = sqlite3.connect(self.config.DB_FILE)
        
        # Initialize components
        self.mapping_loader = PricingMappingLoader(self.conn, self.config)
        self.query_engine = PricingQueryEngine(self.conn, self.config)
        self.exporter = PricingExporter(self.config)
        
        log_file = self.config.LOG_FOLDER / self.config.LOG_FILE_NAME
        self.logger = PricingLogger(log_file)
        
        print("✅ Components initialized")
    
    def _load_mappings(self):
        """Load all mapping files into database"""
        print("\n📂 Loading mapping files...")
        
        self.mapping_loader.load_pricing_multipliers()
        self.mapping_loader.load_part_rules()
        self.mapping_loader.load_prodline_exclusions()
        self.mapping_loader.reindex_all()
        
        print("✅ Mapping files loaded")
    
    def _execute_queries(self):
        """Execute all pricing queries"""
        print("\n🔄 Executing pricing queries...")
        
        # Main updates query
        self.updates_df = self.query_engine.get_updates()
        if self.updates_df is not None:
            print(f"   Updates: {len(self.updates_df)} records")
            self.results['update_count'] = len(self.updates_df)
        
        # Exception queries
        self.exceptions_df = self.query_engine.get_exceptions(self.updates_df)
        if self.exceptions_df is not None:
            print(f"   Exceptions: {len(self.exceptions_df)} records")
            self.results['exception_count'] = len(self.exceptions_df)
        
        # Supplemental queries
        self.avgcost_df = self.query_engine.get_avgcost_adjustments()
        if self.avgcost_df is not None and not self.avgcost_df.empty:
            print(f"   AvgCost Adjustments: {len(self.avgcost_df)} records")
            self.results['supplemental_count'] += 1
        
        print("✅ Queries completed")
    
    def _export_results(self):
        """Export all results to files"""
        print("\n💾 Exporting results...")
        
        # 1. Export main updates
        if self.updates_df is not None and not self.updates_df.empty:
            self._export_updates()
        
        # 2. Export exceptions
        if self.exceptions_df is not None and not self.exceptions_df.empty:
            self._export_exceptions()
        
        # 3. Export supplemental reports
        if self.avgcost_df is not None and not self.avgcost_df.empty:
            self._export_avgcost()
        
        print("✅ Exports completed")
    
    def _export_updates(self):
        """Export main pricing updates"""
        # Remove arpvendno column before export
        export_df = self.updates_df.drop(columns=['arpvendno'], errors='ignore')
        
        # Generate random filename
        filename = self._generate_filename()
        filepath = self.exporter.export_csv(export_df, filename)
        
        # Log the export
        vendnos = self.updates_df['arpvendno'].dropna().unique().tolist() if 'arpvendno' in self.updates_df.columns else []
        self.logger.log_export(
            filename=filename,
            update_count=len(export_df),
            vendnos=vendnos,
            notes="Main pricing updates"
        )
        
        self.results['file_count'] += 1
        self.results['files_created'].append(filepath)
        
        print(f"   ✅ Updates: {filename}")
    
    def _export_exceptions(self):
        """Export pricing exceptions"""
        # Generate filename
        date_str = datetime.now().strftime("%y%m")
        rand_str = self._generate_random_suffix()
        filename = f"Pricing_Exceptions_{date_str}{rand_str}.xlsx"
        
        # Export
        filepath = self.exporter.export_excel(self.exceptions_df, filename, "Pricing Exceptions")
        
        # Remove duplicates
        self.exporter.remove_duplicates(filepath, 'prod')
        
        self.results['file_count'] += 1
        self.results['files_created'].append(filepath)
        
        print(f"   ✅ Exceptions: {filename}")
    
    def _export_avgcost(self):
        """Export avgcost supplemental report"""
        # Generate filename
        filename = self._generate_filename()
        filepath = self.exporter.export_csv(self.avgcost_df, filename)
        
        # Log it
        vendnos = self.avgcost_df.get('arpvendno', pd.Series()).dropna().unique().tolist()
        self.logger.log_export(
            filename=filename,
            update_count=len(self.avgcost_df),
            vendnos=vendnos,
            notes="Avg cost close to repl cost adjustments"
        )
        
        # Write summary text file
        txt_filename = f"cost_adj_summary_{datetime.now().strftime('%m%d%y')}.txt"
        txt_path = self.config.OUTPUT_DIR / txt_filename
        
        with open(txt_path, 'w') as f:
            f.write(f"Supplemental Cost Adjustment Export\n")
            f.write(f"Generated: {datetime.now().strftime('%m/%d/%Y %H:%M:%S')}\n")
            f.write(f"Export File: {filename}\n")
            f.write(f"Item Count: {len(self.avgcost_df)}\n\n")
            f.write("Updated Items:\n")
            for prod in self.avgcost_df['prod'].tolist():
                f.write(f"  {prod}\n")
        
        self.results['file_count'] += 2  # CSV + text file
        self.results['files_created'].append(filepath)
        self.results['files_created'].append(txt_path)
        
        print(f"   ✅ AvgCost: {filename}")
        print(f"   ✅ Summary: {txt_filename}")
    
    def _generate_filename(self):
        """Generate random filename (YYMM + 4 random chars)"""
        yymm = datetime.now().strftime("%y%m")
        rand_suffix = self._generate_random_suffix()
        return f"{yymm}{rand_suffix}.csv"
    
    def _generate_random_suffix(self):
        """Generate random suffix for filename"""
        return ''.join(random.choices(
            string.ascii_uppercase + string.digits,
            k=self.config.RANDOM_SUFFIX_LENGTH
        ))
    
    def _cleanup(self):
        """Cleanup resources"""
        if self.conn:
            self.conn.close()
        print("\n🧹 Cleanup complete")