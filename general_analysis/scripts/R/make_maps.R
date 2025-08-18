# Minimal, reproducible map generation for exports data
# - Inputs: general_analysis/general_analysis/exports/*.csv
# - Outputs: general_analysis/visualizations/*.png

options(repos = c(CRAN = "https://cloud.r-project.org"))

install_if_missing <- function(pkgs) {
  to_install <- pkgs[!pkgs %in% rownames(installed.packages())]
  if (length(to_install) > 0) {
    install.packages(to_install, quiet = TRUE)
  }
}

required_packages <- c(
  "readr", "dplyr", "tidyr", "ggplot2", "sf",
  "rnaturalearth", "rnaturalearthdata", "countrycode",
  "RColorBrewer", "viridis"
)
install_if_missing(required_packages)

suppressPackageStartupMessages({
  library(readr)
  library(dplyr)
  library(tidyr)
  library(ggplot2)
  library(sf)
  library(rnaturalearth)
  library(rnaturalearthdata)
  library(countrycode)
})

#
# Display/save mode helpers
#
args <- commandArgs(trailingOnly = TRUE)
mode <- if ("--show" %in% args) {
  "show"
} else if ("--both" %in% args) {
  "both"
} else if ("--save" %in% args) {
  "save"
} else {
  "auto"
}

is_rstudio <- identical(Sys.getenv("RSTUDIO"), "1") || !is.null(getOption("rstudio.version"))
should_show <- mode == "show" || (mode == "auto" && interactive() && is_rstudio)
should_save <- mode == "both" || mode == "save" || (mode == "auto" && !should_show)

save_or_show <- function(p, filename, width, height, dpi = 200) {
  if (should_save) {
    ggsave(filename = file.path(viz_dir, filename), plot = p, width = width, height = height, dpi = dpi)
  }
  if (should_show) {
    print(p)
  }
}

#
# 1) Paths
#
project_root <- getwd()
exports_dir <- file.path(project_root, "general_analysis", "general_analysis", "exports")
viz_dir <- file.path(project_root, "general_analysis", "visualizations")
if (!dir.exists(viz_dir)) dir.create(viz_dir, recursive = TRUE)

counts_csv <- file.path(exports_dir, "country_category_counts.csv")
locations_csv <- file.path(exports_dir, "trial_locations_long.csv")

stopifnot(file.exists(counts_csv))
stopifnot(file.exists(locations_csv))

#
# 2) Load data
#
country_counts <- readr::read_csv(counts_csv, show_col_types = FALSE)
locations_df <- readr::read_csv(locations_csv, show_col_types = FALSE)

#
# 3) Harmonize country names -> ISO3 and join to world geometries
#
custom_iso3 <- c(
  "United States" = "USA",
  "United Kingdom" = "GBR",
  "South Korea" = "KOR",
  "Czech Republic" = "CZE",
  "Russia" = "RUS",
  "Taiwan" = "TWN",
  "United Arab Emirates" = "ARE",
  "Antigua and Barbuda" = "ATG",
  "Puerto Rico" = "PRI"
)

country_counts <- country_counts %>%
  mutate(
    iso3 = countrycode::countrycode(
      sourcevar = country,
      origin = "country.name",
      destination = "iso3c",
      custom_match = custom_iso3,
      warn = TRUE
    )
  )

missing_iso <- country_counts %>% filter(is.na(iso3)) %>% distinct(country) %>% arrange(country)
if (nrow(missing_iso) > 0) {
  message("Countries without ISO3 match (will be dropped): ", paste(missing_iso$country, collapse = ", "))
}

country_counts_clean <- country_counts %>% filter(!is.na(iso3))

world <- rnaturalearth::ne_countries(scale = "medium", returnclass = "sf") %>%
  st_as_sf()

# Some world datasets use -99 or old codes; keep only valid iso_a3
world <- world %>% filter(iso_a3 != "-99")

world_enriched <- world %>%
  left_join(country_counts_clean %>% group_by(iso3) %>% summarize(trials_total = sum(trials), .groups = "drop"),
            by = c("iso_a3" = "iso3"))

world_by_cat <- world %>%
  left_join(country_counts_clean %>% select(category, iso3, trials), by = c("iso_a3" = "iso3"))

#
# 4) Choropleth: Faceted by category
#
p_facet <- ggplot(world_by_cat) +
  geom_sf(aes(fill = trials), color = "grey70", size = 0.1) +
  scale_fill_viridis_c(option = "plasma", na.value = "#f0f0f0", name = "Trials") +
  facet_wrap(~ category) +
  coord_sf(expand = FALSE) +
  theme_void(base_size = 11) +
  theme(
    legend.position = "bottom",
    strip.text = element_text(face = "bold")
  )

save_or_show(p_facet, "world_trials_by_category_facet.png", width = 14, height = 7.5)

#
# 5) Choropleth: Total trials across categories
#
p_total <- ggplot(world_enriched) +
  geom_sf(aes(fill = trials_total), color = "grey70", size = 0.1) +
  scale_fill_viridis_c(option = "plasma", na.value = "#f0f0f0", name = "Trials") +
  coord_sf(expand = FALSE) +
  theme_void(base_size = 11) +
  theme(legend.position = "bottom")

save_or_show(p_total, "world_trials_total.png", width = 12, height = 6.5)

#
# 6) Centroid point map by category (size ~ trials)
#   Use largest polygon to avoid overseas territories (e.g., France)
#
world_mainland <- world %>%
  mutate(.id_row = dplyr::row_number()) %>%
  sf::st_make_valid() %>%
  sf::st_cast("MULTIPOLYGON", warn = FALSE) %>%
  sf::st_cast("POLYGON", warn = FALSE) %>%
  mutate(.area_sqkm = as.numeric(sf::st_area(geometry)) / 1e6) %>%
  group_by(.id_row) %>%
  slice_max(order_by = .area_sqkm, n = 1, with_ties = FALSE) %>%
  ungroup() %>%
  select(-.area_sqkm) %>%
  arrange(.id_row) %>%
  select(-.id_row)

centroids <- st_point_on_surface(world_mainland) %>% select(iso_a3, geometry)

centroids_with_counts <- centroids %>%
  inner_join(country_counts_clean %>% select(category, iso3, trials), by = c("iso_a3" = "iso3"))

p_points <- ggplot() +
  geom_sf(data = world, fill = "#f8f8f8", color = "grey70", size = 0.1) +
  geom_sf(data = centroids_with_counts, aes(size = trials, color = category), alpha = 0.7) +
  scale_size_continuous(name = "Trials") +
  scale_color_brewer(palette = "Set2", name = "Category") +
  coord_sf(expand = FALSE) +
  theme_void(base_size = 11) +
  theme(legend.position = "right")

save_or_show(p_points, "world_trials_centroids.png", width = 12, height = 6.5)

#
# 7) Sponsor overlay: bubbles by sponsor type/bucket
#
locations_iso <- locations_df %>%
  mutate(
    iso3 = countrycode::countrycode(
      sourcevar = country,
      origin = "country.name",
      destination = "iso3c",
      custom_match = custom_iso3,
      warn = TRUE
    )
  ) %>%
  filter(!is.na(iso3))

# Pick best-available sponsor grouping column
if ("sponsor_type" %in% names(locations_iso)) {
  locations_iso <- locations_iso %>% mutate(sponsor_group = sponsor_type)
} else if ("lead_sponsor_type" %in% names(locations_iso)) {
  locations_iso <- locations_iso %>% mutate(sponsor_group = lead_sponsor_type)
} else if ("sponsor_bucket" %in% names(locations_iso)) {
  locations_iso <- locations_iso %>% mutate(sponsor_group = sponsor_bucket)
} else {
  locations_iso <- locations_iso %>% mutate(sponsor_group = NA_character_)
}

sponsor_counts <- locations_iso %>%
  mutate(sponsor_group = ifelse(is.na(sponsor_group) | sponsor_group == "", "Other/NA", sponsor_group)) %>%
  count(iso3, sponsor_group, name = "trials")

centroids_sponsor <- st_point_on_surface(world_mainland) %>% select(iso_a3, geometry) %>%
  inner_join(sponsor_counts, by = c("iso_a3" = "iso3"))

p_sponsor <- ggplot() +
  geom_sf(data = world, fill = "#f8f8f8", color = "grey70", size = 0.1) +
  geom_sf(data = centroids_sponsor, aes(size = trials, color = sponsor_group), alpha = 0.75) +
  scale_size_continuous(name = "Trials") +
  scale_color_brewer(palette = "Dark2", name = "Sponsor") +
  coord_sf(expand = FALSE) +
  theme_void(base_size = 11) +
  theme(legend.position = "right") +
  facet_wrap(~ sponsor_group)

save_or_show(p_sponsor, "world_trials_sponsor_overlay.png", width = 14, height = 8)

if (should_save) message("Saved maps to: ", viz_dir)


