# Script for plotting Figure 2: a 2x3 grid of example L2 daily profiles, using
# the example_patterns.csv written by
# step_1_create_dfs_for_example_profile_and_transformed_version.py. The plot is
# saved to plots/<today>/example_patterns.jpeg.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

# Resolve this script's directory so it can be run interactively in RStudio
# or non-interactively via `Rscript`.
get_script_dir <- function() {
    args <- commandArgs(trailingOnly = FALSE)
    file_arg <- grep("^--file=", args, value = TRUE)
    if (length(file_arg) > 0) {
        return(normalizePath(dirname(sub("^--file=", "", file_arg[1]))))
    }
    if (requireNamespace("rstudioapi", quietly = TRUE) && rstudioapi::isAvailable()) {
        return(dirname(rstudioapi::getActiveDocumentContext()$path))
    }
    return(getwd())
}
setwd(get_script_dir())

require("formatR")
require("tidyr")
require("ggplot2")
require("feather")
require("arrow")
library(dplyr)
library(forcats)
library(viridis)
library(glue)
library(grid)
library(ggpubr)

# Date-stamped folder written by
# step_1_create_dfs_for_example_profile_and_transformed_version.py. Update to
# match the run whose example_patterns.csv should be plotted.
data_date <- "07_17_2026"

# read csv into df
df <- read.csv(file.path("data", data_date, "example_patterns.csv"))
# Preserve the Example 1..6 ordering emitted by the Python script instead
# of falling back to alphabetical facet ordering.
df$Pattern <- factor(df$Pattern, levels = paste("Example", 1:6))

DATE <- format(Sys.Date(), "%m_%d_%Y")

plot_save_dir <- file.path("plots", DATE)

if (!(file.exists(plot_save_dir))) {
    dir.create(file.path(plot_save_dir), recursive = TRUE)
}

x_breaks <- c(0, 240, 480, 720, 960, 1200, 1440)
x_labels <- c("12am", "4am", "8am", "12pm", "4pm", "8pm", "12am")
y_breaks <- c(0, 1, 2)
y_labels <- c("Not\nOccupied (0)", "Charging (1)", "Connected\nNot Charging (2)")

plot_theme <- function() {
    theme_minimal(base_family = "Helvetica") +
        theme(
            legend.position = "none",
            plot.title = element_text(size = 22),
            strip.text = element_blank(),
            axis.text.y = element_text(size = 14),
            axis.title.x = element_blank(),
            axis.title.y = element_blank(),
            axis.text.x = element_text(size = 14),
            panel.spacing = unit(1.5, "lines")
        )
}


plot <- ggplot(df, aes(x = Time, y = Behavior, group = Pattern)) +
    plot_theme() +
    geom_line() +
    coord_cartesian(ylim = c(0, 2)) +
    scale_y_continuous(breaks = y_breaks, labels = y_labels) +
    scale_x_continuous(breaks = x_breaks, labels = x_labels) +
    facet_wrap(~Pattern, ncol = 3, nrow = 2)
ggsave(plot, filename = paste0("example_patterns.jpeg"), path = plot_save_dir, width = 3456, height = 2234, dpi = 254, units = "px", device = "jpeg")
