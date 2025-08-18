#!/usr/bin/env python3
"""
Concurrent Trial Processing Engine

This module implements parallel processing of clinical trials using ThreadPoolExecutor
with configurable parallelism levels, rate limiting coordination, error isolation,
and progress tracking.

Features:
- ThreadPoolExecutor-based parallel processing
- Configurable batch processing with parallelism control
- Rate limiting coordination across multiple threads
- Proper error isolation between concurrent tasks
- Comprehensive progress tracking for parallel execution
- Thread-safe logging and metrics collection

Requirements addressed: 2.1, 2.2, 2.3, 2.4, 2.5
"""

import asyncio
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed, Future
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import Lock, Event
from typing import Dict, List, Optional, Any, Iterator, Callable, Tuple
from queue import Queue, Empty
import json

from config import PipelineConfig
from enhanced_api_handler import EnhancedAPIHandler
from unified_feature_extractor import UnifiedFeatureExtractor, TrialFeatures


@dataclass
class ProcessingMetrics:
    """Metrics for tracking concurrent processing performance"""
    total_trials: int = 0
    completed_trials: int = 0
    failed_trials: int = 0
    skipped_trials: int = 0
    
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    
    # Performance metrics
    total_processing_time: float = 0.0
    average_processing_time: float = 0.0
    trials_per_minute: float = 0.0
    
    # Concurrency metrics
    active_workers: int = 0
    max_workers_used: int = 0
    
    # Error tracking
    error_counts: Dict[str, int] = field(default_factory=dict)
    retry_counts: Dict[str, int] = field(default_factory=dict)
    
    # Thread safety
    _lock: Lock = field(default_factory=Lock)
    
    def update_completion(self, trial_id: str, success: bool, processing_time: float, error_type: Optional[str] = None):
        """Thread-safe update of completion metrics"""
        with self._lock:
            self.completed_trials += 1
            self.total_processing_time += processing_time
            
            if success:
                pass  # completed_trials already incremented
            else:
                self.failed_trials += 1
                if error_type:
                    self.error_counts[error_type] = self.error_counts.get(error_type, 0) + 1
            
            # Update averages
            if self.completed_trials > 0:
                self.average_processing_time = self.total_processing_time / self.completed_trials
                
                if self.start_time:
                    elapsed_minutes = (datetime.now() - self.start_time).total_seconds() / 60
                    if elapsed_minutes > 0:
                        self.trials_per_minute = self.completed_trials / elapsed_minutes
    
    def update_worker_count(self, active_count: int):
        """Thread-safe update of active worker count"""
        with self._lock:
            self.active_workers = active_count
            self.max_workers_used = max(self.max_workers_used, active_count)
    
    def get_progress_percentage(self) -> float:
        """Get completion percentage"""
        if self.total_trials == 0:
            return 0.0
        return (self.completed_trials / self.total_trials) * 100
    
    def get_eta_minutes(self) -> Optional[float]:
        """Estimate time to completion in minutes"""
        if self.trials_per_minute <= 0 or self.completed_trials == 0:
            return None
        
        remaining_trials = self.total_trials - self.completed_trials
        return remaining_trials / self.trials_per_minute


@dataclass
class BatchResult:
    """Result of processing a batch of trials"""
    batch_id: int
    trial_results: List[Tuple[str, TrialFeatures, bool]]  # (trial_id, features, success)
    batch_processing_time: float
    batch_size: int
    successful_count: int
    failed_count: int
    errors: List[str] = field(default_factory=list)


class ProgressTracker:
    """Thread-safe progress tracking for concurrent processing"""
    
    def __init__(self, total_trials: int, update_interval: float = 5.0):
        self.total_trials = total_trials
        self.update_interval = update_interval
        self.completed_trials = 0
        self.failed_trials = 0
        self.last_update = datetime.now()
        self._lock = Lock()
        self._stop_event = Event()
        self.logger = logging.getLogger(__name__)
        
        # Progress callbacks
        self.progress_callbacks: List[Callable[[float, Dict[str, Any]], None]] = []
    
    def add_progress_callback(self, callback: Callable[[float, Dict[str, Any]], None]):
        """Add a callback function to be called on progress updates"""
        self.progress_callbacks.append(callback)
    
    def update_progress(self, trial_id: str, success: bool, processing_time: float):
        """Update progress in thread-safe manner"""
        with self._lock:
            if success:
                self.completed_trials += 1
            else:
                self.failed_trials += 1
            
            current_time = datetime.now()
            if (current_time - self.last_update).total_seconds() >= self.update_interval:
                self._report_progress()
                self.last_update = current_time
    
    def _report_progress(self):
        """Report current progress (called with lock held)"""
        total_processed = self.completed_trials + self.failed_trials
        progress_percent = (total_processed / self.total_trials) * 100 if self.total_trials > 0 else 0
        
        progress_info = {
            'completed': self.completed_trials,
            'failed': self.failed_trials,
            'total': self.total_trials,
            'progress_percent': progress_percent,
            'timestamp': datetime.now().isoformat()
        }
        
        self.logger.info(
            f"Progress: {total_processed}/{self.total_trials} trials processed "
            f"({progress_percent:.1f}%) - {self.completed_trials} successful, {self.failed_trials} failed"
        )
        
        # Call progress callbacks
        for callback in self.progress_callbacks:
            try:
                callback(progress_percent, progress_info)
            except Exception as e:
                self.logger.warning(f"Progress callback failed: {e}")
    
    def force_update(self):
        """Force a progress update regardless of interval"""
        with self._lock:
            self._report_progress()
    
    def is_complete(self) -> bool:
        """Check if processing is complete"""
        with self._lock:
            return (self.completed_trials + self.failed_trials) >= self.total_trials


class ConcurrentTrialProcessor:
    """
    Manages parallel processing of clinical trials with comprehensive error handling,
    rate limiting, and progress tracking.
    
    This class coordinates multiple threads to process trials concurrently while:
    - Respecting API rate limits across all threads
    - Isolating errors between concurrent tasks
    - Providing real-time progress tracking
    - Managing batch processing for optimal throughput
    """
    
    def __init__(self, config: PipelineConfig, api_handler: EnhancedAPIHandler, 
                 feature_extractor: UnifiedFeatureExtractor):
        self.config = config
        self.api_handler = api_handler
        self.feature_extractor = feature_extractor
        
        # Threading configuration
        self.max_workers = config.concurrency.max_workers
        self.batch_size = config.concurrency.batch_size
        
        # Initialize metrics and tracking
        self.metrics = ProcessingMetrics()
        self.progress_tracker: Optional[ProgressTracker] = None
        
        # Thread coordination
        self._processing_lock = Lock()
        self._shutdown_event = Event()
        
        # Logging
        self.logger = logging.getLogger(__name__)
        
        # Rate limiting coordination
        self._rate_limit_coordinator = self._create_rate_limit_coordinator()
        
        # Error isolation
        self._error_isolation_enabled = True
        self._max_consecutive_failures = 10
        self._consecutive_failures = 0
        self._failure_lock = Lock()
    
    def process_trials_parallel(self, trials: List[Dict[str, Any]], 
                              progress_callback: Optional[Callable[[float, Dict[str, Any]], None]] = None) -> Iterator[TrialFeatures]:
        """
        Process trials in parallel with comprehensive error handling and progress tracking
        
        Args:
            trials: List of trial dictionaries to process
            progress_callback: Optional callback for progress updates
            
        Yields:
            TrialFeatures objects as they are completed
        """
        if not trials:
            self.logger.warning("No trials provided for processing")
            return
        
        # Initialize metrics and progress tracking
        self.metrics = ProcessingMetrics()
        self.metrics.total_trials = len(trials)
        self.metrics.start_time = datetime.now()
        
        self.progress_tracker = ProgressTracker(len(trials))
        if progress_callback:
            self.progress_tracker.add_progress_callback(progress_callback)
        
        self.logger.info(f"Starting parallel processing of {len(trials)} trials with {self.max_workers} workers")
        
        try:
            # Process trials in batches using ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="TrialProcessor") as executor:
                # Create batches
                batches = self._create_batches(trials)
                self.logger.info(f"Created {len(batches)} batches of size {self.batch_size}")
                
                # Submit batch processing tasks
                future_to_batch = {}
                for batch_id, batch in enumerate(batches):
                    future = executor.submit(self._process_batch, batch_id, batch)
                    future_to_batch[future] = (batch_id, batch)
                
                # Process completed batches as they finish
                for future in as_completed(future_to_batch):
                    batch_id, batch = future_to_batch[future]
                    
                    try:
                        batch_result = future.result()
                        
                        # Yield individual trial results (both successful and failed)
                        for trial_id, features, success in batch_result.trial_results:
                            yield features  # Always yield features, even for failed trials (fallback features)
                            if not success:
                                self.logger.warning(f"Trial {trial_id} processing failed")
                        
                        # Update metrics
                        self.metrics.update_worker_count(len([f for f in future_to_batch if not f.done()]))
                        
                        self.logger.debug(f"Batch {batch_id} completed: {batch_result.successful_count} successful, {batch_result.failed_count} failed")
                        
                    except Exception as e:
                        self.logger.error(f"Batch {batch_id} failed completely: {str(e)}")
                        # Update metrics for failed batch
                        for trial in batch:
                            trial_id = trial.get('Trial_ID', 'unknown')
                            self.metrics.update_completion(trial_id, False, 0.0, "batch_failure")
                            self.progress_tracker.update_progress(trial_id, False, 0.0)
        
        except Exception as e:
            self.logger.error(f"Critical error in parallel processing: {str(e)}")
            raise
        
        finally:
            # Finalize metrics
            self.metrics.end_time = datetime.now()
            if self.progress_tracker:
                self.progress_tracker.force_update()
            
            self.logger.info(f"Parallel processing completed. Final metrics: {self._get_metrics_summary()}")
    
    def _create_batches(self, trials: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
        """Create batches of trials for processing"""
        batches = []
        for i in range(0, len(trials), self.batch_size):
            batch = trials[i:i + self.batch_size]
            batches.append(batch)
        return batches
    
    def _process_batch(self, batch_id: int, batch: List[Dict[str, Any]]) -> BatchResult:
        """
        Process a batch of trials with error isolation and rate limiting
        
        Args:
            batch_id: Unique identifier for this batch
            batch: List of trials to process in this batch
            
        Returns:
            BatchResult with processing outcomes
        """
        start_time = datetime.now()
        trial_results = []
        successful_count = 0
        failed_count = 0
        batch_errors = []
        
        self.logger.debug(f"Processing batch {batch_id} with {len(batch)} trials")
        
        for trial in batch:
            trial_id = trial.get('Trial_ID', 'unknown')
            
            try:
                # Check for shutdown signal
                if self._shutdown_event.is_set():
                    self.logger.info(f"Shutdown requested, stopping batch {batch_id}")
                    break
                
                # Process single trial with error isolation
                features, success, processing_time = self._process_single_trial_isolated(trial)
                
                # Record result
                trial_results.append((trial_id, features, success))
                
                if success:
                    successful_count += 1
                else:
                    failed_count += 1
                    # Add processing errors to batch errors for tracking
                    if features.extraction_errors:
                        batch_errors.extend(features.extraction_errors)
                
                # Update progress
                if self.progress_tracker:
                    self.progress_tracker.update_progress(trial_id, success, processing_time)
                
                # Update global metrics
                error_type = None if success else "processing_error"
                self.metrics.update_completion(trial_id, success, processing_time, error_type)
                
                # Rate limiting coordination between batches
                self._coordinate_rate_limiting()
                
            except Exception as e:
                # Isolated error handling
                error_msg = f"Critical error processing trial {trial_id} in batch {batch_id}: {str(e)}"
                self.logger.error(error_msg)
                batch_errors.append(error_msg)
                
                # Create fallback result
                fallback_features = self._create_fallback_features(trial, str(e))
                trial_results.append((trial_id, fallback_features, False))
                failed_count += 1
                
                # Update progress and metrics
                if self.progress_tracker:
                    self.progress_tracker.update_progress(trial_id, False, 0.0)
                self.metrics.update_completion(trial_id, False, 0.0, "critical_error")
                
                # Check for consecutive failures
                self._handle_consecutive_failure()
        
        # Calculate batch processing time
        batch_processing_time = (datetime.now() - start_time).total_seconds()
        
        batch_result = BatchResult(
            batch_id=batch_id,
            trial_results=trial_results,
            batch_processing_time=batch_processing_time,
            batch_size=len(batch),
            successful_count=successful_count,
            failed_count=failed_count,
            errors=batch_errors
        )
        
        self.logger.debug(f"Batch {batch_id} completed in {batch_processing_time:.2f}s")
        
        return batch_result
    
    def _process_single_trial_isolated(self, trial: Dict[str, Any]) -> Tuple[TrialFeatures, bool, float]:
        """
        Process a single trial with proper error isolation
        
        Args:
            trial: Trial data dictionary
            
        Returns:
            Tuple of (features, success, processing_time)
        """
        trial_id = trial.get('Trial_ID', 'unknown')
        start_time = datetime.now()
        
        try:
            # Extract features using unified extractor
            features = self.feature_extractor.extract_all_features(trial)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # Check if extraction was successful (not a fallback response)
            success = not features.partial_response and len(features.extraction_errors) == 0
            
            if success:
                self.logger.debug(f"Successfully processed trial {trial_id} in {processing_time:.2f}s")
            else:
                self.logger.warning(f"Trial {trial_id} processed with errors: {features.extraction_errors}")
            
            return features, success, processing_time
            
        except Exception as e:
            processing_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"Failed to process trial {trial_id}: {str(e)}")
            
            # Create fallback features
            fallback_features = self._create_fallback_features(trial, str(e))
            
            return fallback_features, False, processing_time
    
    def _create_fallback_features(self, trial: Dict[str, Any], error_message: str) -> TrialFeatures:
        """Create fallback TrialFeatures for failed processing"""
        from unified_feature_extractor import TrialFeatures
        
        return TrialFeatures(
            trial_id=trial.get('Trial_ID', 'unknown'),
            trial_title=trial.get('Trial_Title', ''),
            extraction_errors=[f"Concurrent processing failed: {error_message}"],
            partial_response=True,
            processing_timestamp=datetime.now()
        )
    
    def _coordinate_rate_limiting(self):
        """Coordinate rate limiting across multiple threads"""
        if self.config.concurrency.enable_rate_limiting and self._rate_limit_coordinator:
            # Simple coordination - add small delay between batch processing
            time.sleep(0.1)  # 100ms delay to prevent overwhelming the API
    
    def _create_rate_limit_coordinator(self) -> Optional[object]:
        """Create rate limiting coordinator for thread coordination"""
        if not self.config.concurrency.enable_rate_limiting:
            return None
        
        # Simple coordinator using shared state
        return {
            'last_request_time': datetime.now(),
            'request_count': 0,
            'lock': Lock()
        }
    
    def _handle_consecutive_failure(self):
        """Handle consecutive failures with circuit breaker pattern"""
        with self._failure_lock:
            self._consecutive_failures += 1
            
            if self._consecutive_failures >= self._max_consecutive_failures:
                self.logger.error(f"Too many consecutive failures ({self._consecutive_failures}). Implementing circuit breaker.")
                # Add delay to prevent cascading failures
                time.sleep(5.0)
                self._consecutive_failures = 0  # Reset after delay
    
    def _get_metrics_summary(self) -> Dict[str, Any]:
        """Get comprehensive metrics summary"""
        return {
            'total_trials': self.metrics.total_trials,
            'completed_trials': self.metrics.completed_trials,
            'failed_trials': self.metrics.failed_trials,
            'success_rate_percent': (self.metrics.completed_trials / max(self.metrics.total_trials, 1)) * 100,
            'average_processing_time': self.metrics.average_processing_time,
            'trials_per_minute': self.metrics.trials_per_minute,
            'max_workers_used': self.metrics.max_workers_used,
            'error_counts': dict(self.metrics.error_counts),
            'total_processing_time': self.metrics.total_processing_time
        }
    
    def get_progress_info(self) -> Dict[str, Any]:
        """Get current progress information"""
        if not self.progress_tracker:
            return {'status': 'not_started'}
        
        return {
            'status': 'complete' if self.progress_tracker.is_complete() else 'running',
            'progress_percent': self.metrics.get_progress_percentage(),
            'completed': self.metrics.completed_trials,
            'failed': self.metrics.failed_trials,
            'total': self.metrics.total_trials,
            'eta_minutes': self.metrics.get_eta_minutes(),
            'trials_per_minute': self.metrics.trials_per_minute
        }
    
    def shutdown(self):
        """Gracefully shutdown the processor"""
        self.logger.info("Initiating graceful shutdown of concurrent processor")
        self._shutdown_event.set()
    
    def export_metrics(self, filepath: str):
        """Export detailed processing metrics to file"""
        metrics_data = {
            'summary': self._get_metrics_summary(),
            'configuration': {
                'max_workers': self.max_workers,
                'batch_size': self.batch_size,
                'rate_limiting_enabled': self.config.concurrency.enable_rate_limiting
            },
            'timestamp': datetime.now().isoformat()
        }
        
        with open(filepath, 'w') as f:
            json.dump(metrics_data, f, indent=2)
        
        self.logger.info(f"Processing metrics exported to {filepath}")


# Convenience function for creating processor
def create_concurrent_processor(config: PipelineConfig, api_handler: EnhancedAPIHandler, 
                              feature_extractor: UnifiedFeatureExtractor) -> ConcurrentTrialProcessor:
    """Create and return a ConcurrentTrialProcessor instance"""
    return ConcurrentTrialProcessor(config, api_handler, feature_extractor)


if __name__ == "__main__":
    # Example usage and testing
    import json
    from config import ConfigLoader
    from enhanced_api_handler import EnhancedAPIHandler
    from unified_feature_extractor import UnifiedFeatureExtractor
    
    try:
        # Load configuration
        config = ConfigLoader.load_from_env()
        
        # Create components
        api_handler = EnhancedAPIHandler(config)
        feature_extractor = UnifiedFeatureExtractor(api_handler, config)
        processor = ConcurrentTrialProcessor(config, api_handler, feature_extractor)
        
        # Load sample trials for testing
        if config.paths.input_file.exists():
            with open(config.paths.input_file, 'r') as f:
                trials_data = json.load(f)
            
            # Take first 5 trials for testing
            test_trials = trials_data[:5] if len(trials_data) > 5 else trials_data
            
            print(f"Testing concurrent processor with {len(test_trials)} trials...")
            
            # Process trials with progress callback
            def progress_callback(percent: float, info: Dict[str, Any]):
                print(f"Progress: {percent:.1f}% - {info['completed']} completed, {info['failed']} failed")
            
            results = list(processor.process_trials_parallel(test_trials, progress_callback))
            
            print(f"\nProcessing completed. Results: {len(results)} trials processed")
            print("Final metrics:", processor._get_metrics_summary())
            
        else:
            print(f"Input file not found: {config.paths.input_file}")
            
    except Exception as e:
        print(f"Error testing concurrent processor: {e}")