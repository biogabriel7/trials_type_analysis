#!/usr/bin/env python3
"""
Run Optimized Clinical Trial Pipeline

This script runs the optimized pipeline with the unified feature extractor
on your clinical trials dataset.
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime

# Import the optimized components
from config import ConfigLoader, PipelineConfig, APIConfig, ConcurrencyConfig, PersistenceConfig, PathConfig, LoggingConfig, FeatureConfig
from pipeline_orchestrator import PipelineOrchestrator


def create_optimized_config(input_file: str, output_dir: str, api_key: str = None) -> PipelineConfig:
    """Create optimized configuration for the pipeline"""
    
    # Get API key from environment or parameter
    if not api_key:
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("Please set OPENAI_API_KEY environment variable or pass api_key parameter")
    
    # Create output directory
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    
    return PipelineConfig(
        api=APIConfig(
            api_key=api_key,
            model="gpt-4o-mini",  # Cost-effective model
            temperature=0.1,      # Low temperature for consistent extraction
            max_retries=3,
            timeout_seconds=30
        ),
        concurrency=ConcurrencyConfig(
            max_workers=5,        # Moderate concurrency
            batch_size=10,        # Process in batches
            rate_limit_rpm=500,   # Respect rate limits
            rate_limit_tpm=10000,
            enable_rate_limiting=True,
            backoff_factor=2.0,
            max_backoff_seconds=60
        ),
        persistence=PersistenceConfig(
            output_format="csv",      # Easy to analyze
            incremental_save=True,    # Save progress incrementally
            checkpoint_frequency=25,  # Checkpoint every 25 trials
            backup_enabled=True,
            compression=None
        ),
        paths=PathConfig(
            input_file=Path(input_file),
            output_dir=output_path,
            log_dir=output_path / "logs",
            checkpoint_dir=output_path / "checkpoints"
        ),
        logging=LoggingConfig(
            level="INFO",
            enable_structured_logging=True,
            log_to_file=True,
            log_to_console=True,
            max_log_file_size_mb=100,
            log_retention_days=30
        ),
        features=FeatureConfig(
            enable_computed_features=True,
            enable_text_features=True,
            complexity_scoring_enabled=True,
            enrollment_difficulty_scoring_enabled=True,
            feature_validation_enabled=True
        ),
        environment="production",
        version="1.0.0"
    )


def print_performance_summary(stats):
    """Print a nice summary of performance improvements"""
    print("\n" + "="*60)
    print("🚀 OPTIMIZED PIPELINE PERFORMANCE SUMMARY")
    print("="*60)
    
    print(f"📊 Processing Results:")
    print(f"   • Total Trials: {stats.total_trials}")
    print(f"   • Successfully Processed: {stats.successful_trials}")
    print(f"   • Failed: {stats.failed_trials}")
    print(f"   • Success Rate: {stats.success_rate_percent:.1f}%")
    
    print(f"\n💰 API Cost Optimization:")
    print(f"   • Total API Calls: {stats.total_api_calls}")
    print(f"   • Original System Would Use: {stats.total_trials * 4} calls")
    print(f"   • Cost Reduction: {stats.api_cost_reduction_percent:.1f}%")
    print(f"   • Calls per Trial: {stats.total_api_calls / stats.total_trials:.1f}")
    
    print(f"\n⚡ Performance Metrics:")
    print(f"   • Processing Time: {stats.total_processing_time_seconds:.1f} seconds")
    print(f"   • Trials per Second: {stats.trials_per_second:.2f}")
    print(f"   • Average Time per Trial: {stats.average_time_per_trial_seconds:.2f}s")
    
    if hasattr(stats, 'peak_memory_mb'):
        print(f"\n💾 Memory Usage:")
        print(f"   • Peak Memory: {stats.peak_memory_mb:.1f} MB")
    
    print(f"\n📁 Output Files:")
    print(f"   • Results saved to: {stats.output_directory}")
    print(f"   • Logs saved to: {stats.log_directory}")
    
    print("="*60)


def main():
    """Main execution function"""
    print("🧬 Clinical Trial Pipeline - Optimized Version")
    print("=" * 50)
    
    # Configuration
    input_file = "api_calls/trials_output.json"
    output_dir = "optimized_output"
    
    # Check if input file exists
    if not Path(input_file).exists():
        print(f"❌ Error: Input file '{input_file}' not found!")
        print("Please make sure the file exists and try again.")
        return 1
    
    # Load and check dataset
    print(f"📂 Loading dataset from: {input_file}")
    try:
        with open(input_file, 'r') as f:
            trials_data = json.load(f)
        print(f"✅ Loaded {len(trials_data)} trials")
    except Exception as e:
        print(f"❌ Error loading dataset: {e}")
        return 1
    
    # Create configuration
    print("⚙️  Creating optimized configuration...")
    try:
        config = create_optimized_config(input_file, output_dir)
        print("✅ Configuration created successfully")
    except Exception as e:
        print(f"❌ Error creating configuration: {e}")
        print("Make sure OPENAI_API_KEY environment variable is set")
        return 1
    
    # Initialize pipeline
    print("🔧 Initializing optimized pipeline...")
    orchestrator = PipelineOrchestrator(config)
    
    if not orchestrator.initialize_components():
        print("❌ Failed to initialize pipeline components")
        return 1
    
    print("✅ Pipeline initialized successfully")
    
    # Show optimization benefits
    print(f"\n💡 Optimization Benefits:")
    print(f"   • Unified API calls: 1 call per trial (vs 4 in original)")
    print(f"   • Expected API cost reduction: 75%")
    print(f"   • Concurrent processing with {config.concurrency.max_workers} workers")
    print(f"   • Incremental saving every {config.persistence.checkpoint_frequency} trials")
    print(f"   • Rate limiting: {config.concurrency.rate_limit_rpm} requests/minute")
    
    # Ask for confirmation
    response = input(f"\n🚀 Ready to process {len(trials_data)} trials. Continue? (y/N): ")
    if response.lower() not in ['y', 'yes']:
        print("Operation cancelled.")
        return 0
    
    # Execute pipeline
    print(f"\n🏃 Starting optimized pipeline execution...")
    print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    start_time = time.time()
    try:
        stats = orchestrator.execute_pipeline(trials_data)
        end_time = time.time()
        
        # Update stats with timing
        stats.total_processing_time_seconds = end_time - start_time
        stats.trials_per_second = stats.total_trials / stats.total_processing_time_seconds
        stats.average_time_per_trial_seconds = stats.total_processing_time_seconds / stats.total_trials
        stats.output_directory = str(config.paths.output_dir)
        stats.log_directory = str(config.paths.log_dir)
        
        # Print results
        print_performance_summary(stats)
        
        print(f"\n✅ Pipeline completed successfully!")
        print(f"⏰ Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        return 0
        
    except KeyboardInterrupt:
        print(f"\n⚠️  Pipeline interrupted by user")
        print("Partial results may be saved in checkpoint files")
        return 1
    except Exception as e:
        print(f"\n❌ Pipeline execution failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())