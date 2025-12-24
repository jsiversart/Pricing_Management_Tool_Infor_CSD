"""
Pricing Calculation - Main Entry Point
======================================
Calculates price updates from normalized vendor pricing data.

Usage:
    python pricing_main.py
    
Or call from main orchestrator:
    from pricing_main import pricing_calculation_main
    pricing_calculation_main()
"""

from config import PricingCalculation
from pricing_processor import PricingCalculationProcessor


def pricing_calculation_main():
    """Main pricing calculation function"""
    print("="*60)
    print("PRICING CALCULATIONS - STARTING")
    print("="*60)
    
    # Initialize processor
    processor = PricingCalculationProcessor(PricingCalculation)
    
    # Run the complete calculation workflow
    result = processor.process()
    
    # Summary
    print("\n" + "="*60)
    print("✅ PRICING CALCULATIONS COMPLETE")
    print("="*60)
    print(f"Updates Generated: {result['update_count']}")
    print(f"Exceptions Logged: {result['exception_count']}")
    print(f"Supplemental Reports: {result['supplemental_count']}")
    print(f"Files Created: {result['file_count']}")
    print("="*60)
    
    print("\n✅ PROCESS COMPLETED")
    return result


if __name__ == "__main__":
    pricing_calculation_main()