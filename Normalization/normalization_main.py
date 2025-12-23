"""
Pricing File Ingestion - Main Entry Point
=========================================
Reads vendor pricing files, applies mapping rules, and loads into SQLite.

Usage:
    python main.py
"""

# ### TESTING ONLY - REMOVE BEFORE DEPLOYMENT

# if __name__ == "__main__" and __package__ is None:
#     import sys
#     from pathlib import Path

#     PROJECT_ROOT = Path(__file__).resolve().parents[1]
#     sys.path.insert(0, str(PROJECT_ROOT))


# ### TESTING BLOCK END

def normalization_main():
    from pathlib import Path
    import sys
    from config import config
    from Normalization.mapping_interpreter import PricingFileProcessor
    from Notifications.send_emails import run_queries_and_email


    """Main normalization function"""
    print("="*60)
    print("PRICING FILE NORMALIZATION - STARTING")
    print("="*60)
    
    # Initialize processor
    processor = PricingFileProcessor(config)
    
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

# normalization_main()
