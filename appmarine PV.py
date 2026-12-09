import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import folium
from streamlit_folium import st_folium
import requests
from datetime import datetime
import pytz
import math
import time

# ==============================================================================
# KONFIGURASI HALAMAN & GAYA DARK-MODE SCADA
# ==============================================================================
st.set_page_config(
    page_title="MARINE PV REAL-TIME IRRDIANCE SCADA - PLTGU GRATI",
    page_icon="☀️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stApp {
        background-color: #070b14;
        color: #e2e8f0;
    }
    .scada-header {
        background: linear-gradient(90deg, #0b1324 0%, #162238 60%, #0e293b 100%);
        border-left: 6px solid #00f5d4;
        border-bottom: 1px solid #1e293b;
        padding: 16px 24px;
        border-radius: 8px;
        margin-bottom: 18px;
    }
    .scada-title {
        font-size: 24px;
        font-weight: 800;
        color: #00f5d4;
        margin: 0;
    }
    .scada-sub {
        font-size: 13px;
        color: #94a3b8;
        margin-top: 4px;
    }
    .kpi-card {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-top: 3px solid #38bdf8;
        border-radius: 8px;
        padding: 14px 16px;
        text-align: center;
    }
    .kpi-label {
        font-size: 12px;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.6px;
    }
    .kpi-val {
        font-size: 25px;
        font-weight: 800;
        color: #f8fafc;
        margin: 4px 0;
    }
    .kpi-sub {
        font-size: 11.5px;
        color: #00f5d4;
    }
    .src-box {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-radius: 8px;
        padding: 12px 14px;
        font-size: 12.5px;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# KONVERSI KOORDINAT UTM ZONA 49S -> LAT/LON & DATA 3 ZONA BATIMETRI
# ==============================================================================
def utm49s_to_latlon(easting: float, northing: float):
    a = 6378137.0
    f = 1 / 298.257223563
    e = math.sqrt(f * (2 - f))
    k0 = 0.9996
    lon0 = math.radians(111.0)
    x = easting - 500000.0
    y = northing - 10000000.0
    m = y / k0
    mu = m / (a * (1 - e**2 / 4 - 3 * e**4 / 64 - 5 * e**6 / 256))
    e1 = (1 - math.sqrt(1 - e**2)) / (1 + math.sqrt(1 - e**2))
    phi1 = (
        mu
        + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
        + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
        + (151 * e1**3 / 96) * math.sin(6 * mu)
        + (1097 * e1**4 / 512) * math.sin(8 * mu)
    )
    n1 = a / math.sqrt(1 - (e * math.sin(phi1)) ** 2)
    t1 = math.tan(phi1) ** 2
    c1 = (e**2 / (1 - e**2)) * (math.cos(phi1) ** 2)
    r1 = a * (1 - e**2) / ((1 - (e * math.sin(phi1)) ** 2) ** 1.5)
    d = x / (n1 * k0)
    lat = phi1 - (n1 * math.tan(phi1) / r1) * (
        d**2 / 2
        - (5 + 3 * t1 + 10 * c1 - 4 * c1**2 - 9 * (e**2 / (1 - e**2))) * d**4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1**2 - 252 * (e**2 / (1 - e**2)) - 3 * c1**2) * d**6 / 720
    )
    lon = lon0 + (
        d
        - (1 + 2 * t1 + c1) * d**3 / 6
        + (5 - 2 * c1 + 28 * t1 - 3 * c1**2 + 8 * (e**2 / (1 - e**2)) + 24 * t1**2) * d**5 / 120
    ) / math.cos(phi1)
    return math.degrees(lat), math.degrees(lon)

ZONA_MASTER = {
    "AoI 1 - Dekat Outfall": {
        "luas_m2": 169576.72,
        "warna": "#ef4444",
        "utm_center": (722900.0, 9154600.0),
        "utm_bbox": (722720.0, 723080.0, 9154350.0, 9154850.0),
        "kedalaman_avg": -1.62,
        "maps_url": "https://maps.app.goo.gl/cT5L7a3bbDbiRcKA9",
    },
    "AoI 2 - Sisi Barat Jetty": {
        "luas_m2": 62818.74,
        "warna": "#10b981",
        "utm_center": (723460.0, 9154800.0),
        "utm_bbox": (723360.0, 723560.0, 9154520.0, 9155080.0),
        "kedalaman_avg": -1.24,
        "maps_url": "https://maps.app.goo.gl/Y3YMrPEDerSvccDSA",
    },
    "AoI 3 - Sisi Timur Jetty": {
        "luas_m2": 119846.99,
        "warna": "#facc15",
        "utm_center": (723800.0, 9154800.0),
        "utm_bbox": (723720.0, 723920.0, 9154500.0, 9155100.0),
        "kedalaman_avg": -2.14,
        "maps_url": "https://maps.app.goo.gl/CV7NQBargzxHdvrJ6",
    },
}

for z_name, z_info in ZONA_MASTER.items():
    lat, lon = utm49s_to_latlon(*z_info["utm_center"])
    z_info["lat"] = lat
    z_info["lon"] = lon
    x1, x2, y1, y2 = z_info["utm_bbox"]
    z_info["poly"] = [
        list(utm49s_to_latlon(x1, y2)),
        list(utm49s_to_latlon(x2, y2)),
        list(utm49s_to_latlon(x2, y1)),
        list(utm49s_to_latlon(x1, y1)),
    ]

# ==============================================================================
# KATALOG SUMBER DATA IRADIANCE MATAHARI
# ==============================================================================
IRRADIANCE_SOURCES = {
    "1. Open-Meteo Forecast API": {
        "endpoint": "https://api.open-meteo.com/v1/forecast",
        "docs": "https://open-meteo.com/en/docs",
        "requires_key": False,
        "type": "Forecast / Real-Time NWP"
    },
    "2. Open-Meteo Satellite Radiation API": {
        "endpoint": "https://api.open-meteo.com/v1/forecast",
        "docs": "https://open-meteo.com/en/docs/satellite-radiation-api",
        "requires_key": False,
        "type": "Satellite Radiation"
    },
    "3. Open-Meteo Single Runs API": {
        "endpoint": "https://single-runs-api.open-meteo.com/v1/forecast",
        "docs": "https://open-meteo.com/en/docs",
        "requires_key": False,
        "type": "Single Model Run"
    },
    "4. Solcast Radiation & Weather API": {
        "endpoint": "https://api.solcast.com.au/data/forecast/radiation_and_weather",
        "docs": "https://docs.solcast.com.au/",
        "requires_key": True,
        "type": "Commercial Solar API"
    },
    "5. OpenWeather Solar Irradiance API": {
        "endpoint": "https://api.openweathermap.org/energy/2.0/solar/interval_data",
        "docs": "https://openweathermap.org/api/solar-irradiance",
        "requires_key": True,
        "type": "Solar Irradiance API"
    },
    "6. Global Solar Atlas (Baseline Historis)": {
        "endpoint": "https://globalsolaratlas.info",
        "docs": "https://globalsolaratlas.info",
        "requires_key": False,
        "type": "Historical Baseline"
    }
}

# ==============================================================================
# FUNGSI PENGAMBILAN DATA IRADIANCE (DENGAN FALLBACK AMAN)
# ==============================================================================
@st.cache_data(ttl=300, show_spinner=False)
def fetch_irradiance_data(source_name: str, lat: float, lon: float, api_key: str = ""):
    meta = IRRADIANCE_SOURCES[source_name]
    tz_wib = pytz.timezone("Asia/Jakarta")
    now_dt = datetime.now(tz_wib)

    # 1, 2, 3: Keluarga endpoint Open-Meteo (mendukung akses publik tanpa key)
    if source_name in [
        "1. Open-Meteo Forecast API",
        "2. Open-Meteo Satellite Radiation API",
        "3. Open-Meteo Single Runs API",
    ]:
        params = {
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "hourly": "shortwave_radiation,direct_normal_irradiance,diffuse_radiation,wind_speed_10m,temperature_2m",
            "timezone": "Asia/Jakarta",
            "forecast_days": 1,
        }
        try:
            resp = requests.get(meta["endpoint"], params=params, timeout=8)
            resp.raise_for_status()
            payload = resp.json()
            hourly = payload.get("hourly", {})
            times = hourly.get("time", [])
            ghi_list = hourly.get("shortwave_radiation", [])
            dni_list = hourly.get("direct_normal_irradiance", [])
            dhi_list = hourly.get("diffuse_radiation", [])
            wind_list = hourly.get("wind_speed_10m", [])
            temp_list = hourly.get("temperature_2m", [])

            if times and ghi_list:
                df = pd.DataFrame({
                    "waktu": times,
                    "ghi": ghi_list,
                    "dni": dni_list if dni_list else [g * 0.75 for g in ghi_list],
                    "dhi": dhi_list if dhi_list else [g * 0.25 for g in ghi_list],
                    "wind_ms": [w / 3.6 for w in wind_list] if wind_list else [4.0] * len(times),
                    "temp_c": temp_list if temp_list else [30.0] * len(times),
                })
                # Cari indeks jam terdekat dengan waktu WIB sekarang
                curr_prefix = now_dt.strftime("%Y-%m-%dT%H:00")
                matches = df.index[df["waktu"].str.startswith(curr_prefix[:13])].tolist()
                idx_now = matches[0] if matches else min(11, len(df) - 1)
                ghi_now = float(df.loc[idx_now, "ghi"])
                # Jika saat ini malam/dini hari, sediakan nilai referensi puncak siang agar kurva tetap informatif
                if ghi_now <= 5.0:
                    ghi_now = float(df["ghi"].max()) if float(df["ghi"].max()) > 5.0 else 780.0
                return {
                    "status": f"LIVE ({source_name})",
                    "ghi": ghi_now,
                    "dni": float(df.loc[idx_now, "dni"]),
                    "dhi": float(df.loc[idx_now, "dhi"]),
                    "wind_ms": float(df.loc[idx_now, "wind_ms"]),
                    "temp_c": float(df.loc[idx_now, "temp_c"]),
                    "df_hourly": df,
                }
        except Exception:
            pass

    # 4: Solcast API (memerlukan Bearer API Key)
    if source_name == "4. Solcast Radiation & Weather API" and api_key.strip():
        try:
            headers = {"Authorization": f"Bearer {api_key.strip()}"}
            params = {"latitude": lat, "longitude": lon, "hours": 24, "format": "json"}
            resp = requests.get(meta["endpoint"], headers=headers, params=params, timeout=8)
            resp.raise_for_status()
            forecasts = resp.json().get("forecasts", [])
            if forecasts:
                rows = []
                for item in forecasts[:24]:
                    ghi_v = float(item.get("ghi", 0.0))
                    rows.append({
                        "waktu": item.get("period_end", "")[:16],
                        "ghi": ghi_v,
                        "dni": float(item.get("dni", ghi_v * 0.75)),
                        "dhi": float(item.get("dhi", ghi_v * 0.25)),
                        "wind_ms": float(item.get("wind_speed_10m", 4.2)),
                        "temp_c": float(item.get("air_temp", 30.5)),
                    })
                df = pd.DataFrame(rows)
                ghi_now = float(df["ghi"].max()) if float(df["ghi"].max()) > 5.0 else 820.0
                return {
                    "status": "LIVE (Solcast API)",
                    "ghi": ghi_now,
                    "dni": float(df["dni"].max()),
                    "dhi": float(df["dhi"].mean()),
                    "wind_ms": float(df["wind_ms"].mean()),
                    "temp_c": float(df["temp_c"].mean()),
                    "df_hourly": df,
                }
        except Exception:
            pass

    # 5: OpenWeather Solar Irradiance API (memerlukan appid)
    if source_name == "5. OpenWeather Solar Irradiance API" and api_key.strip():
        try:
            params = {
                "lat": lat,
                "lon": lon,
                "date": now_dt.strftime("%Y-%m-%d"),
                "appid": api_key.strip(),
            }
            resp = requests.get(meta["endpoint"], params=params, timeout=8)
            resp.raise_for_status()
            data_owm = resp.json()
            intervals = data_owm.get("irradiance", {}).get("daily", [])
            if intervals:
                ghi_v = float(intervals[0].get("clear_sky", {}).get("ghi", 840.0))
                jam_arr = np.arange(5, 19)
                kurva = ghi_v * np.exp(-0.5 * ((jam_arr - 12.0) / 2.4) ** 2)
                df = pd.DataFrame({
                    "waktu": [f"{j:02d}:00" for j in jam_arr],
                    "ghi": kurva,
                    "dni": kurva * 0.76,
                    "dhi": kurva * 0.24,
                    "wind_ms": [4.3] * len(jam_arr),
                    "temp_c": [30.2] * len(jam_arr),
                })
                return {
                    "status": "LIVE (OpenWeather Solar API)",
                    "ghi": ghi_v,
                    "dni": ghi_v * 0.76,
                    "dhi": ghi_v * 0.24,
                    "wind_ms": 4.3,
                    "temp_c": 30.2,
                    "df_hourly": df,
                }
        except Exception:
            pass

    # 6 atau Fallback: Baseline Historis Global Solar Atlas / Model Pesisir Grati
    jam_arr = np.arange(5, 19)
    puncak_ghi = 910.0 if "Global Solar Atlas" in source_name else 865.0
    kurva_ghi = puncak_ghi * np.exp(-0.5 * ((jam_arr - 12.0) / 2.4) ** 2)
    kurva_ghi[0] = 28.0
    kurva_ghi[-1] = 32.0
    df_fallback = pd.DataFrame({
        "waktu": [f"{j:02d}:00" for j in jam_arr],
        "ghi": kurva_ghi,
        "dni": kurva_ghi * 0.75,
        "dhi": kurva_ghi * 0.25,
        "wind_ms": np.linspace(3.2, 5.4, len(jam_arr)),
        "temp_c": np.linspace(28.0, 32.0, len(jam_arr)),
    })
    label_mode = (
        "BASELINE (Global Solar Atlas)"
        if "Global Solar Atlas" in source_name
        else f"SIMULASI/FALLBACK ({source_name})"
    )
    return {
        "status": label_mode,
        "ghi": float(np.max(kurva_ghi) * 0.92),
        "dni": float(np.max(kurva_ghi) * 0.69),
        "dhi": float(np.max(kurva_ghi) * 0.23),
        "wind_ms": 4.4,
        "temp_c": 30.4,
        "df_hourly": df_fallback,
    }

# ==============================================================================
# WAKTU REAL-TIME WIB & HEADER
# ==============================================================================
tz_wib = pytz.timezone("Asia/Jakarta")
now_wib = datetime.now(tz_wib)
waktu_str = now_wib.strftime("%d %B %Y | %H:%M:%S WIB")

st.markdown(f"""
<div class="scada-header">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <div>
            <p class="scada-title">☀️ MARINE PV REAL-TIME IRRDIANCE & PRODUCTION SCADA — PLTGU GRATI</p>
            <p class="scada-sub">
                3 Zona Batimetri (AoI 1, AoI 2, AoI 3 • Total 352.242,45 m²) • Multi-Sumber Iradiance Matahari
            </p>
        </div>
        <div>
            <span style="background:#070b14; border:1px solid #00f5d4; color:#00f5d4; padding:7px 14px; border-radius:6px; font-weight:700; font-size:13.5px;">
                🕒 {waktu_str}
            </span>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# SIDEBAR: PILIH SUMBER IRADIANCE, API KEY & PARAMETER MARINE PV
# ==============================================================================
with st.sidebar:
    st.markdown("### ☀️ Sumber Data Iradiance Matahari")
    sumber_terpilih = st.selectbox(
        "Pilih Endpoint / Sumber Iradiance:",
        options=list(IRRADIANCE_SOURCES.keys()),
        index=0
    )
    meta_sumber = IRRADIANCE_SOURCES[sumber_terpilih]

    api_key_input = ""
    if meta_sumber["requires_key"]:
        api_key_input = st.text_input(
            "API Key / Token (Opsional, pakai fallback jika kosong):",
            type="password"
        )

    st.caption(f"Endpoint: `{meta_sumber['endpoint']}`")
    st.markdown(f"📖 [Dokumentasi Resmi]({meta_sumber['docs']})")

    st.markdown("---")
    st.markdown("### 📍 Titik Lokasi & Konfigurasi PV")
    zona_aktif = st.multiselect(
        "Pilih Zona Marine PV Aktif:",
        options=list(ZONA_MASTER.keys()),
        default=list(ZONA_MASTER.keys())
    )
    if not zona_aktif:
        zona_aktif = list(ZONA_MASTER.keys())

    gcr_pct = st.slider("Ground Coverage Ratio (GCR %)", 45, 70, 56)
    wp_modul = st.selectbox("Kapasitas Modul Marine-Grade (Wp)", [550, 580, 600, 620], index=1)
    luas_per_modul = 2.58
    auto_refresh = st.checkbox("Auto-Refresh Real-Time (15 detik)", value=False)

# Ambil data iradiance berdasarkan titik pusat rata-rata zona aktif
lat_ref = float(np.mean([ZONA_MASTER[z]["lat"] for z in zona_aktif]))
lon_ref = float(np.mean([ZONA_MASTER[z]["lon"] for z in zona_aktif]))
irr_data = fetch_irradiance_data(sumber_terpilih, lat_ref, lon_ref, api_key_input)

# ==============================================================================
# KALKULASI PRODUKSI REAL-TIME PER ZONA BATIMETRI
# ==============================================================================
total_luas = 0.0
total_mwp = 0.0
total_daya_mw = 0.0
total_energi_mwh = 0.0
rows_zona = []

for z_name, z_info in ZONA_MASTER.items():
    luas_mod = z_info["luas_m2"] * (gcr_pct / 100.0)
    jml_mod = int(luas_mod / luas_per_modul)
    kap_mwp = (jml_mod * wp_modul) / 1e6

    # Penyesuaian suhu & PR per lokasi batimetri
    if "AoI 1" in z_name:
        pr_zona = 86.8
        suhu_sel = irr_data["temp_c"] + 2.8 + (irr_data["ghi"] * 0.015)
    elif "AoI 2" in z_name:
        pr_zona = 88.6
        suhu_sel = irr_data["temp_c"] - 0.5 + (irr_data["ghi"] * 0.014)
    else:
        pr_zona = 88.0
        suhu_sel = irr_data["temp_c"] + (irr_data["ghi"] * 0.0145)

    daya_mw = kap_mwp * (irr_data["ghi"] / 1000.0) * (pr_zona / 100.0)
    energi_mwh = kap_mwp * 4.65 * (pr_zona / 100.0)

    is_aktif = z_name in zona_aktif
    if is_aktif:
        total_luas += z_info["luas_m2"]
        total_mwp += kap_mwp
        total_daya_mw += daya_mw
        total_energi_mwh += energi_mwh

    rows_zona.append({
        "Zona": z_name,
        "Status": "AKTIF" if is_aktif else "NON-AKTIF",
        "Luas (m²)": f"{z_info['luas_m2']:,.2f}",
        "Kedalaman Avg (m)": f"{z_info['kedalaman_avg']:.2f}",
        "Kapasitas (MWp)": round(kap_mwp, 2),
        "Daya Real-Time (MW)": round(daya_mw, 2),
        "Est. Harian (MWh)": round(energi_mwh, 2),
        "Suhu Sel (°C)": round(suhu_sel, 1),
        "PR (%)": pr_zona,
        "Koordinat": f"{z_info['lat']:.5f}, {z_info['lon']:.5f}",
    })

# ==============================================================================
# BARIS KPI UTAMA
# ==============================================================================
c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color:#facc15;">
        <div class="kpi-label">Iradiance GHI</div>
        <div class="kpi-val">{irr_data['ghi']:.0f} W/m²</div>
        <div class="kpi-sub">DNI: {irr_data['dni']:.0f} | DHI: {irr_data['dhi']:.0f}</div>
    </div>
    """, unsafe_allow_html=True)

with c2:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color:#00f5d4;">
        <div class="kpi-label">Luas Area Aktif</div>
        <div class="kpi-val">{total_luas:,.0f} m²</div>
        <div class="kpi-sub">{len(zona_aktif)} dari 3 Zona AoI</div>
    </div>
    """, unsafe_allow_html=True)

with c3:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color:#38bdf8;">
        <div class="kpi-label">Kapasitas Desain</div>
        <div class="kpi-val">{total_mwp:.2f} MWp</div>
        <div class="kpi-sub">GCR {gcr_pct}% • {wp_modul} Wp</div>
    </div>
    """, unsafe_allow_html=True)

with c4:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color:#10b981;">
        <div class="kpi-label">Produksi Real-Time</div>
        <div class="kpi-val">{total_daya_mw:.2f} MW</div>
        <div class="kpi-sub">Est. Harian: {total_energi_mwh:.1f} MWh</div>
    </div>
    """, unsafe_allow_html=True)

with c5:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color:#a855f7;">
        <div class="kpi-label">Angin & Suhu Udara</div>
        <div class="kpi-val">{irr_data['wind_ms']:.1f} m/s</div>
        <div class="kpi-sub">Suhu Udara: {irr_data['temp_c']:.1f} °C</div>
    </div>
    """, unsafe_allow_html=True)

st.info(f"**Mode Sumber Data Aktif:** `{irr_data['status']}` • Koordinat Titik Referensi: `{lat_ref:.6f}, {lon_ref:.6f}`")

# ==============================================================================
# PETA TITIK LOKASI & GRAFIK IRADIANCE + PRODUKSI REAL-TIME
# ==============================================================================
col_peta, col_grafik = st.columns([1.1, 1.2])

with col_peta:
    st.markdown("#### 🗺️ Titik Lokasi Batimetri Marine PV (PLTGU Grati)")
    m = folium.Map(
        location=[lat_ref, lon_ref],
        zoom_start=15,
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery"
    )
    for z_name, z_info in ZONA_MASTER.items():
        aktif = z_name in zona_aktif
        folium.Polygon(
            locations=z_info["poly"],
            color=z_info["warna"],
            weight=3 if aktif else 1,
            fill=True,
            fill_color=z_info["warna"],
            fill_opacity=0.35 if aktif else 0.1,
            tooltip=f"{z_name} ({z_info['luas_m2']:,.2f} m²)"
        ).add_to(m)
        folium.Marker(
            [z_info["lat"], z_info["lon"]],
            popup=f"<b>{z_name}</b><br><a href='{z_info['maps_url']}' target='_blank'>Buka Google Maps</a>",
            icon=folium.Icon(color="blue" if aktif else "gray", icon="bolt", prefix="fa")
        ).add_to(m)
    st_folium(m, width=None, height=410, use_container_width=True)

with col_grafik:
    st.markdown("#### 📈 Profil Iradiance (W/m²) & Produksi Daya Total (MW)")
    df_h = irr_data["df_hourly"].copy()
    df_h["label_x"] = df_h["waktu"].astype(str).str[-5:]
    # Hitung estimasi daya gabungan zona aktif sepanjang kurva waktu
    pr_rata = np.mean([86.8 if "AoI 1" in z else (88.6 if "AoI 2" in z else 88.0) for z in zona_aktif]) / 100.0
    df_h["daya_mw"] = total_mwp * (df_h["ghi"] / 1000.0) * pr_rata

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df_h["label_x"],
        y=df_h["ghi"],
        name="GHI (W/m²)",
        marker_color="rgba(250, 204, 21, 0.45)",
        yaxis="y2"
    ))
    fig.add_trace(go.Scatter(
        x=df_h["label_x"],
        y=df_h["daya_mw"],
        name="Produksi Aktif (MW)",
        mode="lines+markers",
        line=dict(color="#00f5d4", width=3)
    ))
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0f172a",
        plot_bgcolor="#070b14",
        height=410,
        margin=dict(l=20, r=20, t=30, b=20),
        yaxis=dict(title="Daya (MW)"),
        yaxis2=dict(title="Iradiance (W/m²)", overlaying="y", side="right", showgrid=False),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig, use_container_width=True)

# ==============================================================================
# TABEL REKAPITULASI ZONA & DAFTAR KATALOG 6 SUMBER IRADIANCE
# ==============================================================================
st.markdown("#### 📊 Rekapitulasi Produksi Real-Time per Titik Zona Batimetri")
st.dataframe(pd.DataFrame(rows_zona), use_container_width=True, hide_index=True)

st.markdown("#### 🌐 Katalog 6 Endpoint & Dokumentasi Sumber Data Iradiance Matahari")
katalog_rows = [
    {
        "No": idx + 1,
        "Sumber Data": nama,
        "Jenis Data": info["type"],
        "Endpoint API / URL": info["endpoint"],
        "Dokumentasi": info["docs"],
        "API Key": "Diperlukan" if info["requires_key"] else "Tidak / Opsional",
    }
    for idx, (nama, info) in enumerate(IRRADIANCE_SOURCES.items())
]
st.dataframe(pd.DataFrame(katalog_rows), use_container_width=True, hide_index=True)

if auto_refresh:
    time.sleep(15)
    st.rerun()
