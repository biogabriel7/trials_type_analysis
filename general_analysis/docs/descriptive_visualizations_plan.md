## Descriptive Visualizations Plan (R)

**Goal**: Produce static PDF visualizations describing ALS clinical trials (phase counts, enrollment sizes/timelines, sex distribution, single vs combination therapy, etc.). All figures saved as PDF under `general_analysis/visualizations/R`.

### Data source
- File: `nlp_preprocessing/post_processed_data/trial_features_post_process_enriched.csv`
- Key fields used: `phase`, `target_accrual`, `actual_accrual`, `actual_accrual_pct_of_target`, `enrollment_duration_months`, `patient_gender`, `combination_therapy`, `intervention_category`, `is_drug_trial`, `is_device_trial`, `is_cell_therapy`, `start_date`, `enrollment_close_date`, `trial_region`, `countries_count`.

### Output policy
- Format: PDF only.
- Directory: `/Users/gabrielduarte/Documents/GitHub/SaezAtienzar/trials_type_analysis/general_analysis/visualizations/R`.
- File naming convention: `viz_<short-topic>.pdf` (e.g., `viz_trials_by_phase.pdf`).

### Environment (R)
- Packages: `tidyverse` (dplyr, ggplot2, readr, tidyr), `lubridate`, `janitor`, `scales`, optionally `ggrepel`.
- Set a minimal theme (e.g., `theme_minimal()`), consistent fonts, and fixed color palette.

### Data loading and normalization
1) Read CSV with `readr::read_csv()`; let `readr` infer types; convert where needed.
2) Trim/standardize categorical text (e.g., `phase`, `patient_gender`).
3) Derived fields:
   - `trial_type`: prefer `intervention_category` if present; else derive from booleans (`is_drug_trial`, `is_device_trial`, `is_cell_therapy` → `drug`/`device`/`cell_therapy`/`unknown`).
   - `single_vs_combo`: `ifelse(combination_therapy, "combination", "single")` with `NA` handled.
   - `enrollment_duration_months_final`: use `enrollment_duration_months` if non-missing; otherwise compute `interval(month(start_date), month(enrollment_close_date))` via `lubridate` (guard invalid/partial dates) and convert to months.
   - `phase_clean`: factor with ordered levels: `feasibility`, `phase_1`, `phase_1_2`, `phase_2`, `phase_2_3`, `phase_3`, `phase_4`, `not_specified/other`.
   - `gender_clean`: map to `Male`, `Female`, `Both`, `Unspecified`.

4) Missing-data handling:
   - For plots, drop `NA` by default unless stated; annotate `n` used and `NA` count in captions.
   - For skewed numeric distributions, consider winsorizing at 99th percentile for visualization only (report in caption if applied).

### Figures to produce (in order)
Note: device trials will be excluded from all figures (unless stated otherwise).
1) Trials by phase
   - Metric: count of trials per `phase_clean`.
   - Plot: bar chart (ordered by phase), show counts and share labels.
   - Save: `viz_trials_by_phase.pdf`.

2) Target enrollment size distribution
   - Metric: distribution of `target_accrual` (and separately `actual_accrual`).
   - Plot: histogram with appropriate binning; show median and IQR; optionally log10 x-axis for heavy tail.
   - Save: `viz_target_accrual_hist.pdf`, `viz_actual_accrual_hist.pdf`.

3) Enrollment performance vs target
   - Metric: `actual_accrual_pct_of_target` distribution and `actual_accrual` vs `target_accrual` scatter.
   - Plots: (a) histogram of percent-of-target; (b) scatter with y=x reference; optionally color by `phase_clean`.
   - Save: `viz_pct_of_target_hist.pdf`, `viz_actual_vs_target_scatter.pdf`.

4) Enrollment duration
   - Metric: `enrollment_duration_months_final` distribution; compare across `phase_clean`.
   - Plots: histogram (overall) and boxplot by phase.
   - Save: `viz_enrollment_duration_hist.pdf`, `viz_enrollment_duration_by_phase_box.pdf`.

5) Patient gender distribution
   - Metric: count by `gender_clean`.
   - Plot: bar chart; optionally faceted by `phase_clean`.
   - Save: `viz_gender_distribution.pdf` (and `viz_gender_by_phase.pdf` if faceted).

6) Single vs combination therapy
   - Metric: count by `single_vs_combo`.
   - Plot: bar chart; optionally stacked by `trial_type` or `phase_clean`.
   - Save: `viz_single_vs_combo.pdf` (and variants if stratified).

7) Trial type mix (context)
   - Metric: count by `trial_type`.
   - Plot: bar chart; optional facet by `phase_clean`.
   - Save: `viz_trial_type_mix.pdf`.

### Table outputs (optional but recommended)
- Save a compact summary table with key descriptive stats to CSV under `general_analysis/exports`:
  - Phase counts; median/IQR of `target_accrual`, `actual_accrual`, `enrollment_duration_months_final`; gender distribution; single vs combo counts.

### Reproducible script layout
- Script path: `general_analysis/scripts/R/descriptive_analysis.R`.
- Structure:
  1) Setup (libraries, options), output dir creation.
  2) Load + clean + derive fields.
  3) Helper: `save_pdf(width, height, filename, plot_expr)` wrapper around `ggsave()`.
  4) One function per figure (e.g., `plot_trials_by_phase(data)`), each returns a `ggplot`.
  5) Driver section that calls each plot function and saves PDFs per naming convention.

### Quality checks
- After loading: log total rows, distinct `trial_id`, and NA rates of key fields.
- For each plot: annotate caption with `n=` used and any transformations (e.g., log scale, winsorization).

### Next steps
1) Implement data loader + derivations and the `save_pdf` helper.
2) Generate Figure 1: Trials by phase (PDF).
3) Proceed sequentially through the list, committing after each successful figure.


