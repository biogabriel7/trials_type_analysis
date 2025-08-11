#!/usr/bin/env python3
"""
Incremental Persistence and Memory Optimization System

This module provides streaming write capabilities, checkpoint management,
and memory optimization for the clinical trial feature engineering pipeline.
"""

import csv
import json
import sqlite3
import psutil
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Union, Iterator, Any, Protocol
import logging
import pickle
import gzip
import bz2
import lzma
from contextlib import contextmanager

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    logging.warning("pandas not available. Some features may be limited.")

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    PARQUET_AVAILABLE = True
except ImportError:
    PARQUET_AVAILABLE = False
    logging.warning("pyarrow not available. Parquet support disabled.")


@dataclass
class MemoryStats:
    """Memory usage statistics"""
    process_memory_mb: float
    system_memory_percent: float
    available_memory_mb: float
    peak_memory_mb: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class CheckpointMetadata:
    """Metadata for checkpoint recovery"""
    checkpoint_id: str
    timestamp: datetime
    records_processed: int
    last_trial_id: Optional[str]
    output_file_path: Path
    memory_stats: MemoryStats
    error_count: int = 0
    api_calls_count: int = 0


class WriterProtocol(Protocol):
    """Protocol for different output writers"""
    
    def write_record(self, record: Dict[str, Any]) -> None:
        """Write a single record"""
        ...
    
    def flush(self) -> None:
        """Flush any buffered data"""
        ...
    
    def close(self) -> None:
        """Close the writer and cleanup resources"""
        ...


class BaseWriter(ABC):
    """Base class for all output writers"""
    
    def __init__(self, output_path: Path, compression: Optional[str] = None):
        self.output_path = output_path
        self.compression = compression
        self.records_written = 0
        self.is_closed = False
        self._lock = threading.Lock()
    
    @abstractmethod
    def write_record(self, record: Dict[str, Any]) -> None:
        """Write a single record"""
        pass
    
    @abstractmethod
    def flush(self) -> None:
        """Flush any buffered data"""
        pass
    
    @abstractmethod
    def close(self) -> None:
        """Close the writer and cleanup resources"""
        pass
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


class CSVWriter(BaseWriter):
    """CSV writer with append mode support"""
    
    def __init__(self, output_path: Path, compression: Optional[str] = None, 
                 append_mode: bool = True):
        super().__init__(output_path, compression)
        self.append_mode = append_mode
        self.fieldnames: Optional[List[str]] = None
        self.file_handle = None
        self.csv_writer = None
        self._initialize_writer()
    
    def _initialize_writer(self):
        """Initialize CSV writer with proper compression and mode"""
        mode = 'a' if self.append_mode and self.output_path.exists() else 'w'
        
        if self.compression == 'gzip':
            self.file_handle = gzip.open(self.output_path, f'{mode}t', encoding='utf-8')
        elif self.compression == 'bz2':
            self.file_handle = bz2.open(self.output_path, f'{mode}t', encoding='utf-8')
        elif self.compression == 'xz':
            self.file_handle = lzma.open(self.output_path, f'{mode}t', encoding='utf-8')
        else:
            self.file_handle = open(self.output_path, mode, encoding='utf-8', newline='')
        
        # Check if file is empty or new to write headers
        self._needs_header = (mode == 'w' or 
                             (mode == 'a' and self.output_path.stat().st_size == 0))
    
    def write_record(self, record: Dict[str, Any]) -> None:
        """Write a single record to CSV"""
        with self._lock:
            if self.is_closed:
                raise ValueError("Writer is closed")
            
            # Initialize CSV writer on first record
            if self.csv_writer is None:
                self.fieldnames = list(record.keys())
                self.csv_writer = csv.DictWriter(
                    self.file_handle, 
                    fieldnames=self.fieldnames,
                    extrasaction='ignore'
                )
                
                if self._needs_header:
                    self.csv_writer.writeheader()
            
            # Ensure all expected fields are present
            normalized_record = {field: record.get(field, '') for field in self.fieldnames}
            
            self.csv_writer.writerow(normalized_record)
            self.records_written += 1
    
    def flush(self) -> None:
        """Flush CSV data to disk"""
        if self.file_handle and not self.is_closed:
            self.file_handle.flush()
    
    def close(self) -> None:
        """Close CSV writer"""
        with self._lock:
            if not self.is_closed and self.file_handle:
                self.file_handle.close()
                self.is_closed = True


class SQLiteWriter(BaseWriter):
    """SQLite writer with incremental inserts"""
    
    def __init__(self, output_path: Path, table_name: str = 'trial_features',
                 batch_size: int = 100):
        super().__init__(output_path, None)
        self.table_name = table_name
        self.batch_size = batch_size
        self.connection = None
        self.cursor = None
        self.batch_buffer: List[Dict[str, Any]] = []
        self.table_created = False
        self._initialize_connection()
    
    def _initialize_connection(self):
        """Initialize SQLite connection"""
        self.connection = sqlite3.connect(
            str(self.output_path), 
            check_same_thread=False,
            timeout=30.0
        )
        self.cursor = self.connection.cursor()
        
        # Enable WAL mode for better concurrent access
        self.cursor.execute("PRAGMA journal_mode=WAL")
        self.cursor.execute("PRAGMA synchronous=NORMAL")
        self.cursor.execute("PRAGMA cache_size=10000")
        self.connection.commit()
    
    def _create_table_if_needed(self, record: Dict[str, Any]):
        """Create table based on first record structure"""
        if self.table_created:
            return
        
        # Generate column definitions from record
        columns = []
        for key, value in record.items():
            # Avoid conflict with auto-increment id column
            if key.lower() == 'id':
                column_name = 'record_id'
            else:
                column_name = key
                
            if isinstance(value, (int, float)):
                col_type = "REAL"
            elif isinstance(value, bool):
                col_type = "INTEGER"
            elif isinstance(value, datetime):
                col_type = "TEXT"
            else:
                col_type = "TEXT"
            
            columns.append(f'"{column_name}" {col_type}')
        
        create_sql = f"""
        CREATE TABLE IF NOT EXISTS {self.table_name} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            {', '.join(columns)},
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
        
        self.cursor.execute(create_sql)
        
        # Create indexes for common query patterns
        if any('trial_id' in key.lower() for key in record.keys()):
            trial_id_col = next((key for key in record.keys() if 'trial_id' in key.lower()), None)
            if trial_id_col:
                index_col = 'record_id' if trial_id_col.lower() == 'id' else trial_id_col
                self.cursor.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{self.table_name}_trial_id 
                ON {self.table_name}("{index_col}")
                """)
        
        self.connection.commit()
        self.table_created = True
    
    def write_record(self, record: Dict[str, Any]) -> None:
        """Write a single record to SQLite"""
        with self._lock:
            if self.is_closed:
                raise ValueError("Writer is closed")
            
            # Create table on first record (thread-safe)
            if not self.table_created:
                self._create_table_if_needed(record)
            
            # Add to batch buffer
            self.batch_buffer.append(record)
            
            # Flush batch if full
            if len(self.batch_buffer) >= self.batch_size:
                self._flush_batch()
    
    def _flush_batch(self):
        """Flush current batch to database"""
        if not self.batch_buffer:
            return
        
        # Prepare insert statement with column name mapping
        first_record = self.batch_buffer[0]
        original_columns = list(first_record.keys())
        
        # Map column names to avoid conflicts
        db_columns = []
        for col in original_columns:
            if col.lower() == 'id':
                db_columns.append('"record_id"')
            else:
                db_columns.append(f'"{col}"')
        
        placeholders = ', '.join(['?' for _ in original_columns])
        
        insert_sql = f"""
        INSERT INTO {self.table_name} ({', '.join(db_columns)})
        VALUES ({placeholders})
        """
        
        # Convert records to tuples
        batch_data = []
        for record in self.batch_buffer:
            row_data = []
            for col in original_columns:
                value = record.get(col)
                if isinstance(value, datetime):
                    value = value.isoformat()
                elif isinstance(value, (list, dict)):
                    value = json.dumps(value)
                row_data.append(value)
            batch_data.append(tuple(row_data))
        
        # Execute batch insert
        self.cursor.executemany(insert_sql, batch_data)
        self.connection.commit()
        
        self.records_written += len(self.batch_buffer)
        self.batch_buffer.clear()
    
    def flush(self) -> None:
        """Flush any remaining records"""
        self._flush_batch()
    
    def close(self) -> None:
        """Close SQLite connection"""
        with self._lock:
            if not self.is_closed:
                self._flush_batch()
                if self.connection:
                    self.connection.close()
                self.is_closed = True


class ParquetWriter(BaseWriter):
    """Parquet writer with batch processing"""
    
    def __init__(self, output_path: Path, batch_size: int = 1000):
        if not PARQUET_AVAILABLE:
            raise ImportError("pyarrow is required for Parquet support")
        
        super().__init__(output_path, None)
        self.batch_size = batch_size
        self.batch_buffer: List[Dict[str, Any]] = []
        self.schema = None
        self.writer = None
    
    def write_record(self, record: Dict[str, Any]) -> None:
        """Write a single record to Parquet"""
        with self._lock:
            if self.is_closed:
                raise ValueError("Writer is closed")
            
            self.batch_buffer.append(record)
            
            if len(self.batch_buffer) >= self.batch_size:
                self._flush_batch()
    
    def _flush_batch(self):
        """Flush current batch to Parquet file"""
        if not self.batch_buffer:
            return
        
        # Convert to pandas DataFrame
        if PANDAS_AVAILABLE:
            df = pd.DataFrame(self.batch_buffer)
        else:
            # Fallback to pyarrow table creation
            df = pa.Table.from_pylist(self.batch_buffer)
        
        # Initialize writer on first batch
        if self.writer is None:
            if PANDAS_AVAILABLE:
                table = pa.Table.from_pandas(df)
            else:
                table = df
            
            self.schema = table.schema
            self.writer = pq.ParquetWriter(self.output_path, self.schema)
        
        # Write batch
        if PANDAS_AVAILABLE:
            table = pa.Table.from_pandas(df, schema=self.schema)
        else:
            table = df
        
        self.writer.write_table(table)
        
        self.records_written += len(self.batch_buffer)
        self.batch_buffer.clear()
    
    def flush(self) -> None:
        """Flush any remaining records"""
        self._flush_batch()
    
    def close(self) -> None:
        """Close Parquet writer"""
        with self._lock:
            if not self.is_closed:
                self._flush_batch()
                if self.writer:
                    self.writer.close()
                self.is_closed = True


class MemoryMonitor:
    """Monitor and track memory usage"""
    
    def __init__(self, warning_threshold_mb: float = 1000.0, 
                 critical_threshold_mb: float = 2000.0):
        self.warning_threshold_mb = warning_threshold_mb
        self.critical_threshold_mb = critical_threshold_mb
        self.peak_memory_mb = 0.0
        self.process = psutil.Process()
        self._lock = threading.Lock()
    
    def get_current_stats(self) -> MemoryStats:
        """Get current memory statistics"""
        with self._lock:
            memory_info = self.process.memory_info()
            process_memory_mb = memory_info.rss / 1024 / 1024
            
            system_memory = psutil.virtual_memory()
            system_memory_percent = system_memory.percent
            available_memory_mb = system_memory.available / 1024 / 1024
            
            # Update peak memory
            if process_memory_mb > self.peak_memory_mb:
                self.peak_memory_mb = process_memory_mb
            
            return MemoryStats(
                process_memory_mb=process_memory_mb,
                system_memory_percent=system_memory_percent,
                available_memory_mb=available_memory_mb,
                peak_memory_mb=self.peak_memory_mb
            )
    
    def check_memory_pressure(self) -> Optional[str]:
        """Check if memory usage is concerning"""
        stats = self.get_current_stats()
        
        if stats.process_memory_mb > self.critical_threshold_mb:
            return f"CRITICAL: Process memory usage {stats.process_memory_mb:.1f}MB exceeds critical threshold {self.critical_threshold_mb}MB"
        elif stats.process_memory_mb > self.warning_threshold_mb:
            return f"WARNING: Process memory usage {stats.process_memory_mb:.1f}MB exceeds warning threshold {self.warning_threshold_mb}MB"
        elif stats.system_memory_percent > 90:
            return f"WARNING: System memory usage {stats.system_memory_percent:.1f}% is very high"
        
        return None


class IncrementalPersistenceManager:
    """Main class for managing incremental persistence and memory optimization"""
    
    def __init__(self, config, logger: Optional[logging.Logger] = None):
        self.config = config
        self.logger = logger or logging.getLogger(__name__)
        
        # Initialize components
        self.memory_monitor = MemoryMonitor(
            warning_threshold_mb=500.0,
            critical_threshold_mb=1000.0
        )
        
        # State tracking
        self.records_processed = 0
        self.last_checkpoint_count = 0
        self.current_writer: Optional[BaseWriter] = None
        self.checkpoint_metadata: List[CheckpointMetadata] = []
        
        # Ensure directories exist
        self.config.paths.output_dir.mkdir(parents=True, exist_ok=True)
        self.config.paths.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize writer
        self._initialize_writer()
    
    def _initialize_writer(self) -> BaseWriter:
        """Initialize the appropriate writer based on configuration"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        if self.config.persistence.output_format == 'csv':
            output_file = self.config.paths.output_dir / f'trial_features_{timestamp}.csv'
            self.current_writer = CSVWriter(
                output_file, 
                compression=self.config.persistence.compression,
                append_mode=self.config.persistence.incremental_save
            )
        
        elif self.config.persistence.output_format == 'sqlite':
            output_file = self.config.paths.output_dir / f'trial_features_{timestamp}.db'
            self.current_writer = SQLiteWriter(output_file)
        
        elif self.config.persistence.output_format == 'parquet':
            if not PARQUET_AVAILABLE:
                raise ImportError("pyarrow is required for Parquet output")
            output_file = self.config.paths.output_dir / f'trial_features_{timestamp}.parquet'
            self.current_writer = ParquetWriter(output_file)
        
        else:
            raise ValueError(f"Unsupported output format: {self.config.persistence.output_format}")
        
        self.logger.info(f"Initialized {self.config.persistence.output_format} writer: {output_file}")
        return self.current_writer
    
    def write_result(self, result: Dict[str, Any]) -> None:
        """Write a single result with memory monitoring"""
        # Check memory pressure before writing
        memory_warning = self.memory_monitor.check_memory_pressure()
        if memory_warning:
            self.logger.warning(memory_warning)
            
            # Force checkpoint if memory is critical
            if "CRITICAL" in memory_warning:
                self.create_checkpoint(force=True)
        
        # Write the record
        if self.current_writer:
            self.current_writer.write_record(result)
            self.records_processed += 1
            
            # Check if checkpoint is needed
            if self._should_create_checkpoint():
                self.create_checkpoint()
        else:
            raise RuntimeError("No writer initialized")
    
    def write_results_stream(self, results: Iterator[Dict[str, Any]]) -> None:
        """Write results from an iterator for memory-efficient processing"""
        for result in results:
            self.write_result(result)
            
            # Periodic flush to ensure data is written
            if self.records_processed % 10 == 0:
                self.flush()
    
    def _should_create_checkpoint(self) -> bool:
        """Determine if a checkpoint should be created"""
        if not self.config.persistence.incremental_save:
            return False
        
        records_since_checkpoint = self.records_processed - self.last_checkpoint_count
        return records_since_checkpoint >= self.config.persistence.checkpoint_frequency
    
    def create_checkpoint(self, force: bool = False) -> CheckpointMetadata:
        """Create a checkpoint for recovery"""
        if not force and not self._should_create_checkpoint():
            return None
        
        # Flush current data
        self.flush()
        
        # Create checkpoint metadata
        checkpoint_id = f"checkpoint_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        memory_stats = self.memory_monitor.get_current_stats()
        
        checkpoint = CheckpointMetadata(
            checkpoint_id=checkpoint_id,
            timestamp=datetime.now(),
            records_processed=self.records_processed,
            last_trial_id=None,  # Could be enhanced to track last processed trial
            output_file_path=self.current_writer.output_path if self.current_writer else None,
            memory_stats=memory_stats
        )
        
        # Save checkpoint metadata
        checkpoint_file = self.config.paths.checkpoint_dir / f"{checkpoint_id}.pkl"
        with open(checkpoint_file, 'wb') as f:
            pickle.dump(checkpoint, f)
        
        self.checkpoint_metadata.append(checkpoint)
        self.last_checkpoint_count = self.records_processed
        
        self.logger.info(f"Checkpoint created: {checkpoint_id} "
                        f"(records: {self.records_processed}, "
                        f"memory: {memory_stats.process_memory_mb:.1f}MB)")
        
        return checkpoint
    
    def flush(self) -> None:
        """Flush any buffered data"""
        if self.current_writer:
            self.current_writer.flush()
    
    def close(self) -> None:
        """Close the persistence manager and cleanup resources"""
        if self.current_writer:
            self.current_writer.close()
            self.current_writer = None
        
        # Create final checkpoint
        if self.config.persistence.incremental_save:
            self.create_checkpoint(force=True)
        
        # Log final statistics
        final_stats = self.memory_monitor.get_current_stats()
        self.logger.info(f"Persistence manager closed. "
                        f"Total records: {self.records_processed}, "
                        f"Peak memory: {final_stats.peak_memory_mb:.1f}MB")
    
    def get_recovery_checkpoints(self) -> List[CheckpointMetadata]:
        """Get available checkpoints for recovery"""
        checkpoint_files = list(self.config.paths.checkpoint_dir.glob("checkpoint_*.pkl"))
        checkpoints = []
        
        for checkpoint_file in checkpoint_files:
            try:
                with open(checkpoint_file, 'rb') as f:
                    checkpoint = pickle.load(f)
                    checkpoints.append(checkpoint)
            except Exception as e:
                self.logger.warning(f"Failed to load checkpoint {checkpoint_file}: {e}")
        
        # Sort by timestamp
        checkpoints.sort(key=lambda x: x.timestamp, reverse=True)
        return checkpoints
    
    def get_memory_stats(self) -> MemoryStats:
        """Get current memory statistics"""
        return self.memory_monitor.get_current_stats()
    
    @contextmanager
    def streaming_context(self):
        """Context manager for streaming processing"""
        try:
            yield self
        finally:
            self.close()


# Utility functions for memory optimization
def optimize_record_for_memory(record: Dict[str, Any]) -> Dict[str, Any]:
    """Optimize a record to reduce memory usage"""
    optimized = {}
    
    for key, value in record.items():
        # Convert large strings to more memory-efficient representations
        if isinstance(value, str) and len(value) > 1000:
            # Truncate very long strings
            optimized[key] = value[:1000] + "..." if len(value) > 1000 else value
        elif isinstance(value, list) and len(value) > 100:
            # Limit very long lists
            optimized[key] = value[:100]
        elif isinstance(value, dict) and len(value) > 50:
            # Limit very large dictionaries
            optimized[key] = dict(list(value.items())[:50])
        else:
            optimized[key] = value
    
    return optimized


def create_streaming_processor(results: List[Dict[str, Any]]) -> Iterator[Dict[str, Any]]:
    """Convert a list to a memory-efficient iterator"""
    for result in results:
        yield optimize_record_for_memory(result)


if __name__ == "__main__":
    # Example usage and testing
    from config import ConfigLoader, PipelineConfig
    
    # Create test configuration
    test_config = ConfigLoader.load_from_env()
    
    # Test incremental persistence
    with IncrementalPersistenceManager(test_config).streaming_context() as manager:
        # Simulate processing results
        for i in range(100):
            test_record = {
                'Trial_ID': f'trial_{i:03d}',
                'Trial_Title': f'Test Trial {i}',
                'feature_1': i * 1.5,
                'feature_2': f'value_{i}',
                'processing_timestamp': datetime.now().isoformat()
            }
            
            manager.write_result(test_record)
            
            if i % 20 == 0:
                stats = manager.get_memory_stats()
                print(f"Processed {i} records, Memory: {stats.process_memory_mb:.1f}MB")
    
    print("Incremental persistence test completed")