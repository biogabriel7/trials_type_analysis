#!/usr/bin/env python3
"""
Main Pipeline Orchestrator for Clinical Trial Feature Engineering

This module provides the central orchestrator that coordinates all components
of the optimized clinical trial feature engineering pipeline.

Features:
- PipelineOrchestrator class that coordinates all components
- Main execution flow with proper component initialization
- Command-line argument parsing for key parameters
- Pipeline health checks and validation
- Graceful shutdown and cleanup procedures

Requirements addressed: 1.1, 2.1, 5.1, 6.1, 7.1
"""

import argparse
import asyncio
import json
import logging
import signal
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Iterator, Callable
import traceback

# Import all pipeline components
from config import ConfigLoader, PipelineConfig, ConfigValidationError
from enhanced_api_handler import EnhancedAPIHandler
from unified_feature_extractor import UnifiedFeatureExtractor, TrialFeatures
from concurrent_trial_processor import ConcurrentTrialProcessor
from incremental_persistence import IncrementalPersistenceManager
from structured_logging import get_logger, initialize_observability, ObservabilityManager
from error_recovery_manager import ErrorRecoveryManager


@dataclass
class PipelineStats:
    """Pipeline execution statistics"""
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    total_trials: int = 0
    processed_trials: int = 0
    successful_trials: int = 0
    failed_trials: int = 0
    skipped_trials: int = 0
    
    # Performance metrics
    total_processing_time: float = 0.0
    average_processing_time: float = 0.0
    trials_per_minute: float = 0.0
    
    # API metrics
    total_api_calls: int = 0
    api_cost_reduction_percent: float = 0.0
    
    # Memory metrics
    peak_memory_mb: float = 0.0
    
    def calculate_derived_metrics(self):
        """Calculate derived metrics"""
        if self.processed_trials > 0:
            self.average_processing_time = self.total_processing_time / self.processed_trials
        
        if self.start_time and self.end_time:
            duration_minutes = (self.end_time - self.start_time).total_seconds() / 60
            if duration_minutes > 0:
                self.trials_per_minute = self.processed_trials / duration_minutes
        
        # Calculate API cost reduction (4 calls reduced to 1 = 75% reduction)
        if self.total_trials > 0:
            original_calls = self.total_trials * 4  # Original implementation
            actual_calls = self.total_api_calls
            if original_calls > 0:
                self.api_cost_reduction_percent = ((original_calls - actual_calls) / original_calls) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'total_trials': self.total_trials,
            'processed_trials': self.processed_trials,
            'successful_trials': self.successful_trials,
            'failed_trials': self.failed_trials,
            'skipped_trials': self.skipped_trials,
            'total_processing_time': self.total_processing_time,
            'average_processing_time': self.average_processing_time,
            'trials_per_minute': self.trials_per_minute,
            'total_api_calls': self.total_api_calls,
            'api_cost_reduction_percent': self.api_cost_reduction_percent,
            'peak_memory_mb': self.peak_memory_mb
        }


class PipelineHealthChecker:
    """Health check system for pipeline components"""
    
    def __init__(self, config: PipelineConfig, logger):
        self.config = config
        self.logger = logger
        self.health_checks: Dict[str, Callable[[], bool]] = {}
    
    def register_health_check(self, name: str, check_func: Callable[[], bool]):
        """Register a health check function"""
        self.health_checks[name] = check_func
    
    def run_health_checks(self) -> Dict[str, Any]:
        """Run all registered health checks"""
        results = {}
        overall_healthy = True
        
        for name, check_func in self.health_checks.items():
            try:
                is_healthy = check_func()
                results[name] = {
                    'status': 'healthy' if is_healthy else 'unhealthy',
                    'timestamp': datetime.now().isoformat()
                }
                if not is_healthy:
                    overall_healthy = False
            except Exception as e:
                results[name] = {
                    'status': 'error',
                    'error': str(e),
                    'timestamp': datetime.now().isoformat()
                }
                overall_healthy = False
                self.logger.error(f"Health check {name} failed: {e}")
        
        results['overall'] = {
            'status': 'healthy' if overall_healthy else 'unhealthy',
            'timestamp': datetime.now().isoformat()
        }
        
        return results


class PipelineOrchestrator:
    """
    Main pipeline orchestrator that coordinates all components
    
    This class serves as the central coordinator for the optimized clinical trial
    feature engineering pipeline, managing component initialization, execution flow,
    health monitoring, and graceful shutdown.
    """
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.stats = PipelineStats()
        self._shutdown_requested = False
        self._components_initialized = False
        
        # Initialize observability first
        self.observability_manager = initialize_observability(config)
        self.logger = get_logger("pipeline_orchestrator")
        
        # Initialize health checker
        self.health_checker = PipelineHealthChecker(config, self.logger)
        
        # Component references (initialized later)
        self.api_handler: Optional[EnhancedAPIHandler] = None
        self.feature_extractor: Optional[UnifiedFeatureExtractor] = None
        self.concurrent_processor: Optional[ConcurrentTrialProcessor] = None
        self.persistence_manager: Optional[IncrementalPersistenceManager] = None
        self.error_recovery_manager: Optional[ErrorRecoveryManager] = None
        
        # Setup signal handlers for graceful shutdown
        self._setup_signal_handlers()
        
        self.logger.info("Pipeline orchestrator initialized", 
                        extra_data={'config_environment': config.environment})
    
    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            self.logger.info(f"Received signal {signum}, initiating graceful shutdown")
            self._shutdown_requested = True
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def initialize_components(self) -> bool:
        """
        Initialize all pipeline components with proper error handling
        
        Returns:
            True if all components initialized successfully, False otherwise
        """
        try:
            self.logger.info("Initializing pipeline components")
            
            # Initialize error recovery manager first
            self.error_recovery_manager = ErrorRecoveryManager({
                'api_circuit_breaker_threshold': 5,
                'api_circuit_breaker_timeout': 60.0,
                'extraction_circuit_breaker_threshold': 10,
                'extraction_circuit_breaker_timeout': 30.0
            })
            self.logger.info("Error recovery manager initialized")
            
            # Initialize API handler
            self.api_handler = EnhancedAPIHandler(self.config)
            self.logger.info("API handler initialized", 
                           extra_data={'model': self.config.api.model})
            
            # Initialize feature extractor
            self.feature_extractor = UnifiedFeatureExtractor(self.api_handler, self.config)
            self.logger.info("Unified feature extractor initialized")
            
            # Initialize concurrent processor
            self.concurrent_processor = ConcurrentTrialProcessor(
                self.config, self.api_handler, self.feature_extractor
            )
            self.logger.info("Concurrent trial processor initialized", 
                           extra_data={'max_workers': self.config.concurrency.max_workers})
            
            # Initialize persistence manager
            self.persistence_manager = IncrementalPersistenceManager(self.config, self.logger)
            self.logger.info("Incremental persistence manager initialized", 
                           extra_data={'output_format': self.config.persistence.output_format})
            
            # Register health checks
            self._register_health_checks()
            
            self._components_initialized = True
            self.logger.info("All pipeline components initialized successfully")
            
            return True
            
        except Exception as e:
            self.logger.error("Failed to initialize pipeline components", 
                            error_data={'error': str(e), 'traceback': traceback.format_exc()})
            return False
    
    def _register_health_checks(self):
        """Register health checks for all components"""
        
        def check_api_handler():
            """Check if API handler is responsive"""
            if not self.api_handler:
                return False
            try:
                # Simple health check - verify client is configured
                return hasattr(self.api_handler.client, 'api_key') and bool(self.api_handler.client.api_key)
            except Exception:
                return False
        
        def check_persistence_manager():
            """Check if persistence manager is ready"""
            if not self.persistence_manager:
                return False
            try:
                # Check if output directory is writable
                return self.config.paths.output_dir.exists() and self.config.paths.output_dir.is_dir()
            except Exception:
                return False
        
        def check_memory_usage():
            """Check if memory usage is within acceptable limits"""
            try:
                if self.persistence_manager:
                    stats = self.persistence_manager.get_memory_stats()
                    return stats.process_memory_mb < 2000  # 2GB limit
                return True
            except Exception:
                return False
        
        def check_input_file():
            """Check if input file exists and is readable"""
            try:
                return self.config.paths.input_file.exists() and self.config.paths.input_file.is_file()
            except Exception:
                return False
        
        # Register all health checks
        self.health_checker.register_health_check("api_handler", check_api_handler)
        self.health_checker.register_health_check("persistence_manager", check_persistence_manager)
        self.health_checker.register_health_check("memory_usage", check_memory_usage)
        self.health_checker.register_health_check("input_file", check_input_file)
    
    def validate_pipeline_readiness(self) -> Dict[str, Any]:
        """
        Validate that the pipeline is ready to run
        
        Returns:
            Dictionary with validation results
        """
        self.logger.info("Validating pipeline readiness")
        
        validation_results = {
            'ready': True,
            'checks': {},
            'timestamp': datetime.now().isoformat()
        }
        
        # Run health checks
        health_results = self.health_checker.run_health_checks()
        validation_results['checks']['health'] = health_results
        
        if health_results['overall']['status'] != 'healthy':
            validation_results['ready'] = False
        
        # Validate configuration
        config_errors = ConfigLoader.validate_config(self.config)
        validation_results['checks']['configuration'] = {
            'status': 'healthy' if not config_errors else 'unhealthy',
            'errors': config_errors
        }
        
        if config_errors:
            validation_results['ready'] = False
        
        # Check component initialization
        validation_results['checks']['components'] = {
            'status': 'healthy' if self._components_initialized else 'unhealthy',
            'initialized': self._components_initialized
        }
        
        if not self._components_initialized:
            validation_results['ready'] = False
        
        # Log validation results
        if validation_results['ready']:
            self.logger.info("Pipeline validation passed - ready to execute")
        else:
            self.logger.error("Pipeline validation failed", 
                            extra_data={'validation_results': validation_results})
        
        return validation_results
    
    def load_trial_data(self) -> List[Dict[str, Any]]:
        """
        Load trial data from input file
        
        Returns:
            List of trial dictionaries
        """
        self.logger.info(f"Loading trial data from {self.config.paths.input_file}")
        
        try:
            with open(self.config.paths.input_file, 'r', encoding='utf-8') as f:
                trials_data = json.load(f)
            
            if not isinstance(trials_data, list):
                raise ValueError("Input file must contain a JSON array of trials")
            
            self.logger.info(f"Loaded {len(trials_data)} trials from input file")
            return trials_data
            
        except Exception as e:
            self.logger.error(f"Failed to load trial data: {str(e)}")
            raise
    
    def execute_pipeline(self, trials_data: Optional[List[Dict[str, Any]]] = None) -> PipelineStats:
        """
        Execute the main pipeline processing
        
        Args:
            trials_data: Optional trial data (will load from file if not provided)
            
        Returns:
            Pipeline execution statistics
        """
        self.logger.info("Starting pipeline execution")
        self.stats.start_time = datetime.now()
        
        try:
            # Load trial data if not provided
            if trials_data is None:
                trials_data = self.load_trial_data()
            
            self.stats.total_trials = len(trials_data)
            
            # Validate pipeline readiness
            validation_results = self.validate_pipeline_readiness()
            if not validation_results['ready']:
                raise RuntimeError("Pipeline validation failed - cannot execute")
            
            # Setup progress tracking
            def progress_callback(percent: float, info: Dict[str, Any]):
                self.logger.info(f"Processing progress: {percent:.1f}% - "
                               f"{info['completed']} completed, {info['failed']} failed")
                
                # Update stats
                self.stats.processed_trials = info['completed'] + info['failed']
                self.stats.successful_trials = info['completed']
                self.stats.failed_trials = info['failed']
            
            # Process trials using concurrent processor
            self.logger.info(f"Processing {len(trials_data)} trials with concurrent processor")
            
            with self.persistence_manager.streaming_context() as persistence:
                results_count = 0
                
                for features in self.concurrent_processor.process_trials_parallel(
                    trials_data, progress_callback
                ):
                    # Check for shutdown request
                    if self._shutdown_requested:
                        self.logger.info("Shutdown requested during processing")
                        break
                    
                    # Write result to persistence
                    try:
                        # Convert TrialFeatures to dictionary for persistence
                        features_dict = self._features_to_dict(features)
                        persistence.write_result(features_dict)
                        results_count += 1
                        
                        # Update API call count (unified extractor uses 1 call per trial)
                        self.stats.total_api_calls += features.api_calls_used
                        
                    except Exception as e:
                        self.logger.error(f"Failed to persist result for trial {features.trial_id}: {str(e)}")
                        self.stats.failed_trials += 1
                
                self.logger.info(f"Persisted {results_count} trial results")
            
            # Finalize statistics
            self.stats.end_time = datetime.now()
            self.stats.calculate_derived_metrics()
            
            # Get final metrics from components
            if self.api_handler:
                api_metrics = self.api_handler.get_metrics_summary()
                self.stats.total_api_calls = api_metrics.get('total_calls', 0)
            
            if self.persistence_manager:
                memory_stats = self.persistence_manager.get_memory_stats()
                self.stats.peak_memory_mb = memory_stats.peak_memory_mb
            
            self.logger.info("Pipeline execution completed successfully", 
                           extra_data=self.stats.to_dict())
            
            return self.stats
            
        except Exception as e:
            self.stats.end_time = datetime.now()
            self.logger.error("Pipeline execution failed", 
                            error_data={'error': str(e), 'traceback': traceback.format_exc()})
            raise
    
    def _features_to_dict(self, features: TrialFeatures) -> Dict[str, Any]:
        """Convert TrialFeatures to dictionary for persistence"""
        # Convert dataclass to dict
        features_dict = {}
        
        for field_name in features.__dataclass_fields__:
            value = getattr(features, field_name)
            
            # Handle special types
            if isinstance(value, datetime):
                features_dict[field_name] = value.isoformat()
            elif isinstance(value, list):
                features_dict[field_name] = value
            elif isinstance(value, dict):
                features_dict[field_name] = value
            else:
                features_dict[field_name] = value
        
        return features_dict
    
    def shutdown(self):
        """Gracefully shutdown the pipeline"""
        self.logger.info("Initiating graceful pipeline shutdown")
        self._shutdown_requested = True
        
        try:
            # Shutdown concurrent processor
            if self.concurrent_processor:
                self.concurrent_processor.shutdown()
                self.logger.info("Concurrent processor shutdown completed")
            
            # Close persistence manager
            if self.persistence_manager:
                self.persistence_manager.close()
                self.logger.info("Persistence manager closed")
            
            # Export final metrics
            self._export_final_metrics()
            
            self.logger.info("Pipeline shutdown completed successfully")
            
        except Exception as e:
            self.logger.error(f"Error during pipeline shutdown: {str(e)}")
    
    def _export_final_metrics(self):
        """Export final metrics and reports"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            # Export pipeline statistics
            stats_file = self.config.paths.output_dir / f'pipeline_stats_{timestamp}.json'
            with open(stats_file, 'w') as f:
                json.dump(self.stats.to_dict(), f, indent=2)
            
            # Export API metrics
            if self.api_handler:
                api_metrics_file = self.config.paths.output_dir / f'api_metrics_{timestamp}.json'
                self.api_handler.export_metrics(str(api_metrics_file))
            
            # Export error recovery report
            if self.error_recovery_manager:
                error_report_file = self.config.paths.output_dir / f'error_report_{timestamp}.json'
                self.error_recovery_manager.export_error_report(str(error_report_file))
            
            # Export processing metrics
            if self.concurrent_processor:
                processing_metrics_file = self.config.paths.output_dir / f'processing_metrics_{timestamp}.json'
                self.concurrent_processor.export_metrics(str(processing_metrics_file))
            
            self.logger.info("Final metrics exported successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to export final metrics: {str(e)}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get current pipeline status"""
        return {
            'initialized': self._components_initialized,
            'shutdown_requested': self._shutdown_requested,
            'stats': self.stats.to_dict(),
            'health': self.health_checker.run_health_checks() if self._components_initialized else {},
            'timestamp': datetime.now().isoformat()
        }


def create_argument_parser() -> argparse.ArgumentParser:
    """Create command-line argument parser"""
    parser = argparse.ArgumentParser(
        description='Clinical Trial Feature Engineering Pipeline',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run with default configuration
  python pipeline_orchestrator.py
  
  # Run with specific configuration file
  python pipeline_orchestrator.py --config config/production.yaml
  
  # Run with custom input file and output directory
  python pipeline_orchestrator.py --input trials.json --output results/
  
  # Run with increased concurrency
  python pipeline_orchestrator.py --max-workers 10 --batch-size 20
  
  # Run with health check only
  python pipeline_orchestrator.py --health-check-only
        """
    )
    
    # Configuration options
    parser.add_argument(
        '--config', '-c',
        type=str,
        help='Path to configuration file (YAML or JSON)'
    )
    
    parser.add_argument(
        '--input', '-i',
        type=str,
        help='Path to input trials JSON file'
    )
    
    parser.add_argument(
        '--output', '-o',
        type=str,
        help='Output directory for results'
    )
    
    # Processing options
    parser.add_argument(
        '--max-workers',
        type=int,
        help='Maximum number of concurrent workers'
    )
    
    parser.add_argument(
        '--batch-size',
        type=int,
        help='Batch size for concurrent processing'
    )
    
    parser.add_argument(
        '--output-format',
        choices=['csv', 'sqlite', 'parquet', 'json'],
        help='Output format for results'
    )
    
    # Operational options
    parser.add_argument(
        '--health-check-only',
        action='store_true',
        help='Run health checks only and exit'
    )
    
    parser.add_argument(
        '--validate-only',
        action='store_true',
        help='Validate configuration and exit'
    )
    
    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        default='INFO',
        help='Logging level'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Perform dry run without actual processing'
    )
    
    return parser


def load_configuration(args: argparse.Namespace) -> PipelineConfig:
    """Load configuration from file and command line arguments"""
    try:
        # Load base configuration
        if args.config:
            config = ConfigLoader.load_from_file(args.config)
        else:
            config = ConfigLoader.load_from_env()
        
        # Apply command line overrides
        if args.input:
            config.paths.input_file = Path(args.input)
        
        if args.output:
            config.paths.output_dir = Path(args.output)
        
        if args.max_workers:
            config.concurrency.max_workers = args.max_workers
        
        if args.batch_size:
            config.concurrency.batch_size = args.batch_size
        
        if args.output_format:
            config.persistence.output_format = args.output_format
        
        if args.log_level:
            config.logging.level = args.log_level
        
        return config
        
    except Exception as e:
        print(f"Error loading configuration: {e}")
        sys.exit(1)


def main():
    """Main entry point for the pipeline orchestrator"""
    # Parse command line arguments
    parser = create_argument_parser()
    args = parser.parse_args()
    
    # Load configuration
    config = load_configuration(args)
    
    # Create pipeline orchestrator
    orchestrator = PipelineOrchestrator(config)
    
    try:
        # Initialize components
        if not orchestrator.initialize_components():
            print("Failed to initialize pipeline components")
            sys.exit(1)
        
        # Handle special modes
        if args.health_check_only:
            health_results = orchestrator.health_checker.run_health_checks()
            print(json.dumps(health_results, indent=2))
            sys.exit(0 if health_results['overall']['status'] == 'healthy' else 1)
        
        if args.validate_only:
            validation_results = orchestrator.validate_pipeline_readiness()
            print(json.dumps(validation_results, indent=2))
            sys.exit(0 if validation_results['ready'] else 1)
        
        if args.dry_run:
            print("Dry run mode - would process trials but not actually executing")
            validation_results = orchestrator.validate_pipeline_readiness()
            print(f"Pipeline ready: {validation_results['ready']}")
            sys.exit(0)
        
        # Execute main pipeline
        stats = orchestrator.execute_pipeline()
        
        # Print summary
        print("\n" + "="*60)
        print("PIPELINE EXECUTION SUMMARY")
        print("="*60)
        print(f"Total trials: {stats.total_trials}")
        print(f"Processed: {stats.processed_trials}")
        print(f"Successful: {stats.successful_trials}")
        print(f"Failed: {stats.failed_trials}")
        print(f"Success rate: {(stats.successful_trials/max(stats.processed_trials,1)*100):.1f}%")
        print(f"Processing time: {stats.total_processing_time:.2f}s")
        print(f"Average per trial: {stats.average_processing_time:.2f}s")
        print(f"Trials per minute: {stats.trials_per_minute:.1f}")
        print(f"API calls: {stats.total_api_calls}")
        print(f"API cost reduction: {stats.api_cost_reduction_percent:.1f}%")
        print(f"Peak memory: {stats.peak_memory_mb:.1f}MB")
        print("="*60)
        
    except KeyboardInterrupt:
        print("\nReceived interrupt signal, shutting down...")
        orchestrator.shutdown()
        sys.exit(0)
    except Exception as e:
        print(f"Pipeline execution failed: {e}")
        orchestrator.shutdown()
        sys.exit(1)
    finally:
        orchestrator.shutdown()


if __name__ == "__main__":
    main()