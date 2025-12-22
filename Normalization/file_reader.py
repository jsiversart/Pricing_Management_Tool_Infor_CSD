"""
File Reader Factory
==================
Handles reading different file formats based on mapping rules.
"""

import pandas as pd
import csv
from io import StringIO
from pathlib import Path


class FileReaderFactory:
    """Factory for creating appropriate file readers"""
    
    def __init__(self, config):
        """
        Initialize factory with configuration.
        
        Args:
            config: Configuration class
        """
        self.config = config
    
    def read_file(self, file_path, mapping):
        """
        Read file using appropriate strategy based on mapping rules.
        
        Args:
            file_path: Path to the file
            mapping: Mapping rules (Series) for this vendor
        
        Returns:
            DataFrame: File contents, or None if failed
        """
        file_path = Path(file_path)
        
        # Determine reader strategy
        alt_delim = self._get_delimiter(mapping)
        widths = self._get_widths(mapping)
        
        # Choose appropriate reader
        if file_path.suffix in ['.xls', '.xlsx']:
            return self._read_excel(file_path)
        
        elif file_path.suffix == '.prn':
            # PRN files must be described by mapping
            if alt_delim == 'fixed width' and widths:
                return self._read_fixed_width(file_path, widths)
            elif alt_delim:
                return self._read_delimited(file_path, alt_delim)
            else:
                print("⚠️  PRN file requires delimiter or widths in mapping")
                return None

        elif alt_delim == 'fixed width' and widths:
            return self._read_fixed_width(file_path, widths)
        
        elif alt_delim:
            return self._read_delimited(file_path, alt_delim)
        
        elif file_path.suffix == '.csv':
            return self._read_csv(file_path)
        
        else:
            print(f"⚠️  Unknown file type: {file_path.suffix}")
            return None
    
    def _get_delimiter(self, mapping):
        """Extract delimiter from mapping rules"""
        raw_delim = mapping.get('Alternative delimiter')
        if pd.notna(raw_delim):
            return str(raw_delim).strip().lower()
        return None
    
    def _get_widths(self, mapping):
        """Extract fixed-width column specs from mapping"""
        widths_str = mapping.get('Widths')
        if pd.notna(widths_str) and str(widths_str).strip():
            return str(widths_str).strip()
        return None
    
    def _read_excel(self, file_path):
        """Read Excel file"""
        try:
            return pd.read_excel(file_path, dtype=str)
        except Exception as e:
            print(f"⚠️  Error reading Excel: {e}")
            return None
    
    def _read_fixed_width(self, file_path, widths_str):
        """
        Read fixed-width file.
        
        Args:
            file_path: Path to file
            widths_str: Width specification (e.g., "0-10;11-20;21-30")
        
        Returns:
            DataFrame or None
        """
        try:
            # Parse column specifications
            colspecs = []
            for pair in widths_str.split(';'):
                start, end = map(int, pair.split('-'))
                colspecs.append((start, end + 1))  # end is exclusive
            
            max_len = max(end for _, end in colspecs)
            
            # Read and normalize lines
            lines = self._read_text_file(file_path)
            normalized_lines = [self._normalize_line(line, max_len) for line in lines]
            
            # Parse fixed-width format
            buffer = StringIO("\n".join(normalized_lines))
            return pd.read_fwf(buffer, colspecs=colspecs, dtype=str, header=None)
            
        except Exception as e:
            print(f"⚠️  Error reading fixed-width: {e}")
            return None
    
    def _normalize_line(self, line, target_len):
        """Normalize line length for fixed-width parsing"""
        line = line.rstrip("\r\n")
        if len(line) < target_len:
            return line.ljust(target_len)  # Pad with spaces
        elif len(line) > target_len:
            return line[:target_len]  # Truncate
        return line
    
    def _read_delimited(self, file_path, delimiter):
        """
        Read delimited file with custom delimiter.
        
        Args:
            file_path: Path to file
            delimiter: Delimiter character(s)
        
        Returns:
            DataFrame or None
        """
        # Try each encoding in fallback order
        for encoding in self.config.ENCODING_FALLBACK:
            try:
                return pd.read_csv(
                    file_path,
                    sep=delimiter,
                    engine='python',
                    skipinitialspace=True,
                    quoting=csv.QUOTE_NONE,
                    dtype=str,
                    encoding=encoding
                )
            except UnicodeDecodeError:
                continue
            except Exception as e:
                print(f"⚠️  Error reading delimited file with {encoding}: {e}")
                return None
        
        print(f"⚠️  Failed to read file with any encoding")
        return None
    
    def _read_csv(self, file_path):
        """Read standard CSV file"""
        for encoding in self.config.ENCODING_FALLBACK:
            try:
                return pd.read_csv(file_path, dtype=str, encoding=encoding)
            except UnicodeDecodeError:
                continue
            except Exception as e:
                print(f"⚠️  Error reading CSV with {encoding}: {e}")
                return None
        
        print(f"⚠️  Failed to read CSV with any encoding")
        return None
    
    def _read_text_file(self, file_path):
        """Read text file lines with encoding fallback"""
        for encoding in self.config.ENCODING_FALLBACK:
            try:
                with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                    return f.readlines()
            except:
                continue
        
        raise IOError(f"Failed to read text file: {file_path}")