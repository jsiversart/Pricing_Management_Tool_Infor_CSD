"""
Pricing File Ingestion - Main Entry Point
=========================================
Reads vendor pricing files, applies mapping rules, and loads into SQLite.

Usage:
    python main.py
"""


def normalization_main():
    from pathlib import Path
    import sys

    # Add src to path if needed
    sys.path.insert(0, str(Path(__file__).parent))

    from config import Config
    from mapping_interpreter import PricingFileProcessor
    #from price_file_email_reports import run_queries_and_email


    """Main normalization function"""
    print("="*60)
    print("PRICING FILE INGESTION - STARTING")
    print("="*60)
    
    # Initialize processor
    processor = PricingFileProcessor(Config)
    
    # Run the complete ingestion workflow
    result = processor.process_all_files()
    
    # Summary
    print("\n" + "="*60)
    print("✅ INGESTION COMPLETE")
    print("="*60)
    print(f"Files Processed: {result['files_processed']}")
    print(f"Total Records: {result['total_records']}")
    print(f"Records Loaded: {result['records_loaded']}")
    print(f"Errors: {result['errors']}")
    print("="*60)
    
    # Run follow-up email reports
    if result['records_loaded'] > 0:
        print("\n📧 Running email reports...")
        run_queries_and_email()
    
    print("\n✅ PROCESS COMPLETED")
    return 0

