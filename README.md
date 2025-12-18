Pricing Update Script - Customization Guide

📁 File Structure

Your refactored script is now organized into clear, maintainable sections:

pricing\_automation/

├── pricing\_script.py          # Main script (the artifact above)

├── sql\_queries.py             # All SQL queries in functions

├── config.py                  # Optional: move Config class here

└── README.md                  # This guide

🎯 Quick Start



Copy the main script to pricing\_script.py

Create sql\_queries.py with the SQL functions (see template below)

Update Config paths to match your environment

Run: python pricing\_script.py



🔧 Key Customization Points

1\. Add Your SQL Queries

In the main script, find these placeholder sections and add your actual SQL:

Product Adds Query

Location: class SupplementalQueries → PRODUCT\_ADDS

Replace the placeholder with your logic for identifying new products:

pythonPRODUCT\_ADDS = """

-- Your SQL to identify products that need to be added

SELECT DISTINCT

&nbsp;   v.prod,

&nbsp;   v.Vendor AS arpvendno,

&nbsp;   -- add your columns here

FROM vendorpricing v

LEFT JOIN csdpdata c ON v.prod = c.prod

WHERE c.prod IS NULL  -- or your logic

"""

Validation Queries

Location: class ValidationQueries → VALIDATION\_QUERIES

Add as many validation queries as needed:

pythonVALIDATION\_QUERIES = {

&nbsp;   "Price\_Comparison": """

&nbsp;       -- Compare export vs current data

&nbsp;       SELECT \* FROM export\_temp e

&nbsp;       INNER JOIN csdpdata c ON e.prod = c.prod

&nbsp;       WHERE e.baseprice <> c.baseprice

&nbsp;   """,

&nbsp;   

&nbsp;   "Missing\_Vendors": """

&nbsp;       -- Check for orphaned vendor references

&nbsp;       SELECT DISTINCT arpvendno 

&nbsp;       FROM export\_temp

&nbsp;       WHERE arpvendno NOT IN (SELECT vendor\_id FROM vendors)

&nbsp;   """,

&nbsp;   

&nbsp;   # Add more queries here

}

2\. Configure Post-Processing Scripts

Location: class Config → POST\_PROCESS\_SCRIPTS

pythonPOST\_PROCESS\_SCRIPTS = \[

&nbsp;   r"P:\\Scripts\\update\_inventory.py",

&nbsp;   r"P:\\Scripts\\notify\_team.py",

]

These scripts run sequentially after the main process completes.

3\. Customize Output Locations

Location: class Config

pythonclass Config:

&nbsp;   OUTPUT\_DIR = r"P:\\Your\\Path\\Here"

&nbsp;   PRODUCT\_ADDS\_DIR = r"P:\\Your\\ProductAdds\\Path"

&nbsp;   VALIDATION\_DIR = r"P:\\Your\\Validation\\Path"

📊 What Gets Generated

Main Exports



Pricing Updates → {OUTPUT\_DIR}/{YYMM}{RAND}.csv



Contains all approved price changes

Ready for system import





Pricing Exceptions → {OUTPUT\_DIR}/Pricing\_Exceptions\_{YYMM}{RAND}.xlsx



Items that couldn't be updated (with reasons)

Duplicates removed automatically





Export Log → {LOG\_FOLDER}/pricing upload log.xlsx



Tracks all exports with timestamps and vendor info

Auto-fit column widths







Supplemental Reports



Avg Cost Adjustments → {OUTPUT\_DIR}/{YYMM}{RAND}.csv



Items where avg cost ≈ repl cost

Includes summary text file





Product Adds → {PRODUCT\_ADDS\_DIR}/PROD ADDS {DDMMYY}.xlsx



New products to add to system

Only generated if results found







Validation Reports



Validation Issues → {VALIDATION\_DIR}/Validation\_{QueryName}\_{timestamp}.xlsx



One file per validation query that fails

Only generated if issues detected







🔍 Understanding the Flow

1\. Load Mapping Files

&nbsp;  ├─ Pricing Multipliers (with B-/L- prefix logic)

&nbsp;  ├─ Part-Specific Rules

&nbsp;  └─ Product Line Exclusions



2\. Generate Main Updates

&nbsp;  ├─ Run UPDATES\_SQL

&nbsp;  ├─ Export to CSV

&nbsp;  └─ Log to Excel



3\. Generate Exceptions

&nbsp;  ├─ Run NO\_MATCH\_SQL

&nbsp;  ├─ Run NO\_CHANGE\_SQL

&nbsp;  ├─ Run SPECIAL\_PRICING\_SQL

&nbsp;  ├─ Run FAILSAFE\_SQL

&nbsp;  ├─ Anti-join against updates (remove duplicates)

&nbsp;  └─ Export to Excel



4\. Generate Supplemental Reports

&nbsp;  ├─ Avg Cost adjustments

&nbsp;  └─ Product adds



5\. Run Validations

&nbsp;  ├─ Load updates into temp table

&nbsp;  ├─ Run each validation query

&nbsp;  └─ Export reports if issues found



6\. Post-Processing

&nbsp;  └─ Execute external scripts



7\. Cleanup

&nbsp;  └─ Close database connection

🛠️ Advanced Customization

Adding New Report Types



Add SQL query to appropriate class:



pythonclass SupplementalQueries:

&nbsp;   YOUR\_NEW\_REPORT = """

&nbsp;   SELECT ...

&nbsp;   """



Add generation logic in PricingProcessor:



pythondef generate\_supplemental\_reports(self):

&nbsp;   # ... existing code ...

&nbsp;   

&nbsp;   # Your new report

&nbsp;   new\_report\_df = self.db.query\_to\_df(

&nbsp;       SupplementalQueries.YOUR\_NEW\_REPORT

&nbsp;   )

&nbsp;   

&nbsp;   if not new\_report\_df.empty:

&nbsp;       FileExporter.export\_excel(

&nbsp;           new\_report\_df,

&nbsp;           Config.YOUR\_DIR,

&nbsp;           "your\_filename.xlsx"

&nbsp;       )

Custom Export Formats

Modify FileExporter class to add new export types:

python@staticmethod

def export\_with\_formatting(df, directory, filename):

&nbsp;   """Export with custom Excel formatting"""

&nbsp;   filepath = os.path.join(directory, filename)

&nbsp;   

&nbsp;   with pd.ExcelWriter(filepath, engine='openpyxl') as writer:

&nbsp;       df.to\_excel(writer, sheet\_name='Data', index=False)

&nbsp;       

&nbsp;       # Add your formatting here

&nbsp;       workbook = writer.book

&nbsp;       worksheet = writer.sheets\['Data']

&nbsp;       # ... custom formatting ...

&nbsp;   

&nbsp;   return filepath

Adding Email Notifications

Add to PostProcessor class:

python@staticmethod

def send\_email\_notification(results):

&nbsp;   """Send email with export summary"""

&nbsp;   import smtplib

&nbsp;   from email.mime.text import MIMEText

&nbsp;   

&nbsp;   msg = MIMEText(f"Updates: {len(results\['updates'])} items")

&nbsp;   # ... configure and send ...

📝 SQL Queries Template (sql\_queries.py)

Create this file with all your SQL:

python"""

SQL Queries for Pricing Updates

================================

All SQL queries extracted to separate file for maintainability.

"""



def get\_updates\_sql():

&nbsp;   """Main pricing updates - paste your UPDATES\_SQL here"""

&nbsp;   return """

&nbsp;   /\* Your full UPDATES\_SQL \*/

&nbsp;   """



def get\_no\_match\_sql():

&nbsp;   """No match exceptions - paste your NO\_MATCH\_999\_MISC\_SQL here"""

&nbsp;   return """

&nbsp;   /\* Your full NO\_MATCH\_999\_MISC\_SQL \*/

&nbsp;   """



def get\_no\_change\_sql():

&nbsp;   """No change exceptions - paste your NO\_CHANGE\_SQL here"""

&nbsp;   return """

&nbsp;   /\* Your full NO\_CHANGE\_SQL \*/

&nbsp;   """



def get\_special\_pricing\_sql():

&nbsp;   """Special pricing exceptions - paste your SPECIAL\_PRICING\_APPLIES\_SQL here"""

&nbsp;   return """

&nbsp;   /\* Your full SPECIAL\_PRICING\_APPLIES\_SQL \*/

&nbsp;   """



def get\_failsafe\_sql():

&nbsp;   """Failsafe query - paste your FAILSAFE\_SQL here"""

&nbsp;   return """

&nbsp;   /\* Your full FAILSAFE\_SQL \*/

&nbsp;   """

🐛 Debugging Tips

Enable Verbose Logging

Add print statements in key methods:

pythondef generate\_updates(self):

&nbsp;   print(f"🔍 Running updates query...")

&nbsp;   df = self.db.query\_to\_df(get\_updates\_sql())

&nbsp;   print(f"   Found {len(df) if df is not None else 0} rows")

Test Individual Components

pythonif \_\_name\_\_ == "\_\_main\_\_":

&nbsp;   processor = PricingProcessor()

&nbsp;   processor.initialize()

&nbsp;   processor.load\_mapping\_files()

&nbsp;   processor.generate\_updates()  # Test just this

&nbsp;   processor.db.close()

Check Database State

python# Add helper method

def inspect\_tables(self):

&nbsp;   """Print all table names and row counts"""

&nbsp;   tables = self.db.conn.execute(

&nbsp;       "SELECT name FROM sqlite\_master WHERE type='table'"

&nbsp;   ).fetchall()

&nbsp;   

&nbsp;   for (table,) in tables:

&nbsp;       count = self.db.conn.execute(

&nbsp;           f"SELECT COUNT(\*) FROM {table}"

&nbsp;       ).fetchone()\[0]

&nbsp;       print(f"  {table}: {count} rows")

✅ Benefits of This Structure



Maintainability: Each class has a single, clear purpose

Testability: Methods can be tested independently

Extensibility: Easy to add new reports/validations

Readability: Clear workflow from top to bottom

Error Handling: Centralized try/catch in main process

Logging: Comprehensive tracking of all exports



🚀 Next Steps



Copy your original SQL queries into sql\_queries.py

Update the Config section with your actual paths

Add your product adds SQL logic

Add your validation queries

Test with a small dataset first

Add post-processing scripts as needed



Need help with any specific customization? Let me know!

