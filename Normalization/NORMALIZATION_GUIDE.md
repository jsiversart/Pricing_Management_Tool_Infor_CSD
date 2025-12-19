# NORMALIZATION - Quick Reference

## 📁 Project Structure

```
pricing_ingestion/
├── main.py                      # ← Run this
├── config.py                    # ← Update paths here
├── mapping_interpreter.py       # Main orchestrator
├── mapping_loader.py            # Loads Excel mapping rules
├── file_reader.py               # Reads different file formats
├── exclusion_filter.py          # Applies row filters
├── column_extractor.py          # Extracts data columns
├── data_normalizer.py           # Normalizes data format
├── database_handler.py          # SQLite operations
└── price_file_email_reports.py  # Your existing report script
```

## 🚀 Quick Start

```bash
# 1. Update paths in config.py
# 2. Run
python main.py
```

## 🎯 Clean Separation of Concerns

| Module | Purpose | What Goes Here |
|--------|---------|----------------|
| **config.py** | All configuration | Paths, settings, defaults |
| **mapping_interpreter.py** | Workflow orchestration | High-level process flow |
| **mapping_loader.py** | Excel loading | Mapping file reading logic |
| **file_reader.py** | File format handling | CSV, Excel, fixed-width readers |
| **exclusion_filter.py** | Row filtering | Exclusion rule logic |
| **column_extractor.py** | Column extraction | Letter/name-based indexing |
| **data_normalizer.py** | Data transformation | Value normalization, WP Wise rules |
| **database_handler.py** | Database operations | SQLite loading, indexing |

## 📝 Configuration Management

### Current: Excel-Based Rules
**File:** `config.py` → paths only  
**Mapping Rules:** Excel file (columns, exclusions, etc.)

### Future: Environment-Based Rules

Add to `config.py`:

```python
class Config:
    # Existing paths...
    
    # If USE_EXCEL_MAPPINGS is False, use these defaults
    USE_EXCEL_MAPPINGS = True  # Set to False to use code-based rules
    
    # Default mapping rules (when not using Excel)
    DEFAULT_MAPPINGS = {
        '123': {  # Vendor 123
            'part_column': 'A',
            'cost_column': 'B',
            'list_column': 'C',
            'column_type': 'letter',
            'delimiter': ',',
            'product_lines': ['LINE1', 'LINE2'],
            'exclusions': [
                ('D', 'contains:obsolete'),
            ]
        },
        # Add more vendors...
    }
```

Then update `mapping_loader.py`:

```python
def load_mappings(self):
    if self.config.USE_EXCEL_MAPPINGS:
        return self._load_from_excel()
    else:
        return self._load_from_config()
```

## 🔧 Common Customizations

### Add New Column Type

**1. Update config.py:**
```python
OPTIONAL_MAPPING_COLUMNS = [
    # ... existing ...
    'Your New Column',
]
```

**2. Update column_extractor.py:**
```python
COLUMN_DEFINITIONS = [
    # ... existing ...
    ('Your New Column', 'your_new_col', False),  # False = optional
]
```

**3. Update data_normalizer.py:**
```python
def normalize_records(self, ...):
    # ... existing code ...
    your_new_col = extracted_data.get('your_new_col', ...)
    
    record = {
        # ... existing fields ...
        "Your_New_Field": your_new_col.iloc[i] if pd.notna(...) else '',
    }
```

### Add New Exclusion Rule Type

**File:** `exclusion_filter.py` → `_exclusion_match()`

```python
def _exclusion_match(self, value, rule):
    # ... existing rules ...
    
    elif rule.lower().startswith('your_rule:'):
        # Your custom logic
        param = rule[10:].strip()
        return your_custom_logic(value, param)
```

**Usage in Excel mapping:**
```
Exclusion Criteria 1: your_rule:parameter
```

### Add New File Format

**File:** `file_reader.py` → `FileReaderFactory.read_file()`

```python
def read_file(self, file_path, mapping):
    # ... existing logic ...
    
    elif file_path.suffix == '.your_format':
        return self._read_your_format(file_path)

def _read_your_format(self, file_path):
    # Your custom reader
    return df
```

### Add New Normalization Rule

**File:** `data_normalizer.py`

Add new method:
```python
def _normalize_your_field(self, series):
    """Your normalization logic"""
    def normalize_value(val):
        # Your logic here
        return transformed_val
    
    return series.apply(normalize_value)
```

Use in `normalize_records()`:
```python
your_field = self._normalize_your_field(extracted_data['your_field'])
```

## 🧪 Testing Strategy

### Test Individual Components

```python
# Test mapping loader
from config import Config
from mapping_loader import MappingRuleLoader

loader = MappingRuleLoader(Config)
mappings = loader.load_mappings()
print(mappings)

# Test file reader
from file_reader import FileReaderFactory

reader = FileReaderFactory(Config)
df = reader.read_file('test_file.csv', mapping_row)
print(df.head())

# Test exclusion filter
from exclusion_filter import ExclusionFilter

filter = ExclusionFilter()
filtered_df = filter.apply_filters(df, mapping_row)
```

### Test Complete Workflow

```python
# Create test file with known data
# Run main.py
# Query SQLite to verify results

import sqlite3
conn = sqlite3.connect(Config.SQLITE_PATH)
df = pd.read_sql(f"SELECT * FROM {Config.TABLE_NAME} LIMIT 10", conn)
print(df)
```

## 🔄 Migration Path

### Phase 1: Current (Excel-Based) ✅
- All mapping rules in Excel
- Paths in config.py
- Run main.py

### Phase 2: Hybrid
- Core config in code (paths, defaults)
- Vendor-specific rules still in Excel
- Add `USE_EXCEL_MAPPINGS` flag

### Phase 3: Full Code-Based
- All rules in config.py or separate rules file
- Excel optional (backward compatible)
- Environment-specific configurations

## 📊 Workflow Visualization

```
main.py
  ↓
mapping_interpreter.py (orchestrator)
  ↓
  ├─→ mapping_loader.py      → Load Excel rules
  ├─→ file_reader.py          → Read price files
  ├─→ exclusion_filter.py     → Filter rows
  ├─→ column_extractor.py     → Extract columns
  ├─→ data_normalizer.py      → Normalize data
  └─→ database_handler.py     → Load to SQLite
```

## 🐛 Troubleshooting

### Problem: "No mapping found for vendor X"
**Solution:** Check Excel mapping file, ensure Vendor # column matches filename

### Problem: "Column out of bounds"
**Solution:** Verify column letters in mapping match file structure

### Problem: "Failed to read file"
**Solution:** Check Alternative delimiter setting in mapping

### Problem: Exclusion rules not working
**Solution:** 
- Check Column Type Definition (letter vs named)
- Verify Exclusion Column/Criteria pairs match
- Check rule syntax (contains:, in:, regex:, etc.)

### Problem: WP Wise values incorrect
**Solution:** Check `WP_WISE_MAPPING` in config.py

## 🎯 Key Design Principles

### 1. Single Responsibility
Each module does ONE thing well:
- `file_reader.py` only reads files
- `exclusion_filter.py` only filters rows
- etc.

### 2. Easy Extension
Want to add a feature?
- New column type? → Update 3 places
- New exclusion rule? → Update 1 function
- New file format? → Add 1 method

### 3. Configuration Over Code
Change behavior without changing code:
- Update config.py for settings
- Update Excel for mapping rules
- No touching business logic

### 4. Clear Data Flow
```
Raw File → DataFrame → Filtered → Extracted → Normalized → Database
```

Each step is explicit and testable.

## 📋 Next Steps

1. **Immediate:**
   - Copy files to your project
   - Update paths in config.py
   - Run main.py to test

2. **Short Term:**
   - Add any missing column types you need
   - Customize exclusion rules
   - Add validation/error handling

3. **Long Term:**
   - Migrate to code-based mapping rules
   - Add unit tests
   - Add logging for better debugging

## 💡 Tips

- **Start small:** Test with 1-2 files first
- **Check output:** Query SQLite after each run to verify
- **Use print statements:** Each module prints its progress
- **Keep Excel as backup:** Even after code-based rules, keep Excel loader working

## 🔗 Related Files

- **Original script:** Your monolithic version (keep as reference)
- **config.py:** All configuration in one place
- **price_file_email_reports.py:** Runs after ingestion completes# Pricing File Ingestion - Quick Reference

## 📁 Project Structure

```
pricing_ingestion/
├── main.py                      # ← Run this
├── config.py                    # ← Update paths here
├── mapping_interpreter.py       # Main orchestrator
├── mapping_loader.py            # Loads Excel mapping rules
├── file_reader.py               # Reads different file formats
├── exclusion_filter.py          # Applies row filters
├── column_extractor.py          # Extracts data columns
├── data_normalizer.py           # Normalizes data format
├── database_handler.py          # SQLite operations
└── price_file_email_reports.py  # Your existing report script
```

## 🚀 Quick Start

```bash
# 1. Update paths in config.py
# 2. Run
python main.py
```

## 🎯 Clean Separation of Concerns

| Module | Purpose | What Goes Here |
|--------|---------|----------------|
| **config.py** | All configuration | Paths, settings, defaults |
| **mapping_interpreter.py** | Workflow orchestration | High-level process flow |
| **mapping_loader.py** | Excel loading | Mapping file reading logic |
| **file_reader.py** | File format handling | CSV, Excel, fixed-width readers |
| **exclusion_filter.py** | Row filtering | Exclusion rule logic |
| **column_extractor.py** | Column extraction | Letter/name-based indexing |
| **data_normalizer.py** | Data transformation | Value normalization, WP Wise rules |
| **database_handler.py** | Database operations | SQLite loading, indexing |

## 📝 Configuration Management

### Current: Excel-Based Rules
**File:** `config.py` → paths only  
**Mapping Rules:** Excel file (columns, exclusions, etc.)

### Future: Environment-Based Rules

Add to `config.py`:

```python
class Config:
    # Existing paths...
    
    # If USE_EXCEL_MAPPINGS is False, use these defaults
    USE_EXCEL_MAPPINGS = True  # Set to False to use code-based rules
    
    # Default mapping rules (when not using Excel)
    DEFAULT_MAPPINGS = {
        '123': {  # Vendor 123
            'part_column': 'A',
            'cost_column': 'B',
            'list_column': 'C',
            'column_type': 'letter',
            'delimiter': ',',
            'product_lines': ['LINE1', 'LINE2'],
            'exclusions': [
                ('D', 'contains:obsolete'),
            ]
        },
        # Add more vendors...
    }
```

Then update `mapping_loader.py`:

```python
def load_mappings(self):
    if self.config.USE_EXCEL_MAPPINGS:
        return self._load_from_excel()
    else:
        return self._load_from_config()
```

## 🔧 Common Customizations

### Add New Column Type

**1. Update config.py:**
```python
OPTIONAL_MAPPING_COLUMNS = [
    # ... existing ...
    'Your New Column',
]
```

**2. Update column_extractor.py:**
```python
COLUMN_DEFINITIONS = [
    # ... existing ...
    ('Your New Column', 'your_new_col', False),  # False = optional
]
```

**3. Update data_normalizer.py:**
```python
def normalize_records(self, ...):
    # ... existing code ...
    your_new_col = extracted_data.get('your_new_col', ...)
    
    record = {
        # ... existing fields ...
        "Your_New_Field": your_new_col.iloc[i] if pd.notna(...) else '',
    }
```

### Add New Exclusion Rule Type

**File:** `exclusion_filter.py` → `_exclusion_match()`

```python
def _exclusion_match(self, value, rule):
    # ... existing rules ...
    
    elif rule.lower().startswith('your_rule:'):
        # Your custom logic
        param = rule[10:].strip()
        return your_custom_logic(value, param)
```

**Usage in Excel mapping:**
```
Exclusion Criteria 1: your_rule:parameter
```

### Add New File Format

**File:** `file_reader.py` → `FileReaderFactory.read_file()`

```python
def read_file(self, file_path, mapping):
    # ... existing logic ...
    
    elif file_path.suffix == '.your_format':
        return self._read_your_format(file_path)

def _read_your_format(self, file_path):
    # Your custom reader
    return df
```

### Add New Normalization Rule

**File:** `data_normalizer.py`

Add new method:
```python
def _normalize_your_field(self, series):
    """Your normalization logic"""
    def normalize_value(val):
        # Your logic here
        return transformed_val
    
    return series.apply(normalize_value)
```

Use in `normalize_records()`:
```python
your_field = self._normalize_your_field(extracted_data['your_field'])
```

## 🧪 Testing Strategy

### Test Individual Components

```python
# Test mapping loader
from config import Config
from mapping_loader import MappingRuleLoader

loader = MappingRuleLoader(Config)
mappings = loader.load_mappings()
print(mappings)

# Test file reader
from file_reader import FileReaderFactory

reader = FileReaderFactory(Config)
df = reader.read_file('test_file.csv', mapping_row)
print(df.head())

# Test exclusion filter
from exclusion_filter import ExclusionFilter

filter = ExclusionFilter()
filtered_df = filter.apply_filters(df, mapping_row)
```

### Test Complete Workflow

```python
# Create test file with known data
# Run main.py
# Query SQLite to verify results

import sqlite3
conn = sqlite3.connect(Config.SQLITE_PATH)
df = pd.read_sql(f"SELECT * FROM {Config.TABLE_NAME} LIMIT 10", conn)
print(df)
```

## 🔄 Migration Path

### Phase 1: Current (Excel-Based) ✅
- All mapping rules in Excel
- Paths in config.py
- Run main.py

### Phase 2: Hybrid
- Core config in code (paths, defaults)
- Vendor-specific rules still in Excel
- Add `USE_EXCEL_MAPPINGS` flag

### Phase 3: Full Code-Based
- All rules in config.py or separate rules file
- Excel optional (backward compatible)
- Environment-specific configurations

## 📊 Workflow Visualization

```
main.py
  ↓
mapping_interpreter.py (orchestrator)
  ↓
  ├─→ mapping_loader.py      → Load Excel rules
  ├─→ file_reader.py          → Read price files
  ├─→ exclusion_filter.py     → Filter rows
  ├─→ column_extractor.py     → Extract columns
  ├─→ data_normalizer.py      → Normalize data
  └─→ database_handler.py     → Load to SQLite
```

## 🐛 Troubleshooting

### Problem: "No mapping found for vendor X"
**Solution:** Check Excel mapping file, ensure Vendor # column matches filename

### Problem: "Column out of bounds"
**Solution:** Verify column letters in mapping match file structure

### Problem: "Failed to read file"
**Solution:** Check Alternative delimiter setting in mapping

### Problem: Exclusion rules not working
**Solution:** 
- Check Column Type Definition (letter vs named)
- Verify Exclusion Column/Criteria pairs match
- Check rule syntax (contains:, in:, regex:, etc.)

### Problem: WP Wise values incorrect
**Solution:** Check `WP_WISE_MAPPING` in config.py

## 🎯 Key Design Principles

### 1. Single Responsibility
Each module does ONE thing well:
- `file_reader.py` only reads files
- `exclusion_filter.py` only filters rows
- etc.

### 2. Easy Extension
Want to add a feature?
- New column type? → Update 3 places
- New exclusion rule? → Update 1 function
- New file format? → Add 1 method

### 3. Configuration Over Code
Change behavior without changing code:
- Update config.py for settings
- Update Excel for mapping rules
- No touching business logic

### 4. Clear Data Flow
```
Raw File → DataFrame → Filtered → Extracted → Normalized → Database
```

Each step is explicit and testable.

## 📋 Next Steps

1. **Immediate:**
   - Copy files to your project
   - Update paths in config.py
   - Run main.py to test

2. **Short Term:**
   - Add any missing column types you need
   - Customize exclusion rules
   - Add validation/error handling

3. **Long Term:**
   - Migrate to code-based mapping rules
   - Add unit tests
   - Add logging for better debugging

## 💡 Tips

- **Start small:** Test with 1-2 files first
- **Check output:** Query SQLite after each run to verify
- **Use print statements:** Each module prints its progress
- **Keep Excel as backup:** Even after code-based rules, keep Excel loader working

## 🔗 Related Files

- **Original script:** Your monolithic version (keep as reference)
- **config.py:** All configuration in one place
- **price_file_email_reports.py:** Runs after ingestion completes