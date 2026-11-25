# Script for creating line charts showing the fraction of profiles that are
# Charging, Connected Not Charging, and Not Occupied at each 5-minute interval
# across the 24-hour day (midnight to midnight), one subplot per venue ×
# behavior-type combination.
#
# Weekday and Weekend are shown as solid and dashed lines respectively within
# each subplot.
#
# Workflow:
#   1. Run step_1_calculate_charging_connected_hourly_fractions.py to produce the
#      per-venue and overall CSV/feather files under data/.
#   2. Source this script (or run via Rscript) to produce the JPEG output.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

require("rstudioapi")
current_path <- getActiveDocumentContext()$path
setwd(dirname(current_path))

# ---- Shared configuration ----
# random_number_seed, cluster_algorithm, and matlab_results_date are shared
# by every script in step_4_post_processing_and_graphs/ -- they live in
# ../current_results_variables.txt.
read_current_results_variables <- function() {
  txt_path <- normalizePath(
    file.path(dirname(current_path), "..", "current_results_variables.txt"),
    mustWork = TRUE
  )
  lines <- readLines(txt_path)
  parse_val <- function(key) {
    line <- grep(paste0("^\\s*", key, "\\s*="), lines, value = TRUE)[1]
    trimws(sub(".*=\\s*(.*)$", "\\1", line))
  }
  list(
    random_number_seed = parse_val("random_number_seed"),
    cluster_algorithm = parse_val("cluster_algorithm"),
    matlab_results_date = parse_val("matlab_results_date")
  )
}
.current_results <- read_current_results_variables()
random_number_seed <- .current_results$random_number_seed
cluster_algorithm <- .current_results$cluster_algorithm
results_date <- .current_results$matlab_results_date

# ---- Venue / behavior ordering ----
venue_levels <- c(
  "Business", "Fleet", "Govt", "Hotel", "Leisure",
  "Med", "Parking", "Retail", "Travel", "Overall"
)
venue_labels <- c(
  "Business" = "Business",
  "Fleet"    = "Fleet",
  "Govt"     = "Govt.\nOffice",
  "Hotel"    = "Hotel",
  "Leisure"  = "Leisure",
  "Med"      = "Med. or\nEduc.",
  "Parking"  = "Parking",
  "Retail"   = "Retail",
  "Travel"   = "Travel",
  "Overall"  = "Overall"
)
behavior_levels <- c("Early Morning", "Extended Early Morning", "Morning", "All Day", "Evening", "Extended Evening", "Overnight", "Always Connected", "Sparse", "Overall")

# Display labels for the behavior strip headings: insert a newline after every
# word so multi-word headings (e.g. "Extended Early Morning") stack vertically
# instead of being truncated by the narrow facet strips.
behavior_labels <- setNames(gsub(" ", "\n", behavior_levels), behavior_levels)

color_values <- c(
  CH  = "#1b9e77", # green
  CNC = "#d95f02", # orange
  NO  = "#7570b3" # purple
)

data_venue_levels <- venue_levels[venue_levels != "Overall"]

# ---- Output directory ----
DATE <- format(Sys.Date(), "%m_%d_%Y")
output_dir <- file.path(cluster_algorithm, paste0("random_", random_number_seed), DATE)
if (!file.exists(output_dir)) dir.create(output_dir, recursive = TRUE)

library(tidyverse)

# ---- Theme ----
plot_theme <- function() {
  theme_minimal(base_family = "Helvetica") +
    theme(
      strip.placement = "outside",
      strip.background = element_rect(fill = "White", color = NA),
      legend.position = "bottom",
      legend.box = "vertical",
      legend.key.width = unit(2, "cm"),
      legend.text = element_text(size = 20),
      legend.title = element_blank(),
      plot.title = element_blank(),
      axis.title.x = element_text(size = 27, hjust = 0.5),
      axis.line.x = element_blank(),
      axis.text.x = element_text(size = 16, angle = 40, hjust = 1),
      axis.text.y = element_text(size = 20),
      axis.title.y = element_text(size = 27, hjust = 0.5),
      strip.text = element_text(size = 22, face = "bold"),
      strip.clip = "off",
      legend.box.background = element_rect(colour = "black", fill = "white"),
      panel.spacing = unit(1.5, "lines"),
      plot.margin = margin(t = 25, r = 25, b = 5, l = 25, unit = "mm")
    )
}

# ---- File-path helpers ----
venue_data_path <- function(venue) {
  file.path(
    "data", cluster_algorithm, "by_venue",
    paste0("L2_", venue),
    paste0("random_", random_number_seed),
    results_date,
    paste0("L2_", venue, "_charging_connected_hourly_fractions.csv")
  )
}

overall_data_path <- function() {
  file.path(
    "data", cluster_algorithm, "overall",
    "L2_overall_charging_connected_hourly_fractions.csv"
  )
}

# ---- Read per-venue data (all behaviors including Overall-behavior per venue) ----
all_venue_data <- purrr::map_dfr(data_venue_levels, function(venue) {
  p <- venue_data_path(venue)
  if (!file.exists(p)) {
    message(sprintf("\u26a0\ufe0f Missing hourly fractions file for %s: %s", venue, p))
    return(tibble())
  }
  readr::read_csv(p, show_col_types = FALSE)
})

if (nrow(all_venue_data) == 0L) {
  stop(paste0(
    "No per-venue hourly fractions found. ",
    "Run step_1_calculate_charging_connected_hourly_fractions.py first."
  ))
}

# ---- Read cross-venue overall data (venue = 'Overall') ----
overall_data <- {
  op <- overall_data_path()
  if (file.exists(op)) {
    readr::read_csv(op, show_col_types = FALSE)
  } else {
    message(sprintf("\u26a0\ufe0f Missing cross-venue hourly fractions: %s", op))
    tibble()
  }
}

# ---- Combine and factor ----
all_data <- dplyr::bind_rows(all_venue_data, overall_data) %>%
  dplyr::mutate(
    time_hours = time_minutes / 60,
    venue      = factor(venue, levels = venue_levels),
    behavior   = factor(behavior, levels = behavior_levels),
    daytype    = factor(daytype, levels = c("Weekday", "Weekend")),
    status     = factor(status, levels = c("CH", "CNC", "NO"))
  ) %>%
  dplyr::filter(!is.na(behavior)) # drop rows whose behavior isn't in behavior_levels

if (nrow(all_data) == 0L) {
  stop("All rows dropped after factoring — check that behavior_levels matches the data.")
}

# ---- Identify missing venue × behavior panels ----
present_panels <- all_data %>% dplyr::distinct(venue, behavior)
missing_panels <- tidyr::expand_grid(
  venue    = factor(venue_levels, levels = venue_levels),
  behavior = factor(behavior_levels, levels = behavior_levels)
) %>%
  dplyr::anti_join(present_panels, by = c("venue", "behavior"))

# ---- Build plot ----
p <- ggplot() +
  # Grey-out panels with no data
  geom_rect(
    data = missing_panels,
    inherit.aes = FALSE,
    aes(xmin = 0, xmax = 24, ymin = 0, ymax = 1),
    fill = "grey92", color = "grey85"
  ) +
  # Lines: color = status, linetype = daytype
  geom_line(
    data = all_data,
    aes(x = time_hours, y = frac, color = status, linetype = daytype),
    linewidth = 0.7
  ) +
  facet_grid(
    venue ~ behavior,
    switch = "y", drop = FALSE,
    labeller = labeller(venue = venue_labels, behavior = behavior_labels)
  ) +
  scale_color_manual(
    values = color_values,
    name   = NULL,
    breaks = c("CH", "CNC", "NO"),
    labels = c("Charging", "Connected Not Charging", "Not Occupied")
  ) +
  scale_linetype_manual(
    values = c("Weekday" = "solid", "Weekend" = "dashed"),
    name   = NULL
  ) +
  scale_x_continuous(
    breaks = c(0, 6, 12, 18, 24),
    labels = c("12am", "6am", "12pm", "6pm", "12am"),
    limits = c(0, 24),
    expand = c(0, 0)
  ) +
  scale_y_continuous(
    labels   = scales::percent_format(accuracy = 1),
    limits   = c(0, 1),
    expand   = expansion(mult = c(0, 0.05)),
    position = "right"
  ) +
  labs(x = NULL, y = "Percentage of daily charging profiles") +
  plot_theme() +
  guides(
    color = guide_legend(order = 1, override.aes = list(linewidth = 2), key.width = unit(2, "cm")),
    linetype = guide_legend(order = 2, override.aes = list(linewidth = 1), key.width = unit(2, "cm"))
  )

# ---- Save ----
output_file <- file.path(output_dir, "venue_behavior_line_chart_charging_connected_not_occupied.jpeg")

ggsave(output_file, plot = p, width = 5500, height = 4468, dpi = 254, units = "px", device = "jpeg")

message(sprintf("\u2705 Plot saved to: %s", normalizePath(output_file)))
