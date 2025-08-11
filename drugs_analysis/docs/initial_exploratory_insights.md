# Initial Exploratory Insights for Drug Trials

This document summarizes the initial exploratory analysis of the ALS drug trials data. The analysis was performed to understand the characteristics of these trials and to identify factors that differentiate successful from unsuccessful trials.

## 1. Data Loading and Overview

The first step is to load the data and get a general overview of its structure and quality.

```python
import pandas as pd
df = pd.read_csv('../data/als_drug_trials.csv')
print(df.head())
print(df.info())
```

**Insights:**
- The dataset contains 16,427 trials and 68 columns.
- The data quality is better than for the device trials, but there is still a significant amount of missing data in some columns.

## 2. Descriptive Statistics (Successful vs. Unsuccessful)

Next, we generate descriptive statistics for the numerical columns, separating the data for successful and unsuccessful trials.

```python
successful_trials = df[df['reached_phase_3_plus'] == 1]
unsuccessful_trials = df[df['reached_phase_3_plus'] == 0]
print('Successful Trials Descriptive Statistics:')
print(successful_trials.describe())
print('\nUnsuccessful Trials Descriptive Statistics:')
print(unsuccessful_trials.describe())
```

**Insights:**
- **Number of Sites**: Successful trials are significantly larger, with a mean of 36 reported sites, compared to only 6 for unsuccessful trials.
- **Duration**: Successful trials tend to be longer (mean study duration of 60 weeks vs. 45 weeks).
- **Number of Arms**: Successful trials have a more consistent number of arms, with less variability than unsuccessful trials.

## 3. Analysis of Key Categorical Features (Successful vs. Unsuccessful)

We then analyze some of the key categorical features that describe the trial design, comparing successful and unsuccessful trials.

### Study Design, Control Type, and Blinding

```python
print('Successful Trials Study Design:')
print(successful_trials['study_design'].value_counts(normalize=True))
print('\nUnsuccessful Trials Study Design:')
print(unsuccessful_trials['study_design'].value_counts(normalize=True))

print('\nSuccessful Trials Control Type:')
print(successful_trials['control_type'].value_counts(normalize=True))
print('\nUnsuccessful Trials Control Type:')
print(unsuccessful_trials['control_type'].value_counts(normalize=True))

print('\nSuccessful Trials Blinding:')
print(successful_trials['blinding'].value_counts(normalize=True))
print('\nUnsuccessful Trials Blinding:')
print(unsuccessful_trials['blinding'].value_counts(normalize=True))
```

**Insights:**
- **Rigor is Key**: The analysis reveals a strong correlation between trial success and the rigor of the study design.
- **Study Design**: Successful trials are much more likely to be `parallel` design (70% vs. 45%) and less likely to be `single_arm` (9% vs. 27%).
- **Control Type**: Successful trials are overwhelmingly `placebo` controlled (67% vs. 37%).
- **Blinding**: Successful trials are predominantly `double_blind` (66% vs. 34%).

### Mechanism of Action

```python
print('Successful Trials Mechanism Of Action:')
print(successful_trials['Primary Tested Drug: Mechanism Of Action'].value_counts().nlargest(10))
print('\nUnsuccessful Trials Mechanism Of Action:')
print(unsuccessful_trials['Primary Tested Drug: Mechanism Of Action'].value_counts().nlargest(10))
```

**Insights:**
- The analysis of the mechanism of action is hampered by poor data quality, with "Unidentified pharmacological activity" being the most frequent category in both groups.
- "Free radical scavenger; Apoptosis stimulant; Apoptosis inhibitor" (corresponding to Edaravone) is prominent in both successful and unsuccessful trials.

## Summary of Findings

The initial analysis of the drug trials data provides a clear and actionable insight: **the rigor of the trial design is a key factor in success.** Successful trials are characterized by being parallel, placebo-controlled, double-blind, and multi-center. This suggests that adherence to high-quality trial design principles is crucial for increasing the chances of success in ALS drug development.

