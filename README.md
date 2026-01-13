# Pricing Management System Documentation

**Automated vendor pricing updates and monitoring system**

A Python-based tool that processes vendor price files, applies mapping rules, and generates import-ready files for your pricing system (SAAFT/CSD).

---

## 📑 Table of Contents

- [Quick Start](#-quick-start)
- [Prerequisites](#-prerequisites)
- [System Overview](#-system-overview)
- [Directory Structure](#-directory-structure)
- [File Naming Conventions](#-file-naming-conventions)
- [Mapping Configuration](#-mapping-configuration)
- [Running the System](#-running-the-system)
- [Output Files](#-output-files)
- [Catalog Additions](#-catalog-adds)
- [Email Notifications - CSD Maintenance](#-email-notifications-maint)
- [Post-Processing Steps](#-post-processing-steps)
- [Troubleshooting](#-troubleshooting)
- [Advanced Topics](#-advanced-topics)

---

## Quick Start

### Required Paths

```
Input Directory:  P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Pricing Files In
Output Directory: P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Update Files Out
Mapping File:     P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Price update mapping rules.xlsx
Template File:    P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Pricing Files In\resources\999 MMDDYY template.xlsx
```

### Basic Workflow

1. Place price files in input directory with correct naming: `[vendor#] [MMDDYY].[ext]`
2. Verify mapping rules, pricing multipliers are configured for all vendors
3. Run `python main.py`
4. Import generated CSV files into SAAFT/CSD
5. Run DCDCF and PDAPF
6. Archive processed files

---

## Prerequisites

Before running the system, ensure:

### 1. **Price Files Are Ready**
- All vendor price files are placed in the **input directory**
- Files follow the naming convention: `[vendor number] [MMDDYY].[ext]`
  - Example: `775 010826.txt`
  - Example: `123 123125.csv`

### 2. **Mapping File Is Configured**
The mapping file (`Price update mapping rules.xlsx`) must contain:

- **[mapping] tab**: Column mappings for each vendor
- **[matrix] tab**: Pricing multipliers and rules for each vendor
- **[rules] column**: Special pricing rules notation
- **[part specific rules] tab**: Part-specific rules (for individual item exceptions)

### 3. **Miscellaneous Updates (Optional)**
For non-price-file updates:
- Use the template: `999 MMDDYY template.xlsx`
- Set vendor number to **999**
- List actual vendor numbers for each item in the template
- Items will be repriced based on their specific vendor number

---

## System Overview

### What It Does

The Pricing Management System automates the process of:

1. **Reading** vendor price files in various formats
2. **Normalizing** data according to mapping rules
3. **Calculating** new prices based on multipliers and special rules
4. **Generating** import-ready CSV files
5. **Identifying** exceptions and pricing issues
6. **Tracking** all pricing updates in a centralized log

### Key Components

```
Pricing_Management/
├── main.py                    # Main execution script
├── test_run.py               # Testing script
├── config_example.py         # Configuration template
├── Calculations/             # Pricing calculation logic
├── Data_Handling/            # File I/O and data processing
├── Normalization/            # Data standardization
└── Notifications/            # Alerting and reporting
```

---

## 📁 Directory Structure

### Input Directory
**Location**: `P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Pricing Files In`

This is where you place vendor price files for processing. Each file should follow the naming convention.

**Subdirectories**:
- `resources/`: Contains the misc update template (`999 MMDDYY template.xlsx`)
- `archive/`: Move processed files here after successful import

### Output Directory
**Location**: `P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Update Files Out`

Generated files appear here:
- Main import CSV files
- Exception reports
- Summary files

**Subdirectories**:
- `archive/`: Move processed output files here after successful import

---

## 📝 File Naming Conventions

### Input Files (Vendor Price Files)

**Format**: `[vendor number] [MMDDYY].[extension]`

**Examples**:
- `775 010826.txt` - Vendor 775, January 8, 2026
- `123 123125.csv` - Vendor 123, December 31, 2025
- `999 011526.xlsx` - Miscellaneous updates, January 15, 2026

**Rules**:
- Vendor number can be any length
- Date must be exactly 6 digits (MMDDYY)
- Space between vendor number and date is required
- File extension can be: `.txt`, `.csv`, `.xlsx`, `.xls`

### Output Files

**Main Import File**: `[YYMM][random string].csv`
- Example: `2601abc1.csv` (January 2026)

**Exceptions File**: `Pricing_Exceptions_[YYMM][random string].xlsx`

**Cost Adjustment Summary**: `cost_adj_for_replcost_equal_avgcost_MMDDYY.txt`
- Generated only when deferred pricing items exist

---

## 🗺️ Mapping Configuration

The mapping file (`Price update mapping rules.xlsx`) is the heart of the system. It contains three critical tabs:

### 1. [mapping] Tab - Column Mappings

Defines how columns in vendor price files map to your system fields. Each vendor may have different file formats, column names, and data structures.

**Core Concept**: The system needs to know where to find critical data in each vendor's file. Some vendors use named columns (headers), others use fixed letter positions, and some use fixed-width formats.

**Required Columns in Mapping Tab**:

- **Vendor #**: Vendor number (must match filename)
- **Updatable Product Lines**: Which product lines from this vendor should be processed
  - Example: `TRLGPT, TRSMPT, TREXCL` or `WPEP, WPDISP, WPMSBR`
- **Column Type Definition**: How columns are identified in the vendor file
  - `Name`: Use column headers/names
  - `Letter`: Use Excel-style column letters (A, B, C, etc.)
  - `fixed width`: Use character positions
- **Part # Column**: Where to find the part/item number
- **Replacement Cost Column**: Where to find the cost
- **Description Column**: Where to find the item description
- **List Price Column**: Vendor's list price (if provided)
- **Previous Price Column**: Last communicated price (if available)
- **Effective Date Column**: When pricing becomes effective
- **Additional columns as needed** (Vendor #, Core, returnable flags, etc.)

**Column Type Examples**:

1. **Name-Based Mapping** (vendor uses headers):
   ```
   Column Type: Name
   Part # Column: MNEMONIC
   Replacement Cost Column: New_Net
   Description Column: DESCRIPTION
   ```
   System looks for columns with these exact names in the vendor file

2. **Letter-Based Mapping** (no headers, use column positions):
   ```
   Column Type: Letter
   Part # Column: A
   Replacement Cost Column: E
   Description Column: D
   List Price Column: K
   ```
   System uses Excel-style column letters (A=1st column, B=2nd, etc.)


**Special Configuration Options**:

- **Alternative Delimiter**: 
  - Default: Comma (,) for CSV files
  - Override examples: `\t` (tab), `~` (tilde), `|` (pipe)
  - Used when vendor file uses non-standard separators

- **Update Pricing On Decrease**: 
  - `Y`: Update prices even when they go down
	- margins will be protected by deferred repricing alert checks, if the price is going down and item would be pushed under margin, replcost only is updated, base and list updates deferred
  - Blank/N: Only update when prices increase (safety feature)

- **Exclusion Criteria** (up to 3 sets):
  - **Exclusion Column X**: Which column to check
  - **Exclusion Criteria X**: What to look for
  
  **Exclusion Types**:
  - `in:` - Exact match(es), comma-separated
    - Example: `in:0` excludes items where price = 0
    - Example: `in:USE|KIT` excludes items marked USE or KIT
  - `contains:` - Partial text match
    - Example: `contains:NLA` excludes items with "NLA" in description
    - Example: `contains:999` excludes items with 999 in specified column

**Real-World Examples**:

**Example 1 - Vendor 775 (Named columns, multiple exclusions)**:
```
Vendor: 775
Product Lines: TRLGPT, TRSMPT, TREXCL
Column Type: Name
Part #: MNEMONIC
Cost: New_Net
Description: DESCRIPTION
Previous Price: Last_Communicated_Net
Effective Date: Effective_Date
Additional Rules: y (has returnable flag)
Update On Decrease: Y
Exclusion 1: New_Net | in:0 (skip items with 0 cost)
```

**Example 2 - Vendor 825 (Letter-based, custom delimiter)**:
```
Vendor: 825
Product Lines: WPEP, WPDISP, WPMSBR, WPMSDC, WPVP
Column Type: Letter
Part #: B
Cost: I
Description: D
List Price: K
Vendor # Column: Q
Returnable Column: M
Additional Rules: y (core value handling)
Alternative Delimiter: ~ (tilde)
Update On Decrease: Y
Exclusion 1: C | in:USE|KIT (skip USE and KIT items)
```

**Example 3 - Vendor 797 (Fixed-width format)**:
```
Vendor: 797
Product Lines: WCEP, WCUPDT, WCPT
Column Type: fixed width
Widths: 0-14;15-33;34-35;36-36;37-37;38-38;...
Additional Rules: y
Update On Decrease: Y
Exclusion 1: B | contains:USE
Exclusion 2: N | contains:999
```

**Example 4 - Vendor 999 (Miscellaneous updates)**:
```
Vendor: 999
Column Type: Name
Part #: Part Number
Cost: New Price
Previous Price: Old Price
Vendor: Vendor (each row specifies its actual vendor)
Update On Decrease: Y
```
Used for one-off updates where each item may belong to different vendors

**Tips for Configuration**:

1. **Always verify column mappings** before first run with new vendor
2. **Test with small sample** to ensure mappings are correct
3. **Document special cases** in NOTES column
4. **Review exclusions carefully** - they permanently skip items
5. **Use fixed-width only when necessary** - it's more fragile
6. **Keep alternative delimiters consistent** across similar vendors


### 2. [matrix] Tab - Pricing Rules

Contains pricing multipliers for each vendor based on cost ranges. The system applies different multipliers depending on the item's cost level.

**Structure**:
```
Vendor | 0.01-1.49 | 1.5-4.99 | 5-49.99 | ... | 0.01-4.99 | 5-49.99 | ... | Special Rules
-------|-----------|----------|---------|-----|-----------|---------|-----|---------------
17     | 1.5       | 1.5      | 1.5     | ... | 2.5       | 2.5     | ... | 
47     | 1.43      | 1.43     | 1.43    | ... | 2.5       | 2.5     | ... | take_min
```

**Column Groups**:

1. **Base Price Multipliers** (first set of cost ranges):
   - 0.01-1.49, 1.5-4.99, 5-49.99, 50-74.99, 75-99.99, 100-499.99, 500-999.99, 1000-999999
   - Applied to replacement cost to calculate base selling price
   - Example: Item costs $10, falls in 5-49.99 range, uses that column's multiplier

2. **List Price Multipliers** (second set of cost ranges):
   - 0.01-4.99, 5-49.99, 50-74.99, 75-99999
   - Applied to replacement cost to calculate list price
   - Higher than base price multipliers

**Special Pricing Rules**:

The system supports special rules in the final columns:

- **take_min**: Use the lower value between calculated price and vendor's list price
  - Example: Calculated = $15, Vendor List = $12 → Use $12
- **take_max**: Use the higher value between calculated price and vendor's list price
  - Example: Calculated = $15, Vendor List = $18 → Use $18
- **list_or_baseX**: If a vendor list price is present, use the vendor list for list price, unless vendor list price is less than calculated base price.  If  list price is less than calculated base price, base price is multiplied by X 	(change x to multiplier) and that is used for list. 


**How It Works**:
1. System identifies item's replacement cost
2. Determines which cost range the item falls into
3. Applies corresponding multiplier from that column
4. If special rules exist, applies those after calculation
5. Final price is used for the update


### 3. [parts specific rules] Tab - Part-Specific Rules

**Purpose**: Override general vendor rules for specific parts that require special handling

**Use Cases**:
- Items with high average cost but lower replacement cost- that need base and list price holds until average costs stabilize
- Items requiring alternative multipliers different from vendor defaults
- Items that should only update replacement cost (not pricing)
- Exclusion of specific items from updates
- Items with minimum list price requirements
- Special product-specific agreements or contracts

**Column Definitions**:

- **Internal Prod**: Your internal product/part number
- **Exclude**: Mark to completely exclude item from any updates
- **Update_repl_only**: Only update replacement cost, don't change selling prices
  - Use when: Costs are volatile or average cost is elevated
- **Alt_base_mult**: Alternative base price multiplier (overrides [matrix] tab)
  - Example: 1.35, 1.65, 2.48
- **Alt_list_mult**: Alternative list price multiplier (overrides [matrix] tab)
  - Example: 2.48 for special product categories
- **Min_List**: Enforce minimum list price regardless of calculation
- **Avg_cost_hold**: Hold pricing updates until average cost aligns with replacement cost
  - Common scenario: Average cost is high, wait for it to drop closer to replacement cost
- **Update_repl_only-NOT_CHECKING_AVG**: Update replacement cost only, bypass average cost checks
  - Use for: Items with persistent cost calculation issues.  This field is informational only
- **Reasoning**: Document why the rule exists (for future reference)

**Typical Scenarios**:

1. **High Average Cost Hold**:
   ```
   Avg_cost_hold = Y
   Reasoning: "avg cost high, hold base and list til avg close to replcost"
   ```
   System will skip price updates but may still update replacement cost

2. **Alternative Multipliers**:
   ```
   Alt_base_mult = 1.65
   Alt_list_mult = 2.48
   Reasoning: "Battery multiplier"
   ```
   Used for special product categories with different margin requirements

3. **Replacement Cost Only**:
   ```
   Update_repl_only = Y
   Reasoning: "addon cost issue - only update replacement cost until resolved"
   ```
   Updates cost but freezes selling prices until issue is resolved

4. **Special Agreement**:
   ```
   Alt_base_mult = 1.35
   Reasoning: "Per Mark" or "Special contract"
   ```
   Custom pricing per business agreement

**Important**: 
- Part-specific rules in [tab] tab **always override** [matrix] tab rules
- Clear or edit these entries after processing `cost_adj_for_replcost_equal_avgcost` summary files and pricing exceptions
- Regularly review and clean up outdated rules
- Document reasoning for future reference and troubleshooting


---

## 🎯 Running the System

### Step-by-Step Execution

#### 1. Prepare Input Files
```bash
# Place all vendor files in input directory
# Example:
P:\...\Pricing Files In\775 010826.txt
P:\...\Pricing Files In\123 010826.csv
P:\...\Pricing Files In\999 010826.xlsx
```

#### 2. Run the Script
```bash
python main.py
```

**What Happens**:
- System reads all files from input directory
- Applies mapping rules from mapping file
- Calculates new prices based on multipliers
- Identifies exceptions and edge cases
- Generates output files

#### 3. Monitor Progress
The system will display:
- Files being processed
- Number of items processed per vendor
- Exceptions identified
- Output files generated

---

## 📤 Output Files

### 1. Main Import File(s)

**Format**: `[YYMM][random string].csv`

**Content**: Price updates ready for system import
- Contains: item number, vendor, new price, cost, etc.
- Pre-formatted for SAAFT/CSD import
- May include multiple files if deferred pricing exists

**Columns** (typical):
```
prod, arpvendno, baseprice, replcost, avgcost, ...
```

### 2. Pricing Exceptions File

**Format**: `Pricing_Exceptions_[YYMM][random string].xlsx`

**Content**: Items that couldn't be automatically processed

**Exception Types**:
- **No Match**: Item not found in vendor mapping
- **No Change**: Calculated price matches existing price
- **Special Pricing Applies**: Item has override rules
- **Failsafe Triggered**: Safety check prevented update

**Action Required**: Review each exception and determine if manual intervention is needed.

### 3. Cost Adjustment Summary (Conditional)

**File 1**: `[YYMM][random string].csv` (additional import file)

**File 2**: `cost_adj_for_replcost_equal_avgcost_MMDDYY.txt` (summary report)

**When Generated**: When items have average cost equal to replacement cost

**Purpose**: These items require two-stage processing:
1. First import adjusts the cost
2. Second import (deferred) adjusts the price after cost stabilizes

**Summary File Contains**:
- List of affected items
- Current avg cost vs replacement cost
- Recommended action

### 4. Pricing Upload Log

**Format**: Excel file with auto-fitted columns

**Location**: Defined in log folder configuration

**Content**: Historical record of all price updates
- Timestamp
- Vendor
- Number of items updated
- File names
- User who ran the update

---

## 🔄 Post-Processing Steps

After the system generates files, complete these steps:

### 1. System Import

**For Each Generated CSV File**:

```bash
# Load into SAAFT/CSD
1. Open SAAFT or CSD interface
2. Navigate to import function
3. Select generated CSV file ([YYMM][random string].csv)
4. Confirm import settings
5. Execute import
```

### 2. Run DCDCF

**What**: Data Conversion and Data Check Function

**When**: After importing EACH CSV file

**Purpose**: Validates and processes the imported data

```bash
# Run DCDCF for each import
DCDCF [import_file_id]
```

**Wait**: Allow DCDCF to complete before proceeding to next file

### 3. Run PDAPF (Once)

**What**: Pricing Data Application and Processing Function

**When**: After ALL DCDCF jobs complete

**Purpose**: Applies pricing changes across the system

```bash
# Run once after all imports are done
PDAPF
```

### 4. Update Mapping File

**Critical**: Update mapping rules to prevent issues in next run

#### A. Clear/Edit "Avg Price Hold" Rules

**Reference**: Items in `cost_adj_for_replcost_equal_avgcost_MMDDYY.txt`

**Action**:
- Open mapping file [tab] tab
- Find items listed in summary file
- Clear the "avg price hold" checkbox OR delete entire row
- This allows these items to be repriced in the next cycle

#### B. Add "Deferred Reprice Alert" Items

**Reference**: Items marked for deferred repricing in main output

**Action**:
- Add items to [part specific rules] tab
- Check "avg price hold" column
- These items will be repriced in the next update cycle

#### C. Resolve Pricing Exceptions

**Reference**: `Pricing_Exceptions_[YYMM]*.xlsx`

**Actions**:
1. Review each exception
2. Determine root cause (missing mapping, incorrect multiplier, etc.)
3. Update mapping file accordingly
4. Document resolution in notes column

**Common Fixes**:
- Add missing vendor to [mapping] or [matrix] tabs
- Correct column mappings
- Add part-specific rules in [tab] tab
- Update multipliers

### 5. Archive Files

**Move to Archive**:

**Input Files**:
```
From: P:\...\Pricing Files In\775 010826.txt
To:   P:\...\Pricing Files In\archive\775 010826.txt
```

**Output Files**:
```
From: P:\...\Update Files Out\2601abc123def.csv
To:   P:\...\Update Files Out\archive\2601abc123def.csv
```

**Best Practice**: Create subfolders by month or vendor for organization

---

## Catalog Additions 

The Catalog Add process identifies **new products present in vendor pricing data that do not yet exist in the internal catalog** and prepares them for controlled addition into downstream systems.

### Function behavior
- Queries the internal pricing database using a defined catalog eligibility query
- Filters out products already present in `csdpdata`
- Applies vendor-specific, product-pattern, and data-quality rules
- Excludes proxy vendor (`999`), placeholder, pack, and invalid records
- Generates a dated Excel export containing review-ready catalog add data
- Produces downstream add files for ICSP and ICSW
- Sends an email notification upon completion

### Data sources
- **Database:** Internal pricing database  
- **Primary table:** `vendorpricing`  
- **Validation table:** `csdpdata`

### Vendor & product eligibility rules
Products must:
- Have a non-zero replacement cost
- Originate from approved vendors
- Match allowed product number patterns where required
- Not already exist in the internal catalog
- Not represent proxy vendor, pack, or virtual items

Vendor-specific logic is enforced directly in the catalog query to prevent invalid additions.

### Outputs
- **Excel export:**  
  `PROD ADDS MMDDYY.xlsx`  
  Used for review and approval prior to system entry

- **System add files:**  
  Generated for:
  - ICSP
  - ICSW

No catalog records are automatically loaded.

### Safeguards
- Process exits cleanly if no eligible products are found
- All outputs require manual review and loading
- Core requirements are evaluated and flagged
- Vendor and product constraints prevent unintended additions



---

## 📤 Email Notifications- ICSW Updates

### Overview

This script generates a **vendor pricing maintenance audit export** and emails the results to designated recipients.  
It compares data between the `vendorpricing` and `csdpdata` tables to identify items requiring **mass maintenance updates** related to Wise flags, returnable status, core setup, and product line alignment.

The export is **informational only** and does not make system changes.

---

### Delivery Details

- **Delivery Method**: Email
- **Email Subject**: `Price File Mass Maint and Cores`
- **Attachment Type**: Plain text file (`.txt`)
- **Recipients**: Configured in the script (`RECIPIENTS`)

---

### Export Structure

The attachment contains multiple **clearly labeled sections**, one per validation check.

Each section follows this format:

-- SECTION LABEL
prod1,prod2,prod3,...


If no discrepancies are found, the section will display:

(no results)


This confirms the check ran successfully and requires no action.

---

### Validation Sections

#### WP_WISE → Y  
**[SAAMM WP WISE TEMPLATE]**

- Vendor: **825**
- Vendor pricing indicates `WP_Wise = 'Y'`
- CSD item is not currently set to `WP_Wise = 'Y'`

**Action**: Update listed products to **WP Wise = Y**

---

#### WP_WISE → N  
**[SAAMM WP WISE TEMPLATE]**

- Vendor: **825**
- Vendor pricing indicates `WP_Wise = 'N'`
- CSD item is not currently set to `WP_Wise = 'N'`

**Action**: Update listed products to **WP Wise = N**

---

#### TR_RETURNABLE → Y  
**[SAAMM TR RETURNABLE TEMPLATE]**

- Vendor: **775**
- Vendor pricing returnable flag differs from CSD
- Vendor pricing indicates item is returnable

**Action**: Set **TR Returnable = Y**

---

#### TR_RETURNABLE → N  
**[SAAMM TR RETURNABLE TEMPLATE]**

- Vendor: **775**
- Vendor pricing returnable flag differs from CSD
- Vendor pricing indicates item is not returnable

**Action**: Set **TR Returnable = N**

---

#### Product Missing Core

- Item is marked **non-core** in CSD
- A valid, non-zero core value exists

**Meaning**: Core value exists but core setup is missing or incorrect  
**Action**: Review and correct core flag / core configuration

---

#### PRODLINE → GENET  
**[PRODLINE FIX TEMPLATE]**

- Vendor: **360**
- Vendor pricing indicates `GE_Net = 'N'`
- Item is currently assigned to product line **GEEP**

**Action**: Move item to **GENET** product line

---

#### PRODLINE → GEEP  
**[PRODLINE FIX TEMPLATE]**

- Vendor: **360**
- Vendor pricing indicates `GE_Net ≠ 'N'`
- Item is currently assigned to product line **GENET**

**Action**: Move item to **GEEP** product line

---

### Usage Notes

- Product numbers are comma-separated for **easy copy/paste** into SAAMM mass maintenance templates
- Sections showing `(no results)` require **no action**
- Any query execution errors are surfaced inline in the export
- The report reflects the **database state at runtime**

---

### Automation Behavior

- Connects to the internal pricing SQLite database
- Executes predefined discrepancy checks
- Writes a consolidated results file
- Emails the file automatically
- Safe to run repeatedly (no side effects)





## 🔧 Troubleshooting

### Common Issues and Solutions

#### Issue: File Not Processing

**Symptom**: Input file ignored by system

**Possible Causes**:
1. Incorrect filename format
2. File in wrong directory
3. File already processed (duplicate)

**Solutions**:
- Verify filename matches: `[vendor#] [MMDDYY].[ext]`
- Check file is in input directory (not archive subfolder)
- Ensure file hasn't been processed before

---

#### Issue: "No Mapping Found" Exception

**Symptom**: All items from a vendor appear in exceptions file

**Cause**: Vendor not configured in mapping file

**Solution**:
1. Open `Price update mapping rules.xlsx`
2. Add vendor to [mapping] tab with column mappings
3. Add vendor to [matrix] tab with pricing rules
4. Re-run script

---

#### Issue: Prices Not Changing

**Symptom**: Items processed but prices remain the same

**Possible Causes**:
1. Multiplier set to 1.0 (no change)
2. "Hold avg price" rule active
3. Vendor cost hasn't changed

**Solutions**:
- Check [matrix] tab for correct multiplier
- Review [tab] tab for part-specific holds
- Verify vendor file contains updated costs

---

#### Issue: Too Many Exceptions

**Symptom**: Large number of items in exceptions file

**Possible Causes**:
1. Incorrect column mappings
2. Data format issues in vendor file
3. Missing product data in system

**Solutions**:
- Review [mapping] tab column assignments
- Open vendor file and verify data structure
- Check if vendor changed their file format
- Contact vendor if data quality issues persist

---

#### Issue: Deferred Pricing File Generated

**Symptom**: Two CSV files generated instead of one

**Explanation**: This is expected behavior when avg cost = replacement cost

**Action Required**:
1. Import first CSV normally
2. Run DCDCF
3. Wait for cost to stabilize (may take one cycle)
4. Import second CSV in next update cycle
5. Update mapping file to clear hold rules (see Post-Processing step 4A)

---

## 📚 Advanced Topics


### Margin Checking


### Product Line Exclusions

Some product lines may be excluded from automatic updates:

**Configuration**: Specify in [matrix] tab or system configuration

**Common Exclusions**:
- Special contract items
- Consignment inventory
- Items under price protection agreements

---

### Miscellaneous Updates (Vendor 999)

Use vendor 999 for updates not from a standard vendor price file:

**Use Cases**:
- One-off price adjustments
- Corrections
- Price locks/unlocks
- Cross-vendor updates

**Process**:
1. Copy template: `999 MMDDYY template.xlsx`
2. Fill in items with their ACTUAL vendor numbers
3. System will apply each vendor's specific rules
4. Place in input directory
5. Run normally

---

### Testing Mode

Use `test_run.py` for testing without affecting production data:

```bash
python test_run.py
```

**What It Does**:
- Processes files without generating final imports
- Creates test output in separate directory
- Allows validation of mapping changes
- Useful for troubleshooting

---

## 📞 Support and Feedback

### Getting Help

If you encounter issues:

1. **Check this documentation** for common solutions
2. **Review the exceptions file** for specific error messages
3. **Verify mapping configuration** matches vendor file structure
4. **Test with a small batch** of items first
5. **Document the issue** with screenshots and error messages

### Reporting Issues

When reporting a problem, include:
- Input file name and vendor
- Error message or unexpected behavior
- Steps to reproduce
- Screenshot of exceptions file (if applicable)
- Current mapping configuration for that vendor

---

## 📋 Quick Reference

### Essential File Paths
```
Input:    P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Pricing Files In
Output:   P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Update Files Out
Mapping:  P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Price update mapping rules.xlsx
Template: P:\Analyst Files\Working directory\Data Conversion Automations\Pricing Updates\Pricing Files In\resources\999 MMDDYY template.xlsx
```

### Naming Conventions
```
Input:  [vendor#] [MMDDYY].[ext]
Output: [YYMM][random].csv
```

### Processing Workflow
```
1. Place files → 2. Run main.py → 3. Import CSVs → 4. Run DCDCF → 5. Run PDAPF → 6. Update mapping → 7. Archive
```

### Critical Tabs in Mapping File
```
[mapping] → Column mappings
[matrix]  → Pricing rules and multipliers  
[tab]     → Part-specific exceptions
[rules]   → Special pricing rule definitions
```

---

## 📄 Appendix: Configuration Template

### config_example.py Structure

```python
# Copy to config.py and customize

class Config:
    # Directories
    INPUT_DIR = r"P:\...\Pricing Files In"
    OUTPUT_DIR = r"P:\...\Update Files Out"
    
    # Files
    MAPPING_FILE = r"P:\...\Price update mapping rules.xlsx"
    TEMPLATE_FILE = r"P:\...\999 MMDDYY template.xlsx"
    LOG_FILE = r"P:\...\pricing upload log.xlsx"
    
    # Processing Rules
    DEFAULT_MULTIPLIER = 1.35
    MIN_MARGIN = 0.20
    MAX_MARGIN = 0.45
    
    # Feature Flags
    ENABLE_DEFERRED_PRICING = True
    ENABLE_VALIDATION_CHECKS = True
    GENERATE_EXCEPTIONS = True
```

---

**Version**: 1.0  
**Last Updated**: January 2026  
**Maintained By**: Julian Sivers | Purchasing Dept.