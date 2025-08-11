# Feature Definitions and Analysis Framework for Device Trials

## Overview
This document provides comprehensive definitions for all features in the device trials dataset and outlines their expected importance in understanding the landscape of these trials.

## Feature Categories

### 1. Trial Identification and Basic Info

| Feature | Type | Description | Analysis Priority |
|---|---|---|---|
| `trial_id` | String | Unique identifier | Exclude from analysis |
| `trial_title` | String | Full trial title | Text analysis only |
| `phase` | Categorical | Original phase designation | High |

### 2. Trial Design Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `study_design` | Categorical | Parallel, crossover, single-arm | High | Single-arm or feasibility studies may be prevalent. |
| `num_arms` | Numeric | Number of treatment arms | Medium | Might be low for device trials. |
| `control_type` | Categorical | Placebo, active_comparator, none | High | Sham controls are important for devices. |
| `blinding` | Categorical | Double, single, open-label | High | Blinding can be challenging for devices. |
| `randomization` | Categorical | Randomized vs non-randomized | High | Randomization is key for rigor. |
| `is_multicenter` | Boolean | Single vs multiple sites | Medium | May indicate the scale of the trial. |
| `has_extension_phase` | Boolean | Extension study available | Medium | Might be rare if trials are terminated early. |
| `is_dose_escalation` | Boolean | Dose escalation study | Low | Less common for devices than for drugs. |
| `study_duration_weeks`| Numeric | Total study duration | Medium | Varies greatly depending on the device. |

### 3. Patient Population Characteristics

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `min_age` | Numeric | Minimum age requirement | Medium | |
| `max_age` | Numeric | Maximum age requirement | Medium | |
| `min_alsfrs_r_score` | Numeric | Minimum ALSFRS-R score | High | Defines the patient population's baseline. |
| `min_fvc_percent` | Numeric | Minimum forced vital capacity | High | Crucial for respiratory device trials. |
| `requires_genetic_testing`| Boolean | Genetic testing required | Low | Less common for device trials. |
| `bulbar_onset_allowed` | Boolean | Bulbar onset patients included | Medium | Important for devices targeting speech or swallowing. |
| `requires_riluzole_stable`| Boolean | Stable riluzole required | Low | |
| `requires_caregiver` | Boolean | Caregiver requirement | Medium | May be important for home-use devices. |
| `allows_ventilation` | Boolean | Ventilated patients allowed | High | Defines the target population's respiratory status. |
| `pregnancy_excluded` | Boolean | Pregnancy exclusion | Low | Standard. |
| `disease_stage_requirement`| Categorical | Early, any, etc. | High | |
| `symptom_duration_max_months`| Numeric | Maximum symptom duration | Medium | |

### 4. Treatment and Intervention Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `intervention_category`| Categorical | Drug, device, cell_therapy, etc. | High | Key to sub-grouping device trials. |
| `specific_interventions`| String | Detailed intervention list | High | Will reveal the specific devices being tested. |
| `is_drug_trial` | Boolean | Includes drug component | Low | Should be false. |
| `is_device_trial` | Boolean | Includes device component | High | Should be true. |
| `is_cell_therapy` | Boolean | Cell therapy trial | Low | Should be false. |
| `route_of_administration`| Categorical | IV, intrathecal, etc. | Low | Often not applicable to devices. |
| `requires_surgery` | Boolean | Surgical procedure required | High | A major factor in device trial complexity and risk. |
| `home_use_capable` | Boolean | Can be used at home | High | Important for usability and adoption. |
| `is_repurposed_drug` | Boolean | Repurposed medication | Low | Not applicable. |
| `combination_therapy`| Boolean | Multiple interventions | Medium | Might be combined with other therapies. |

### 5. Primary Outcome Measures

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `primary_endpoint_category`| Categorical | Functional, safety, biomarker | High | Safety and feasibility may be common endpoints. |
| `measures_alsfrs_r` | Boolean | ALSFRS-R measured | High | A standard measure of function. |
| `alsfrs_r_as_primary` | Boolean | ALSFRS-R as primary endpoint | High | Indicates a focus on functional improvement. |
| `measures_survival` | Boolean | Survival measured | Medium | May be less common in early-stage device trials. |
| `measures_respiratory` | Boolean | Respiratory function measured | High | Critical for many ALS patients. |
| `measures_muscle_strength`| Boolean | Muscle strength measured | Medium | |
| `measures_quality_of_life`| Boolean | QoL measured | Medium | Important for patient-centric outcomes. |
| `has_biomarker_endpoints`| Boolean | Biomarker outcomes | Medium | |
| `has_pk_pd_endpoints` | Boolean | Pharmacokinetics measured | Low | Not applicable. |
| `uses_patient_reported_outcomes`| Boolean | Patient-reported measures | Medium | |
| `num_primary_endpoints`| Numeric | Number of primary endpoints | Medium | |
| `num_secondary_endpoints`| Numeric | Number of secondary endpoints | Low | |

### 6. Trial Metadata and Complexity

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `title_length_words` | Numeric | Words in title | Low | |
| `title_has_phase` | Boolean | Phase mentioned in title | Low | |
| `title_has_acronym` | Boolean | Acronym in title | Low | |
| `num_inclusion_criteria`| Numeric | Number of inclusion criteria | Medium | Reflects the selectivity of the trial. |
| `num_exclusion_criteria`| Numeric | Number of exclusion criteria | Medium | Reflects the selectivity of the trial. |
| `num_treatment_arms` | Numeric | Number of treatment arms | Medium | |
| `complexity_score` | Numeric | Overall complexity rating | High | |
| `enrollment_difficulty`| Categorical | Easy, medium, hard | High | |

### 7. Trial Status and Results

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `Trial Status` | Categorical | Completed, terminated, etc. | High | Understanding why trials are terminated is key. |
| `Trial Results` | Categorical | Results availability | Medium | |
| `Actual Accrual (% of Target)`| Numeric | Enrollment success rate | High | |

### 8. Sponsor and Geography

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `Sponsor/Collaborator Type`| Categorical | Industry, academic, etc. | Medium | |
| `Sponsor/Collaborator: Parent HQ Country`| Categorical | Sponsor country | Medium | |
| `Trial Region` | Categorical | Geographic region | Medium | |
| `Countries Count` | Numeric | Number of countries | Medium | |
| `Reported Sites` | Numeric | Number of sites | Medium | |

### 9. Timeline Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---|---|---|---|---|
| `Enrollment Duration (Mos.)`| Numeric | Time to complete enrollment | High | |
| `Treatment Duration (Mos.)`| Numeric | Duration of treatment | Medium | |

### 10. Derived Features

| Feature | Type | Description | Expected Importance | Analysis Use |
|---|---|---|---|---|
| `reached_phase_3_plus`| Boolean | Target variable | N/A | All values are 0. |
