import os
import time
from datetime import datetime
from typing import Dict
import requests
import pandas as pd
from etl_script.constants import (
    LOCAL_TMP_DATA_DIR,
    OPEN_METEO_FOLDER
)
from etl_script.SharePoint_utility import SharePoint__upload_file

# ===================== CONFIG =====================
TIMEFORMAT = "iso8601"
TEMPERATURE_UNIT = "celsius"
WIND_SPEED_UNIT = "kmh"
PRECIP_UNIT = "mm"
CELL_SELECTION = "land"
PAST_DAYS = 5
FORECAST_DAYS = 16
TIMEZONE = "auto"

# Daily variables
DAILY_VARS = [
    "weather_code",
    "temperature_2m_max", "temperature_2m_mean", "temperature_2m_min",
    "apparent_temperature_max", "apparent_temperature_mean", "apparent_temperature_min",
    "sunrise", "sunset", "daylight_duration", "sunshine_duration",
    "uv_index_max", "uv_index_clear_sky_max",
    "precipitation_sum", "rain_sum", "showers_sum", "snowfall_sum",
    "precipitation_hours",
    "precipitation_probability_max", "precipitation_probability_mean", "precipitation_probability_min",
    "wind_speed_10m_max", "wind_gusts_10m_max", "wind_direction_10m_dominant",
    "shortwave_radiation_sum", "et0_fao_evapotranspiration",
]

# Locations
LOCATIONS = [
    {"country":"Brazil","admin":"Minas Gerais","name":"Varginha (Sul de Minas)", "lat":-21.55167,"lon":-45.43},
    {"country":"Brazil","admin":"Espírito Santo","name":"Colatina", "lat":-19.5394,"lon":-40.6306},
    {"country":"Brazil","admin":"São Paulo","name":"Franca (Mogiana)", "lat":-20.5386,"lon":-47.4008},
    {"country":"Brazil","admin":"Bahia","name":"Vitória da Conquista", "lat":-14.86583,"lon":-40.83889},
    {"country":"Vietnam","admin":"Đắk Lắk","name":"Buôn Ma Thuột", "lat":12.6675,"lon":108.0378},
    {"country":"Vietnam","admin":"Lâm Đồng","name":"Đà Lạt", "lat":11.94646,"lon":108.44193},
    {"country":"Vietnam","admin":"Gia Lai","name":"Pleiku", "lat":13.98333,"lon":108.0},
    {"country":"Vietnam","admin":"Đắk Nông","name":"Gia Nghĩa", "lat":12.004,"lon":107.691},
]

# ===================== HELPERS =====================
def safe_name(*parts) -> str:
    """Tạo tên hợp lệ cho file từ các phần string"""
    s = "_".join(str(p) for p in parts)
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in s).strip()

def ensure_tmp_dir():
    tmp_dir = os.path.join(LOCAL_TMP_DATA_DIR, "open_meteo")
    os.makedirs(tmp_dir, exist_ok=True)
    return tmp_dir

def request_json(url: str, params: Dict, max_retry=3, timeout=90):
    for i in range(max_retry):
        try:
            r = requests.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if i == max_retry - 1:
                raise
            time.sleep(1.5 * (i + 1))

def df_from_daily(block: dict) -> pd.DataFrame:
    """Chuyển dữ liệu daily từ JSON sang DataFrame"""
    if not block or "time" not in block:
        return pd.DataFrame()
    df = pd.DataFrame(block)
    cols = ["time"] + [c for c in df.columns if c != "time"]
    return df[cols]

# ===================== MAIN LOGIC =====================
def download_and_upload(lat: float, lon: float, base_name: str, location_info: dict):
    base_url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": ",".join(DAILY_VARS),
        "timezone": TIMEZONE,
        "timeformat": TIMEFORMAT,
        "temperature_unit": TEMPERATURE_UNIT,
        "wind_speed_unit": WIND_SPEED_UNIT,
        "precipitation_unit": PRECIP_UNIT,
        "cell_selection": CELL_SELECTION,
        "past_days": PAST_DAYS,
        "forecast_days": FORECAST_DAYS,
    }

    data = request_json(base_url, params)
    daily_df = df_from_daily(data.get("daily", {}))

    if daily_df.empty:
        print(f"[WARN] {base_name}: empty daily data")
        return
    
    for col, value in location_info.items():
        daily_df.insert(1, col, value)

    # Tạo file tạm
    tmp_dir = ensure_tmp_dir()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    tmp_file_path = os.path.join(tmp_dir, f"openmeteo_{base_name}_{timestamp}.csv")
    daily_df.to_csv(tmp_file_path, index=False, encoding="utf-8-sig")

    # Upload lên SharePoint
    SharePoint__upload_file(tmp_file_path, OPEN_METEO_FOLDER)
    print(f"[OK] {base_name}: uploaded to SharePoint")

    # Xóa file tạm
    os.remove(tmp_file_path)

def main():
    for loc in LOCATIONS:
        base = safe_name(loc["country"], loc["admin"], loc["name"])
        print(f"\n=== {loc['country']} / {loc['admin']} / {loc['name']} ===")
        download_and_upload(loc["lat"], loc["lon"], base, location_info=loc)

if __name__ == "__main__":
    main()
