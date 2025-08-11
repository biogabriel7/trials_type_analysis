# Statistical Framework for Drug Trial Analysis

## Overview

This document details the statistical methods and considerations for analyzing drug trials in ALS, with special attention to the challenges posed by class imbalance.

## Dataset Characteristics

- **Total Sample Size**: 16,427 trials
- **Success Group**: 70 trials (0.43%)
- **Failure Group**: 16,357 trials (99.57%)
- **Feature Count**: 68 variables
- **Missing Data**: Variable by feature

## Statistical Challenges

### 1. Class Imbalance
- **Extreme Imbalance**: ~234:1 ratio (failure:success)
- **Baseline Rate**: 0.43% success rate affects interpretation.
- **Comparison Metrics**: Traditional accuracy metrics for predictive models can be misleading. The focus will be on explanatory analysis.

### 2. Multiple Comparisons
- **68 Features**: Risk of Type I errors increases with multiple tests.
- **Family-wise Error Rate**: Need to control the false positive rate.

## Statistical Methods by Data Type

### Continuous Variables

#### Descriptive Statistics
- **Central Tendency**: Mean, median.
- **Dispersion**: Standard deviation, IQR, range.
- **Distribution**: Shapiro-Wilk test for normality.

#### Comparative Tests
- **Primary Test**: Mann-Whitney U (Wilcoxon rank-sum test).
  - **Rationale**: Non-parametric, robust to outliers and non-normality, suitable for imbalanced data.

- **Effect Size**: Multiple measures for robustness.
  - **Cohen's d**: (mean₁ - mean₂) / pooled_sd
  - **Cliff's Delta**: Non-parametric effect size.

### Categorical Variables

#### Descriptive Statistics
- **Frequency Tables**: Count and percentage for each category.
- **Cross-tabulations**: 2x2 tables for binary outcomes.

#### Comparative Tests
- **Primary Test**: Chi-squared test or Fisher's Exact Test.
  - **Rationale**: Fisher's test is ideal for small expected frequencies, which might occur even with a larger overall sample size due to the extreme imbalance.

#### Effect Size Measures
- **Odds Ratio (OR)**: With 95% Confidence Intervals.
- **Cramér's V**: For strength of association.

## Multiple Comparisons Correction

### Method: Benjamini-Hochberg Procedure
- **False Discovery Rate (FDR)**: To control the expected proportion of false positives.

### Reporting Strategy
- Report raw p-values with FDR-adjusted values.
- Flag significant results after correction.

## Feature Importance Ranking

### Scoring System
For each feature, calculate a composite score:

**Score = |Effect Size| × (1 - p_value)**

Where:
- **Effect Size**: Cliff's δ for continuous, Cramér's V for categorical.
- **p_value**: Raw p-value from the comparative test.

## Missing Data Handling

### Analysis Strategy
1.  **Pattern Analysis**: Identify missingness patterns.
2.  **Complete Case Analysis**: Primary analysis on complete cases.
3.  **Sensitivity Analysis**: Consider multiple imputation if missingness is high for key variables.

## Validation and Robustness Checks

### Bootstrap Analysis
- **Resampling**: Use bootstrapping to generate confidence intervals for effect sizes to check for stability.

### Sensitivity Analysis
- **Outlier Influence**: Remove extreme values and re-analyze to see the impact on results.

## Reporting Standards

- Sample sizes for all comparisons.
- Test statistics with degrees of freedom.
- Raw and adjusted p-values.
- Effect sizes with confidence intervals.
- Assumptions checked and documented.
- Missing data handling described.

## Software and Implementation

- **Python**: `scipy.stats`, `statsmodels`.
- **R**: Base stats.
