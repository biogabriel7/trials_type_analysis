# Statistical Framework for Cell Therapy Analysis

## Overview

This document details the statistical methods and considerations for analyzing cell therapy trials in ALS, with special attention to the challenges posed by small sample sizes and class imbalance.

## Dataset Characteristics

- **Total Sample Size**: 97 trials
- **Success Group**: 5 trials (5.2%)
- **Failure Group**: 92 trials (94.8%)
- **Feature Count**: 68 variables
- **Missing Data**: Variable by feature

## Statistical Challenges

### 1. Small Sample Size Issues
- **Low Statistical Power**: With only 5 successful trials, power to detect differences is limited
- **Large Confidence Intervals**: Estimates will have wide uncertainty bounds
- **Sensitive to Outliers**: Single observations can heavily influence results

### 2. Class Imbalance
- **Extreme Imbalance**: 18.4:1 ratio (failure:success)
- **Baseline Rate**: 5.2% success rate affects interpretation
- **Comparison Metrics**: Traditional accuracy metrics may be misleading

### 3. Multiple Comparisons
- **68 Features**: Risk of Type I errors increases with multiple tests
- **Family-wise Error Rate**: Need to control false positive rate
- **Effect Size vs Significance**: Focus on practical significance

## Statistical Methods by Data Type

### Continuous Variables

#### Descriptive Statistics
- **Central Tendency**: Mean, median (report both due to potential skewness)
- **Dispersion**: Standard deviation, IQR, range
- **Distribution**: Shapiro-Wilk test for normality (if n ≥ 3 per group)

#### Comparative Tests
- **Primary Test**: Mann-Whitney U (Wilcoxon rank-sum test)
  - **Rationale**: Non-parametric, robust to small samples and outliers
  - **Assumptions**: Independent observations, ordinal data
  - **Output**: U-statistic, z-score, p-value

- **Effect Size**: Multiple measures for robustness
  - **Cohen's d**: (mean₁ - mean₂) / pooled_sd
  - **Cliff's Delta**: Non-parametric effect size
  - **Rank-biserial correlation**: r = 1 - (2U)/(n₁×n₂)

#### Interpretation Guidelines
| Effect Size (Cliff's δ) | Interpretation |
|-------------------------|----------------|
| \|δ\| < 0.147          | Negligible     |
| 0.147 ≤ \|δ\| < 0.33   | Small          |
| 0.33 ≤ \|δ\| < 0.474   | Medium         |
| \|δ\| ≥ 0.474          | Large          |

### Categorical Variables

#### Descriptive Statistics
- **Frequency Tables**: Count and percentage for each category
- **Cross-tabulations**: 2×2 tables for binary outcomes
- **Missing Data**: Count and handle appropriately

#### Comparative Tests
- **Primary Test**: Fisher's Exact Test
  - **Rationale**: Exact p-values for small expected frequencies
  - **Assumptions**: Independent observations, fixed marginals
  - **Output**: Odds ratio, 95% CI, exact p-value

- **Alternative**: Chi-square test (if expected frequencies ≥ 5)
  - **Yates Correction**: For 2×2 tables with small samples
  - **Output**: χ² statistic, degrees of freedom, p-value

#### Effect Size Measures
- **Odds Ratio (OR)**: exp(ln(ad/bc))
  - **Interpretation**: OR > 1 indicates higher odds in success group
  - **95% Confidence Intervals**: Include uncertainty
- **Cramér's V**: √(χ²/(n×min(r-1,c-1)))
  - **Range**: 0 to 1, higher values indicate stronger association

### Mixed and Ordinal Variables

- **Ordinal Data**: Treat as continuous if ≥5 levels, otherwise categorical
- **Binary Data**: Use as categorical
- **Sparse Categories**: Combine levels if necessary (document decisions)

## Multiple Comparisons Correction

### Method: Benjamini-Hochberg Procedure
- **False Discovery Rate (FDR)**: Control expected proportion of false positives
- **Procedure**: 
  1. Order p-values: p₁ ≤ p₂ ≤ ... ≤ pₘ
  2. Find largest k: pₖ ≤ (k/m) × α
  3. Reject H₀ for all i ≤ k

### Reporting Strategy
- **Primary**: Report raw p-values with FDR-adjusted values
- **Secondary**: Flag significant results after correction
- **Transparency**: Document all tests performed

## Feature Importance Ranking

### Scoring System
For each feature, calculate a composite score:

**Score = |Effect Size| × (1 - p_value) × Domain_Weight**

Where:
- **Effect Size**: Cliff's δ for continuous, Cramér's V for categorical
- **p_value**: Raw p-value from comparative test
- **Domain_Weight**: 1.0 (uniform weighting unless expert input available)

### Ranking Categories
1. **High Importance**: Score ≥ 0.7
2. **Medium Importance**: 0.4 ≤ Score < 0.7
3. **Low Importance**: 0.2 ≤ Score < 0.4
4. **Minimal Importance**: Score < 0.2

## Power Analysis and Sample Size Considerations

### Post-hoc Power Analysis
- **For Continuous Variables**: Calculate power for detecting medium effects (d = 0.5)
- **For Categorical Variables**: Power for detecting OR = 3.0
- **Interpretation**: Document what effect sizes we can reliably detect

### Confidence Interval Interpretation
Given small sample sizes, focus on:
- **Width of CIs**: Indicates precision of estimates
- **Practical Significance**: Effect sizes meaningful in clinical context
- **Overlap Assessment**: Degree of separation between groups

## Missing Data Handling

### Analysis Strategy
1. **Pattern Analysis**: Identify missingness patterns (MCAR, MAR, MNAR)
2. **Complete Case Analysis**: Primary analysis on complete cases
3. **Sensitivity Analysis**: Multiple imputation if >10% missing

### Imputation Methods (if needed)
- **Continuous Variables**: Multiple imputation by chained equations (MICE)
- **Categorical Variables**: Mode imputation or MICE
- **Documentation**: Report imputation assumptions and methods

## Validation and Robustness Checks

### Bootstrap Analysis
- **Resampling**: 1000 bootstrap samples
- **Confidence Intervals**: Bootstrap percentile method
- **Stability**: Check consistency of effect size estimates

### Sensitivity Analysis
- **Outlier Influence**: Remove extreme values and re-analyze
- **Alternative Tests**: Compare results across different statistical tests
- **Subgroup Analysis**: If sufficient data, stratify by key variables

## Reporting Standards

### Statistical Reporting Checklist
- [ ] Sample sizes for all comparisons
- [ ] Test statistics with degrees of freedom
- [ ] Raw and adjusted p-values
- [ ] Effect sizes with confidence intervals
- [ ] Assumptions checked and documented
- [ ] Missing data handling described
- [ ] Multiple comparisons addressed

### Result Interpretation Framework
1. **Statistical Significance**: p < 0.05 after FDR correction
2. **Practical Significance**: Effect size in meaningful range
3. **Clinical Relevance**: Findings applicable to trial design
4. **Uncertainty**: Acknowledge limitations and confidence intervals

## Software and Implementation

### Recommended Tools
- **Python**: scipy.stats, statsmodels
- **R**: Base stats, exact2x2, coin packages
- **Validation**: Cross-check results between tools

### Code Documentation
- **Reproducibility**: All analyses fully scripted
- **Version Control**: Track analysis versions
- **Comments**: Extensive documentation of decisions

## Quality Assurance

### Verification Steps
1. **Data Integrity**: Verify data loading and filtering
2. **Test Selection**: Confirm appropriate statistical tests
3. **Calculation Accuracy**: Hand-verify key calculations
4. **Interpretation**: Review conclusions for logical consistency

### Peer Review
- **Statistical Methods**: Expert review of approach
- **Code Review**: Independent verification of implementation
- **Results Validation**: Cross-check findings

## Limitations and Caveats

### Statistical Limitations
- **Small Sample Size**: Limited power and precision
- **Multiple Testing**: Risk of false discoveries
- **Observational Data**: Cannot infer causation

### Interpretation Caveats
- **Generalizability**: Results specific to this dataset
- **Temporal Effects**: Trials span different time periods
- **Selection Bias**: Successful trials may differ systematically

### Recommendations for Future Analysis
- **Larger Samples**: Combine with other datasets if possible
- **Longitudinal Analysis**: Track trials over time
- **External Validation**: Test findings in independent datasets

---

*Document Version: 1.0*  
*Created: 2025-08-05*  
*Statistical Methods Review: Pending*