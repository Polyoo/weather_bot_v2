# ============================================================
#  weather.py — AMBIL DATA CUACA SEBENAR (Open-Meteo, PERCUMA)
#  Tanpa API key, tanpa daftar — terus guna!
# ============================================================

import requests
import logging
from dataclasses import dataclass
from typing import Optional, Dict
from datetime import datetime, timezone
from config import OPEN_METEO_URL, CITIES

logger = logging.getLogger(__name__)


@dataclass
class WeatherForecast:
    city: str
    current_temp_c: float
    current_temp_f: float
    feels_like_c: float
    feels_like_f: float
    high_today_c: float
    high_today_f: float
    low_today_c: float
    low_today_f: float
    humidity: float
    condition: str
    confidence: float       # 0.0 - 1.0 keyakinan forecast
    fetched_at: str


def celsius_to_fahrenheit(c: float) -> float:
    return round((c * 9/5) + 32, 1)


def fahrenheit_to_celsius(f: float) -> float:
    return round((f - 32) * 5/9, 1)


def get_weather_condition(code: int) -> str:
    """Tukar WMO weather code kepada description."""
    conditions = {
        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy",
        3: "Overcast", 45: "Foggy", 48: "Icy fog",
        51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
        61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
        71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
        80: "Slight showers", 81: "Moderate showers", 82: "Violent showers",
        95: "Thunderstorm", 96: "Thunderstorm with hail",
    }
    return conditions.get(code, f"Code {code}")


def get_confidence(temp_c: float, high_c: float, low_c: float) -> float:
    """
    Kira keyakinan forecast berdasarkan spread suhu hari ini.
    Spread kecil = lebih yakin = confidence tinggi.
    """
    spread = high_c - low_c
    if spread <= 3:
        return 0.95   # Sangat yakin
    elif spread <= 6:
        return 0.85   # Yakin
    elif spread <= 10:
        return 0.70   # Sederhana yakin
    elif spread <= 15:
        return 0.55   # Kurang yakin
    else:
        return 0.40   # Tidak pasti


def fetch_forecast(city_name: str) -> Optional[WeatherForecast]:
    """
    Ambil forecast cuaca dari Open-Meteo.
    PERCUMA, tanpa API key, data dari NOAA + ECMWF.
    """
    city = CITIES.get(city_name)
    if not city:
        logger.warning(f"Bandar {city_name} tidak dijumpai dalam config")
        return None

    try:
        params = {
            "latitude":              city["lat"],
            "longitude":             city["lon"],
            "current":               [
                "temperature_2m",
                "apparent_temperature",
                "relative_humidity_2m",
                "weather_code"
            ],
            "daily":                 [
                "temperature_2m_max",
                "temperature_2m_min",
            ],
            "temperature_unit":      "celsius",
            "timezone":              "auto",
            "forecast_days":         1
        }

        r = requests.get(OPEN_METEO_URL, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()

        current = data.get("current", {})
        daily   = data.get("daily", {})

        temp_c       = float(current.get("temperature_2m", 0))
        feels_c      = float(current.get("apparent_temperature", 0))
        humidity     = float(current.get("relative_humidity_2m", 0))
        weather_code = int(current.get("weather_code", 0))

        high_c = float(daily.get("temperature_2m_max", [temp_c])[0])
        low_c  = float(daily.get("temperature_2m_min", [temp_c])[0])

        confidence = get_confidence(temp_c, high_c, low_c)

        forecast = WeatherForecast(
            city           = city_name,
            current_temp_c = round(temp_c, 1),
            current_temp_f = celsius_to_fahrenheit(temp_c),
            feels_like_c   = round(feels_c, 1),
            feels_like_f   = celsius_to_fahrenheit(feels_c),
            high_today_c   = round(high_c, 1),
            high_today_f   = celsius_to_fahrenheit(high_c),
            low_today_c    = round(low_c, 1),
            low_today_f    = celsius_to_fahrenheit(low_c),
            humidity       = humidity,
            condition      = get_weather_condition(weather_code),
            confidence     = confidence,
            fetched_at     = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
        )

        logger.info(
            f"  🌡️  {city_name}: "
            f"{temp_c}°C / {forecast.current_temp_f}°F | "
            f"High: {high_c}°C / {forecast.high_today_f}°F | "
            f"Low: {low_c}°C / {forecast.low_today_f}°F | "
            f"Confidence: {confidence*100:.0f}%"
        )

        return forecast

    except Exception as e:
        logger.error(f"❌ Gagal ambil cuaca {city_name}: {e}")
        return None


def fetch_all_forecasts() -> Dict[str, WeatherForecast]:
    """Ambil forecast untuk semua bandar."""
    logger.info("🌤️  Mengambil data cuaca dari Open-Meteo...")
    results = {}
    for city_name in CITIES:
        forecast = fetch_forecast(city_name)
        if forecast:
            results[city_name] = forecast
    logger.info(f"✅ Data cuaca {len(results)} bandar diambil")
    return results
