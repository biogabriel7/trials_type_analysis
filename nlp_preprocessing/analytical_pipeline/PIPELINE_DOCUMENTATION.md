# Clinical Trial Feature Extraction Pipeline

## 🧬 Overview

This is an advanced, production-ready pipeline for extracting comprehensive features from clinical trial data, specifically optimized for **ALS (Amyotrophic Lateral Sclerosis)** research. The pipeline leverages AI-powered natural language processing to transform unstructured clinical trial descriptions into structured, analyzable data.

## 🎯 Key Value Propositions

- **75% API Cost Reduction**: Unified extraction approach reduces from 4 API calls to 1 per trial
- **Robust Data Quality Handling**: Automatically handles NaN, float, and missing data issues
- **Concurrent Processing**: Processes multiple trials in parallel for optimal performance
- **Comprehensive Feature Coverage**: Extracts 50+ features across study design, treatment, population, and endpoints
- **Production-Ready**: Full error recovery, logging, checkpointing, and monitoring

## 🏗️ Architecture

### Core Components

```mermaid
graph TD
    A[Input JSON Data] --> B[PipelineOrchestrator]
    B --> C[DataQualityAnalyzer]
    B --> D[ConcurrentTrialProcessor]
    D --> E[UnifiedFeatureExtractor]
    E --> F[EnhancedAPIHandler]
    E --> G[ErrorRecoveryManager]
    D --> H[IncrementalPersistenceManager]
    H --> I[Output CSV/JSON]
    B --> J[StructuredLogging]
```

### 1. **PipelineOrchestrator** (`pipeline_orchestrator.py`)
- **Role**: Central coordinator managing the entire pipeline
- **Features**: 
  - Component initialization and health checks
  - Progress tracking and statistics
  - Graceful shutdown handling
  - Memory and performance monitoring

### 2. **UnifiedFeatureExtractor** (`unified_feature_extractor.py`)
- **Role**: AI-powered feature extraction engine
- **Innovation**: Consolidates 4 separate API calls into 1 unified call
- **Features**:
  - Comprehensive prompt engineering for all feature categories
  - Robust data type handling (handles NaN/float/null values)
  - Text-based feature extraction (regex, counting, analysis)
  - Computed features (complexity scores, enrollment difficulty)
  - Fallback mechanisms for partial responses

### 3. **ConcurrentTrialProcessor** (`concurrent_trial_processor.py`)
- **Role**: High-performance parallel processing engine
- **Features**:
  - Configurable worker pools (default: 5 workers)
  - Batch processing with rate limiting
  - Error isolation per trial
  - Progress tracking and metrics collection

### 4. **EnhancedAPIHandler** (`enhanced_api_handler.py`)
- **Role**: Intelligent API interaction manager
- **Features**:
  - Exponential backoff retry logic
  - Rate limiting and quota management
  - Circuit breaker patterns
  - Cost optimization and usage tracking

### 5. **ErrorRecoveryManager** (`error_recovery_manager.py`)
- **Role**: Comprehensive error handling and recovery
- **Features**:
  - Multiple recovery strategies (retry, fallback, graceful degradation)
  - Circuit breaker implementation
  - Error classification and routing
  - Recovery decision trees

### 6. **DataQualityAnalyzer** (`data_quality_analyzer.py`)
- **Role**: Pre-processing data quality assessment
- **Features**:
  - Identifies problematic data types (NaN, float in text fields)
  - Risk assessment and recommendations
  - Detailed quality reports
  - Proactive issue detection

## 🔧 Features Extracted

### Study Design Features (10 features)
```yaml
- phase: Trial phase (1, 2, 3, pilot, etc.)
- study_design: Design type (parallel, crossover, single_arm)
- num_arms: Number of treatment arms
- control_type: Control group type (placebo, sham, active)
- blinding: Blinding method (double_blind, single_blind, open_label)
- randomization: Randomization status
- is_multicenter: Multi-center trial flag
- has_extension_phase: Extension phase availability
- is_dose_escalation: Dose escalation design
- study_duration_weeks: Study duration in weeks
```

### Treatment Features (10 features)
```yaml
- intervention_category: Primary intervention type
- specific_interventions: List of specific treatments
- is_drug_trial: Drug trial flag
- is_device_trial: Device trial flag
- is_cell_therapy: Cell therapy flag
- route_of_administration: Drug delivery method
- requires_surgery: Surgical requirement flag
- home_use_capable: Home use capability
- is_repurposed_drug: Repurposed drug flag
- combination_therapy: Combination therapy flag
```

### Population Features (12 features)
```yaml
- disease_stage_requirement: Required disease stage
- symptom_duration_max_months: Maximum symptom duration
- min_age: Minimum participant age
- max_age: Maximum participant age
- min_alsfrs_r_score: Minimum ALSFRS-R score requirement
- min_fvc_percent: Minimum FVC percentage
- requires_genetic_testing: Genetic testing requirement
- bulbar_onset_allowed: Bulbar onset eligibility
- requires_riluzole_stable: Stable riluzole requirement
- requires_caregiver: Caregiver requirement
- allows_ventilation: Ventilation allowance
- pregnancy_excluded: Pregnancy exclusion
```

### Endpoint Features (12 features)
```yaml
- primary_endpoint_category: Primary endpoint type
- measures_alsfrs_r: ALSFRS-R measurement flag
- alsfrs_r_as_primary: ALSFRS-R as primary endpoint
- measures_survival: Survival measurement flag
- measures_respiratory: Respiratory measurement flag
- measures_muscle_strength: Muscle strength measurement
- measures_quality_of_life: QoL measurement flag
- has_biomarker_endpoints: Biomarker endpoint flag
- has_pk_pd_endpoints: PK/PD endpoint flag
- uses_patient_reported_outcomes: PRO usage flag
- num_primary_endpoints: Number of primary endpoints
- num_secondary_endpoints: Number of secondary endpoints
```

### Text-Based Features (6 features)
```yaml
- title_length_words: Title word count
- title_has_phase: Phase mention in title
- title_has_acronym: Acronym presence in title
- num_inclusion_criteria: Count of inclusion criteria
- num_exclusion_criteria: Count of exclusion criteria
- num_treatment_arms: Extracted treatment arms count
```

### Computed Features (2 features)
```yaml
- complexity_score: Overall trial complexity score
- enrollment_difficulty: Enrollment difficulty score
```

## 🚀 Quick Start

### Prerequisites
```bash
pip install -r requirements.txt
```

### Required Environment Variables
```bash
export OPENAI_API_KEY="your-api-key-here"
```

### Basic Usage

#### 1. Analyze Data Quality (Recommended First Step)
```bash
python data_quality_analyzer.py input_trials.json
```
**Output**: Comprehensive data quality report identifying potential issues

#### 2. Run the Pipeline
```bash
python run_with_config.py
```

#### 3. Monitor Progress
The pipeline provides real-time progress updates:
```
🏃 Starting optimized pipeline execution...
⏰ Started at: 2025-07-21 12:00:00
INFO: Processing progress: 15.2% - 150 completed, 10 failed
```

## ⚙️ Configuration

### Configuration File (`config_optimized.yaml`)
```yaml
# API Configuration
api:
  model: "gpt-4o-mini"
  temperature: 0.1
  max_tokens: 1500

# Concurrency Settings
concurrency:
  max_workers: 5
  batch_size: 10
  rate_limit_rpm: 500

# Feature Extraction
features:
  enable_text_features: true
  enable_computed_features: true
  complexity_scoring_enabled: true
  enrollment_difficulty_scoring_enabled: true

# Persistence
persistence:
  output_format: "csv"
  checkpoint_frequency: 25
  streaming_enabled: true

# Paths
paths:
  input_file: "api_calls/trials_output.json"
  output_dir: "optimized_output"
  log_dir: "optimized_output/logs"
```

### Environment Variable Overrides
```bash
# Override any config value
export PIPELINE_CONCURRENCY_MAX_WORKERS=10
export PIPELINE_API_MODEL="gpt-4"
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

## 📈 Output Format

### CSV Output Structure
```csv
trial_id,trial_title,phase,study_design,num_arms,...,processing_timestamp,extraction_errors
NCT12345,Phase 2 Study...,2,parallel,2,...,2025-07-21T12:00:00,[],
```

### Key Output Fields
- **Processing Metadata**: `processing_timestamp`, `processing_duration`, `api_calls_used`
- **Quality Indicators**: `extraction_errors`, `confidence_scores`, `partial_response`
- **All Feature Categories**: Design, treatment, population, endpoints, text, computed

## 🛡️ Error Handling & Data Quality

### Robust Data Quality Handling
The pipeline automatically handles common data quality issues:

```python
# Handles these problematic cases gracefully:
- NaN values in text fields
- Float values where strings expected  
- None/null values
- Empty strings
- Mixed data types
```

### Error Recovery Strategies
1. **Retry Logic**: Exponential backoff for transient failures
2. **Fallback Responses**: Partial feature extraction when API fails
3. **Circuit Breakers**: Prevent cascade failures
4. **Graceful Degradation**: Continue processing despite individual failures

### Data Quality Warnings
```
Data quality: Field 'Treatment_Plan' is NaN
Data quality: Field 'Inclusion_Criteria' is float (3.14) instead of string
```

## 📊 Performance & Monitoring

### Real-Time Metrics
- **Processing Rate**: Trials per minute
- **Success Rate**: Percentage of successful extractions
- **API Efficiency**: Cost reduction percentage
- **Memory Usage**: Peak memory consumption
- **Error Rates**: Categorized by error type

### Logging
- **Structured JSON Logging**: Machine-readable logs
- **Multiple Log Levels**: DEBUG, INFO, WARNING, ERROR
- **Context Tracking**: Trial ID, batch ID, worker ID
- **Performance Metrics**: Processing times, API usage

### Checkpointing
- **Automatic Checkpoints**: Every 25 trials (configurable)
- **Resume Capability**: Restart from last checkpoint
- **Progress Persistence**: State saved to disk

## 🔧 Advanced Features

### 1. Cost Optimization
- **Unified API Calls**: 75% reduction in API costs
- **Intelligent Batching**: Optimal batch sizes for throughput
- **Rate Limiting**: Respect API quotas
- **Token Optimization**: Efficient prompt engineering

### 2. Concurrent Processing
- **Parallel Execution**: Multiple workers processing simultaneously
- **Load Balancing**: Automatic work distribution
- **Resource Management**: Memory and CPU optimization
- **Fault Isolation**: Individual trial failures don't affect others

### 3. Quality Assurance
- **Feature Validation**: Automatic validation of extracted features
- **Confidence Scoring**: AI confidence in extractions
- **Partial Response Handling**: Graceful handling of incomplete data
- **Data Quality Metrics**: Comprehensive quality assessment

## 🐛 Troubleshooting

### Common Issues

#### 1. API Rate Limits
```yaml
# Reduce rate in config
concurrency:
  rate_limit_rpm: 100  # Lower value
  max_workers: 2       # Fewer workers
```

#### 2. Memory Issues
```yaml
# Reduce batch size
concurrency:
  batch_size: 5        # Smaller batches
```

#### 3. Data Quality Issues
```bash
# Run data quality analysis first
python data_quality_analyzer.py your_data.json
```

#### 4. High Error Rates
- Check API key validity
- Verify input data format
- Review error logs for patterns
- Consider reducing concurrency

### Log Analysis
```bash
# Check recent errors
grep "ERROR" optimized_output/logs/pipeline_orchestrator.log | tail -20

# Monitor progress
grep "Processing progress" optimized_output/logs/pipeline_orchestrator.log
```

## 📋 Recent Improvements

### Version 2.1 (July 2025)
- **🔧 Fixed Critical Data Type Issues**: Resolved "float object is not subscriptable" errors
- **📊 Enhanced Data Quality Handling**: Robust handling of NaN/float values in text fields
- **🔍 Added Data Quality Analyzer**: Pre-processing data quality assessment tool
- **📈 Improved Error Reporting**: More specific error categorization and logging
- **⚡ Performance Optimizations**: Better memory usage and processing efficiency

### Key Fixes Applied
1. **Safe String Conversion**: All text fields now safely converted before processing
2. **Prompt Building Robustness**: No more crashes on malformed data
3. **Enhanced Validation**: Proactive data quality checks
4. **Better Error Messages**: Specific error types for easier debugging

## 📚 API Reference

### Main Classes

#### `PipelineOrchestrator`
```python
orchestrator = PipelineOrchestrator(config)
stats = orchestrator.execute_pipeline(trials_data)
```

#### `UnifiedFeatureExtractor`
```python
extractor = UnifiedFeatureExtractor(api_handler, config)
features = extractor.extract_all_features(trial_data)
```

#### `DataQualityAnalyzer`
```python
analyzer = DataQualityAnalyzer()
analysis = analyzer.analyze_trial_data(input_file)
```

## 🤝 Contributing

### Development Setup
```bash
git clone <repository>
cd clinical-trial-pipeline
pip install -r requirements.txt
python -m pytest tests/
```

### Code Style
- Follow PEP 8 guidelines
- Use type hints
- Add comprehensive docstrings
- Include unit tests for new features

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For issues, questions, or contributions:
1. Check this documentation first
2. Review existing issues in the repository
3. Run data quality analysis to identify data-related problems
4. Check logs for detailed error information
5. Create a new issue with full context and logs

---

**Built with ❤️ for advancing ALS research through better data extraction and analysis.** 