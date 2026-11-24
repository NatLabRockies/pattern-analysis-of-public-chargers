# Script for creating a visual with box-and-whisker plots (subplot per venue,
# three boxes per subplot: Charging, Connected Not Charging, Not Occupied)
# showing the per-station-day distributions across all station-days.
#
# Input CSV comes from calculate_charging_connected_time_distributions.py.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

require("rstudioapi")
current_path <- getActiveDocumentContext()$path
setwd(dirname(current_path))

## user inputs
l2_or_dc <- "L2"

# Which day_type slice to plot. "All" pools weekdays + weekends (averaging
# across all station-days); "Weekday" or "Weekend" render the split versions.
day_type_to_plot <- "All"

# random_number_seed, cluster_algorithm, and matlab_results_date are shared
# by every plotting script in graphs_for_paper_may_2026 -- they live in
# current_results_variables.txt at the root of that folder.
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

# Expected venue ordering. "Overall" is added at the end so the last panel
# pools every venue's station-days.
venue_levels <- c("Business", "Fleet", "Govt", "Hotel", "Leisure", "Med", "Parking", "Retail", "Travel", "Overall")
venue_labels <- c(
    "Business" = "Business",
    "Fleet"    = "Fleet",
    "Govt"     = "Govt. Office",
    "Hotel"    = "Hotel",
    "Leisure"  = "Leisure",
    "Med"      = "Med. or Educ.",
    "Parking"  = "Parking",
    "Retail"   = "Retail",
    "Travel"   = "Travel",
    "Overall"  = "Overall"
)

status_levels <- c("CH", "CNC", "NO")
status_labels <- c(
    CH  = "Charging",
    CNC = "Connected\nNot Charging",
    NO  = "Not\nOccupied"
)
color_values <- c(
    CH  = "#1b9e77",
    CNC = "#d95f02",
    NO  = "#7570b3"
)

# save directory (mirrors output dirs of the other May-2026 paper scripts)
DATE <- format(Sys.Date(), "%m_%d_%Y")
output_dir <- file.path(cluster_algorithm, paste0("random_", random_number_seed), DATE)
if (!(file.exists(output_dir))) {
    dir.create(file.path(output_dir), recursive = TRUE)
}

library(tidyverse)

# ---------
# Load precomputed 5-number summaries + Tukey whiskers
# ---------
input_csv <- file.path(
    "data",
    cluster_algorithm,
    paste0("random_", random_number_seed),
    results_date,
    paste0(l2_or_dc, "_station_day_box_stats.csv")
)
if (!file.exists(input_csv)) {
    stop(sprintf(
        "Missing input file: %s. Run calculate_charging_connected_time_distributions.py first.",
        input_csv
    ))
}

box_stats <- readr::read_csv(input_csv, show_col_types = FALSE) %>%
    dplyr::filter(day_type == day_type_to_plot) %>%
    dplyr::mutate(
        venue  = factor(venue, levels = venue_levels),
        status = factor(status, levels = status_levels)
    )

if (nrow(box_stats) == 0L) {
    stop(sprintf(
        "No rows in %s with day_type = '%s'. Available day_type values: %s.",
        input_csv, day_type_to_plot,
        paste(unique(readr::read_csv(input_csv, show_col_types = FALSE)$day_type), collapse = ", ")
    ))
}

# Per-venue station and station-day (profile) counts shown under each facet
# header. Counts are identical across statuses, so keep one row per venue.
venue_n <- box_stats %>%
    dplyr::filter(status == "CH") %>%
    dplyr::select(venue, n, n_stations) %>%
    dplyr::distinct()
facet_labels <- setNames(
    sprintf(
        "%s\n%s stations\n%s profiles",
        venue_labels[as.character(venue_n$venue)],
        formatC(venue_n$n_stations, format = "d", big.mark = ","),
        formatC(venue_n$n, format = "d", big.mark = ",")
    ),
    as.character(venue_n$venue)
)
  
# ---------
# Plot theme
# ---------
plot_theme <- function() {
    theme_minimal(base_family = "Helvetica") +
        theme(
            strip.background = element_rect(fill = "white", color = NA),
            strip.text = element_text(size = 18, face = "bold"),
            legend.position = "bottom",
            legend.text = element_text(size = 18),
            legend.title = element_blank(),
            legend.box.background = element_rect(colour = "black", fill = "white"),
            plot.title = element_text(size = 24, hjust = 0.5),
            plot.subtitle = element_text(size = 14, hjust = 0.5, color = "grey30"),
            axis.title.x = element_blank(),
            axis.title.y = element_text(size = 20),
            axis.text.x = element_text(size = 16),
            axis.text.y = element_text(size = 16),
            panel.spacing = unit(1.2, "lines"),
            plot.margin = margin(t = 15, r = 15, b = 5, l = 15, unit = "mm")
        )
}

# ---------
# Build the box plot (one subplot per venue, three boxes per subplot)
# geom_boxplot(stat = "identity") lets us feed the precomputed 5-number
# summary directly, so the plot draws instantly even for millions of pooled
# station-days.
# ---------
p <- ggplot(box_stats, aes(x = status, fill = status)) +
    geom_boxplot(
        aes(
            ymin = ymin, lower = lower, middle = middle,
            upper = upper, ymax = ymax
        ),
        stat = "identity",
        width = 0.6,
        color = "black",
        alpha = 0.85
    ) +
    geom_point(
        aes(y = mean, shape = "Mean"),
        size = 4, fill = "white", color = "black", stroke = 0.8
    ) +
    facet_wrap(~venue, ncol = 5, labeller = labeller(venue = facet_labels)) +
    scale_x_discrete(labels = status_labels) +
    scale_y_continuous(
        limits = c(0, 24),
        breaks = c(0, 6, 12, 18, 24),
        expand = expansion(mult = c(0, 0.02))
    ) +
    scale_fill_manual(
        values = color_values,
        breaks = status_levels,
        labels = c(
            "Charging",
            "Connected Not Charging",
            "Not Occupied"
        )
    ) +
    scale_shape_manual(
        name = NULL,
        values = c(Mean = 23),
        labels = c(Mean = "Mean"),
        guide = guide_legend(override.aes = list(fill = "white", color = "black", size = 4, stroke = 0.6))
    ) +
    labs(
        title = sprintf(
            "%s station-day distributions of Charging, Connected Not Charging, and Not Occupied time",
            l2_or_dc
        ),
        y = "Hours per day"
    ) +
    plot_theme()

# ---------
# Save and preview
# ---------
output_base <- paste0(
    l2_or_dc,
    "_station_day_box_plots_by_venue_",
    tolower(day_type_to_plot)
)
output_file <- file.path(output_dir, paste0(output_base, ".jpeg"))

ggsave(
    output_file,
    plot = p,
    width = 5500, height = 3500, dpi = 254, units = "px", device = "jpeg"
)

print(p)
message(sprintf("\u2705 Plot saved to: %s", normalizePath(output_file)))
