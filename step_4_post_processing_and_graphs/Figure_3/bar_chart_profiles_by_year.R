# Script for creating Figure 3: a bar plot of the number of L2 daily charging
# profiles by year (plus a Total bar), using the yearly counts written by
# ../Figure_4/step_1_calculate_state_yearly_and_total_counts.py. The plot is saved to
# <today>/daily_charging_profiles_by_year_L2.jpeg.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

require("rstudioapi")
current_path <- getActiveDocumentContext()$path
setwd(dirname(current_path))

library(ggplot2)
library(scales)

plot_theme <- function() {
    theme_minimal(base_family = "Helvetica") %+replace%
        theme(
            legend.position = c(0.1, 0.35),
            legend.text = element_text(size = 18),
            legend.title = element_text(size = 18),
            plot.title = element_text(size = 25),
            axis.text.y = element_text(size = 18),
            axis.title.x = element_blank(),
            axis.title.y = element_text(size = 23, angle = 90, vjust = 1.5),
            axis.text.x = element_text(size = 23)
        )
}

DATE <- format(Sys.Date(), "%m_%d_%y")

plot_save_dir <- DATE

if (!(file.exists(plot_save_dir))) {
    dir.create(file.path(plot_save_dir), recursive = TRUE)
}

# ---------------------------------------------------------------------------
# read profile_data_date from the shared current_results_variables file so
# this stays in sync with ../Figure_4/step_1_calculate_state_yearly_and_total_counts.py,
# which produces the yearly counts.
# ---------------------------------------------------------------------------
current_results_path <- normalizePath(
    file.path("..", "current_results_variables.txt"),
    mustWork = TRUE
)
current_results_lines <- readLines(current_results_path)
current_results <- list()
for (line in current_results_lines) {
    if (grepl("=", line, fixed = TRUE)) {
        parts <- strsplit(line, "=", fixed = TRUE)[[1]]
        current_results[[trimws(parts[1])]] <- trimws(parts[2])
    }
}
profile_data_date <- current_results[["profile_data_date"]]

counts_dir <- file.path(
    "..", "Figure_4", "data", profile_data_date
)

counts_file <- file.path(counts_dir, "L2_yearly_counts.csv")
raw <- read.csv(counts_file, stringsAsFactors = FALSE)

total <- sum(raw$count)
data <- data.frame(
    Year = factor(
        c(as.character(raw$year), "Total"),
        levels = c(as.character(raw$year), "Total")
    ),
    Profiles = c(raw$count, total)
)

plot <- ggplot(data, aes(x = Year, y = Profiles)) +
    geom_bar(stat = "identity", show.legend = FALSE) +
    geom_text(aes(label = scales::comma(Profiles)), vjust = -0.5, size = 7) +
    scale_y_continuous(
        labels = scales::label_number(scale = 1e-6, suffix = "M"),
        breaks = seq(0, max(data$Profiles), by = 500000)
    ) +
    labs(
        x = NULL,
        y = "Number of Daily Charging Profiles in Millions"
    ) +
    plot_theme()

ggsave(
    plot,
    filename = "daily_charging_profiles_by_year_L2.jpeg",
    path = plot_save_dir,
    width = 3456, height = 2234, dpi = 254, units = "px", device = "jpeg"
)
