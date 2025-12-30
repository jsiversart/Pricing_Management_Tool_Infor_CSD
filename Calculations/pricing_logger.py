"""
Pricing Logger
=============
Maintains Excel log of all pricing exports.
"""

import pandas as pd
from datetime import datetime
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter


class PricingLogger:
    """Logs pricing exports to Excel file"""
    
    def __init__(self, log_file):
        """
        Initialize logger.
        
        Args:
            log_file: Path to log Excel file
        """
        self.log_file = log_file
    
    def log_export(self, filename, update_count, vendnos=None, notes=""):
        """
        Add export entry to log.
        
        Args:
            filename: Name of exported file
            update_count: Number of records exported
            vendnos: List of vendor numbers affected
            notes: Optional notes
        """
        # Build vendor string
        if vendnos and len(vendnos) > 0:
            vendno_str = ", ".join(map(str, sorted(vendnos)))
        else:
            vendno_str = ""
        
        # Create log entry
        log_entry = {
            "File_Name": filename,
            "File_Creation_TS": datetime.now().strftime("%m/%d/%Y %H:%M:%S"),
            "ARP_Vendnos": vendno_str,
            "Update_Count": update_count,
            "Min_Effective_Date": "",
            "Max_Effective_Date": "",
            "Notes": notes
        }
        
        # Append to or create log file
        if self.log_file.exists():
            log_df = pd.read_excel(self.log_file)
            log_df = pd.concat([log_df, pd.DataFrame([log_entry])], ignore_index=True)
        else:
            log_df = pd.DataFrame([log_entry])
        
        # Save log
        log_df.to_excel(self.log_file, index=False)
        
        # Auto-fit columns
        self._auto_fit_columns()
    
    def _auto_fit_columns(self):
        """Auto-fit column widths in log file"""
        try:
            wb = load_workbook(self.log_file)
            ws = wb.active
            
            for col in ws.columns:
                max_length = 0
                col_letter = get_column_letter(col[0].column)
                
                for cell in col:
                    try:
                        max_length = max(max_length, len(str(cell.value)))
                    except:
                        pass
                
                ws.column_dimensions[col_letter].width = max_length + 2
            
            wb.save(self.log_file)
        except Exception as e:
            print(f"⚠️  Auto-fit error: {e}")