# Script for creating Figure 6: plots of three example daily profiles for each
# L2 behavior type, using the dataframes written by
# step_1_create_dfs_for_example_behavior_patterns.py. For each behavior type an
# overlaid and a separated (one profile per row) plot are saved, along with
# combined 2-column versions of both, to
# plots/overall_plots/random_<seed>/<today>/.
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
script_dir <- get_script_dir()
setwd(script_dir)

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

L2_behavior_types <- c("Sparse", "Always Connected", "Early Morning", "Extended Early Morning", "Morning", "All Day", "Evening", "Extended Evening", "Overnight")

## User Inputs
# random_number_seed and matlab_results_date are shared by
# every script in step_4_post_processing_and_graphs/ -- they live in
# ../current_results_variables.txt. Read them here so Python and R always
# agree on which MATLAB run is being post-processed.
read_current_results_variables <- function() {
    txt_path <- normalizePath(
        file.path(script_dir, "..", "current_results_variables.txt"),
        mustWork = TRUE
    )
    lines <- readLines(txt_path)
    parse_val <- function(key) {
        line <- grep(paste0("^\\s*", key, "\\s*="), lines, value = TRUE)[1]
        trimws(sub(".*=\\s*(.*)$", "\\1", line))
    }
    list(
        random_number_seed = parse_val("random_number_seed"),
        matlab_results_date = parse_val("matlab_results_date")
    )
}
.current_results <- read_current_results_variables()
random_number_seed <- .current_results$random_number_seed
# Date stamp of the folder that step_1_create_dfs_for_example_behavior_patterns.py wrote its
# overall_data outputs into (mirrors `matlab_results_date` in that script).
input_data_date <- .current_results$matlab_results_date
# Today's date -- stamps this script's plot outputs so each rerun gets its
# own folder (mirrors the Python script's results_date pattern).
results_date <- format(Sys.Date(), "%m_%d_%Y")

# Input mirrors the Python script's OVERALL_DFS_DIR (relative to this script):
#   data/overall_data/random_<seed>/<input_data_date>/
data_dir <- paste0(
    "data/overall_data",
    "/random_", random_number_seed,
    "/", input_data_date
)

# Plots go under a sibling `plots/` tree alongside `data/`:
#   plots/overall_plots/random_<seed>/<results_date>/
plot_save_dir <- paste0(
    "plots/overall_plots",
    "/random_", random_number_seed,
    "/", results_date
)

if (!(file.exists(plot_save_dir))) {
    dir.create(file.path(plot_save_dir), recursive = TRUE)
}

x_breaks <- c(0, 120, 240, 360, 480, 600, 720, 840, 960, 1080, 1200, 1320, 1440)
x_labels <- c("12am", "2am", "4am", "6am", "8am", "10am", "12pm", "2pm", "4pm", "6pm", "8pm", "10pm", "12am")
combined_sep_x_breaks <- c(0, 240, 480, 720, 960, 1200, 1440)
combined_sep_x_labels <- c("12am", "4am", "8am", "12pm", "4pm", "8pm", "12am")
y_breaks <- c(0, 1, 2)
y_labels <- c("Not\nOccupied", "Charging", "Connected\nNot Charging")

plot_theme <- function() {
    theme_minimal(base_family = "Helvetica") +
        theme(
            legend.position = c(0.1, 0.35),
            legend.text = element_text(size = 18),
            legend.title = element_text(size = 18),
            plot.title = element_text(size = 25),
            axis.text.y = element_text(size = 18),
            axis.title.x = element_blank(),
            axis.title.y = element_blank(),
            axis.text.x = element_text(size = 23)
        )
}

graph_example_patterns <- function(behavior_type, data_dir, plot_save_dir) {
    df <- arrow::read_feather(paste0(data_dir, "/", behavior_type, "_example_patterns.feather"), as_data_frame = TRUE)
    df$Time <- as.numeric(df$Time)
    df$Behavior <- as.numeric(df$Behavior)
    plot <- ggplot(df, aes(x = Time, y = Behavior, group = Pattern, color = Pattern)) +
        plot_theme() +
        geom_line(linewidth = 1.2) +
        coord_cartesian(ylim = c(0, 2)) +
        scale_y_continuous(breaks = y_breaks, labels = y_labels) +
        scale_x_continuous(breaks = x_breaks, labels = x_labels) +
        ggtitle(paste0(behavior_type, " Example Patterns"))
    ggsave(plot, filename = paste0(behavior_type, "_example_patterns.jpeg"), path = plot_save_dir, width = 3456, height = 2234, dpi = 254, units = "px", device = "jpeg")

    # Separated version: one pattern per row, no strip labels, shared x-axis
    sep_plot <- ggplot(df, aes(x = Time, y = Behavior, group = Pattern, color = Pattern)) +
        plot_theme() +
        theme(
            strip.text = element_blank(),
            legend.position = "none",
            plot.title = element_text(size = 18, hjust = 0.5)
        ) +
        geom_line(linewidth = 1.2) +
        coord_cartesian(ylim = c(0, 2)) +
        scale_y_continuous(breaks = c(0, 1, 2), labels = c("0", "1", "2")) +
        scale_x_continuous(breaks = x_breaks, labels = x_labels) +
        facet_grid(Pattern ~ .) +
        labs(title = "0 = Not Occupied     1 = Charging     2 = Connected Not Charging")
    ggsave(sep_plot, filename = paste0("separated_", behavior_type, "_example_patterns.jpeg"), path = plot_save_dir, width = 3456, height = 2234, dpi = 254, units = "px", device = "jpeg")

    # Return stripped-down versions for the two combined visuals
    list(
        main = plot +
            ggtitle(behavior_type) +
            theme(
                legend.position  = "bottom",
                plot.title       = element_text(hjust = 0.5, size = 32),
                legend.text      = element_text(size = 24),
                legend.title     = element_text(size = 24),
                axis.text.y      = element_text(size = 24),
                axis.text.x      = element_text(size = 28)
            ),
        sep = sep_plot +
            ggtitle(behavior_type) +
            scale_x_continuous(breaks = combined_sep_x_breaks, labels = combined_sep_x_labels) +
            theme(
                plot.title         = element_text(hjust = 0.5, size = 46),
                axis.text.y        = element_text(size = 38),
                axis.text.x        = element_text(size = 38),
                axis.text.y.left   = element_text(margin = margin(r = 20)),
                axis.text.x.bottom = element_text(margin = margin(t = 20)),
                panel.spacing.y    = unit(50, "pt"),
                plot.margin        = margin(15, 40, 15, 40)
            )
    )
}

all_plots_for_combined <- list()
sep_plots_for_combined <- list()

for (behavior_type in L2_behavior_types) {
    plots <- graph_example_patterns(behavior_type, data_dir, plot_save_dir)
    all_plots_for_combined[[behavior_type]] <- plots$main
    sep_plots_for_combined[[behavior_type]] <- plots$sep
}

n_rows_combined <- ceiling(length(L2_behavior_types) / 2)

# Combined non-separated: 2 columns, common legend at bottom
combined_main <- ggarrange(
    plotlist = all_plots_for_combined,
    ncol = 2, nrow = n_rows_combined,
    common.legend = TRUE, legend = "bottom",
    align = "hv"
)
ggsave(combined_main,
    filename = "combined_example_patterns.jpeg",
    path = plot_save_dir,
    width = 3456 * 2, height = 2234 * n_rows_combined,
    dpi = 254, units = "px", device = "jpeg"
)

# Combined separated: 2 columns, shared encoding note at bottom
combined_sep <- ggarrange(
    plotlist = sep_plots_for_combined,
    ncol = 2, nrow = n_rows_combined,
    align = "hv"
)
# Second legend line: colored line keys for each example pattern, reusing the
# separated plots' color mapping so the colors match the panels.
example_color_legend <- get_legend(
    sep_plots_for_combined[[1]] +
        guides(color = guide_legend(override.aes = list(linewidth = 3))) +
        theme(
            legend.position = "bottom",
            legend.title = element_blank(),
            legend.text = element_text(size = 38, face = "bold", margin = margin(l = 10, r = 60)),
            legend.key.width = unit(90, "pt")
        )
)
combined_sep <- annotate_figure(
    combined_sep,
    bottom = gridExtra::arrangeGrob(
        text_grob(
            "0 = Not Occupied     1 = Charging     2 = Connected Not Charging",
            size = 38, face = "bold", hjust = 0.5
        ),
        example_color_legend,
        ncol = 1,
        heights = unit(c(70, 110), "pt")
    )
)
ggsave(combined_sep,
    filename = "combined_separated_example_patterns.jpeg",
    path = plot_save_dir,
    width = 3456 * 2, height = 2300 * n_rows_combined,
    dpi = 254, units = "px", device = "jpeg"
)
