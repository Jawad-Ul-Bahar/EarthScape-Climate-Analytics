# EarthScape climate analysis in R
# First create the CSV extracts:
#   python scripts/export_tableau.py
# Then run this file in RStudio (set the working directory to the
# project folder) or with:  Rscript analysis/climate_analysis.R

monthly <- read.csv("exports/tableau/climate_monthly.csv")
extremes <- read.csv("exports/tableau/extreme_events.csv")
forecast <- read.csv("exports/tableau/ml_forecast.csv")

cat("Monthly records:", nrow(monthly), "\n")
cat("Cities:", paste(sort(unique(monthly$city)), collapse = ", "), "\n\n")

# Average temperature and AQI for each city
city_summary <- aggregate(
  cbind(temp_mean, humidity_mean, aqi_mean, precip_total) ~ city,
  data = monthly, mean
)
print(round(city_summary, 2))

# Correlation between weather measurements
metrics <- monthly[, c("temp_mean", "humidity_mean", "pressure_mean",
                       "wind_mean", "precip_total", "aqi_mean")]
cat("\nCorrelation matrix:\n")
print(round(cor(metrics, use = "complete.obs"), 3))

# Extreme events by type
cat("\nExtreme events by type:\n")
print(table(extremes$type))

# Plots (saved as PNG files in the exports folder)
dir.create("exports/r-plots", showWarnings = FALSE, recursive = TRUE)

yearly <- aggregate(temp_mean ~ year, data = monthly, mean)
png("exports/r-plots/yearly_temperature.png", width = 900, height = 550)
plot(yearly$year, yearly$temp_mean, type = "b", pch = 19,
     xlab = "Year", ylab = "Mean temperature (C)",
     main = "EarthScape - Yearly Mean Temperature")
dev.off()

png("exports/r-plots/temp_vs_aqi.png", width = 900, height = 550)
plot(monthly$temp_mean, monthly$aqi_mean, pch = 16, col = "steelblue",
     xlab = "Mean temperature (C)", ylab = "Mean AQI",
     main = "Temperature vs Air Quality")
dev.off()

if (nrow(forecast) > 0) {
  png("exports/r-plots/forecast.png", width = 900, height = 550)
  plot(forecast$year, forecast$value, type = "b", pch = 19,
       xlab = "Year", ylab = "Predicted temperature (C)",
       main = "EarthScape - Temperature Forecast")
  dev.off()
}

cat("\nPlots saved in exports/r-plots/\n")
