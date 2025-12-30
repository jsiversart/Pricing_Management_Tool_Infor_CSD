"""
Pricing Automation - Master Orchestrator
========================================
Complete automated pricing system.

Workflow:
    1. Normalize vendor pricing files
    2. Calculate pricing updates
    3. Generate reports and exports
    4. Send notifications

Usage:
    python main.py
"""

import sys
from pathlib import Path
from datetime import datetime


def main():
    """
    Execute complete pricing automation workflow.
    
    Returns:
        int: Exit code (0 = success, 1 = error)
    """
    start_time = datetime.now()
    
    print("="*70)
    print(" "*15 + "PRICING AUTOMATION SYSTEM")
    print("="*70)
    print(f"Started: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70)
    
    try:
        # ========================================
        # STEP 1: NORMALIZE VENDOR PRICING FILES
        # ========================================
        print("\n" + "="*70)
        print("STEP 1: VENDOR PRICING FILE NORMALIZATION")
        print("="*70)
        
        from normalization_main import normalization_main
        norm_result = normalization_main()
        
        if norm_result['errors'] > 0:
            print(f"\n⚠️  WARNING: {norm_result['errors']} errors during normalization")
        
        # ========================================
        # STEP 2: CALCULATE PRICING UPDATES
        # ========================================
        print("\n" + "="*70)
        print("STEP 2: PRICING CALCULATIONS")
        print("="*70)
        
        from pricing_main import pricing_calculation_main
        pricing_result = pricing_calculation_main()
        
        # ========================================
        # STEP 3: SEND NOTIFICATIONS (OPTIONAL)
        # ========================================
        if pricing_result['update_count'] > 0:
            print("\n" + "="*70)
            print("STEP 3: NOTIFICATIONS")
            print("="*70)
            
            try:
                from Notifications.send_emails import run_queries_and_email
                run_queries_and_email()
                print("✅ Notifications sent")
            except ImportError:
                print("⚠️  Notification module not found, skipping")
            except Exception as e:
                print(f"⚠️  Notification error: {e}")
        
        # ========================================
        # FINAL SUMMARY
        # ========================================
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        print("\n" + "="*70)
        print("FINAL SUMMARY")
        print("="*70)
        print(f"\n📂 NORMALIZATION:")
        print(f"   Files Processed: {norm_result['files_processed']}")
        print(f"   Files Skipped: {norm_result.get('files_skipped', 0)}")
        print(f"   Total Records: {norm_result['total_records']}")
        print(f"   Records Loaded: {norm_result['records_loaded']}")
        if norm_result['errors'] > 0:
            print(f"   ⚠️  Errors: {norm_result['errors']}")
        
        print(f"\n💰 PRICING CALCULATIONS:")
        print(f"   Updates Generated: {pricing_result['update_count']}")
        print(f"   Exceptions Logged: {pricing_result['exception_count']}")
        print(f"   Supplemental Reports: {pricing_result['supplemental_count']}")
        print(f"   Files Created: {pricing_result['file_count']}")
        
        print(f"\n📄 FILES CREATED:")
        all_files = pricing_result.get('files_created', [])
        for filepath in all_files:
            print(f"   - {Path(filepath).name}")
        
        print(f"\n⏱️  EXECUTION TIME:")
        print(f"   Duration: {duration:.1f} seconds")
        print(f"   Completed: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        print("\n" + "="*70)
        print("✅ PROCESS COMPLETED SUCCESSFULLY")
        print("="*70)
        
        return 0
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Process interrupted by user")
        return 1
    
    except Exception as e:
        print(f"\n\n❌ FATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())