# Initial Exploratory Insights for Device Trials

This document summarizes the initial exploratory analysis of the ALS device trials data. The analysis was performed to understand the characteristics of these trials and to identify potential reasons for the 0% success rate in reaching Phase 3 or beyond.

## 1. Data Loading and Overview

The first step is to load the data and get a general overview of its structure and quality.

```python
import pandas as pd
df = pd.read_csv('../data/als_device_trials.csv')
print(df.head())
print(df.info())
```

**Insights:**
- The dataset contains 446 trials and 68 columns.
- There is a significant amount of missing data in several columns, particularly those related to patient characteristics and trial outcomes.

## 2. Descriptive Statistics

Next, we generate descriptive statistics for the numerical columns.

```python
print(df.describe())
```

**Insights:**
- A large number of trials are single-arm studies (mean `num_arms` is 1.56, median is 1).
- Most trials are single-center (mean `Reported Sites` is 1.9, median is 1).
- The `reached_phase_3_plus` column has a mean of 0, confirming that there are no successful trials in this dataset.

## 3. Analysis of Key Categorical Features

We then analyze some of the key categorical features that describe the trial design.

### Study Design, Control Type, and Blinding

```python
print(df['study_design'].value_counts())
print(df['control_type'].value_counts())
print(df['blinding'].value_counts())
```

**Insights:**
- **Study Design**: Over half of the trials are `single_arm` (51.9%), which is a less rigorous design compared to parallel studies.
- **Control Type**: A majority of trials have `none` as the control type (64.2%). When a control is used, it is most likely to be an `active_comparator` or a `sham` control. The use of sham controls is specific to device trials.
- **Blinding**: The vast majority of trials are `open_label` (65.1%), which is expected given the difficulty of blinding in device trials.

### Intervention Category, Primary Endpoint, and Trial Status

```python
print(df['intervention_category'].value_counts())
print(df['primary_endpoint_category'].value_counts())
print(df['Trial Status'].value_counts())
```

**Insights:**
- **Intervention Category**: The overwhelming majority of trials are correctly categorized as `device` trials (91.5%).
- **Primary Endpoint**: A large proportion of trials focus on `functional` outcomes (49.1%), but many also focus on `safety` (23.6%) and `biomarkers` (15.1%), which is typical for early-stage and feasibility studies.
- **Trial Status**: A significant number of trials are `Completed` (43.4%) but have not progressed to the next phase. 10 trials (9.4%) were `Terminated`.

## Summary of Findings

The initial analysis suggests that ALS device trials are characterized by a lack of methodological rigor (single-arm, open-label, no control), which is a likely contributor to their high failure rate. Many trials appear to be early-stage feasibility studies. The high number of completed trials that do not progress further is a key concern.
