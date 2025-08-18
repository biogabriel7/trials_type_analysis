#!/usr/bin/env python3
"""
Unified Feature Extraction System for Clinical Trial Pipeline

This module consolidates the 4 separate API calls (design, treatment, population, endpoints)
into a single API call per trial, reducing API costs by 75% while maintaining feature quality.

Features:
- Single consolidated prompt requesting all feature types
- Comprehensive JSON response parsing and validation
- Fallback mechanisms for partial responses
- Type-safe feature extraction with dataclasses
- Computed feature generation

Requirements addressed: 1.1, 1.3, 1.4
"""

import json
import re
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Optional, Any, Union
from pathlib import Path

from enhanced_api_handler import EnhancedAPIHandler
from config import PipelineConfig


@dataclass
class TrialFeatures:
    """Consolidated feature model for all extracted features"""
    # Core trial information
    trial_id: str
    trial_title: str
    
    # Design Features
    phase: Optional[str] = None
    study_design: Optional[str] = None
    num_arms: Optional[int] = None
    control_type: Optional[str] = None
    blinding: Optional[str] = None
    randomization: Optional[str] = None
    is_multicenter: Optional[bool] = None
    has_extension_phase: Optional[bool] = None
    is_dose_escalation: Optional[bool] = None
    study_duration_weeks: Optional[int] = None
    
    # Treatment Features
    intervention_category: Optional[str] = None
    specific_interventions: List[str] = field(default_factory=list)
    is_drug_trial: Optional[bool] = None
    is_device_trial: Optional[bool] = None
    is_cell_therapy: Optional[bool] = None
    route_of_administration: Optional[str] = None
    requires_surgery: Optional[bool] = None
    home_use_capable: Optional[bool] = None
    is_repurposed_drug: Optional[bool] = None
    combination_therapy: Optional[bool] = None
    
    # Population Features
    disease_stage_requirement: Optional[str] = None
    symptom_duration_max_months: Optional[int] = None
    min_age: Optional[int] = None
    max_age: Optional[int] = None
    min_alsfrs_r_score: Optional[int] = None
    min_fvc_percent: Optional[int] = None
    requires_genetic_testing: Optional[bool] = None
    bulbar_onset_allowed: Optional[bool] = None
    requires_riluzole_stable: Optional[bool] = None
    requires_caregiver: Optional[bool] = None
    allows_ventilation: Optional[bool] = None
    pregnancy_excluded: Optional[bool] = None
    
    # Endpoint Features
    primary_endpoint_category: Optional[str] = None
    measures_alsfrs_r: Optional[bool] = None
    alsfrs_r_as_primary: Optional[bool] = None
    measures_survival: Optional[bool] = None
    measures_respiratory: Optional[bool] = None
    measures_muscle_strength: Optional[bool] = None
    measures_quality_of_life: Optional[bool] = None
    has_biomarker_endpoints: Optional[bool] = None
    has_pk_pd_endpoints: Optional[bool] = None
    uses_patient_reported_outcomes: Optional[bool] = None
    num_primary_endpoints: Optional[int] = None
    num_secondary_endpoints: Optional[int] = None
    
    # Text-based Features
    title_length_words: int = 0
    title_has_phase: bool = False
    title_has_acronym: bool = False
    num_inclusion_criteria: int = 0
    num_exclusion_criteria: int = 0
    num_treatment_arms: int = 1
    
    # Computed Features
    complexity_score: int = 0
    enrollment_difficulty: int = 0
    
    # Processing Metadata
    processing_timestamp: datetime = field(default_factory=datetime.now)
    api_calls_used: int = 1  # Always 1 for unified extraction
    processing_duration: float = 0.0
    extraction_errors: List[str] = field(default_factory=list)
    confidence_scores: Dict[str, float] = field(default_factory=dict)
    partial_response: bool = False


@dataclass
class UnifiedAPIResponse:
    """Expected structure from consolidated API call"""
    study_design: Dict[str, Any] = field(default_factory=dict)
    treatment: Dict[str, Any] = field(default_factory=dict)
    population: Dict[str, Any] = field(default_factory=dict)
    endpoints: Dict[str, Any] = field(default_factory=dict)
    confidence_scores: Dict[str, float] = field(default_factory=dict)
    extraction_notes: List[str] = field(default_factory=list)


class FeatureValidationError(Exception):
    """Custom exception for feature validation errors"""
    pass


class UnifiedFeatureExtractor:
    """
    Single API call extractor that consolidates all feature types
    
    This class replaces the 4 separate extractors (StudyDesignExtractor, TreatmentExtractor,
    PopulationExtractor, EndpointExtractor) with a single unified approach that:
    - Makes only 1 API call per trial instead of 4
    - Uses structured JSON response format
    - Provides comprehensive validation and fallback mechanisms
    - Maintains backward compatibility with existing feature schema
    """
    
    def __init__(self, api_handler: EnhancedAPIHandler, config: PipelineConfig):
        self.api_handler = api_handler
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Feature categories for validation
        self.required_categories = ['study_design', 'treatment', 'population', 'endpoints']
        
        # Default values for fallback responses
        self.default_responses = self._initialize_default_responses()
    
    def extract_all_features(self, trial_data: Dict[str, Any]) -> TrialFeatures:
        """
        Extract all features for a single trial in one API call
        
        Args:
            trial_data: Dictionary containing trial information
            
        Returns:
            TrialFeatures object with all extracted features
        """
        start_time = datetime.now()
        trial_id = self._safe_to_string(trial_data.get('Trial_ID', 'unknown'))
        
        try:
            # Validate trial data quality and log warnings
            data_warnings = self._validate_trial_data(trial_data)
            if data_warnings:
                self.logger.debug(f"Data quality issues for trial {trial_id}: {'; '.join(data_warnings)}")
            
            # Build unified prompt
            prompt = self._build_unified_prompt(trial_data)
            
            # Make single API call
            self.logger.debug(f"Making unified API call for trial {trial_id}")
            api_response = self.api_handler.call_api_with_retry(
                prompt=prompt,
                trial_id=trial_id,
                max_tokens=1500  # Increased for comprehensive response
            )
            
            # Parse and validate response
            unified_response = self._parse_api_response(api_response, trial_id)
            
            # Extract features from unified response
            features = self._extract_features_from_response(trial_data, unified_response)
            
            # Add text-based features (now with robust error handling)
            features = self._add_text_features(features, trial_data)
            
            # Add data quality warnings to extraction errors if any
            if data_warnings:
                features.extraction_errors.extend([f"Data quality: {warning}" for warning in data_warnings])
            
            # Add computed features if enabled
            if self.config.features.enable_computed_features:
                features = self._add_computed_features(features)
            
            # Set processing metadata
            processing_duration = (datetime.now() - start_time).total_seconds()
            features.processing_duration = processing_duration
            features.processing_timestamp = start_time
            
            self.logger.info(f"Successfully extracted features for trial {trial_id} in {processing_duration:.2f}s")
            
            return features
            
        except Exception as e:
            # Enhanced error logging with specific error categorization
            error_type = type(e).__name__
            error_message = str(e)
            
            # Check for specific data-related errors that we've now fixed
            if "float" in error_message and ("subscriptable" in error_message or "attribute" in error_message):
                self.logger.error(f"Data type error for trial {trial_id}: {error_message} - Data quality issue detected and handled")
            else:
                self.logger.error(f"Feature extraction failed for trial {trial_id} ({error_type}): {error_message}")
            
            # Return fallback response with detailed error information
            detailed_error = f"{error_type}: {error_message}"
            fallback_features = self._create_fallback_response(trial_data, detailed_error)
            fallback_features.processing_duration = (datetime.now() - start_time).total_seconds()
            
            return fallback_features
    
    def _build_unified_prompt(self, trial_data: Dict[str, Any]) -> str:
        """
        Build consolidated prompt that requests all feature types in single API call
        
        This prompt is designed to extract all the features that were previously
        extracted by 4 separate API calls, maintaining the same level of detail
        while being more efficient.
        """
        # Safely convert all fields to strings before any operations
        title = self._safe_to_string(trial_data.get('Trial_Title', ''))
        objective = self._safe_to_string(trial_data.get('Trial_Objective', ''))
        treatment_plan = self._safe_to_string(trial_data.get('Treatment_Plan', 'Not specified'))[:1000]
        primary_endpoints = self._safe_to_string(trial_data.get('Primary_Endpoint_Details', 'Not specified'))[:800]
        secondary_endpoints = self._safe_to_string(trial_data.get('Secondary_Other_Endpoint_Details', 'Not specified'))[:800]
        inclusion_criteria = self._safe_to_string(trial_data.get('Inclusion_Criteria', ''))[:1000]
        exclusion_criteria = self._safe_to_string(trial_data.get('Exclusion_Criteria', ''))[:1000]
        
        prompt = f"""
You are a clinical trial analysis expert. Analyze this ALS clinical trial and extract comprehensive features across all categories in a single JSON response.

TRIAL INFORMATION:
Title: "{title}"
Objective: "{objective}"
Treatment Plan: "{treatment_plan}"
Primary Endpoints: "{primary_endpoints}"
Secondary Endpoints: "{secondary_endpoints}"
Inclusion Criteria: "{inclusion_criteria}"
Exclusion Criteria: "{exclusion_criteria}"

Extract features in the following JSON structure with ALL categories:

{{
  "study_design": {{
    "phase": "1/1b/2/2a/2b/3/4/pilot/feasibility/not_specified",
    "study_design": "parallel/crossover/single_arm/factorial/adaptive/not_specified",
    "num_arms": integer or null,
    "control_type": "placebo/sham/active_comparator/none/historical",
    "blinding": "double_blind/single_blind/open_label/triple_blind",
    "randomization": "randomized/non_randomized/not_specified",
    "is_multicenter": true/false,
    "has_extension_phase": true/false,
    "is_dose_escalation": true/false,
    "study_duration_weeks": number or null
  }},
  "treatment": {{
    "intervention_category": "drug/device/cell_therapy/behavioral/combination/other",
    "specific_interventions": ["list all interventions mentioned"],
    "is_drug_trial": true/false,
    "is_device_trial": true/false,
    "is_cell_therapy": true/false,
    "route_of_administration": "oral/IV/subcutaneous/intrathecal/topical/other/na",
    "requires_surgery": true/false,
    "home_use_capable": true/false,
    "is_repurposed_drug": true/false,
    "combination_therapy": true/false
  }},
  "population": {{
    "disease_stage_requirement": "early/moderate/advanced/any",
    "symptom_duration_max_months": number or null,
    "min_age": number or null,
    "max_age": number or null,
    "min_alsfrs_r_score": number or null,
    "min_fvc_percent": number or null,
    "requires_genetic_testing": true/false,
    "bulbar_onset_allowed": true/false,
    "requires_riluzole_stable": true/false,
    "requires_caregiver": true/false,
    "allows_ventilation": true/false,
    "pregnancy_excluded": true/false
  }},
  "endpoints": {{
    "primary_endpoint_category": "survival/functional/biomarker/safety/composite/qol",
    "measures_alsfrs_r": true/false,
    "alsfrs_r_as_primary": true/false,
    "measures_survival": true/false,
    "measures_respiratory": true/false,
    "measures_muscle_strength": true/false,
    "measures_quality_of_life": true/false,
    "has_biomarker_endpoints": true/false,
    "has_pk_pd_endpoints": true/false,
    "uses_patient_reported_outcomes": true/false,
    "num_primary_endpoints": integer,
    "num_secondary_endpoints": integer
  }},
  "confidence_scores": {{
    "study_design": 0.0-1.0,
    "treatment": 0.0-1.0,
    "population": 0.0-1.0,
    "endpoints": 0.0-1.0
  }},
  "extraction_notes": ["any important notes or uncertainties"]
}}

IMPORTANT INSTRUCTIONS:
1. Provide ALL four main categories (study_design, treatment, population, endpoints)
2. Use exact field names and value formats as specified
3. Set confidence_scores based on how clear the information is in the source text
4. Include extraction_notes for any ambiguities or assumptions made
5. Use null for numeric values that cannot be determined
6. Use false as default for boolean values when unclear
7. Ensure the response is valid JSON
"""
        
        return prompt
    
    def _parse_api_response(self, api_response: Dict[str, Any], trial_id: str) -> UnifiedAPIResponse:
        """
        Parse and validate the consolidated JSON response
        
        Args:
            api_response: Raw API response dictionary
            trial_id: Trial ID for logging purposes
            
        Returns:
            UnifiedAPIResponse object with validated data
            
        Raises:
            FeatureValidationError: If response structure is invalid
        """
        # Handle API call failures
        if 'error' in api_response:
            self.logger.warning(f"API call failed for trial {trial_id}: {api_response.get('error')}")
            return self._create_default_unified_response()
        
        try:
            # Validate that all required categories are present
            missing_categories = []
            for category in self.required_categories:
                if category not in api_response:
                    missing_categories.append(category)
            
            if missing_categories:
                self.logger.warning(f"Missing categories in response for trial {trial_id}: {missing_categories}")
                # Add default responses for missing categories
                for category in missing_categories:
                    api_response[category] = self.default_responses[category]
            
            # Create UnifiedAPIResponse object
            unified_response = UnifiedAPIResponse(
                study_design=api_response.get('study_design', {}),
                treatment=api_response.get('treatment', {}),
                population=api_response.get('population', {}),
                endpoints=api_response.get('endpoints', {}),
                confidence_scores=api_response.get('confidence_scores', {}),
                extraction_notes=api_response.get('extraction_notes', [])
            )
            
            # Validate individual category structures
            self._validate_category_structure(unified_response, trial_id)
            
            return unified_response
            
        except Exception as e:
            self.logger.error(f"Failed to parse API response for trial {trial_id}: {str(e)}")
            raise FeatureValidationError(f"Invalid API response structure: {str(e)}")
    
    def _validate_category_structure(self, response: UnifiedAPIResponse, trial_id: str) -> None:
        """Validate the structure of each feature category"""
        validation_errors = []
        
        # Validate study_design category
        design_fields = ['phase', 'study_design', 'num_arms', 'control_type', 'blinding', 'randomization']
        for field in design_fields:
            if field not in response.study_design:
                validation_errors.append(f"Missing study_design.{field}")
        
        # Validate treatment category
        treatment_fields = ['intervention_category', 'specific_interventions', 'is_drug_trial']
        for field in treatment_fields:
            if field not in response.treatment:
                validation_errors.append(f"Missing treatment.{field}")
        
        # Validate population category
        population_fields = ['disease_stage_requirement', 'min_age', 'max_age']
        for field in population_fields:
            if field not in response.population:
                validation_errors.append(f"Missing population.{field}")
        
        # Validate endpoints category
        endpoint_fields = ['primary_endpoint_category', 'measures_alsfrs_r', 'measures_survival']
        for field in endpoint_fields:
            if field not in response.endpoints:
                validation_errors.append(f"Missing endpoints.{field}")
        
        if validation_errors:
            self.logger.warning(f"Validation errors for trial {trial_id}: {validation_errors}")
            # Don't raise exception, just log warnings for partial responses
    
    def _extract_features_from_response(self, trial_data: Dict[str, Any], response: UnifiedAPIResponse) -> TrialFeatures:
        """
        Extract TrialFeatures from the unified API response
        
        Args:
            trial_data: Original trial data
            response: Parsed unified API response
            
        Returns:
            TrialFeatures object with all extracted features
        """
        # Determine if this is a partial response based on error indicators in extraction notes
        partial_response = any(
            'error' in note.lower() or 'failed' in note.lower() or 'default' in note.lower()
            for note in response.extraction_notes
        )
        
        features = TrialFeatures(
            trial_id=self._safe_to_string(trial_data.get('Trial_ID', 'unknown')),
            trial_title=self._safe_to_string(trial_data.get('Trial_Title', '')),
            
            # Study Design Features
            phase=response.study_design.get('phase'),
            study_design=response.study_design.get('study_design'),
            num_arms=response.study_design.get('num_arms'),
            control_type=response.study_design.get('control_type'),
            blinding=response.study_design.get('blinding'),
            randomization=response.study_design.get('randomization'),
            is_multicenter=response.study_design.get('is_multicenter'),
            has_extension_phase=response.study_design.get('has_extension_phase'),
            is_dose_escalation=response.study_design.get('is_dose_escalation'),
            study_duration_weeks=response.study_design.get('study_duration_weeks'),
            
            # Treatment Features
            intervention_category=response.treatment.get('intervention_category'),
            specific_interventions=response.treatment.get('specific_interventions', []),
            is_drug_trial=response.treatment.get('is_drug_trial'),
            is_device_trial=response.treatment.get('is_device_trial'),
            is_cell_therapy=response.treatment.get('is_cell_therapy'),
            route_of_administration=response.treatment.get('route_of_administration'),
            requires_surgery=response.treatment.get('requires_surgery'),
            home_use_capable=response.treatment.get('home_use_capable'),
            is_repurposed_drug=response.treatment.get('is_repurposed_drug'),
            combination_therapy=response.treatment.get('combination_therapy'),
            
            # Population Features
            disease_stage_requirement=response.population.get('disease_stage_requirement'),
            symptom_duration_max_months=response.population.get('symptom_duration_max_months'),
            min_age=response.population.get('min_age'),
            max_age=response.population.get('max_age'),
            min_alsfrs_r_score=response.population.get('min_alsfrs_r_score'),
            min_fvc_percent=response.population.get('min_fvc_percent'),
            requires_genetic_testing=response.population.get('requires_genetic_testing'),
            bulbar_onset_allowed=response.population.get('bulbar_onset_allowed'),
            requires_riluzole_stable=response.population.get('requires_riluzole_stable'),
            requires_caregiver=response.population.get('requires_caregiver'),
            allows_ventilation=response.population.get('allows_ventilation'),
            pregnancy_excluded=response.population.get('pregnancy_excluded'),
            
            # Endpoint Features
            primary_endpoint_category=response.endpoints.get('primary_endpoint_category'),
            measures_alsfrs_r=response.endpoints.get('measures_alsfrs_r'),
            alsfrs_r_as_primary=response.endpoints.get('alsfrs_r_as_primary'),
            measures_survival=response.endpoints.get('measures_survival'),
            measures_respiratory=response.endpoints.get('measures_respiratory'),
            measures_muscle_strength=response.endpoints.get('measures_muscle_strength'),
            measures_quality_of_life=response.endpoints.get('measures_quality_of_life'),
            has_biomarker_endpoints=response.endpoints.get('has_biomarker_endpoints'),
            has_pk_pd_endpoints=response.endpoints.get('has_pk_pd_endpoints'),
            uses_patient_reported_outcomes=response.endpoints.get('uses_patient_reported_outcomes'),
            num_primary_endpoints=response.endpoints.get('num_primary_endpoints'),
            num_secondary_endpoints=response.endpoints.get('num_secondary_endpoints'),
            
            # Metadata
            confidence_scores=response.confidence_scores,
            extraction_errors=response.extraction_notes,
            partial_response=partial_response
        )
        
        return features   
 
    def _safe_to_string(self, value: Any) -> str:
        """
        Safely convert any value to string, handling float/NaN/None cases
        
        Args:
            value: Value to convert to string
            
        Returns:
            String representation, empty string for NaN/None
        """
        if value is None:
            return ''
        
        # Handle NaN values (both pandas and numpy)
        if isinstance(value, float):
            import math
            if math.isnan(value):
                return ''
        
        # Convert to string and strip whitespace
        try:
            result = str(value).strip()
            # Handle common "null" representations
            if result.lower() in ['nan', 'none', 'null', '']:
                return ''
            return result
        except Exception:
            return ''
    
    def _validate_trial_data(self, trial_data: Dict[str, Any]) -> List[str]:
        """
        Validate trial data and identify potential data quality issues
        
        Args:
            trial_data: Trial data dictionary
            
        Returns:
            List of data quality warnings
        """
        warnings = []
        trial_id = self._safe_to_string(trial_data.get('Trial_ID', 'unknown'))
        
        # Check critical string fields
        string_fields = ['Trial_Title', 'Inclusion_Criteria', 'Exclusion_Criteria', 'Treatment_Plan']
        
        for field in string_fields:
            value = trial_data.get(field)
            
            if value is None:
                warnings.append(f"Field '{field}' is None")
            elif isinstance(value, float):
                import math
                if math.isnan(value):
                    warnings.append(f"Field '{field}' is NaN")
                else:
                    warnings.append(f"Field '{field}' is a float ({value}) instead of string")
            elif isinstance(value, (int, bool)):
                warnings.append(f"Field '{field}' is {type(value).__name__} ({value}) instead of string")
            elif isinstance(value, str):
                if len(value.strip()) == 0:
                    warnings.append(f"Field '{field}' is empty string")
                elif value.strip().lower() in ['nan', 'none', 'null']:
                    warnings.append(f"Field '{field}' contains null-like value: '{value}'")
        
        return warnings
    
    def _add_text_features(self, features: TrialFeatures, trial_data: Dict[str, Any]) -> TrialFeatures:
        """
        Add text-based features extracted from trial data
        
        Args:
            features: TrialFeatures object to update
            trial_data: Original trial data dictionary
            
        Returns:
            Updated TrialFeatures object with text features
        """
        if not self.config.features.enable_text_features:
            return features
        
        try:
            # Title analysis - safely convert to string first
            title = self._safe_to_string(trial_data.get('Trial_Title', ''))
            features.title_length_words = len(title.split()) if title else 0
            features.title_has_phase = bool(re.search(r'Phase\s+\d', title, re.I)) if title else False
            features.title_has_acronym = bool(re.findall(r'\b[A-Z]{2,}\b', title)) if title else False
            
            # Criteria analysis - safely convert to string first
            inclusion = self._safe_to_string(trial_data.get('Inclusion_Criteria', ''))
            exclusion = self._safe_to_string(trial_data.get('Exclusion_Criteria', ''))
            features.num_inclusion_criteria = inclusion.count('\n') + 1 if inclusion else 0
            features.num_exclusion_criteria = exclusion.count('\n') + 1 if exclusion else 0
            
            # Treatment arms extraction with improved regex - safely convert to string first
            treatment = self._safe_to_string(trial_data.get('Treatment_Plan', ''))
            features.num_treatment_arms = self._extract_number_of_arms(treatment)
            
        except Exception as e:
            self.logger.warning(f"Failed to extract text features for trial {features.trial_id}: {str(e)}")
            features.extraction_errors.append(f"Text feature extraction failed: {str(e)}")
        
        return features
    
    def _extract_number_of_arms(self, treatment_text: Any) -> int:
        """
        Extract number of treatment arms with improved regex and error handling
        
        Args:
            treatment_text: Treatment plan text (will be safely converted to string)
            
        Returns:
            Number of treatment arms (defaults to 1 if not found)
        """
        # Safely convert to string
        text = self._safe_to_string(treatment_text)
        
        if not text:
            return 1
        
        try:
            # Look for explicit "Number of Arms:" pattern
            arms_match = re.search(r'Number of Arms:\s*(\d+)', text, re.I)
            if arms_match:
                return int(arms_match.group(1))
            
            # Look for "X-arm" pattern
            arm_pattern = re.search(r'(\d+)[-\s]arm', text, re.I)
            if arm_pattern:
                return int(arm_pattern.group(1))
            
            # Look for "X arms" pattern
            arms_pattern = re.search(r'(\d+)\s+arms', text, re.I)
            if arms_pattern:
                return int(arms_pattern.group(1))
            
            # Default to 1 if no pattern found
            return 1
            
        except (ValueError, AttributeError, TypeError) as e:
            self.logger.debug(f"Failed to extract number of arms from text: {str(e)}")
            return 1
    
    def _add_computed_features(self, features: TrialFeatures) -> TrialFeatures:
        """
        Add computed/composite features based on extracted features
        
        Args:
            features: TrialFeatures object to update
            
        Returns:
            Updated TrialFeatures object with computed features
        """
        try:
            # Calculate complexity score
            if self.config.features.complexity_scoring_enabled:
                features.complexity_score = self._calculate_complexity_score(features)
            
            # Calculate enrollment difficulty
            if self.config.features.enrollment_difficulty_scoring_enabled:
                features.enrollment_difficulty = self._calculate_enrollment_difficulty(features)
                
        except Exception as e:
            self.logger.warning(f"Failed to calculate computed features for trial {features.trial_id}: {str(e)}")
            features.extraction_errors.append(f"Computed feature calculation failed: {str(e)}")
        
        return features
    
    def _calculate_complexity_score(self, features: TrialFeatures) -> int:
        """Calculate trial complexity score based on various factors"""
        score = 0
        
        # Multi-arm studies are more complex
        if features.num_arms and features.num_arms > 2:
            score += 10
        
        # Multicenter studies are more complex
        if features.is_multicenter:
            score += 10
        
        # High number of exclusion criteria increases complexity
        if features.num_exclusion_criteria > 10:
            score += 10
        
        # Biomarker endpoints add complexity
        if features.has_biomarker_endpoints:
            score += 15
        
        # Genetic testing requirements add complexity
        if features.requires_genetic_testing:
            score += 15
        
        # Dose escalation studies are more complex
        if features.is_dose_escalation:
            score += 10
        
        # Multiple primary endpoints add complexity
        if features.num_primary_endpoints and features.num_primary_endpoints > 1:
            score += 10
        
        # Cell therapy trials are typically more complex
        if features.is_cell_therapy:
            score += 20
        
        return score
    
    def _calculate_enrollment_difficulty(self, features: TrialFeatures) -> int:
        """Calculate enrollment difficulty score based on inclusion/exclusion criteria"""
        score = 0
        
        # Short symptom duration requirement makes enrollment harder
        if features.symptom_duration_max_months and features.symptom_duration_max_months < 24:
            score += 20
        
        # High ALSFRS-R score requirement limits eligible patients
        if features.min_alsfrs_r_score and features.min_alsfrs_r_score > 35:
            score += 20
        
        # High FVC requirement limits eligible patients
        if features.min_fvc_percent and features.min_fvc_percent > 70:
            score += 20
        
        # Caregiver requirement can be limiting
        if features.requires_caregiver:
            score += 10
        
        # Genetic testing requirement significantly limits pool
        if features.requires_genetic_testing:
            score += 25
        
        # Stable riluzole requirement can be limiting
        if features.requires_riluzole_stable:
            score += 10
        
        # Surgery requirement limits enrollment
        if features.requires_surgery:
            score += 15
        
        # Early disease stage requirement limits pool
        if features.disease_stage_requirement == 'early':
            score += 15
        
        return score
    
    def _create_fallback_response(self, trial_data: Dict[str, Any], error_message: str) -> TrialFeatures:
        """
        Create fallback response when feature extraction fails
        
        Args:
            trial_data: Original trial data
            error_message: Error message to include
            
        Returns:
            TrialFeatures object with minimal information and error details
        """
        features = TrialFeatures(
            trial_id=self._safe_to_string(trial_data.get('Trial_ID', 'unknown')),
            trial_title=self._safe_to_string(trial_data.get('Trial_Title', '')),
            extraction_errors=[f"Feature extraction failed: {error_message}"],
            partial_response=True
        )
        
        # Try to extract basic text features even if API call failed
        try:
            features = self._add_text_features(features, trial_data)
        except Exception as e:
            self.logger.warning(f"Even text feature extraction failed: {str(e)}")
            features.extraction_errors.append(f"Text feature extraction also failed: {str(e)}")
        
        return features
    
    def _create_default_unified_response(self) -> UnifiedAPIResponse:
        """Create default unified response for fallback scenarios"""
        return UnifiedAPIResponse(
            study_design=self.default_responses['study_design'],
            treatment=self.default_responses['treatment'],
            population=self.default_responses['population'],
            endpoints=self.default_responses['endpoints'],
            confidence_scores={'study_design': 0.0, 'treatment': 0.0, 'population': 0.0, 'endpoints': 0.0},
            extraction_notes=['Default response due to API failure']
        )
    
    def _initialize_default_responses(self) -> Dict[str, Dict[str, Any]]:
        """Initialize default responses for each feature category"""
        return {
            'study_design': {
                'phase': 'not_specified',
                'study_design': 'not_specified',
                'num_arms': None,
                'control_type': 'none',
                'blinding': 'open_label',
                'randomization': 'not_specified',
                'is_multicenter': False,
                'has_extension_phase': False,
                'is_dose_escalation': False,
                'study_duration_weeks': None
            },
            'treatment': {
                'intervention_category': 'other',
                'specific_interventions': [],
                'is_drug_trial': False,
                'is_device_trial': False,
                'is_cell_therapy': False,
                'route_of_administration': 'na',
                'requires_surgery': False,
                'home_use_capable': False,
                'is_repurposed_drug': False,
                'combination_therapy': False
            },
            'population': {
                'disease_stage_requirement': 'any',
                'symptom_duration_max_months': None,
                'min_age': None,
                'max_age': None,
                'min_alsfrs_r_score': None,
                'min_fvc_percent': None,
                'requires_genetic_testing': False,
                'bulbar_onset_allowed': True,
                'requires_riluzole_stable': False,
                'requires_caregiver': False,
                'allows_ventilation': True,
                'pregnancy_excluded': True
            },
            'endpoints': {
                'primary_endpoint_category': 'safety',
                'measures_alsfrs_r': False,
                'alsfrs_r_as_primary': False,
                'measures_survival': False,
                'measures_respiratory': False,
                'measures_muscle_strength': False,
                'measures_quality_of_life': False,
                'has_biomarker_endpoints': False,
                'has_pk_pd_endpoints': False,
                'uses_patient_reported_outcomes': False,
                'num_primary_endpoints': 1,
                'num_secondary_endpoints': 0
            }
        }
    
    def export_features_to_dict(self, features: TrialFeatures) -> Dict[str, Any]:
        """
        Export TrialFeatures to dictionary format for compatibility
        
        Args:
            features: TrialFeatures object to export
            
        Returns:
            Dictionary representation of features
        """
        return asdict(features)
    
    def validate_extracted_features(self, features: TrialFeatures) -> List[str]:
        """
        Validate extracted features and return list of validation issues
        
        Args:
            features: TrialFeatures object to validate
            
        Returns:
            List of validation error messages
        """
        if not self.config.features.feature_validation_enabled:
            return []
        
        validation_errors = []
        
        # Check for required fields
        if not features.trial_id:
            validation_errors.append("Missing trial_id")
        
        if not features.trial_title:
            validation_errors.append("Missing trial_title")
        
        # Validate numeric ranges
        if features.min_age is not None and (features.min_age < 0 or features.min_age > 120):
            validation_errors.append(f"Invalid min_age: {features.min_age}")
        
        if features.max_age is not None and (features.max_age < 0 or features.max_age > 120):
            validation_errors.append(f"Invalid max_age: {features.max_age}")
        
        if features.min_alsfrs_r_score is not None and (features.min_alsfrs_r_score < 0 or features.min_alsfrs_r_score > 48):
            validation_errors.append(f"Invalid min_alsfrs_r_score: {features.min_alsfrs_r_score}")
        
        if features.min_fvc_percent is not None and (features.min_fvc_percent < 0 or features.min_fvc_percent > 100):
            validation_errors.append(f"Invalid min_fvc_percent: {features.min_fvc_percent}")
        
        # Validate logical consistency
        if features.min_age is not None and features.max_age is not None and features.min_age > features.max_age:
            validation_errors.append("min_age cannot be greater than max_age")
        
        # Check for partial response quality
        if features.partial_response and len(features.extraction_errors) == 0:
            validation_errors.append("Marked as partial response but no extraction errors recorded")
        
        return validation_errors
    
    def get_extraction_summary(self, features: TrialFeatures) -> Dict[str, Any]:
        """
        Get summary of extraction results for monitoring and debugging
        
        Args:
            features: TrialFeatures object to summarize
            
        Returns:
            Dictionary with extraction summary
        """
        # Count non-null features by category
        design_features = sum(1 for field in ['phase', 'study_design', 'num_arms', 'control_type', 'blinding', 'randomization'] 
                             if getattr(features, field) is not None)
        
        treatment_features = sum(1 for field in ['intervention_category', 'is_drug_trial', 'is_device_trial', 'route_of_administration'] 
                                if getattr(features, field) is not None)
        
        population_features = sum(1 for field in ['disease_stage_requirement', 'min_age', 'max_age', 'min_alsfrs_r_score'] 
                                 if getattr(features, field) is not None)
        
        endpoint_features = sum(1 for field in ['primary_endpoint_category', 'measures_alsfrs_r', 'measures_survival'] 
                               if getattr(features, field) is not None)
        
        return {
            'trial_id': features.trial_id,
            'extraction_successful': not features.partial_response,
            'processing_duration_seconds': features.processing_duration,
            'api_calls_used': features.api_calls_used,
            'features_extracted': {
                'design': design_features,
                'treatment': treatment_features,
                'population': population_features,
                'endpoints': endpoint_features,
                'total': design_features + treatment_features + population_features + endpoint_features
            },
            'confidence_scores': features.confidence_scores,
            'extraction_errors_count': len(features.extraction_errors),
            'computed_features': {
                'complexity_score': features.complexity_score,
                'enrollment_difficulty': features.enrollment_difficulty
            }
        }


# Convenience function for backward compatibility
def create_unified_extractor(api_handler: EnhancedAPIHandler, config: PipelineConfig) -> UnifiedFeatureExtractor:
    """Create and return a UnifiedFeatureExtractor instance"""
    return UnifiedFeatureExtractor(api_handler, config)


if __name__ == "__main__":
    # Example usage and testing
    import sys
    from config import ConfigLoader
    from enhanced_api_handler import EnhancedAPIHandler
    
    try:
        # Load configuration
        config = ConfigLoader.load_from_env()
        
        # Create API handler and extractor
        api_handler = EnhancedAPIHandler(config)
        extractor = UnifiedFeatureExtractor(api_handler, config)
        
        # Test with sample trial data
        sample_trial = {
            'Trial_ID': 'TEST_001',
            'Trial_Title': 'Phase 2 Study of Drug X in ALS Patients',
            'Trial_Objective': 'To evaluate the safety and efficacy of Drug X in patients with ALS',
            'Treatment_Plan': 'Randomized, double-blind, placebo-controlled study. Number of Arms: 2',
            'Primary_Endpoint_Details': 'Change in ALSFRS-R score from baseline to 12 months',
            'Secondary_Other_Endpoint_Details': 'Survival, quality of life measures',
            'Inclusion_Criteria': 'Age 18-75, ALS diagnosis, ALSFRS-R score >= 30',
            'Exclusion_Criteria': 'Pregnancy, severe cardiac disease, other neurological conditions'
        }
        
        print("Testing unified feature extractor...")
        features = extractor.extract_all_features(sample_trial)
        
        print(f"Extraction completed for trial: {features.trial_id}")
        print(f"Processing duration: {features.processing_duration:.2f}s")
        print(f"API calls used: {features.api_calls_used}")
        print(f"Partial response: {features.partial_response}")
        print(f"Extraction errors: {len(features.extraction_errors)}")
        
        # Print feature summary
        summary = extractor.get_extraction_summary(features)
        print(f"Features extracted: {summary['features_extracted']}")
        print(f"Confidence scores: {summary['confidence_scores']}")
        
        # Validate features
        validation_errors = extractor.validate_extracted_features(features)
        if validation_errors:
            print(f"Validation errors: {validation_errors}")
        else:
            print("All features validated successfully")
            
    except Exception as e:
        print(f"Error testing unified extractor: {e}")
        sys.exit(1)