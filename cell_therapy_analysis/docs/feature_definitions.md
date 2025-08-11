# Feature Definitions and Analysis Framework

## Overview
This document provides comprehensive definitions for all features in the cell therapy dataset and outlines their expected importance in predicting trial success.

## Feature Categories

### 1. Trial Identification and Basic Info

| Feature | Type | Description | Analysis Priority |
|---------|------|-------------|------------------|
| `trial_id` | String | Unique identifier | Exclude from analysis |
| `trial_title` | String | Full trial title | Text analysis only |
| `phase` | Categorical | Original phase designation | Context only (target derived from this) |

### 2. Trial Design Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `study_design` | Categorical | Parallel, crossover, single-arm | High | Parallel designs may be more rigorous |
| `num_arms` | Numeric | Number of treatment arms | Medium | Fewer arms = simpler, more focused |
| `control_type` | Categorical | Placebo, active_comparator, none | High | Controls indicate rigor |
| `blinding` | Categorical | Double, single, open-label | High | Blinding reduces bias |
| `randomization` | Categorical | Randomized vs non-randomized | High | Randomization is gold standard |
| `is_multicenter` | Boolean | Single vs multiple sites | High | Multi-center = broader support |
| `has_extension_phase` | Boolean | Extension study available | Medium | Extensions indicate promise |
| `is_dose_escalation` | Boolean | Dose escalation study | Medium | May indicate early phase |
| `study_duration_weeks` | Numeric | Total study duration | Medium | Longer studies may show effects |

### 3. Patient Population Characteristics

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `min_age` | Numeric | Minimum age requirement | Medium | Age restrictions affect generalizability |
| `max_age` | Numeric | Maximum age requirement | Medium | Wider range may be better |
| `min_alsfrs_r_score` | Numeric | Minimum ALSFRS-R score | High | Higher score = earlier disease |
| `min_fvc_percent` | Numeric | Minimum forced vital capacity | High | Respiratory function critical |
| `requires_genetic_testing` | Boolean | Genetic testing required | Medium | May indicate targeted approach |
| `bulbar_onset_allowed` | Boolean | Bulbar onset patients included | Medium | Inclusion shows broader applicability |
| `requires_riluzole_stable` | Boolean | Stable riluzole required | Low | Standard background therapy |
| `requires_caregiver` | Boolean | Caregiver requirement | Low | Practical consideration |
| `allows_ventilation` | Boolean | Ventilated patients allowed | Medium | More severe disease |
| `pregnancy_excluded` | Boolean | Pregnancy exclusion | Low | Standard safety measure |
| `disease_stage_requirement` | Categorical | Early, any, etc. | High | Disease stage affects outcomes |
| `symptom_duration_max_months` | Numeric | Maximum symptom duration | Medium | Earlier intervention may be better |

### 4. Treatment and Intervention Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `intervention_category` | Categorical | Drug, device, cell_therapy, etc. | High | Different mechanisms of action |
| `specific_interventions` | String | Detailed intervention list | Text analysis | May reveal patterns |
| `is_drug_trial` | Boolean | Includes drug component | Medium | Combined approaches |
| `is_device_trial` | Boolean | Includes device component | Medium | Delivery mechanism |
| `is_cell_therapy` | Boolean | Cell therapy trial | Context | All should be True |
| `route_of_administration` | Categorical | IV, intrathecal, etc. | High | Route affects efficacy |
| `requires_surgery` | Boolean | Surgical procedure required | Medium | Indicates invasiveness |
| `home_use_capable` | Boolean | Can be used at home | Low | Convenience factor |
| `is_repurposed_drug` | Boolean | Repurposed medication | Low | Most not applicable |
| `combination_therapy` | Boolean | Multiple interventions | Medium | Combinations may be synergistic |

### 5. Primary Outcome Measures

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `primary_endpoint_category` | Categorical | Functional, safety, biomarker | High | Functional endpoints more meaningful |
| `measures_alsfrs_r` | Boolean | ALSFRS-R measured | High | Gold standard outcome |
| `alsfrs_r_as_primary` | Boolean | ALSFRS-R as primary endpoint | High | Shows confidence in intervention |
| `measures_survival` | Boolean | Survival measured | Medium | Ultimate endpoint |
| `measures_respiratory` | Boolean | Respiratory function measured | High | Critical for ALS |
| `measures_muscle_strength` | Boolean | Muscle strength measured | Medium | Functional assessment |
| `measures_quality_of_life` | Boolean | QoL measured | Low | Subjective endpoint |
| `has_biomarker_endpoints` | Boolean | Biomarker outcomes | Medium | Mechanistic understanding |
| `has_pk_pd_endpoints` | Boolean | Pharmacokinetics measured | Low | Mainly for drugs |
| `uses_patient_reported_outcomes` | Boolean | Patient-reported measures | Low | Subjective |
| `num_primary_endpoints` | Numeric | Number of primary endpoints | Medium | Fewer = more focused |
| `num_secondary_endpoints` | Numeric | Number of secondary endpoints | Low | Exploratory |

### 6. Trial Metadata and Complexity

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `title_length_words` | Numeric | Words in title | Low | May reflect complexity |
| `title_has_phase` | Boolean | Phase mentioned in title | Low | Descriptive |
| `title_has_acronym` | Boolean | Acronym in title | Low | May indicate branding |
| `num_inclusion_criteria` | Numeric | Number of inclusion criteria | Medium | More criteria = more selective |
| `num_exclusion_criteria` | Numeric | Number of exclusion criteria | Medium | More exclusions = more selective |
| `num_treatment_arms` | Numeric | Number of treatment arms | Medium | Same as num_arms |
| `complexity_score` | Numeric | Overall complexity rating | High | Optimal complexity level |
| `enrollment_difficulty` | Categorical | Easy, medium, hard | High | Easier enrollment = better execution |

### 7. Trial Status and Results

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `Trial Status` | Categorical | Completed, terminated, etc. | High | Completion indicates feasibility |
| `Trial Results` | Categorical | Results availability | Medium | Results indicate transparency |
| `Actual Accrual (% of Target)` | Numeric | Enrollment success rate | High | Full enrollment critical |

### 8. Sponsor and Geography

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `Sponsor/Collaborator Type` | Categorical | Industry, academic, etc. | Medium | Industry may have more resources |
| `Sponsor/Collaborator: Parent HQ Country` | Categorical | Sponsor country | Medium | Regional expertise differences |
| `Trial Region` | Categorical | Geographic region | Medium | Infrastructure differences |
| `Countries Count` | Numeric | Number of countries | Medium | International = more robust |
| `Reported Sites` | Numeric | Number of sites | Medium | More sites = broader reach |

### 9. Drug-Specific Features (if applicable)

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `Primary Tested Drug: Mechanism Of Action` | Categorical | Drug mechanism | High | Specific mechanisms may work better |
| `Primary Tested Drug: Target` | Categorical | Drug target | High | Certain targets more promising |
| `Primary Tested Drug: Therapeutic Class` | Categorical | Drug class | Medium | Class-specific effects |

### 10. Timeline Features

| Feature | Type | Description | Expected Importance | Hypothesis |
|---------|------|-------------|-------------------|------------|
| `Enrollment Duration (Mos.)` | Numeric | Time to complete enrollment | High | Faster enrollment = better feasibility |
| `Treatment Duration (Mos.)` | Numeric | Duration of treatment | Medium | Longer treatment may show effects |

### 11. Derived Features

| Feature | Type | Description | Expected Importance | Analysis Use |
|---------|------|-------------|-------------------|--------------|
| `reached_phase_3_plus` | Boolean | Target variable | N/A | Dependent variable |

## Feature Analysis Strategy

### High Priority Features (Expected Strong Association)
1. `primary_endpoint_category` - Functional vs safety focus
2. `measures_alsfrs_r` - Gold standard outcome
3. `alsfrs_r_as_primary` - Confidence indicator
4. `study_design` - Rigor of design
5. `control_type` - Presence of controls
6. `blinding` - Bias reduction
7. `is_multicenter` - Scale and support
8. `min_alsfrs_r_score` - Disease severity
9. `min_fvc_percent` - Respiratory function
10. `enrollment_difficulty` - Feasibility

### Medium Priority Features
- Patient population characteristics
- Trial complexity measures
- Geographic and sponsor factors
- Timeline and enrollment metrics

### Low Priority Features
- Title characteristics
- Patient-reported outcomes
- Convenience factors
- Standard safety measures

## Missing Data Expectations

### Expected High Missingness (>20%)
- Biomarker-specific scores (ALSFRS-R, FVC)
- Drug mechanism details
- Exact enrollment timelines

### Expected Low Missingness (<5%)
- Basic trial design features
- Primary endpoint information
- Trial status

## Statistical Considerations by Feature Type

### Continuous Variables
- Check for normality and outliers
- Use non-parametric tests given small sample sizes
- Report effect sizes with confidence intervals

### Categorical Variables
- Use Fisher's exact test for small expected frequencies
- Combine sparse categories if necessary
- Calculate odds ratios for interpretability

### Text Variables
- Extract key terms and concepts
- Create binary indicators for important keywords
- Consider sentiment or length metrics

## Domain Expert Validation

### Features Requiring Expert Input
1. Clinical significance of biomarker thresholds
2. Importance of specific intervention types
3. Regional differences in trial conduct
4. Timeline benchmarks for cell therapy

### Validation Process
- Review feature definitions with ALS researchers
- Validate hypotheses with clinical experts
- Confirm practical significance thresholds
- Update importance rankings based on feedback

---

*Document Version: 1.0*  
*Created: 2025-08-05*  
*Expert Review: Pending*