#!/usr/bin/env Rscript

# lintr-annotations.R -- convert a lintr results dump into GitHub Actions
# annotations. Part of RECETOX/github-actions; used by
# .github/workflows/r-lint.yml, which checks this repository out into
# .recetox-gh-actions and calls:
#
#   Rscript .recetox-gh-actions/scripts/lintr-annotations.R lintr_results.json
#
# Expected JSON schema (written by the lint step with
# jsonlite::write_json(..., auto_unbox = TRUE, dataframe = "rows")):
# a JSON array with one object per lint:
#
#   filename       string   path relative to the package root, e.g.
#                           "R/hello.R"
#   line_number    integer  1-based line of the lint
#   column_number  integer  1-based column of the lint
#   type           string   lintr severity: "style", "warning" or "error"
#   linter         string   name(s) of the linter(s) that fired
#   message        string   single-line lint message
#
# An empty array ("[]") means "no lints" and exits 0.
#
# Environment variables:
#   LINTR_PREFIX         package root relative to the workspace root; when
#                        set and not ".", filenames are prefixed with it so
#                        annotations point at paths inside the repository.
#   FAIL_ON_LINT         "true" -> exit non-zero when at least one lint was
#                        found (default: annotate only, exit 0).
#   GITHUB_STEP_SUMMARY  when set, a Markdown summary table is appended.

args <- commandArgs(trailingOnly = TRUE)
results_path <- if (length(args) >= 1L && nzchar(args[[1L]])) args[[1L]] else "lintr_results.json"

fail_on_lint <- tolower(Sys.getenv("FAIL_ON_LINT")) %in% c("true", "1", "yes")
prefix <- Sys.getenv("LINTR_PREFIX", ".")

# Escaping for GitHub workflow commands: data may not contain raw CR/LF and
# needs %25/%0D/%0A; property values additionally escape ':'.
esc_data <- function(x) {
  x <- gsub("%", "%25", x, fixed = TRUE)
  x <- gsub("\r", "%0D", x, fixed = TRUE)
  x <- gsub("\n", "%0A", x, fixed = TRUE)
  x
}
esc_prop <- function(x) {
  x <- gsub(":", "%3A", x, fixed = TRUE)
  esc_data(x)
}

if (!file.exists(results_path)) {
  cat(sprintf("::error::lintr results file not found: %s\n", esc_data(results_path)))
  quit(save = "no", status = 1L)
}

if (!requireNamespace("jsonlite", quietly = TRUE)) {
  cat("::error::the jsonlite package is required to read the lintr results\n")
  quit(save = "no", status = 1L)
}

res <- jsonlite::fromJSON(results_path, simplifyDataFrame = TRUE)

# "[]" parses to NULL or to a zero-row/zero-column data frame.
if (is.null(res) || !is.data.frame(res) && length(res) == 0L ||
    is.data.frame(res) && nrow(res) == 0L) {
  cat("lintr: no lints found. Hooray!\n")
  quit(save = "no", status = 0L)
}
res <- as.data.frame(res, stringsAsFactors = FALSE)

n <- nrow(res)
have <- function(col) isTRUE(col %in% names(res))
filename <- if (have("filename")) as.character(res$filename) else rep(".", n)
line <- if (have("line_number")) suppressWarnings(as.integer(res$line_number)) else rep(NA_integer_, n)
col <- if (have("column_number")) suppressWarnings(as.integer(res$column_number)) else rep(NA_integer_, n)
type <- if (have("type")) tolower(as.character(res$type)) else rep("style", n)
linter <- if (have("linter")) as.character(res$linter) else rep("lintr", n)
msg <- if (have("message")) as.character(res$message) else rep("lint", n)

# Make paths relative to the repository (annotation) root.
if (nzchar(prefix) && !prefix %in% c(".", "./")) {
  filename <- paste0(sub("/+$", "", prefix), "/", filename)
}

# lintr "error" -> ::error, everything else ("warning", "style") -> ::warning.
level <- ifelse(type == "error", "error", "warning")

for (i in seq_len(n)) {
  props <- paste0("file=", esc_prop(filename[[i]]))
  if (!is.na(line[[i]])) props <- paste0(props, ",line=", line[[i]])
  if (!is.na(col[[i]])) props <- paste0(props, ",col=", col[[i]])
  cat(sprintf("::%s %s::%s\n", level[[i]], props,
              esc_data(paste(linter[[i]], msg[[i]], sep = ": "))))
}

n_error <- sum(level == "error")
n_warning <- sum(level == "warning")
cat(sprintf("lintr: %d lint(s) reported (%d error-level, %d warning/style).\n",
            n, n_error, n_warning))

summary_file <- Sys.getenv("GITHUB_STEP_SUMMARY")
if (nzchar(summary_file)) {
  table_rows <- sprintf(
    "| %s | %s | %s | %s | %s |",
    gsub("|", "\\|", filename, fixed = TRUE),
    ifelse(is.na(line), "", as.character(line)),
    type,
    gsub("|", "\\|", linter, fixed = TRUE),
    substr(gsub("|", "\\|", msg, fixed = TRUE), 1L, 200L)
  )
  lines <- c(
    "## lintr report",
    "",
    sprintf("%d lint(s): %d error-level, %d warning/style.", n, n_error, n_warning),
    "",
    "| file | line | type | linter | message |",
    "| --- | --- | --- | --- | --- |",
    table_rows
  )
  try({
    con <- file(summary_file, open = "at")
    writeLines(lines, con)
    close(con)
  }, silent = TRUE)
}

if (fail_on_lint && n > 0L) {
  cat(sprintf("::error::lintr found %d lint(s) and fail_on_lint is enabled\n", n))
  quit(save = "no", status = 1L)
}
quit(save = "no", status = 0L)
