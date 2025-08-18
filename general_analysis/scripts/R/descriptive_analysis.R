# Descriptive analysis and PDF visualizations for ALS clinical trials

suppressPackageStartupMessages({
  library(dplyr)
  library(ggplot2)
  library(readr)
  library(tidyr)
  library(lubridate)
  library(stringr)
  library(scales)
  library(purrr)
})

# -----------------------------------------------------------------------------
# Configuration

# -----------------------------------------------------------------------------

project_root <- "/Users/gabrielduarte/Documents/GitHub/SaezAtienzar/trials_type_analysis"
input_csv_relative <- "nlp_preprocessing/post_processed_data/trial_features_post_process_enriched.csv"
input_csv_absolute <- file.path(project_root, input_csv_relative)

output_dir <- file.path(project_root, "general_analysis/visualizations/R")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

# Exclusion toggles
exclude_device_trials <- TRUE

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------

read_trials_csv <- function() {
  input_path <- if (file.exists(input_csv_relative)) input_csv_relative else input_csv_absolute
  message("Reading: ", input_path)
  readr::read_csv(input_path, show_col_types = FALSE)
}

parse_possible_date <- function(x) {
  # Attempts multiple common date formats; returns POSIXct or NA
  if (is.null(x)) return(NA)
  suppressWarnings(lubridate::parse_date_time(x, orders = c(
    "Ymd", "ymd", "mdy", "dmy", "BdY", "bdy", "m/d/y", "d/m/y"
  )))
}

compute_enrollment_months <- function(start_chr, close_chr) {
  start_date <- parse_possible_date(start_chr)
  end_date   <- parse_possible_date(close_chr)
  if (is.na(start_date) || is.na(end_date) || end_date < start_date) return(NA_real_)
  as.numeric(lubridate::time_length(lubridate::interval(start_date, end_date), unit = "months"))
}

derive_fields <- function(df) {
  df %>%
    mutate(
      # Trial type: prefer explicit intervention_category; else derive from booleans
      trial_type = dplyr::case_when(
        !is.na(intervention_category) & intervention_category != "" ~ tolower(as.character(intervention_category)),
        isTRUE(is_drug_trial) ~ "drug",
        isTRUE(is_device_trial) ~ "device",
        isTRUE(is_cell_therapy) ~ "cell_therapy",
        TRUE ~ "unknown"
      ),

      # Single vs combination therapy
      single_vs_combo = dplyr::case_when(
        is.na(combination_therapy) ~ "unspecified",
        combination_therapy ~ "combination",
        TRUE ~ "single"
      ),

      # Phase mapping based on observed tokens in CSV (e.g., 1, 2, 3, 4, 1/2, 2/3, 1b, 2a, pilot, feasibility, not_specified)
      phase_raw = tolower(as.character(phase)) %>% stringr::str_squish(),
      phase_clean_tmp = dplyr::case_when(
        # Feasibility-like labels
        phase_raw %in% c("feasibility", "pilot", "pilot/feasibility") ~ "feasibility",

        # Combination phases
        phase_raw %in% c("1/2", "1b/2", "1/2a", "1b/2a") ~ "phase_1_2",
        phase_raw %in% c("2/3", "2b/3") ~ "phase_2_3",

        # Single phases with subletters
        phase_raw %in% c("1", "1a", "1b", "1/1b") ~ "phase_1",
        phase_raw %in% c("2", "2a", "2b") ~ "phase_2",
        phase_raw %in% c("3", "3a", "3b") ~ "phase_3",
        phase_raw %in% c("4") ~ "phase_4",

        # Multi or unclear
        phase_raw %in% c("1-3", "1/2/3", "0", "not_specified", "na", "n/a", "") ~ "not_specified_other",

        # Fallback
        TRUE ~ "not_specified_other"
      ),
      # Extract any numbers present to optionally pick the highest as fallback
      phase_nums = stringr::str_extract_all(phase_raw, "\\d+"),
      phase_max = suppressWarnings(vapply(phase_nums, function(v) if (length(v)) max(as.integer(v), na.rm = TRUE) else NA_integer_, integer(1))),
      phase_clean = dplyr::case_when(
        phase_clean_tmp != "not_specified_other" ~ phase_clean_tmp,
        !is.na(phase_max) & phase_max == 1L ~ "phase_1",
        !is.na(phase_max) & phase_max == 2L ~ "phase_2",
        !is.na(phase_max) & phase_max == 3L ~ "phase_3",
        !is.na(phase_max) & phase_max == 4L ~ "phase_4",
        TRUE ~ "not_specified_other"
      ),
      phase_clean = factor(
        phase_clean,
        levels = c("feasibility", "phase_1", "phase_1_2", "phase_2", "phase_2_3", "phase_3", "phase_4", "not_specified_other"),
        ordered = TRUE
      ),

      # Collapsed phase for plotting with nice labels
      phase_for_plot = dplyr::case_when(
        phase_clean == "feasibility" ~ "Feasibility",
        phase_clean %in% c("phase_1") ~ "Phase I",
        phase_clean %in% c("phase_1_2", "phase_2") ~ "Phase II",
        phase_clean %in% c("phase_2_3", "phase_3") ~ "Phase III",
        phase_clean == "phase_4" ~ "Phase IV",
        TRUE ~ "Not specified"
      ),
      phase_for_plot = factor(
        phase_for_plot,
        levels = c("Feasibility", "Phase I", "Phase II", "Phase III", "Phase IV", "Not specified"),
        ordered = TRUE
      ),

      # Clean gender
      gender_clean = dplyr::case_when(
        is.na(patient_gender) | patient_gender == "" ~ "Unspecified",
        str_detect(tolower(patient_gender), "both") ~ "Both",
        str_detect(tolower(patient_gender), "female") & str_detect(tolower(patient_gender), "male") ~ "Both",
        str_detect(tolower(patient_gender), "female") ~ "Female",
        str_detect(tolower(patient_gender), "male") ~ "Male",
        TRUE ~ "Unspecified"
      ),

      # Enrollment duration fallback computation
      enrollment_duration_months_final = dplyr::coalesce(
        suppressWarnings(as.numeric(enrollment_duration_months)),
        mapply(compute_enrollment_months, start_date, enrollment_close_date) %>% as.numeric()
      )
    ) %>%
    select(-phase_raw, -phase_nums, -phase_max, -phase_clean_tmp)
}

save_plot_pdf <- function(plot_obj, filename, width = 7, height = 4) {
  stopifnot(inherits(plot_obj, "ggplot"))
  filepath <- file.path(output_dir, filename)
  ggplot2::ggsave(filename = filepath, plot = plot_obj, width = width, height = height, units = "in")
  message("Saved: ", filepath)
}

# -----------------------------------------------------------------------------
# Plots
# -----------------------------------------------------------------------------

plot_trials_by_phase <- function(df, caption_note = "") {
  counts <- df %>%
    filter(!is.na(phase_for_plot), phase_for_plot != "Not specified") %>%
    count(phase_for_plot, name = "n") %>%
    mutate(pct = n / sum(n))

  # Use first color from categorical palette
  categorical_palette <- c("#8a3ffc", "#33b1ff", "#007d79", "#ff7eb6", "#fa4d56", 
                           "#fff1f1", "#6fdc8c", "#4589ff", "#d12771", "#d2a106", 
                           "#08bdba", "#bae6ff", "#ba4e00", "#d4bbff")

  ggplot(counts, aes(x = phase_for_plot, y = n)) +
    geom_col(fill = categorical_palette[1]) +
    geom_text(aes(label = scales::percent(pct, accuracy = 0.1)), vjust = -0.25, size = 3) +
    scale_y_continuous(expand = expansion(mult = c(0.02, 0.1))) +
    labs(
      title = "ALS Clinical Trials by Phase",
      x = "Phase",
      y = "Number of trials",
      caption = paste0(
        "n=", format(sum(counts$n), big.mark = ","),
        "; Source: trial_features_post_process_enriched.csv",
        if (nzchar(caption_note)) paste0("; ", caption_note) else ""
      )
    ) +
    theme_classic(base_size = 12) +
    theme(
      panel.background = element_rect(fill = "white", colour = NA),
      plot.background = element_rect(fill = "white", colour = NA),
      panel.grid.major = element_blank(),
      panel.grid.minor = element_blank(),
      axis.text.x = element_text(angle = 15, hjust = 1)
    )
}

# Stacked by trial type (Drug vs Cell therapy) per phase – relative shares within each phase (100%)
plot_trials_by_phase_by_type <- function(df, caption_note = "") {
  df_counts <- df %>%
    filter(!is.na(phase_for_plot), phase_for_plot != "Not specified") %>%
    mutate(trial_type_nice = dplyr::case_when(
      tolower(trial_type) == "drug" ~ "Drug",
      tolower(trial_type) == "cell_therapy" ~ "Cell therapy",
      TRUE ~ "Other"
    )) %>%
    filter(trial_type_nice %in% c("Drug", "Cell therapy")) %>%
    count(phase_for_plot, trial_type_nice, name = "n") %>%
    group_by(phase_for_plot) %>%
    mutate(phase_total = sum(n), prop = n / phase_total) %>%
    arrange(phase_for_plot, desc(trial_type_nice)) %>%  # Ensure consistent ordering
    mutate(ypos = cumsum(prop) - 0.5 * prop) %>%  # Center of each segment
    ungroup()

  ggplot(df_counts, aes(x = phase_for_plot, y = prop, fill = trial_type_nice)) +
    geom_col() +
    geom_text(aes(y = ypos, label = scales::percent(prop, accuracy = 0.1)),
              size = 3, color = "black") +
    scale_fill_manual(name = "Trial type",
                      values = c("Drug" = "#33b1ff", "Cell therapy" = "#6fdc8c")) +
    scale_y_continuous(labels = scales::percent, expand = expansion(mult = c(0.02, 0.05))) +
    labs(
      title = "ALS Clinical Trials by Phase (by trial type)",
      x = "Phase",
      y = "Share of trials",
      caption = paste0(
        "n=", format(sum(df_counts$phase_total[match(levels(df_counts$phase_for_plot), df_counts$phase_for_plot)] , na.rm = TRUE), big.mark = ","),
        "; Source: trial_features_post_process_enriched.csv",
        if (nzchar(caption_note)) paste0("; ", caption_note) else ""
      )
    ) +
    theme_classic(base_size = 12) +
    theme(
      panel.background = element_rect(fill = "white", colour = NA),
      plot.background = element_rect(fill = "white", colour = NA),
      panel.grid.major = element_blank(),
      panel.grid.minor = element_blank(),
      axis.text.x = element_text(angle = 15, hjust = 1)
    )
}

# Recruitment (target accrual) distribution by phase
plot_recruitment_by_phase <- function(df, caption_note = "") {
  df_filtered <- df %>%
    filter(!is.na(phase_for_plot), !is.na(target_accrual), target_accrual > 0,
           phase_for_plot != "Not specified")
  
  # Summary statistics by phase
  recruitment_stats <- df_filtered %>%
    group_by(phase_for_plot) %>%
    summarise(
      n = n(),
      median_target = median(target_accrual, na.rm = TRUE),
      q25 = quantile(target_accrual, 0.25, na.rm = TRUE),
      q75 = quantile(target_accrual, 0.75, na.rm = TRUE),
      mean_target = mean(target_accrual, na.rm = TRUE),
      .groups = "drop"
    )
  
  ggplot(df_filtered, aes(x = phase_for_plot, y = target_accrual)) +
    geom_jitter(alpha = 0.6, size = 1.2, width = 0.2, color = "#666666") +
    geom_boxplot(fill = NA, color = "black", outlier.shape = NA, alpha = 0.8) +
    geom_segment(data = recruitment_stats, 
                 aes(x = as.numeric(phase_for_plot) - 0.35, 
                     xend = as.numeric(phase_for_plot) + 0.35,
                     y = median_target, yend = median_target), 
                 color = "red", size = 1.2) +
    geom_text(data = recruitment_stats,
              aes(x = phase_for_plot, y = median_target, 
                  label = scales::comma(median_target)),
              color = "red", size = 3, vjust = -0.5, fontface = "bold") +
    scale_y_continuous(
      labels = scales::comma,
      expand = expansion(mult = c(0.02, 0.05))
    ) +
    labs(
      title = "Target Recruitment by Phase",
      x = "Phase",
      y = "Target accrual",
      caption = paste0(
        "n=", format(nrow(df_filtered), big.mark = ","),
        "; Red lines = median; Source: trial_features_post_process_enriched.csv",
        if (nzchar(caption_note)) paste0("; ", caption_note) else ""
      )
    ) +
    theme_classic(base_size = 12) +
    theme(
      panel.background = element_rect(fill = "white", colour = NA),
      plot.background = element_rect(fill = "white", colour = NA),
      panel.grid.major = element_blank(),
      panel.grid.minor = element_blank(),
      axis.text.x = element_text(angle = 15, hjust = 1)
    )
}

# Primary endpoint categories by phase using AI-extracted endpoint columns
plot_endpoints_by_phase <- function(df, caption_note = "") {
  df_endpoints <- df %>%
    filter(!is.na(phase_for_plot), phase_for_plot != "Not specified") %>%
    # Create endpoint categories based on AI-extracted boolean columns
    mutate(
      endpoint_categories = pmap(list(measures_alsfrs_r, measures_survival, measures_respiratory, 
                                     measures_muscle_strength, measures_quality_of_life, 
                                     has_biomarker_endpoints, has_pk_pd_endpoints), 
                                function(alsfrs, survival, respiratory, muscle, qol, biomarker, pkpd) {
        categories <- c()
        if (isTRUE(alsfrs)) categories <- c(categories, "ALSFRS-R/Functional")
        if (isTRUE(survival)) categories <- c(categories, "Survival")
        if (isTRUE(respiratory)) categories <- c(categories, "Respiratory")
        if (isTRUE(muscle)) categories <- c(categories, "Muscle Strength")
        if (isTRUE(qol)) categories <- c(categories, "Quality of Life")
        if (isTRUE(biomarker)) categories <- c(categories, "Biomarker")
        if (isTRUE(pkpd)) categories <- c(categories, "PK/PD")
        
        if (length(categories) == 0) return("Safety/Other")
        if (length(categories) == 1) return(categories[1])
        return("Multiple Endpoints")
      })
    ) %>%
    # Convert list column to character
    mutate(endpoint_clean = map_chr(endpoint_categories, ~ .x)) %>%
    count(phase_for_plot, endpoint_clean, name = "n") %>%
    group_by(phase_for_plot) %>%
    mutate(phase_total = sum(n), prop = n / phase_total) %>%
    ungroup()

  # Reorder endpoint categories by overall frequency
  endpoint_order <- df_endpoints %>%
    group_by(endpoint_clean) %>%
    summarise(total = sum(n), .groups = "drop") %>%
    arrange(desc(total)) %>%
    pull(endpoint_clean)
  
  df_endpoints <- df_endpoints %>%
    mutate(endpoint_clean = factor(endpoint_clean, levels = endpoint_order))

  # User's preferred categorical color palette
  categorical_palette <- c("#8a3ffc", "#33b1ff", "#007d79", "#ff7eb6", "#fa4d56", 
                           "#fff1f1", "#6fdc8c", "#4589ff", "#d12771", "#d2a106", 
                           "#08bdba", "#bae6ff", "#ba4e00", "#d4bbff")
  
  # Assign colors to endpoint categories (in order of frequency)
  endpoint_categories <- levels(df_endpoints$endpoint_clean)
  custom_colors <- setNames(categorical_palette[1:length(endpoint_categories)], endpoint_categories)
  
  # Text colors: white on dark colors, black on light colors
  # Dark colors (white text): #8a3ffc, #007d79, #fa4d56, #d12771, #ba4e00
  # Light colors (black text): #33b1ff, #ff7eb6, #fff1f1, #6fdc8c, #4589ff, #d2a106, #08bdba, #bae6ff, #d4bbff
  dark_colors <- c("#8a3ffc", "#007d79", "#fa4d56", "#d12771", "#ba4e00")
  
  text_colors <- sapply(custom_colors, function(color) {
    if (color %in% dark_colors) "white" else "black"
  })
  names(text_colors) <- names(custom_colors)

  ggplot(df_endpoints, aes(x = phase_for_plot, y = prop, fill = endpoint_clean)) +
    geom_col() +
    geom_text(aes(label = ifelse(prop >= 0.05, paste0(round(prop*100, 1), "%"), ""),
                  color = endpoint_clean),
              position = position_stack(vjust = 0.5), size = 2.5, fontface = "bold") +
    scale_fill_manual(name = "Primary endpoint", values = custom_colors) +
    scale_color_manual(values = text_colors, guide = "none") +
    scale_y_continuous(labels = scales::percent, expand = expansion(mult = c(0, 0.02))) +
    labs(
      title = "Primary Endpoint Categories by Phase",
      x = "Phase",
      y = "Share of trials",
      caption = paste0(
        "n=", format(sum(df_endpoints$n), big.mark = ","),
        " trials with specified endpoints; Source: trial_features_post_process_enriched.csv",
        if (nzchar(caption_note)) paste0("; ", caption_note) else ""
      )
    ) +
    theme_classic(base_size = 12) +
    theme(
      panel.background = element_rect(fill = "white", colour = NA),
      plot.background = element_rect(fill = "white", colour = NA),
      panel.grid.major = element_blank(),
      panel.grid.minor = element_blank(),
      axis.text.x = element_text(angle = 15, hjust = 1),
      legend.position = "bottom"
    ) +
    guides(fill = guide_legend(nrow = 2, byrow = TRUE))
}

# Detailed breakdown of Multiple Endpoints combinations by phase
plot_multiple_endpoints_detail <- function(df, caption_note = "") {
  df_multi <- df %>%
    filter(!is.na(phase_for_plot), phase_for_plot != "Not specified") %>%
    # Create detailed endpoint combinations
    mutate(
      endpoint_combination = pmap_chr(list(measures_alsfrs_r, measures_survival, measures_respiratory, 
                                          measures_muscle_strength, measures_quality_of_life, 
                                          has_biomarker_endpoints, has_pk_pd_endpoints), 
                                     function(alsfrs, survival, respiratory, muscle, qol, biomarker, pkpd) {
        categories <- c()
        if (isTRUE(alsfrs)) categories <- c(categories, "ALSFRS-R")
        if (isTRUE(survival)) categories <- c(categories, "Survival")
        if (isTRUE(respiratory)) categories <- c(categories, "Respiratory")
        if (isTRUE(muscle)) categories <- c(categories, "Muscle")
        if (isTRUE(qol)) categories <- c(categories, "QoL")
        if (isTRUE(biomarker)) categories <- c(categories, "Biomarker")
        if (isTRUE(pkpd)) categories <- c(categories, "PK/PD")
        
        if (length(categories) == 0) return("Safety/Other")
        if (length(categories) == 1) return(categories[1])
        return(paste(sort(categories), collapse = " + "))
      })
    ) %>%
    # Only keep trials with multiple endpoints
    filter(str_detect(endpoint_combination, "\\+")) %>%
    count(phase_for_plot, endpoint_combination, sort = TRUE) %>%
    # Get top combinations overall first
    group_by(endpoint_combination) %>%
    mutate(total_n = sum(n)) %>%
    ungroup() %>%
    # Keep only combinations that appear in top 10 overall
    filter(total_n >= sort(unique(total_n), decreasing = TRUE)[min(10, length(unique(total_n)))]) %>%
    select(-total_n)

  # Custom colors for phases
  categorical_palette <- c("#8a3ffc", "#33b1ff", "#007d79", "#ff7eb6", "#fa4d56", 
                           "#fff1f1", "#6fdc8c", "#4589ff", "#d12771", "#d2a106", 
                           "#08bdba", "#bae6ff", "#ba4e00", "#d4bbff")
  
  ggplot(df_multi, aes(x = reorder(endpoint_combination, n), y = n, fill = phase_for_plot)) +
    geom_col() +
    geom_text(aes(label = ifelse(n >= 3, n, "")), 
              position = position_stack(vjust = 0.5), size = 2.5, color = "white", fontface = "bold") +
    scale_fill_manual(name = "Phase", values = categorical_palette[1:length(unique(df_multi$phase_for_plot))]) +
    scale_y_continuous(expand = expansion(mult = c(0.02, 0.05))) +
    coord_flip() +
    labs(
      title = "Multiple Endpoint Combinations by Phase",
      x = "Endpoint Combination",
      y = "Number of trials",
      caption = paste0(
        "Top combinations shown; Source: trial_features_post_process_enriched.csv",
        if (nzchar(caption_note)) paste0("; ", caption_note) else ""
      )
    ) +
    theme_classic(base_size = 12) +
    theme(
      panel.background = element_rect(fill = "white", colour = NA),
      plot.background = element_rect(fill = "white", colour = NA),
      panel.grid.major = element_blank(),
      panel.grid.minor = element_blank(),
      axis.text.y = element_text(size = 9),
      legend.position = "bottom"
    ) +
    guides(fill = guide_legend(nrow = 1))
}

# Number of arms distribution by phase
plot_arms_by_phase <- function(df, caption_note = "") {
  df_arms <- df %>%
    filter(!is.na(phase_for_plot), phase_for_plot != "Not specified",
           !is.na(num_arms), num_arms > 0) %>%
    # Cap extreme values for visualization
    mutate(num_arms_capped = pmin(num_arms, 6)) %>%
    mutate(arms_label = ifelse(num_arms_capped == 6, "6+", as.character(num_arms_capped)))
  
  # Summary statistics by phase
  arms_stats <- df_arms %>%
    group_by(phase_for_plot) %>%
    summarise(
      n = n(),
      median_arms = median(num_arms, na.rm = TRUE),
      mean_arms = mean(num_arms, na.rm = TRUE),
      .groups = "drop"
    )
  
  ggplot(df_arms, aes(x = phase_for_plot, y = num_arms_capped)) +
    geom_jitter(alpha = 0.6, size = 1.2, width = 0.2, color = "#666666") +
    geom_boxplot(fill = NA, color = "black", outlier.shape = NA, alpha = 0.8) +
    geom_segment(data = arms_stats, 
                 aes(x = as.numeric(phase_for_plot) - 0.35, 
                     xend = as.numeric(phase_for_plot) + 0.35,
                     y = median_arms, yend = median_arms), 
                 color = "red", size = 1.2) +
    geom_text(data = arms_stats,
              aes(x = phase_for_plot, y = median_arms, 
                  label = median_arms),
              color = "red", size = 3, vjust = -0.5, fontface = "bold") +
    scale_y_continuous(
      breaks = 1:6,
      labels = c("1", "2", "3", "4", "5", "6+"),
      expand = expansion(mult = c(0.02, 0.05))
    ) +
    labs(
      title = "Number of Treatment Arms by Phase",
      x = "Phase",
      y = "Number of arms",
      caption = paste0(
        "n=", format(nrow(df_arms), big.mark = ","),
        "; Red lines = median; Source: trial_features_post_process_enriched.csv",
        if (nzchar(caption_note)) paste0("; ", caption_note) else ""
      )
    ) +
    theme_classic(base_size = 12) +
    theme(
      panel.background = element_rect(fill = "white", colour = NA),
      plot.background = element_rect(fill = "white", colour = NA),
      panel.grid.major = element_blank(),
      panel.grid.minor = element_blank(),
      axis.text.x = element_text(angle = 15, hjust = 1)
    )
}

# -----------------------------------------------------------------------------
# Driver
# -----------------------------------------------------------------------------

run_all <- function() {
  df_raw <- read_trials_csv()

  message("Rows loaded: ", nrow(df_raw))
  if ("trial_id" %in% names(df_raw)) {
    message("Distinct trial_id: ", dplyr::n_distinct(df_raw$trial_id))
  }

  df <- derive_fields(df_raw)

  # Global exclusion: remove device trials if configured
  if (isTRUE(exclude_device_trials)) {
    before_n <- nrow(df)
    df <- df %>% filter(tolower(trial_type) != "device")
    message("Excluded device trials: ", before_n - nrow(df))
  }

  # Figure 1: Trials by phase
  caption_note <- if (isTRUE(exclude_device_trials)) "devices excluded" else ""
  p1 <- plot_trials_by_phase(df, caption_note = caption_note)
  save_plot_pdf(p1, "viz_trials_by_phase.pdf", width = 8, height = 4.5)

  # Figure 1b: Trials by phase, colored by trial type (Drug vs Cell therapy)
  p1b <- plot_trials_by_phase_by_type(
    df,
    caption_note = paste(caption_note, "only Drug and Cell therapy shown")
  )
  save_plot_pdf(p1b, "viz_trials_by_phase_by_type.pdf", width = 8.5, height = 4.8)

  # Figure 2: Target recruitment by phase
  p2 <- plot_recruitment_by_phase(df, caption_note = caption_note)
  save_plot_pdf(p2, "viz_recruitment_by_phase.pdf", width = 8, height = 4.5)

  # Figure 3: Primary endpoints by phase
  p3 <- plot_endpoints_by_phase(df, caption_note = caption_note)
  save_plot_pdf(p3, "viz_endpoints_by_phase.pdf", width = 9, height = 5.5)

  # Figure 4: Multiple endpoints detail
  p4 <- plot_multiple_endpoints_detail(df, caption_note = caption_note)
  save_plot_pdf(p4, "viz_multiple_endpoints_detail.pdf", width = 10, height = 6)

  # Figure 5: Number of arms by phase
  p5 <- plot_arms_by_phase(df, caption_note = caption_note)
  save_plot_pdf(p5, "viz_arms_by_phase.pdf", width = 8, height = 4.5)

  invisible(df)
}

# Execute when sourced or run interactively
if (interactive() || identical(environment(), globalenv())) {
  try(run_all(), silent = FALSE)
}


