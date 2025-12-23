"""
Database Handler
===============
Handles SQLite database operations.
"""

import pandas as pd
import sqlite3


class DatabaseHandler:
    """Handles loading data into SQLite and managing indexes"""
    
    def __init__(self, config):
        """
        Initialize handler with configuration.
        
        Args:
            config: Configuration class
        """
        self.config = config
    
    def load_data(self, records):
        """
        Load normalized records into SQLite database.
        
        Args:
            records: List of record dicts
        """
        if not records:
            print("⚠️  No records to load")
            return
        
        # Convert to DataFrame
        df = pd.DataFrame(records)
        
        print(f"\n💾 Loading {len(df)} records into SQLite...")
        print(f"   Database: {self.config.SQLITE_PATH}")
        print(f"   Table: {self.config.TABLE_NAME}")
        
        # Connect to database
        conn = None
        try:
            conn = sqlite3.connect(self.config.SQLITE_PATH)
            
            # Load data (replace existing table)
            df.to_sql(
                self.config.TABLE_NAME,
                conn,
                if_exists='replace',
                index=False
            )
            
            print(f"✅ Data loaded successfully")
            
            # Create indexes
            self._ensure_indexes(conn)
            
        except Exception as e:
            print(f"❌ Error loading data: {e}")
            raise
        
        finally:
            if conn:
                conn.close()
    
    def _ensure_indexes(self, conn):
        """
        Create indexes on the table for better query performance.
        
        Args:
            conn: SQLite connection
        """
        print(f"\n🔧 Creating indexes...")
        
        cursor = conn.cursor()
        
        try:
            for idx, columns in enumerate(self.config.TABLE_INDEXES):
                # Build index name
                col_str = '_'.join(columns)
                index_name = f"idx_{self.config.TABLE_NAME}_{col_str}"
                
                # Build column list
                col_list = ', '.join(columns)
                
                # Create index
                sql = f"CREATE INDEX IF NOT EXISTS {index_name} ON {self.config.TABLE_NAME}({col_list})"
                cursor.execute(sql)
                
                print(f"   ✅ Index on ({col_list})")
            
            conn.commit()
            print(f"✅ All indexes created")
            
        except Exception as e:
            print(f"⚠️  Error creating indexes: {e}")
        
        finally:
            cursor.close()