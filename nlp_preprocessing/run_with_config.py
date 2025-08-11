#!/usr/bin/env python3
"""
Run Optimized Pipeline with Configuration File

This script runs the optimized pipeline using a YAML configuration file.
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime

from config import ConfigLoader
from pipeline_orchestrator import PipelineOrchestrator


def main():
    """Main execution function"""
    print("🧬 Clinical Trial Pipeline - Optimized Version (Config File)")
    print("=" * 60)
    
    # Load configuration
    config_file = "config_optimized.yaml"
    
    if not Path(config_file).exists():
        print(f"❌ Configuration file '{config_file}' not found!")
        return 1
    
    print(f"⚙️  Loading configuration from: {config_file}")
    try:
        # Load config with environment variable overrides
        config = ConfigLoader.load_with_overrides(config_file, env_overrides=True)
        print("✅ Configuration loaded successfully")
    except Exception as e:
        print(f"❌ Error loading configuration: {e}")
        return 1
    
    # Check if input file exists
    if not config.paths.input_file.exists():
        print(f"❌ Input file '{config.paths.input_file}' not found!")
        return 1
    
    # Load dataset
    print(f"📂 Loading dataset from: {config.paths.input_file}")
    try:
        with open(config.paths.input_file, 'r') as f:
            trials_data = json.load(f)
        
        # Full dataset processing
        # trials_data = trials_data[:3]  # Uncomment this line for testing with 3 trials
        
        print(f"✅ Loaded {len(trials_data)} trials")
    except Exception as e:
        print(f"❌ Error loading dataset: {e}")
        return 1
    
    # Initialize pipeline
    print("🔧 Initializing optimized pipeline...")
    orchestrator = PipelineOrchestrator(config)
    
    if not orchestrator.initialize_components():
        print("❌ Failed to initialize pipeline components")
        return 1
    
    print("✅ Pipeline initialized successfully")
    
    # Show configuration summary
    print(f"\n📋 Configuration Summary:")
    print(f"   • Model: {config.api.model}")
    print(f"   • Max Workers: {config.concurrency.max_workers}")
    print(f"   • Batch Size: {config.concurrency.batch_size}")
    print(f"   • Rate Limit: {config.concurrency.rate_limit_rpm} req/min")
    print(f"   • Output Format: {config.persistence.output_format}")
    print(f"   • Output Directory: {config.paths.output_dir}")
    print(f"   • Checkpoint Frequency: {config.persistence.checkpoint_frequency}")
    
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
        stats = orchestrator.execute_pipeline(trials_data)  # Pass the limited trials data
        end_time = time.time()
        
        # Print results
        print("\n" + "="*60)
        print("🚀 PIPELINE EXECUTION COMPLETED")
        print("="*60)
        
        print(f"📊 Results:")
        print(f"   • Total Trials: {stats.total_trials}")
        print(f"   • Successful: {stats.successful_trials}")
        print(f"   • Failed: {stats.failed_trials}")
        success_rate = (stats.successful_trials / stats.total_trials * 100) if stats.total_trials > 0 else 0
        print(f"   • Success Rate: {success_rate:.1f}%")
        
        print(f"\n💰 API Optimization:")
        print(f"   • Total API Calls: {stats.total_api_calls}")
        print(f"   • Cost Reduction: {stats.api_cost_reduction_percent:.1f}%")
        
        print(f"\n⚡ Performance:")
        print(f"   • Processing Time: {end_time - start_time:.1f} seconds")
        print(f"   • Trials per Second: {stats.total_trials / (end_time - start_time):.2f}")
        
        print(f"\n📁 Output:")
        print(f"   • Results: {config.paths.output_dir}")
        print(f"   • Logs: {config.paths.log_dir}")
        
        print("="*60)
        print("✅ Pipeline completed successfully!")
        
        return 0
        
    except KeyboardInterrupt:
        print(f"\n⚠️  Pipeline interrupted by user")
        return 1
    except Exception as e:
        print(f"\n❌ Pipeline execution failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())