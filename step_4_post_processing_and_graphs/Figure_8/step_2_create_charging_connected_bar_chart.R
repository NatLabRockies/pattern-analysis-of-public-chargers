# Script for creating a visual with bar charts for each venue and behavior type showing charging, connected not charging, and not occupied
# for weekday and weekend
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

require("rstudioapi")
current_path <- getActiveDocumentContext()$path
setwd(dirname(current_path))

## user inputs
l2_or_dc <- "L2"

# random_number_seed, cluster_algorithm, and matlab_results_date are shared by every plotting
# script in graphs_for_paper_may_2026/ -- they live in
# current_results_variables.txt at the root of that folder. Read them here so
# Python and R always agree on which MATLAB run is being post-processed.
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
# Date stamp of the per-venue sunplot CSVs written by the sunplot Python
# scripts (mirrors `matlab_results_date` there).
results_date <- .current_results$matlab_results_date

# Toggle between percent stacks and actual values
show_percent <- TRUE # TRUE = percent (0–100% per bar), FALSE = actual values

# NEW: Toggle between stacked bars and grouped bars
stacked_bars <- FALSE # TRUE = stacked bars (your original behavior), FALSE = grouped/dodged bars

# Expected venue and behavior ordering
venue_levels <- c("Business", "Fleet", "Govt", "Hotel", "Leisure", "Med", "Parking", "Retail", "Travel", "Overall")
behavior_levels <- c("Early Morning", "Extended Early Morning", "Morning", "All Day", "Evening", "Extended Evening", "Overnight", "Always Connected", "Sparse", "Overall")
# Display labels for the behavior strip headings: insert a newline after every
# word so multi-word headings (e.g. "Extended Early Morning") stack vertically
# instead of being truncated by the narrow facet strips.
behavior_labels <- setNames(gsub(" ", "\n", behavior_levels), behavior_levels)
venue_labels <- c(
  "Business"       = "Business",
  "Fleet"          = "Fleet",
  "Govt"           = "Govt.\nOffice",
  "Hotel"          = "Hotel",
  "Leisure"        = "Leisure",
  "Med"            = "Med. or\nEduc.",
  "Parking"        = "Parking",
  "Retail"         = "Retail",
  "Travel"         = "Travel",
  "Overall"        = "Overall"
)

color_values <- c(
  CH  = "#1b9e77", # green
  CNC = "#d95f02", # blue
  NO  = "#7570b3" # purple
)

# Venues for which individual per-venue data files exist. Used for file loading;
# does not include the synthetic "Overall" row added for the aggregate column/row.
data_venue_levels <- venue_levels[venue_levels != "Overall"]


# save directory
DATE <- format(Sys.Date(), "%m_%d_%Y")
output_dir <- file.path(cluster_algorithm, paste0("random_", random_number_seed), DATE)
if (!(file.exists(output_dir))) {
  dir.create(file.path(output_dir), recursive = TRUE)
}

# ---------
# EVSE behavior grid by venue (CH / CNC / NO)
# Reads each venue's CSV from its own folder (same as your working script)
# ---------

library(tidyverse)

plot_theme <- function() {
  theme_minimal(base_family = "Helvetica") +
    theme(
      strip.placement = "outside",
      strip.background = element_rect(fill = "White", color = NA),
      legend.position = "bottom",
      legend.box = "horizontal",
      legend.text = element_text(size = 20),
      legend.title = element_blank(),
      # plot.title = element_text(size = 30, hjust = 0.5),
      plot.title = element_blank(),
      axis.title.x = element_text(size = 27, hjust = 0.5),
      axis.line.x = element_blank(),
      axis.text.x = element_text(size = 20, angle = 45, hjust = 1),
      axis.text.y = element_text(size = 20),
      axis.title.y = element_text(size = 27, hjust = 0.5),
      strip.text = element_text(size = 22, face = "bold"),
      strip.clip = "off",
      legend.box.background = element_rect(colour = "black", fill = "white"),
      panel.spacing = unit(1.5, "lines"),
      plot.margin = margin(t = 25, r = 25, b = 5, l = 25, unit = "mm")
    )
}

# ---------
# 2) Helpers
# ---------
label_to_status <- function(label) {
  # Normalize: uppercase and remove non-letters so "C.N.C." -> "CNC", "N.O." -> "NO", "CH." -> "CH"
  clean <- toupper(gsub("[^A-Z]", "", label))
  case_when(
    grepl("^CH", clean) ~ "CH",
    grepl("CNC", clean) ~ "CNC",
    grepl("^NO", clean) ~ "NO",
    TRUE ~ NA_character_
  )
}

# Build full file path for a given venue. Mirrors the sunplot Python scripts'
# output structure:
#   sunplots/sunplot_dfs/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/random_<seed>/<results_date>/<venue>_sunplot_df.csv
venue_csv_path <- function(venue) {
  file.path(
    "..",
    "sunplots",
    "sunplot_dfs",
    cluster_algorithm,
    "by_venue",
    paste0(l2_or_dc, "_", venue),
    paste0("random_", random_number_seed),
    results_date,
    paste0(venue, "_sunplot_df.csv")
  )
}

# Path to the per-venue bootstrap CI CSV produced by
# create_charging_connected_bootstrap_cis.py.
# Layout mirrors detailed_cluster_plots/data/...:
#   data/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/random_<seed>/<results_date>/
#       <L2|DC>_<venue>_charging_connected_bootstrap_cis.csv
venue_ci_csv_path <- function(venue) {
  file.path(
    "data",
    cluster_algorithm,
    "by_venue",
    paste0(l2_or_dc, "_", venue),
    paste0("random_", random_number_seed),
    results_date,
    paste0(l2_or_dc, "_", venue, "_charging_connected_bootstrap_cis.csv")
  )
}

# Path to the cross-venue overall bootstrap CI CSV produced by
# calculate_charging_connected_bootstrap_cis_and_quartiles.py.
# Contains venue = "Overall" rows for every behavior type, plus an
# "Overall"/"Overall" cell for the bottom-right intersection.
overall_ci_csv_path <- function() {
  file.path(
    "data",
    cluster_algorithm,
    "overall",
    paste0(l2_or_dc, "_overall_charging_connected_bootstrap_cis.csv")
  )
}

# ---------
# 3) Read & tidy all venues
# ---------
all_data <- purrr::map_dfr(data_venue_levels, function(venue) {
  csv_path <- venue_csv_path(venue)
  print(csv_path)

  if (!file.exists(csv_path)) {
    message(sprintf("⚠️ Missing file for %s: %s", venue, csv_path))
    return(tibble()) # empty -> greyed-out behavior panels
  }

  df <- readr::read_csv(csv_path, show_col_types = FALSE)

  # Keep only relevant columns if extra exist
  keep_cols <- intersect(c("Label", "ID", "Parents", "Value"), names(df))
  df <- df %>% dplyr::select(dplyr::all_of(keep_cols))

  # Status-level rows look like IDs ending with "_Weekday_[0-2]" or "_Weekend_[0-2]"
  # Derive behavior (Morning, All Day, etc.) from Parents; daytype from _Weekday/_Weekend
  df_status <- df %>%
    dplyr::filter(stringr::str_detect(ID, "_Weekday_\\d+$|_Weekend_\\d+$")) %>%
    dplyr::mutate(
      behavior = stringr::str_remove(Parents, "_Weekday.*$|_Weekend.*$"),
      daytype  = dplyr::if_else(stringr::str_detect(Parents, "_Weekday"), "Weekday", "Weekend"),
      status   = label_to_status(Label),
      venue    = venue
    ) %>%
    dplyr::filter(!is.na(status)) %>%
    dplyr::select(venue, behavior, daytype, status, Value)

  df_status
})

# Abort if absolutely no data across all venues
if (nrow(all_data) == 0L) {
  stop("No data found in any venue paths. Check your inputs and folder structure.")
}

# Factor orders & ensure facets keep empty panels
all_data <- all_data %>%
  dplyr::mutate(
    venue    = factor(venue, levels = venue_levels),
    behavior = factor(behavior, levels = behavior_levels),
    daytype  = factor(daytype, levels = c("Weekday", "Weekend")),
    status   = factor(status, levels = c("CH", "CNC", "NO"))
  )

# ---------
# 3b) Read & tidy bootstrap CI files (one per venue)
# ---------
# Mean / ci_lower / ci_upper are stored as fractions (0-1) so they are
# directly comparable with the percent + grouped bar heights, which equal
# mean(percent_X) / 100 (since percent_0 + percent_1 + percent_2 = 100
# for every profile row).
all_ci_data <- purrr::map_dfr(data_venue_levels, function(venue) {
  ci_path <- venue_ci_csv_path(venue)
  if (!file.exists(ci_path)) {
    message(sprintf("⚠️ Missing bootstrap CI file for %s: %s", venue, ci_path))
    return(tibble())
  }
  readr::read_csv(ci_path, show_col_types = FALSE) %>%
    dplyr::transmute(
      venue,
      behavior = behavior,
      daytype,
      status,
      mean,
      ci_lower,
      ci_upper,
      q25,
      q75
    )
})

if (nrow(all_ci_data) > 0L) {
  all_ci_data <- all_ci_data %>%
    dplyr::mutate(
      venue    = factor(venue, levels = venue_levels),
      behavior = factor(behavior, levels = behavior_levels),
      daytype  = factor(daytype, levels = c("Weekday", "Weekend")),
      status   = factor(status, levels = c("CH", "CNC", "NO"))
    )
}

# Load Overall-venue CI data: venue = "Overall" rows for every behavior type
# plus the Overall/Overall cell. Produced by
# calculate_charging_connected_bootstrap_cis_and_quartiles.py.
overall_venue_ci_raw <- {
  op <- overall_ci_csv_path()
  if (file.exists(op)) {
    readr::read_csv(op, show_col_types = FALSE) %>%
      dplyr::transmute(
        venue = "Overall",
        behavior,
        daytype,
        status,
        mean,
        ci_lower,
        ci_upper,
        q25,
        q75
      ) %>%
      dplyr::mutate(
        venue    = factor(venue, levels = venue_levels),
        behavior = factor(behavior, levels = behavior_levels),
        daytype  = factor(daytype, levels = c("Weekday", "Weekend")),
        status   = factor(status, levels = c("CH", "CNC", "NO"))
      )
  } else {
    message(sprintf("\u26a0\ufe0f Missing cross-venue CI file: %s", op))
    tibble()
  }
}

# Full CI dataset: per-venue rows (including Overall behavior per venue) +
# Overall-venue rows (including Overall/Overall cell).
all_ci_data_full <- dplyr::bind_rows(all_ci_data, overall_venue_ci_raw)

# ---------
# 4) Compute missing panels & global ymax for grey shading
# ---------
present_panels <- all_data %>% dplyr::distinct(venue, behavior)

# Include panels covered by CI data (Overall behavior per venue,
# Overall venue per behavior, and Overall/Overall).
present_panels_full <- dplyr::bind_rows(
  present_panels,
  all_ci_data_full %>% dplyr::distinct(venue, behavior)
) %>%
  dplyr::distinct(venue, behavior)

missing_panels <- tidyr::expand_grid(
  venue    = factor(venue_levels, levels = venue_levels),
  behavior = factor(behavior_levels, levels = behavior_levels)
) %>%
  dplyr::anti_join(present_panels_full, by = c("venue", "behavior"))

# Compute raw y_max (for actual values)
y_max_raw <- all_data %>%
  dplyr::group_by(venue, behavior, daytype) %>%
  dplyr::summarise(total = sum(Value), .groups = "drop") %>%
  dplyr::summarise(y_max = max(total, na.rm = TRUE)) %>%
  dplyr::pull(y_max)

if (length(y_max_raw) == 0L || is.na(y_max_raw)) y_max_raw <- 1

# Use 1 for percent mode; raw max for actual values
y_max <- if (show_percent) 1 else y_max_raw

# ---------
# 5) NEW: Position & plotting data based on toggles
# ---------
# If grouped + percent, we need to compute shares per daytype (Weekday/Weekend)
plot_df <- if (show_percent && !stacked_bars) {
  all_data %>%
    dplyr::group_by(venue, behavior, daytype) %>%
    dplyr::mutate(
      total = sum(Value, na.rm = TRUE),
      Value = dplyr::if_else(total > 0, Value / total, 0)
    ) %>%
    dplyr::ungroup()
} else {
  # For stacked (percent or actual) OR grouped-actual, use the original all_data unchanged
  all_data
}

# Determine position based on toggles (keeps stacked behavior identical to your original)
pos_mode <- if (stacked_bars) {
  if (show_percent) "fill" else "stack"
} else {
  position_dodge(width = 0.7)
}

# Build bar data for "Overall" behavior (per venue) and "Overall" venue rows
# directly from CI means, which are already on the 0-1 scale matching the
# normalized bar heights — so no Value/total step is needed. Only valid in
# percent + grouped mode where the means are comparable to the bar heights.
if (show_percent && !stacked_bars) {
  overall_plot_df <- all_ci_data_full %>%
    dplyr::filter(
      as.character(behavior) == "Overall" | as.character(venue) == "Overall"
    ) %>%
    dplyr::select(venue, behavior, daytype, status, Value = mean)
  plot_df_full <- dplyr::bind_rows(plot_df, overall_plot_df)
} else {
  plot_df_full <- plot_df
}

# Bootstrap CIs are valid bar-position values only in percent + grouped
# mode (where bar heights equal mean(percent_X) / 100). In other modes the
# CIs would be in different units than the bars, so skip the overlay.
show_cis <- show_percent && !stacked_bars && nrow(all_ci_data_full) > 0L
ci_dodge <- position_dodge(width = 0.7)
quartile_dodge <- position_dodge(width = 0.7)

# Secondary y-axis transformation: convert fraction of day (0-1) to hours (0-24)
# Only used when show_percent = TRUE
sec_axis_for_hours <- if (show_percent) {
  sec_axis(
    trans = ~ . * 24,
    name = "Hours per Day",
    breaks = c(0, 6, 12, 18, 24),
    labels = function(x) sprintf("%.0f", x)
  )
} else {
  NULL
}

# ---------
# 6) Plot - Create base plot structure
# ---------
p_base <- ggplot() +
  # Grey-out panels with no venue–behavior data
  geom_rect(
    data = missing_panels,
    inherit.aes = FALSE,
    aes(xmin = 0.5, xmax = 2.5, ymin = 0, ymax = y_max),
    fill = "grey92", color = "grey85"
  ) +
  # Bars (stacked or grouped) for Weekday/Weekend
  geom_col(
    data = plot_df_full,
    aes(x = daytype, y = Value, fill = status),
    width = 0.7, color = NA, position = pos_mode
  ) +
  facet_grid(venue ~ behavior, switch = "y", drop = FALSE, labeller = labeller(venue = venue_labels, behavior = behavior_labels)) +
  # Keep both x categories visible across panels
  scale_x_discrete(limits = c("Weekday", "Weekend"), drop = FALSE) +
  scale_fill_manual(
    values = color_values,
    name = NULL,
    breaks = c("CH", "CNC", "NO"),
    labels = c("Charging", "Connected Not Charging", "Not Occupied")
  ) +
  labs(
    title = "Percent of time Charging, Connected Not Charging,\nand Not Occupied by Venue and Behavior type",
    # subtitle = paste0(
    #   if (show_percent) "Percent " else "Actual ",
    #   if (stacked_bars) "stacked bars" else "grouped bars",
    #   "; grey panels indicate missing venue–behavior combinations"
    # ),
    x = NULL, y = "Average percentage of hours per day"
  ) +
  plot_theme()

# Version 1: Standard plots WITHOUT secondary axis (hours)
p <- p_base +
  scale_y_continuous(
    labels = scales::percent_format(accuracy = 1), # converts 0..1 to 0%, 1%, etc.
    limits = c(0, 1), # keep percent range
    expand = expansion(mult = c(0, 0.05)),
    position = "right"
  )

# Version 2: Dual-axis plots WITH secondary axis (hours)
p_dual <- p_base +
  scale_y_continuous(
    labels = scales::percent_format(accuracy = 1), # converts 0..1 to 0%, 1%, etc.
    limits = c(0, 1), # keep percent range
    expand = expansion(mult = c(0, 0.05)),
    position = "right",
    sec.axis = sec_axis_for_hours
  )

# Build "with CI" variants (one without dual axis, one with)
p_without_ci <- p
p_without_ci_dual <- p_dual

if (show_cis) {
  p_with_ci <- p +
    ggplot2::geom_linerange(
      data = all_ci_data_full,
      aes(x = daytype, ymin = ci_lower, ymax = ci_upper, group = status),
      position = ci_dodge,
      color = "black", linewidth = 0.5,
      inherit.aes = FALSE,
      show.legend = FALSE
    ) +
    ggplot2::geom_point(
      data = all_ci_data_full,
      aes(x = daytype, y = ci_lower, group = status),
      position = ci_dodge,
      color = "black", size = 1.2,
      inherit.aes = FALSE,
      show.legend = FALSE
    ) +
    ggplot2::geom_point(
      data = all_ci_data_full,
      aes(x = daytype, y = ci_upper, group = status),
      position = ci_dodge,
      color = "black", size = 1.2,
      inherit.aes = FALSE,
      show.legend = FALSE
    )

  p_with_ci_dual <- p_dual +
    ggplot2::geom_linerange(
      data = all_ci_data_full,
      aes(x = daytype, ymin = ci_lower, ymax = ci_upper, group = status),
      position = ci_dodge,
      color = "black", linewidth = 0.5,
      inherit.aes = FALSE,
      show.legend = FALSE
    ) +
    ggplot2::geom_point(
      data = all_ci_data_full,
      aes(x = daytype, y = ci_lower, group = status),
      position = ci_dodge,
      color = "black", size = 1.2,
      inherit.aes = FALSE,
      show.legend = FALSE
    ) +
    ggplot2::geom_point(
      data = all_ci_data_full,
      aes(x = daytype, y = ci_upper, group = status),
      position = ci_dodge,
      color = "black", size = 1.2,
      inherit.aes = FALSE,
      show.legend = FALSE
    )
} else {
  p_with_ci <- p
  p_with_ci_dual <- p_dual
}

# Build "with quartiles" variants (one without dual axis, one with)
# q25 / q75 are on the same 0-1 scale as the bar heights.
if (show_cis) {
  p_with_quartiles <- p +
    ggplot2::geom_linerange(
      data = all_ci_data_full,
      aes(x = daytype, ymin = q25, ymax = q75, group = status),
      position = quartile_dodge,
      color = "black", linewidth = 0.5,
      inherit.aes = FALSE,
      show.legend = FALSE
    ) +
    ggplot2::geom_point(
      data = all_ci_data_full,
      aes(x = daytype, y = q25, group = status, color = "25th percentile"),
      position = quartile_dodge,
      size = 1.2,
      inherit.aes = FALSE
    ) +
    ggplot2::geom_point(
      data = all_ci_data_full,
      aes(x = daytype, y = q75, group = status, color = "75th percentile"),
      position = quartile_dodge,
      size = 1.2,
      inherit.aes = FALSE
    ) +
    scale_color_manual(
      values = c("25th percentile" = "black", "75th percentile" = "grey40"),
      name = NULL
    ) +
    guides(
      fill  = guide_legend(order = 1, override.aes = list(size = 5)),
      color = guide_legend(order = 2, override.aes = list(size = 5))
    ) +
    theme(legend.box = "vertical")

  p_with_quartiles_dual <- p_dual +
    ggplot2::geom_linerange(
      data = all_ci_data_full,
      aes(x = daytype, ymin = q25, ymax = q75, group = status),
      position = quartile_dodge,
      color = "black", linewidth = 0.5,
      inherit.aes = FALSE,
      show.legend = FALSE
    ) +
    ggplot2::geom_point(
      data = all_ci_data_full,
      aes(x = daytype, y = q25, group = status, color = "25th percentile"),
      position = quartile_dodge,
      size = 1.2,
      inherit.aes = FALSE
    ) +
    ggplot2::geom_point(
      data = all_ci_data_full,
      aes(x = daytype, y = q75, group = status, color = "75th percentile"),
      position = quartile_dodge,
      size = 1.2,
      inherit.aes = FALSE
    ) +
    scale_color_manual(
      values = c("25th percentile" = "black", "75th percentile" = "grey40"),
      name = NULL
    ) +
    guides(
      fill  = guide_legend(order = 1, override.aes = list(size = 5)),
      color = guide_legend(order = 2, override.aes = list(size = 5))
    ) +
    theme(legend.box = "vertical")
} else {
  p_with_quartiles <- p
  p_with_quartiles_dual <- p_dual
}


# ---------
# 7) Save and preview
# ---------
mode_tag <- if (show_percent) "pct" else "raw"
style_tag <- if (stacked_bars) "stacked" else "grouped"
output_base <- paste0("venue_behavior_grid_", mode_tag, "_", style_tag, "_charging_connected_not_occupied")
output_file_without_ci <- file.path(output_dir, paste0(output_base, "_without_ci.jpeg"))
output_file_with_ci <- file.path(output_dir, paste0(output_base, "_with_ci.jpeg"))
output_file_with_quartiles <- file.path(output_dir, paste0(output_base, "_with_quartiles.jpeg"))

# Dual-axis variants (with secondary y-axis showing hours)
output_base_dual <- paste0("venue_behavior_grid_", mode_tag, "_", style_tag, "_charging_connected_not_occupied_dual_axis")
output_file_without_ci_dual <- file.path(output_dir, paste0(output_base_dual, "_without_ci.jpeg"))
output_file_with_ci_dual <- file.path(output_dir, paste0(output_base_dual, "_with_ci.jpeg"))
output_file_with_quartiles_dual <- file.path(output_dir, paste0(output_base_dual, "_with_quartiles.jpeg"))

ggsave(output_file_without_ci, plot = p_without_ci, width = 5500, height = 4468, dpi = 254, units = "px", device = "jpeg")
ggsave(output_file_with_ci, plot = p_with_ci, width = 5500, height = 4468, dpi = 254, units = "px", device = "jpeg")
ggsave(output_file_with_quartiles, plot = p_with_quartiles, width = 5500, height = 4468, dpi = 254, units = "px", device = "jpeg")

# Save dual-axis variants (with secondary y-axis showing hours)
ggsave(output_file_without_ci_dual, plot = p_without_ci_dual, width = 5500, height = 4468, dpi = 254, units = "px", device = "jpeg")
ggsave(output_file_with_ci_dual, plot = p_with_ci_dual, width = 5500, height = 4468, dpi = 254, units = "px", device = "jpeg")
ggsave(output_file_with_quartiles_dual, plot = p_with_quartiles_dual, width = 5500, height = 4468, dpi = 254, units = "px", device = "jpeg")

message(sprintf("✅ Dual-axis plot (without CIs) saved to: %s", normalizePath(output_file_without_ci_dual)))
message(sprintf("✅ Dual-axis plot (with CIs) saved to: %s", normalizePath(output_file_with_ci_dual)))
message(sprintf("✅ Dual-axis plot (with quartiles) saved to: %s", normalizePath(output_file_with_quartiles_dual)))

print(p_with_quartiles)
message(sprintf("✅ Plot (without CIs) saved to: %s", normalizePath(output_file_without_ci)))
message(sprintf("✅ Plot (with CIs) saved to: %s", normalizePath(output_file_with_ci)))
message(sprintf("✅ Plot (with quartiles) saved to: %s", normalizePath(output_file_with_quartiles)))
