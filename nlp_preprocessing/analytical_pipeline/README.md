# Clinical Trial NLP Preprocessing Pipeline

A production-ready, AI-powered feature extraction pipeline for clinical trial data, specifically optimized for ALS (Amyotrophic Lateral Sclerosis) research. This pipeline transforms unstructured clinical trial descriptions into structured, analyzable features with 75% API cost reduction and robust error handling.

## 🎯 Key Features

- **75% API Cost Reduction**: Unified extraction approach reduces from 4 API calls to 1 per trial
- **Concurrent Processing**: Parallel execution with configurable workers (default: 5)
- **Robust Error Handling**: Comprehensive error recovery and circuit breaker patterns
- **Data Quality Management**: Handles NaN, float, and missing data gracefully
- **Production-Ready**: Full logging, monitoring, checkpointing, and health checks
- **50+ Features Extracted**: Comprehensive coverage across study design, treatment, population, and endpoints

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    Pipeline Orchestrator                        │
│                  (Central Coordination)                         │
└─────────────────────┬───────────────────────────────────────────┘
                      │
    ┌─────────────────┼─────────────────┐
    │                 │                 │
    ▼                 ▼                 ▼
┌─────────┐    ┌─────────────┐    ┌─────────────┐
│   API   │    │ Concurrent  │    │ Persistence │
│ Handler │    │ Processor   │    │  Manager    │
└─────────┘    └─────────────┘    └─────────────┘
    │                 │                 │
    ▼                 ▼                 ▼
┌─────────┐    ┌─────────────┐    ┌─────────────┐
│ Feature │    │   Error     │    │  Logging &  │
│Extractor│    │ Recovery    │    │ Monitoring  │
└─────────┘    └─────────────┘    └─────────────┘
```

## 📦 Core Components

### 1. **Pipeline Orchestrator** (`pipeline_orchestrator.py`)
Central coordinator managing the entire pipeline execution flow.

**Key Features:**
- Component initialization and health checks
- Progress tracking and statistics
- Graceful shutdown handling
- Memory and performance monitoring

### 2. **Unified Feature Extractor** (`unified_feature_extractor.py`)
AI-powered feature extraction engine that consolidates multiple API calls.

**Innovation:** Reduces 4 separate API calls to 1 unified call per trial
**Features:**
- Comprehensive prompt engineering for all feature categories
- Robust data type handling (NaN/float/null values)
- Text-based feature extraction (regex, counting, analysis)
- Computed features (complexity scores, enrollment difficulty)

### 3. **Concurrent Trial Processor** (`concurrent_trial_processor.py`)
High-performance parallel processing engine.

**Features:**
- Configurable worker pools (default: 5 workers)
- Batch processing with rate limiting
- Error isolation per trial
- Progress tracking and metrics collection

### 4. **Enhanced API Handler** (`enhanced_api_handler.py`)
Intelligent API interaction manager with cost optimization.

**Features:**
- Exponential backoff retry logic
- Rate limiting and quota management
- Circuit breaker patterns
- Cost optimization and usage tracking

### 5. **Configuration System** (`config.py`)
Type-safe configuration management with validation.

**Features:**
- Dataclass-based configuration with type hints
- YAML and JSON configuration file support
- Environment variable loading
- Configuration validation with clear error messages

## 🚀 Quick Start

### Prerequisites

```bash
# Install dependencies
pip install -r requirements.txt

# Set your OpenAI API key
export OPENAI_API_KEY="your-api-key-here"
```

### Basic Usage

#### Option 1: Simple Execution
```bash
python run_optimized_pipeline.py
```

#### Option 2: Configuration-Based Execution
```bash
# Create configuration file first
python config.py create-example

# Run with configuration
python run_with_config.py
```

#### Option 3: Command Line Interface
```bash
# Run with custom parameters
python pipeline_orchestrator.py \
  --input trials.json \
  --output results/ \
  --max-workers 10 \
  --batch-size 20

# Health check only
python pipeline_orchestrator.py --health-check-only

# Validate configuration
python pipeline_orchestrator.py --validate-only
```

## 📊 Input Data Format

### Expected JSON Structure
```json
[
  {
    "Trial_ID": "NCT12345678",
    "Trial_Title": "Phase 2 Study of Drug X in ALS",
    "Trial_Objective": "To evaluate safety and efficacy...",
    "Treatment_Plan": "Randomized, double-blind study...",
    "Primary_Endpoint_Details": "Change in ALSFRS-R score...",
    "Secondary_Other_Endpoint_Details": "Survival analysis...",
    "Inclusion_Criteria": "Age 18-75, ALS diagnosis...",
    "Exclusion_Criteria": "Pregnancy, severe cardiac disease..."
  }
]
```

### Data Quality Requirements
- **Trial_ID**: Must be present and unique
- **Trial_Title**: Should be string (not NaN/float)
- **Text Fields**: Should be strings, but pipeline handles NaN/float gracefully
- **Optional Fields**: Missing fields are handled with default values

## 🔧 Features Extracted (50+ Features)

### Study Design Features (10)
- `phase`: Trial phase (1, 2, 3, pilot, etc.)
- `study_design`: Design type (parallel, crossover, single_arm)
- `num_arms`: Number of treatment arms
- `control_type`: Control group type (placebo, sham, active)
- `blinding`: Blinding method (double_blind, single_blind, open_label)
- `randomization`: Randomization status
- `is_multicenter`: Multi-center trial flag
- `has_extension_phase`: Extension phase availability
- `is_dose_escalation`: Dose escalation design
- `study_duration_weeks`: Study duration in weeks

### Treatment Features (10)
- `intervention_category`: Primary intervention type
- `specific_interventions`: List of specific treatments
- `is_drug_trial`: Drug trial flag
- `is_device_trial`: Device trial flag
- `is_cell_therapy`: Cell therapy flag
- `route_of_administration`: Drug delivery method
- `requires_surgery`: Surgical requirement flag
- `home_use_capable`: Home use capability
- `is_repurposed_drug`: Repurposed drug flag
- `combination_therapy`: Combination therapy flag

### Population Features (12)
- `disease_stage_requirement`: Required disease stage
- `symptom_duration_max_months`: Maximum symptom duration
- `min_age`: Minimum participant age
- `max_age`: Maximum participant age
- `min_alsfrs_r_score`: Minimum ALSFRS-R score requirement
- `min_fvc_percent`: Minimum FVC percentage
- `requires_genetic_testing`: Genetic testing requirement
- `bulbar_onset_allowed`: Bulbar onset eligibility
- `requires_riluzole_stable`: Stable riluzole requirement
- `requires_caregiver`: Caregiver requirement
- `allows_ventilation`: Ventilation allowance
- `pregnancy_excluded`: Pregnancy exclusion

### Endpoint Features (12)
- `primary_endpoint_category`: Primary endpoint type
- `measures_alsfrs_r`: ALSFRS-R measurement flag
- `alsfrs_r_as_primary`: ALSFRS-R as primary endpoint
- `measures_survival`: Survival measurement flag
- `measures_respiratory`: Respiratory measurement flag
- `measures_muscle_strength`: Muscle strength measurement
- `measures_quality_of_life`: QoL measurement flag
- `has_biomarker_endpoints`: Biomarker endpoint flag
- `has_pk_pd_endpoints`: PK/PD endpoint flag
- `uses_patient_reported_outcomes`: PRO usage flag
- `num_primary_endpoints`: Number of primary endpoints
- `num_secondary_endpoints`: Number of secondary endpoints

### Text-Based Features (6)
- `title_length_words`: Title word count
- `title_has_phase`: Phase mention in title
- `title_has_acronym`: Acronym presence in title
- `num_inclusion_criteria`: Count of inclusion criteria
- `num_exclusion_criteria`: Count of exclusion criteria
- `num_treatment_arms`: Extracted treatment arms count

### Computed Features (2)
- `complexity_score`: Overall trial complexity score
- `enrollment_difficulty`: Enrollment difficulty score

## ⚙️ Configuration

### Configuration File Example (`config_optimized.yaml`)
```yaml
# API Configuration
api:
  api_key: "${OPENAI_API_KEY}"
  model: "gpt-4o-mini"
  temperature: 0.1
  max_retries: 3

# Concurrency Settings
concurrency:
  max_workers: 5
  batch_size: 10
  rate_limit_rpm: 500

# Output Settings
persistence:
  output_format: "csv"
  checkpoint_frequency: 25
  incremental_save: true

# File Paths
paths:
  input_file: "api_calls/trials_output.json"
  output_dir: "optimized_output"

# Logging
logging:
  level: "INFO"
  enable_structured_logging: true
  log_to_file: true
```

### Environment Variables
```bash
# Required
export OPENAI_API_KEY="your-api-key"

# Optional overrides
export MAX_WORKERS=10
export BATCH_SIZE=20
export LOG_LEVEL=DEBUG
export OUTPUT_FORMAT=parquet
```

## 📈 Output Format

### CSV Output Structure
```csv
trial_id,trial_title,phase,study_design,num_arms,intervention_category,...
NCT12345,Phase 2 Study...,2,parallel,2,drug,...
```

### Output Files Generated
- `results.csv` - Main feature extraction results
- `pipeline_stats_TIMESTAMP.json` - Pipeline execution statistics
- `api_metrics_TIMESTAMP.json` - API usage metrics
- `error_report_TIMESTAMP.json` - Error analysis report
- `logs/` - Detailed execution logs

## 🛡️ Error Handling & Data Quality

### Robust Data Quality Handling
The pipeline automatically handles common data quality issues:
- NaN values in text fields
- Float values where strings expected
- None/null values
- Empty strings
- Mixed data types

### Error Recovery Strategies
1. **Retry Logic**: Exponential backoff for transient failures
2. **Fallback Responses**: Partial feature extraction when API fails
3. **Circuit Breakers**: Prevent cascade failures
4. **Graceful Degradation**: Continue processing despite individual failures

## 📊 Performance Monitoring

### Real-Time Metrics
- **Processing Rate**: Trials per minute
- **Success Rate**: Percentage of successful extractions
- **API Efficiency**: Cost reduction percentage
- **Memory Usage**: Peak memory consumption
- **Error Rates**: Categorized by error type

### Example Output
```
🚀 PIPELINE EXECUTION SUMMARY
====================================
Total trials: 1000
Processed: 995
Successful: 987
Failed: 8
Success rate: 99.2%
Processing time: 245.3s
Average per trial: 0.25s
Trials per minute: 243.7
API calls: 995
API cost reduction: 75.1%
Peak memory: 156.3MB
====================================
```

## 🐛 Troubleshooting

### Common Issues

#### 1. API Rate Limits
```yaml
# Reduce rate in config
concurrency:
  rate_limit_rpm: 100
  max_workers: 2
```

#### 2. Memory Issues
```yaml
# Reduce batch size
concurrency:
  batch_size: 5
```

#### 3. Data Quality Issues
```bash
# Check data quality first
python -c "
from data_quality_analyzer import DataQualityAnalyzer
analyzer = DataQualityAnalyzer()
analysis = analyzer.analyze_trial_data('your_data.json')
print(analysis)
"
```

#### 4. Configuration Errors
```bash
# Validate configuration
python pipeline_orchestrator.py --validate-only
```

### Log Analysis
```bash
# Check recent errors
grep "ERROR" optimized_output/logs/pipeline_orchestrator.log | tail -20

# Monitor progress
grep "Processing progress" optimized_output/logs/pipeline_orchestrator.log
```

## 🔄 Development Workflow

### 1. Setup Development Environment
```bash
git clone <repository>
cd nlp_preprocessing
pip install -r requirements.txt
export OPENAI_API_KEY="your-key"
```

### 2. Test with Small Dataset
```bash
# Test with 3 trials
python -c "
import json
with open('api_calls/trials_output.json', 'r') as f:
    data = json.load(f)
with open('test_trials.json', 'w') as f:
    json.dump(data[:3], f)
"

# Run test
python run_optimized_pipeline.py --input test_trials.json --output test_output/
```

### 3. Health Checks
```bash
# Verify system health
python pipeline_orchestrator.py --health-check-only
```

### 4. Production Run
```bash
# Full dataset processing
python run_with_config.py
```

## 📚 File Structure

```
nlp_preprocessing/
├── README.md                          # This file
├── requirements.txt                   # Python dependencies
├── config.py                         # Configuration management
├── pipeline_orchestrator.py          # Main coordinator
├── unified_feature_extractor.py      # AI feature extraction
├── concurrent_trial_processor.py     # Parallel processing
├── enhanced_api_handler.py           # API management
├── error_recovery_manager.py         # Error handling
├── incremental_persistence.py        # Data persistence
├── structured_logging.py             # Logging system
├── run_optimized_pipeline.py         # Simple execution script
├── run_with_config.py                # Config-based execution
├── PIPELINE_DOCUMENTATION.md         # Detailed technical docs
└── config_optimized.yaml            # Example configuration
```

## 🤝 Contributing

### Code Style
- Follow PEP 8 guidelines
- Use type hints
- Add comprehensive docstrings
- Include unit tests for new features

### Development Setup
```bash
# Install development dependencies
pip install pytest black flake8 mypy

# Run tests
python -m pytest tests/

# Format code
black .

# Type checking
mypy .
```

## 📄 License

This project is licensed under the MIT License.

## 🆘 Support

For issues or questions:

1. **Check Documentation**: Review this README and `PIPELINE_DOCUMENTATION.md`
2. **Run Health Checks**: `python pipeline_orchestrator.py --health-check-only`
3. **Check Logs**: Review logs in `optimized_output/logs/`
4. **Validate Configuration**: `python pipeline_orchestrator.py --validate-only`
5. **Test with Small Dataset**: Start with 3-5 trials to isolate issues

### Common Solutions

| Issue | Solution |
|-------|----------|
| API key not found | Set `OPENAI_API_KEY` environment variable |
| Rate limit errors | Reduce `rate_limit_rpm` in configuration |
| Memory issues | Reduce `batch_size` and `max_workers` |
| Data quality errors | Check input data format and handle NaN values |
| Permission errors | Ensure output directory is writable |

---

**Built with ❤️ for advancing ALS research through better data extraction and analysis.**