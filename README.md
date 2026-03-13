# Pricing Management System

Automated vendor pricing ingestion and normalization system built in Python.

This project processes vendor pricing files in multiple formats, applies configurable pricing rules, and generates import-ready data for a pricing management system.

It was designed to replace a manual vendor price update workflow and automate pricing validation, rule enforcement, and exception reporting.

---

# Key Features

- Multi-format vendor file ingestion (`.csv`, `.txt`, `.xlsx`)
- Configurable column mapping per vendor
- Dynamic pricing rule engine
- Cost-based price calculations
- Exception detection and reporting
- Automated discrepancy reporting via email
- SQLite data integration
- Modular architecture for vendor onboarding

---

# Tech Stack

- **Python**
- **Pandas**
- **SQLite**
- **OpenPyXL**
- **SMTP (email reporting)**

---

# How It Works

## 1. Vendor File Ingestion

Vendor pricing files are placed into the input directory and automatically detected.

Example format:

775 010826.txt
123 010826.csv
999 010826.xlsx


The system parses files using vendor-specific mapping rules.

---

## 2. Data Normalization

Vendor formats vary widely, including:

- named columns
- positional columns
- fixed-width files
- custom delimiters

A configurable mapping file defines how each vendor file is interpreted and normalized into a consistent internal structure.

---

## 3. Pricing Rule Engine

Prices are calculated using a configurable matrix of multipliers based on cost ranges.

Example:

Cost Range Multiplier
0.01 – 4.99 1.50
5.00 – 49.99 1.43
50 – 999 1.38


Special rules allow:

- minimum / maximum price enforcement
- vendor list price overrides
- item-specific exceptions

---

## 4. Exception Detection

Items that cannot be processed automatically are flagged for review.

Examples include:

- missing product mappings
- cost anomalies
- pricing rule conflicts
- excluded items

An exception report is generated automatically for review.

---

## 5. Output Generation

The system produces import-ready CSV files for pricing updates.

Outputs include:

- pricing update file
- exception report
- cost adjustment summary
- historical upload log

---

## 6. Maintenance Audit Reporting

A secondary script performs database validation checks and generates an email report identifying configuration discrepancies between vendor pricing and internal product records.

Checks include:

- returnable flag mismatches
- Wise item flag differences
- missing core configurations
- incorrect product line assignments

Results are delivered via automated email as a structured audit report.

---

# Configuration

The system is driven by an Excel configuration file containing:

### Mapping Rules
Defines how each vendor file is parsed.

### Pricing Matrix
Defines cost-based pricing multipliers per vendor.

### Part-Specific Overrides
Allows item-level exceptions to pricing logic.

---

# Example Workflow

Vendor price files arrive

Files placed in input directory

Script parses and normalizes data

Pricing rules applied

Exceptions detected

Import files generated

Reports sent


---

# Key Engineering Challenges

This project required solving several real-world data engineering problems:

### Normalizing inconsistent vendor file formats
Vendors provided price updates in multiple incompatible formats including CSV, Excel, delimited text files, and fixed-width files.  
A configurable mapping system was built to normalize these sources without requiring code changes for new vendors.

### Designing a configurable pricing rule engine
Pricing rules vary by vendor and cost range.  
The system uses a configurable pricing matrix and rule definitions to calculate selling prices dynamically.

### Handling incomplete and inconsistent vendor data
Vendor files frequently contain missing fields, zero costs, discontinued items, or formatting inconsistencies.  
Validation logic and exclusion rules were implemented to prevent invalid updates.

### Preventing margin erosion during automated price updates
Automated price decreases can introduce risk if average cost or replacement cost are misaligned.  
The system includes safeguards such as deferred repricing, exception handling, and cost validation checks.

---

# Why This Project Exists

Vendor pricing updates previously required manual review and manipulation across multiple file formats.

This system automates:

- vendor data normalization
- price calculation
- rule enforcement
- discrepancy detection
- reporting

Resulting in faster, safer, and more consistent pricing updates.

---

# Future Improvements

- CLI interface
- automated vendor onboarding
- schema validation
- containerization
- expanded test coverage
- scheduled execution (cron / workflow orchestration)

---

# Author

Julian Sivers  
Purchasing / Pricing Systems Automation