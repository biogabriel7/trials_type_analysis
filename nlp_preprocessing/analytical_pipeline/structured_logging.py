#!/usr/bin/env python3
"""
Structured Logging and Observability System

This module provides comprehensive logging, metrics collection, and observability
features for the clinical trial feature engineering pipeline.
"""

import json
import logging
import logging.handlers
import time
import threading
from abc import ABC, abstractmethod
from collections import defaultdict, deque
from contextlib import contextmanager
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Callable
import traceback
import psutil
import sys

try:
    import structlog
    STRUCTLOG_AVAILABLE = True
except ImportError:
    STRUCTLOG_AVAILABLE = False


class LogLevel(Enum):
    """Log level enumeration"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class EventType(Enum):
    """Event type enumeration for structured logging"""
    PIPELINE_START = "pipeline_start"
    PIPELINE_END = "pipeline_end"
    TRIAL_START = "trial_start"
    TRIAL_END = "trial_end"
    API_CALL_START = "api_call_start"
    API_CALL_END = "api_call_end"
    BATCH_START = "batch_start"
    BATCH_END = "batch_end"
    ERROR = "error"
    CHECKPOINT = "checkpoint"
    MEMORY_WARNING = "memory_warning"
    RATE_LIMIT = "rate_limit"
    RETRY = "retry"


@dataclass
class LogContext:
    """Context information for structured logging"""
    trial_id: Optional[str] = None
    batch_id: Optional[str] = None
    extractor: Optional[str] = None
    attempt: int = 1
    session_id: Optional[str] = None
    thread_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary, excluding None values"""
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class MetricData:
    """Individual metric data point"""
    name: str
    value: Union[int, float]
    timestamp: datetime
    tags: Dict[str, str] = field(default_factory=dict)
    unit: Optional[str] = None


@dataclass
class TimingData:
    """Timing measurement data"""
    operation: str
    duration_ms: float
    start_time: datetime
    end_time: datetime
    context: Dict[str, Any] = field(default_factory=dict)
    success: bool = True


@dataclass
class ErrorData:
    """Error information for logging"""
    error_type: str
    error_message: str
    error_code: Optional[str] = None
    stack_trace: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)
    recovery_suggestion: Optional[str] = None
    is_retryable: bool = False


class MetricsCollector:
    """Thread-safe metrics collection system"""
    
    def __init__(self, max_history: int = 10000):
        self.max_history = max_history
        self._metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=max_history))
        self._counters: Dict[str, int] = defaultdict(int)
        self._gauges: Dict[str, float] = defaultdict(float)
        self._timers: Dict[str, List[float]] = defaultdict(list)
        self._lock = threading.Lock()
    
    def increment(self, name: str, value: int = 1, tags: Optional[Dict[str, str]] = None) -> None:
        """Increment a counter metric"""
        with self._lock:
            key = self._build_key(name, tags)
            self._counters[key] += value
            self._add_metric(name, value, tags)
    
    def gauge(self, name: str, value: float, tags: Optional[Dict[str, str]] = None) -> None:
        """Set a gauge metric"""
        with self._lock:
            key = self._build_key(name, tags)
            self._gauges[key] = value
            self._add_metric(name, value, tags)
    
    def timing(self, name: str, duration_ms: float, tags: Optional[Dict[str, str]] = None) -> None:
        """Record a timing metric"""
        with self._lock:
            key = self._build_key(name, tags)
            self._timers[key].append(duration_ms)
            # Keep only recent timings
            if len(self._timers[key]) > 1000:
                self._timers[key] = self._timers[key][-500:]
            self._add_metric(name, duration_ms, tags, unit="ms")
    
    def _build_key(self, name: str, tags: Optional[Dict[str, str]]) -> str:
        """Build a unique key for the metric"""
        if not tags:
            return name
        tag_str = ",".join(f"{k}={v}" for k, v in sorted(tags.items()))
        return f"{name}[{tag_str}]"
    
    def _add_metric(self, name: str, value: Union[int, float], 
                   tags: Optional[Dict[str, str]] = None, unit: Optional[str] = None) -> None:
        """Add metric to history"""
        metric = MetricData(
            name=name,
            value=value,
            timestamp=datetime.now(),
            tags=tags or {},
            unit=unit
        )
        self._metrics[name].append(metric)
    
    def get_counter(self, name: str, tags: Optional[Dict[str, str]] = None) -> int:
        """Get current counter value"""
        with self._lock:
            key = self._build_key(name, tags)
            return self._counters.get(key, 0)
    
    def get_gauge(self, name: str, tags: Optional[Dict[str, str]] = None) -> float:
        """Get current gauge value"""
        with self._lock:
            key = self._build_key(name, tags)
            return self._gauges.get(key, 0.0)
    
    def get_timing_stats(self, name: str, tags: Optional[Dict[str, str]] = None) -> Dict[str, float]:
        """Get timing statistics"""
        with self._lock:
            key = self._build_key(name, tags)
            timings = self._timers.get(key, [])
            
            if not timings:
                return {}
            
            return {
                'count': len(timings),
                'min': min(timings),
                'max': max(timings),
                'avg': sum(timings) / len(timings),
                'p50': self._percentile(timings, 50),
                'p95': self._percentile(timings, 95),
                'p99': self._percentile(timings, 99)
            }
    
    def _percentile(self, values: List[float], percentile: int) -> float:
        """Calculate percentile"""
        if not values:
            return 0.0
        sorted_values = sorted(values)
        index = int(len(sorted_values) * percentile / 100)
        return sorted_values[min(index, len(sorted_values) - 1)]
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all current metrics"""
        with self._lock:
            return {
                'counters': dict(self._counters),
                'gauges': dict(self._gauges),
                'timing_stats': {
                    name: self.get_timing_stats(name.split('[')[0])
                    for name in self._timers.keys()
                }
            }
    
    def reset(self) -> None:
        """Reset all metrics"""
        with self._lock:
            self._counters.clear()
            self._gauges.clear()
            self._timers.clear()
            self._metrics.clear()


class StructuredLogger:
    """Main structured logging class with contextual information"""
    
    def __init__(self, name: str, config=None):
        self.name = name
        self.config = config
        self.metrics = MetricsCollector()
        self._context_stack: List[LogContext] = []
        self._session_id = self._generate_session_id()
        
        # Initialize logger
        self.logger = logging.getLogger(name)
        self._setup_logger()
        
        # Initialize structlog if available
        if STRUCTLOG_AVAILABLE:
            self._setup_structlog()
    
    def _generate_session_id(self) -> str:
        """Generate unique session ID"""
        return f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{id(self)}"
    
    def _setup_logger(self):
        """Setup standard Python logger"""
        if self.config and hasattr(self.config, 'logging'):
            level = getattr(logging, self.config.logging.level)
            self.logger.setLevel(level)
            
            # Clear existing handlers
            self.logger.handlers.clear()
            
            # Console handler
            if self.config.logging.log_to_console:
                console_handler = logging.StreamHandler(sys.stdout)
                console_handler.setLevel(level)
                
                if self.config.logging.enable_structured_logging:
                    formatter = self._create_structured_formatter()
                else:
                    formatter = logging.Formatter(self.config.logging.format)
                
                console_handler.setFormatter(formatter)
                self.logger.addHandler(console_handler)
            
            # File handler
            if self.config.logging.log_to_file and hasattr(self.config, 'paths'):
                log_file = self.config.paths.log_dir / f"{self.name}.log"
                log_file.parent.mkdir(parents=True, exist_ok=True)
                
                file_handler = logging.handlers.RotatingFileHandler(
                    log_file,
                    maxBytes=self.config.logging.max_log_file_size_mb * 1024 * 1024,
                    backupCount=5
                )
                file_handler.setLevel(level)
                
                if self.config.logging.enable_structured_logging:
                    formatter = self._create_structured_formatter()
                else:
                    formatter = logging.Formatter(self.config.logging.format)
                
                file_handler.setFormatter(formatter)
                self.logger.addHandler(file_handler)
        else:
            # Default setup
            self.logger.setLevel(logging.INFO)
            handler = logging.StreamHandler()
            handler.setFormatter(self._create_structured_formatter())
            self.logger.addHandler(handler)
    
    def _create_structured_formatter(self) -> logging.Formatter:
        """Create structured JSON formatter"""
        class StructuredFormatter(logging.Formatter):
            def format(self, record):
                log_data = {
                    'timestamp': datetime.fromtimestamp(record.created).isoformat(),
                    'level': record.levelname,
                    'logger': record.name,
                    'message': record.getMessage(),
                    'module': record.module,
                    'function': record.funcName,
                    'line': record.lineno
                }
                
                # Add structured data if present
                if hasattr(record, 'structured_data'):
                    log_data.update(record.structured_data)
                
                return json.dumps(log_data, default=self._json_serializer)
            
            def _json_serializer(self, obj):
                """Custom JSON serializer for non-serializable objects"""
                if isinstance(obj, datetime):
                    return obj.isoformat()
                elif hasattr(obj, '__dict__'):
                    return obj.__dict__
                else:
                    return str(obj)
        
        return StructuredFormatter()
    
    def _setup_structlog(self):
        """Setup structlog if available"""
        structlog.configure(
            processors=[
                structlog.stdlib.filter_by_level,
                structlog.stdlib.add_logger_name,
                structlog.stdlib.add_log_level,
                structlog.stdlib.PositionalArgumentsFormatter(),
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.processors.StackInfoRenderer(),
                structlog.processors.format_exc_info,
                structlog.processors.UnicodeDecoder(),
                structlog.processors.JSONRenderer()
            ],
            context_class=dict,
            logger_factory=structlog.stdlib.LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )
    
    @contextmanager
    def context(self, **kwargs):
        """Context manager for adding contextual information"""
        context = LogContext(**kwargs)
        context.session_id = self._session_id
        context.thread_id = threading.current_thread().name
        
        self._context_stack.append(context)
        try:
            yield context
        finally:
            if self._context_stack:
                self._context_stack.pop()
    
    def _get_current_context(self) -> Dict[str, Any]:
        """Get current logging context"""
        context = {}
        for ctx in self._context_stack:
            context.update(ctx.to_dict())
        return context
    
    def _log_with_context(self, level: LogLevel, message: str, 
                         event_type: Optional[EventType] = None,
                         extra_data: Optional[Dict[str, Any]] = None,
                         error_data: Optional[ErrorData] = None,
                         timing_data: Optional[TimingData] = None):
        """Internal method to log with context"""
        
        # Build structured data
        structured_data = {
            'event_type': event_type.value if event_type else None,
            'session_id': self._session_id,
            'thread_id': threading.current_thread().name,
            'timestamp': datetime.now().isoformat()
        }
        
        # Add current context
        structured_data.update(self._get_current_context())
        
        # Add extra data
        if extra_data:
            structured_data.update(extra_data)
        
        # Add error data
        if error_data:
            structured_data['error'] = asdict(error_data)
        
        # Add timing data
        if timing_data:
            structured_data['timing'] = asdict(timing_data)
        
        # Remove None values
        structured_data = {k: v for k, v in structured_data.items() if v is not None}
        
        # Create log record
        log_level = getattr(logging, level.value)
        record = self.logger.makeRecord(
            self.logger.name, log_level, "", 0, message, (), None
        )
        record.structured_data = structured_data
        
        # Log the record
        self.logger.handle(record)
        
        # Update metrics
        self.metrics.increment(f"log_events.{level.value.lower()}")
        if event_type:
            self.metrics.increment(f"events.{event_type.value}")
    
    def debug(self, message: str, **kwargs):
        """Log debug message"""
        self._log_with_context(LogLevel.DEBUG, message, **kwargs)
    
    def info(self, message: str, **kwargs):
        """Log info message"""
        self._log_with_context(LogLevel.INFO, message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        """Log warning message"""
        self._log_with_context(LogLevel.WARNING, message, **kwargs)
    
    def error(self, message: str, **kwargs):
        """Log error message"""
        self._log_with_context(LogLevel.ERROR, message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        """Log critical message"""
        self._log_with_context(LogLevel.CRITICAL, message, **kwargs)
    
    def log_event(self, event_type: EventType, message: str, **kwargs):
        """Log a specific event type"""
        self._log_with_context(LogLevel.INFO, message, event_type=event_type, **kwargs)
    
    def log_error(self, message: str, error: Exception, 
                  recovery_suggestion: Optional[str] = None,
                  is_retryable: bool = False, **kwargs):
        """Log an error with full context"""
        error_data = ErrorData(
            error_type=type(error).__name__,
            error_message=str(error),
            stack_trace=traceback.format_exc(),
            recovery_suggestion=recovery_suggestion,
            is_retryable=is_retryable,
            context=kwargs
        )
        
        self._log_with_context(
            LogLevel.ERROR, 
            message, 
            event_type=EventType.ERROR,
            error_data=error_data
        )
    
    def log_timing(self, operation: str, duration_ms: float, 
                   success: bool = True, **kwargs):
        """Log timing information"""
        timing_data = TimingData(
            operation=operation,
            duration_ms=duration_ms,
            start_time=datetime.now() - timedelta(milliseconds=duration_ms),
            end_time=datetime.now(),
            success=success,
            context=kwargs
        )
        
        self.metrics.timing(f"operation.{operation}", duration_ms)
        
        self._log_with_context(
            LogLevel.INFO,
            f"Operation {operation} completed in {duration_ms:.2f}ms",
            timing_data=timing_data
        )
    
    @contextmanager
    def timer(self, operation: str, **kwargs):
        """Context manager for timing operations"""
        start_time = time.time()
        success = True
        
        try:
            yield
        except Exception as e:
            success = False
            raise
        finally:
            duration_ms = (time.time() - start_time) * 1000
            self.log_timing(operation, duration_ms, success=success, **kwargs)
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics"""
        return self.metrics.get_all_metrics()


class ObservabilityManager:
    """Central manager for observability features"""
    
    def __init__(self, config=None):
        self.config = config
        self.loggers: Dict[str, StructuredLogger] = {}
        self.global_metrics = MetricsCollector()
        self._resource_monitor = ResourceMonitor()
        self._start_time = datetime.now()
    
    def get_logger(self, name: str) -> StructuredLogger:
        """Get or create a structured logger"""
        if name not in self.loggers:
            self.loggers[name] = StructuredLogger(name, self.config)
        return self.loggers[name]
    
    def get_resource_stats(self) -> Dict[str, Any]:
        """Get current resource usage statistics"""
        return self._resource_monitor.get_stats()
    
    def get_pipeline_stats(self) -> Dict[str, Any]:
        """Get overall pipeline statistics"""
        uptime = datetime.now() - self._start_time
        
        # Aggregate metrics from all loggers
        all_metrics = {}
        for logger_name, logger in self.loggers.items():
            logger_metrics = logger.get_metrics()
            for metric_type, metrics in logger_metrics.items():
                if metric_type not in all_metrics:
                    all_metrics[metric_type] = {}
                for metric_name, value in metrics.items():
                    prefixed_name = f"{logger_name}.{metric_name}"
                    all_metrics[metric_type][prefixed_name] = value
        
        return {
            'uptime_seconds': uptime.total_seconds(),
            'start_time': self._start_time.isoformat(),
            'resource_stats': self.get_resource_stats(),
            'metrics': all_metrics
        }


class ResourceMonitor:
    """Monitor system resource usage"""
    
    def __init__(self):
        self.process = psutil.Process()
        self._start_memory = self.process.memory_info().rss
        self._peak_memory = self._start_memory
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current resource statistics"""
        memory_info = self.process.memory_info()
        cpu_percent = self.process.cpu_percent()
        
        # Update peak memory
        if memory_info.rss > self._peak_memory:
            self._peak_memory = memory_info.rss
        
        # System stats
        system_memory = psutil.virtual_memory()
        system_cpu = psutil.cpu_percent(interval=0.1)
        
        return {
            'process': {
                'memory_mb': memory_info.rss / 1024 / 1024,
                'memory_peak_mb': self._peak_memory / 1024 / 1024,
                'memory_growth_mb': (memory_info.rss - self._start_memory) / 1024 / 1024,
                'cpu_percent': cpu_percent,
                'threads': self.process.num_threads(),
                'open_files': len(self.process.open_files())
            },
            'system': {
                'memory_percent': system_memory.percent,
                'memory_available_mb': system_memory.available / 1024 / 1024,
                'cpu_percent': system_cpu,
                'cpu_count': psutil.cpu_count()
            }
        }


# Convenience functions for easy usage
_global_observability_manager: Optional[ObservabilityManager] = None


def get_logger(name: str) -> StructuredLogger:
    """Get a structured logger instance"""
    global _global_observability_manager
    if _global_observability_manager is None:
        _global_observability_manager = ObservabilityManager()
    return _global_observability_manager.get_logger(name)


def initialize_observability(config=None) -> ObservabilityManager:
    """Initialize global observability manager"""
    global _global_observability_manager
    _global_observability_manager = ObservabilityManager(config)
    return _global_observability_manager


def get_pipeline_stats() -> Dict[str, Any]:
    """Get overall pipeline statistics"""
    global _global_observability_manager
    if _global_observability_manager is None:
        return {}
    return _global_observability_manager.get_pipeline_stats()


if __name__ == "__main__":
    # Example usage and testing
    from config import ConfigLoader
    
    # Initialize observability
    config = ConfigLoader.load_from_env()
    obs_manager = initialize_observability(config)
    
    # Get logger
    logger = get_logger("test_pipeline")
    
    # Test structured logging
    with logger.context(trial_id="NCT12345678", extractor="unified"):
        logger.info("Starting trial processing")
        
        # Test timing
        with logger.timer("api_call", endpoint="openai"):
            time.sleep(0.1)  # Simulate API call
        
        # Test error logging
        try:
            raise ValueError("Test error")
        except Exception as e:
            logger.log_error(
                "API call failed", 
                e, 
                recovery_suggestion="Check API key and retry",
                is_retryable=True
            )
        
        logger.log_event(EventType.TRIAL_END, "Trial processing completed")
    
    # Print metrics
    print("=== Pipeline Statistics ===")
    stats = get_pipeline_stats()
    print(json.dumps(stats, indent=2, default=str))