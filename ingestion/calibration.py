"""Calibration of synthetic climate values to realistic city ranges.

The bundled demo dataset is synthetic. Its raw precipitation values are
per-reading amounts, so summing roughly 900 hourly readings in a month
produced about 368 mm per month and about 4,210 mm per city per year --
far above real annual rainfall for these cities (Karachi is roughly
200-300 mm/year, Lahore roughly 600 mm/year). Monthly totals are
therefore rescaled to each city's long-term annual rainfall normal while
keeping the year-to-year variation of the source data, and redistributed
across months with a seasonal profile so the monsoon months (July and
August) carry most of the rain, as they do in Pakistan.

Annual normals below are approximate long-term averages (mm/year) used
only to keep the synthetic demo data in a realistic range.
"""

# Approximate long-term annual rainfall normals, mm per year.
ANNUAL_RAINFALL_NORMAL_MM = {
    "Karachi": 250.0,
    "Hyderabad": 200.0,
    "Multan": 180.0,
    "Quetta": 250.0,
    "Faisalabad": 350.0,
    "Lahore": 600.0,
    "Sialkot": 900.0,
    "Peshawar": 400.0,
    "Rawalpindi": 1000.0,
    "Islamabad": 1100.0,
}

# Share of annual rain falling in each month (Jan..Dec), sums to 1.0.
# Monsoon profile: most rain in July/August (southern and central cities).
_MONSOON_PROFILE = [0.03, 0.03, 0.04, 0.02, 0.02, 0.06,
                    0.30, 0.28, 0.13, 0.03, 0.02, 0.04]
# Northern profile: monsoon peak plus winter/spring western disturbances.
_NORTH_PROFILE = [0.06, 0.07, 0.09, 0.05, 0.04, 0.06,
                  0.24, 0.22, 0.09, 0.02, 0.02, 0.04]
# Western profile (Quetta, Peshawar): winter/spring rain matters more.
_WEST_PROFILE = [0.10, 0.11, 0.13, 0.08, 0.04, 0.03,
                 0.14, 0.13, 0.06, 0.04, 0.05, 0.09]

_CITY_PROFILE = {
    "Karachi": _MONSOON_PROFILE,
    "Hyderabad": _MONSOON_PROFILE,
    "Multan": _MONSOON_PROFILE,
    "Faisalabad": _MONSOON_PROFILE,
    "Lahore": _NORTH_PROFILE,
    "Sialkot": _NORTH_PROFILE,
    "Rawalpindi": _NORTH_PROFILE,
    "Islamabad": _NORTH_PROFILE,
    "Quetta": _WEST_PROFILE,
    "Peshawar": _WEST_PROFILE,
}

DEFAULT_ANNUAL_NORMAL_MM = 400.0


def annual_normal_mm(city):
    return ANNUAL_RAINFALL_NORMAL_MM.get(city, DEFAULT_ANNUAL_NORMAL_MM)


def calibrate_year_precip(city, raw_monthly, city_raw_annual_mean=None):
    """Return calibrated {month: precip_total_mm} for one city-year.

    raw_monthly maps month (1-12) to the raw summed precipitation.
    The calibrated annual total keeps this year's relative wetness
    (raw annual / the city's raw annual mean) applied to the city's
    rainfall normal. Months are then split by a blend of the seasonal
    profile (70%) and the raw monthly shares (30%), so July/August are
    clearly the wettest months without every year looking identical.
    If city_raw_annual_mean is not given, the year is scaled so its
    annual total equals the normal exactly.
    """
    raw_total = sum(max(0.0, float(v)) for v in raw_monthly.values())
    normal = annual_normal_mm(city)
    if city_raw_annual_mean and city_raw_annual_mean > 0 and raw_total > 0:
        annual_total = normal * (raw_total / city_raw_annual_mean)
    else:
        annual_total = normal
    # Guard: never let a synthetic year drift to an impossible total.
    annual_total = min(max(annual_total, normal * 0.4), normal * 1.8)

    profile = _CITY_PROFILE.get(city, _MONSOON_PROFILE)
    weights = {}
    for month in range(1, 13):
        raw_share = (max(0.0, float(raw_monthly.get(month, 0.0))) / raw_total) if raw_total > 0 else 0.0
        weights[month] = 0.7 * profile[month - 1] + 0.3 * raw_share
    weight_sum = sum(weights.values()) or 1.0
    return {
        month: round(annual_total * weights[month] / weight_sum, 2)
        for month in range(1, 13)
        if month in raw_monthly
    }


def calibrate_monthly_docs(docs):
    """Calibrate precip_total in climate_monthly-style docs in place.

    docs are dicts with city/year/month/precip_total. Returns the docs.
    Already-calibrated data (annual totals near the city normal) is left
    unchanged, so running this twice does not shrink real values.
    """
    by_city_year = {}
    for doc in docs:
        by_city_year.setdefault((doc["city"], doc["year"]), {})[doc["month"]] = doc
    raw_annual_by_city = {}
    for (city, _year), months in by_city_year.items():
        # Only complete years set the city's raw annual mean; a partial
        # final year (e.g. January 2019 only) would skew the scale.
        if len(months) == 12:
            raw_annual_by_city.setdefault(city, []).append(
                sum(float(d.get("precip_total") or 0.0) for d in months.values())
            )
    for (city, _year), months in by_city_year.items():
        annuals = raw_annual_by_city[city]
        raw_mean = sum(annuals) / len(annuals) if annuals else 0.0
        # Skip data that is already in a realistic range for the city.
        if raw_mean <= annual_normal_mm(city) * 1.8:
            continue
        raw_monthly = {m: float(d.get("precip_total") or 0.0) for m, d in months.items()}
        calibrated = calibrate_year_precip(city, raw_monthly, raw_mean)
        for month, value in calibrated.items():
            months[month]["precip_total"] = value
    return docs


def calibrate_aqi_max(aqi_max, aqi_mean=None):
    """Pull capped synthetic AQI peaks into a realistic range.

    The synthetic source capped AQI at 500, so 43% of monthly peaks sat
    exactly on 500. Real monthly peak AQI in these cities is usually in
    the 250-400 range during smog season. Values are compressed above
    300 instead of being left on the cap.
    """
    value = float(aqi_max or 0.0)
    if value <= 300:
        return round(value, 2)
    return round(300.0 + (value - 300.0) * 0.45, 2)


def calibrate_temp_max(temp_max):
    """Compress extreme synthetic temperature peaks.

    Monthly peaks above 47 C are compressed so the hottest month tops
    out near 48.4 C (Multan/Jacobabad-class heat) instead of 50.4 C
    appearing across many cities.
    """
    value = float(temp_max or 0.0)
    if value <= 47.0:
        return round(value, 2)
    return round(47.0 + (value - 47.0) * 0.4, 2)
