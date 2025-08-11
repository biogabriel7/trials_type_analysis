# Feature Definitions and Analysis Framework for Drug Trials

## Overview
This document provides comprehensive definitions for all features in the drug trials dataset and outlines their expected importance in predicting trial success.

## Feature Categories

### 1. Trial Identification and Basic Info

| Feature | Type | Description | Analysis Priority |
|---|---|---|---|
| `trial_id` | String | Unique identifier | Exclude from analysis |
| `trial_title` | String | Full trial title | Text analysis only |
| `phase` | Categorical | Original phase designation | Context only (target derived from this) |

### 2. Trial Design Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `study_design` | Categorical | Parallel, crossover, single-arm | High | Parallel designs may be more rigorous. |
| `num_arms` | Numeric | Number of treatment arms | Medium | |
| `control_type` | Categorical | Placebo, active_comparator, none | High | Placebo controls are the gold standard. |
| `blinding` | Categorical | Double, single, open-label | High | Double-blind is the gold standard. |
| `randomization` | Categorical | Randomized vs non-randomized | High | Randomization is key for reducing bias. |
| `is_multicenter` | Boolean | Single vs multiple sites | High | Multi-center trials may have more power. |
| `has_extension_phase` | Boolean | Extension study available | Medium | May indicate promising results. |
| `is_dose_escalation` | Boolean | Dose escalation study | Medium | Common in early phase drug trials. |
| `study_duration_weeks`| Numeric | Total study duration | Medium | |

### 3. Patient Population Characteristics

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `min_age` | Numeric | Minimum age requirement | Medium | |
| `max_age` | Numeric | Maximum age requirement | Medium | |
| `min_alsfrs_r_score` | Numeric | Minimum ALSFRS-R score | High | Defines the patient population's baseline. |
| `min_fvc_percent` | Numeric | Minimum forced vital capacity | High | Crucial for respiratory function. |
| `requires_genetic_testing`| Boolean | Genetic testing required | Medium | May indicate a targeted therapy. |
| `bulbar_onset_allowed` | Boolean | Bulbar onset patients included | Medium | |
| `requires_riluzole_stable`| Boolean | Stable riluzole required | Low | Standard of care. |
| `requires_caregiver` | Boolean | Caregiver requirement | Low | |
| `allows_ventilation` | Boolean | Ventilated patients allowed | Medium | |
| `pregnancy_excluded` | Boolean | Pregnancy exclusion | Low | Standard. |
| `disease_stage_requirement`| Categorical | Early, any, etc. | High | |
| `symptom_duration_max_months`| Numeric | Maximum symptom duration | Medium | |

### 4. Treatment and Intervention Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `intervention_category`| Categorical | Drug, device, cell_therapy, etc. | High | Should be 'drug' or 'combination'. |
| `specific_interventions`| String | Detailed intervention list | Text analysis | |
| `is_drug_trial` | Boolean | Includes drug component | High | Should be true. |
| `is_device_trial` | Boolean | Includes device component | Low | Should be false. |
| `is_cell_therapy` | Boolean | Cell therapy trial | Low | Should be false. |
| `route_of_administration`| Categorical | IV, intrathecal, etc. | High | Oral route may be preferred for chronic use. |
| `requires_surgery` | Boolean | Surgical procedure required | Low | Should be rare. |
| `home_use_capable` | Boolean | Can be used at home | High | Most oral drugs are. |
| `is_repurposed_drug` | Boolean | Repurposed medication | High | Repurposed drugs may have known safety profiles. |
| `combination_therapy`| Boolean | Multiple interventions | Medium | |

### 5. Drug-Specific Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `Primary Tested Drug: Mechanism Of Action` | Categorical | Drug mechanism | High | Key differentiator between drugs. |
| `Primary Tested Drug: Target` | Categorical | Drug target | High | Key differentiator between drugs. |
| `Primary Tested Drug: Therapeutic Class` | Categorical | Drug class | High | Key differentiator between drugs. |

### 6. Primary Outcome Measures

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `primary_endpoint_category`| Categorical | Functional, safety, biomarker | High | |
| `measures_alsfrs_r` | Boolean | ALSFRS-R measured | High | Gold standard functional outcome. |
| `alsfrs_r_as_primary` | Boolean | ALSFRS-R as primary endpoint | High | Indicates focus on function. |
| `measures_survival` | Boolean | Survival measured | High | Ultimate endpoint for a fatal disease. |
| `measures_respiratory`| Boolean | Respiratory function measured | High | |
| `measures_muscle_strength`| Boolean | Muscle strength measured | Medium | |
| `measures_quality_of_life`| Boolean | QoL measured | Medium | |
| `has_biomarker_endpoints`| Boolean | Biomarker outcomes | High | May indicate target engagement. |
| `has_pk_pd_endpoints` | Boolean | Pharmacokinetics measured | High | Crucial for drug trials. |
| `uses_patient_reported_outcomes`| Boolean | Patient-reported measures | Medium | |
| `num_primary_endpoints`| Numeric | Number of primary endpoints | Medium | |
| `num_secondary_endpoints`| Numeric | Number of secondary endpoints | Low | |

### 7. Trial Metadata and Complexity

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `title_length_words` | Numeric | Words in title | Low | |
| `title_has_phase` | Boolean | Phase mentioned in title | Low | |
| `title_has_acronym` | Boolean | Acronym in title | Low | |
| `num_inclusion_criteria`| Numeric | Number of inclusion criteria | Medium | |
| `num_exclusion_criteria`| Numeric | Number of exclusion criteria | Medium | |
| `num_treatment_arms` | Numeric | Number of treatment arms | Medium | |
| `complexity_score` | Numeric | Overall complexity rating | High | |
| `enrollment_difficulty`| Categorical | Easy, medium, hard | High | |

### 8. Trial Status and Results

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `Trial Status` | Categorical | Completed, terminated, etc. | High | |
| `Trial Results` | Categorical | Results availability | Medium | |
| `Actual Accrual (% of Target)`| Numeric | Enrollment success rate | High | |

### 9. Sponsor and Geography

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `Sponsor/Collaborator Type`| Categorical | Industry, academic, etc. | Medium | |
| `Sponsor/Collaborator: Parent HQ Country`| Categorical | Sponsor country | Medium | |
| `Trial Region` | Categorical | Geographic region | Medium | |
| `Countries Count` | Numeric | Number of countries | Medium | |
| `Reported Sites` | Numeric | Number of sites | Medium | |

### 10. Timeline Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `Enrollment Duration (Mos.)`| Numeric | Time to complete enrollment | High | |
| `Treatment Duration (Mos.)`| Numeric | Duration of treatment | Medium | |

### 11. Derived Features

| Feature | Type | Description | Expected Importance | Analysis Use |
|---|---|---|---|---|
| `reached_phase_3_plus`| Boolean | Target variable | N/A | Dependent variable |
