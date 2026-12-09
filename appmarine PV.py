import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import folium
from streamlit_folium import st_folium
from datetime import datetime
import pytz
import time

# ==============================================================================
# KONFIGURASI HALAMAN & DARK-MODE INDUSTRIAL MARINE SCADA
# ==============================================================================
st.set_page_config(
    page_title="MARINE PV REAL-TIME SCADA — PLTGU GRATI",
    page_icon="🌊",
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
        background: linear-gradient(90deg, #0b1324 0%, #162238 100%);
        border-left: 6px solid #00f5d4;
        border-bottom: 1px solid #1e293b;
        padding: 16px 24px;
        border-radius: 8px;
        margin-bottom: 18px;
    }
    .scada-title {
        font-size: 25px;
        font-weight: 800;
        color: #00f5d4;
        letter-spacing: 0.8px;
        margin: 0;
    }
    .scada-sub {
        font-size: 13px;
        color: #94a3b8;
        margin-top: 4px;
    }
    .kpi-box {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-top: 3px solid #38bdf8;
        border-radius: 8px;
        padding: 14px;
        text-align: center;
    }
    .kpi-title {
        font-size: 12px;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.7px;
    }
    .kpi-num {
        font-size: 25px;
        font-weight: 800;
        color: #f8fafc;
        margin: 4px 0;
    }
    .kpi-note {
        font-size: 12px;
        color: #00f5d4;
    }
    .alarm-ok {
        background-color: rgba(16, 185, 129, 0.14);
        border: 1px solid #10b981;
        color: #34d399;
        padding: 12px 16px;
        border-radius: 6px;
        font-weight: 600;
    }
    .alarm-warn {
        background-color: rgba(245, 158, 11, 0.16);
        border: 1px solid #f59e0b;
        color: #fbbf24;
        padding: 12px 16px;
        border-radius: 6px;
        font-weight: 600;
    }
    .alarm-crit {
        background-color: rgba(239, 68, 68, 0.20);
        border: 1px solid #ef4444;
        color: #f87171;
        padding: 12px 16px;
        border-radius: 6px;
        font-weight: 700;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# WAKTU REAL-TIME WIB & ALARM AUDIO BROWSER
# ==============================================================================
tz_wib = pytz.timezone("Asia/Jakarta")
now_wib = datetime.now(tz_wib)
wib_str = now_wib.strftime("%d %B %Y | %H:%M:%S WIB")

if "alarm_acked" not in st.session_state:
    st.session_state.alarm_acked = False

def play_alarm_beep(freq=880):
    components.html(f"""
        <script>
            try {{
                const ctx = new (window.AudioContext || window.webkitAudioContext)();
                const osc = ctx.createOscillator();
                const gain = ctx.createGain();
                osc.type = "sawtooth";
                osc.frequency.value = {freq};
                gain.gain.value = 0.08;
                osc.connect(gain);
                gain.connect(ctx.destination);
                osc.start();
                setTimeout(() => {{ osc.stop(); ctx.close(); }}, 350);
            }} catch (e) {{}}
        </script>
    """, height=0)

# ==============================================================================
# DATA MASTER 3 AOI (LUAS, TAUTAN LOKASI & BATIMETRI PLTGU GRATI)
# ==============================================================================
AOI_DATA = {
    "AOI 1": {
        "nama": "AOI 1 — Dekat Outfall",
        "luas_m2": 169576.72,
        "warna_nama": "Merah",
        "hex": "#ef4444",
        "folium_color": "red",
        "maps_url": "https://maps.app.goo.gl/cT5L7a3bbDbiRcKA9",
        "marker": [-7.6438, 113.0169],
        "polygon": [
            [-7.6416, 113.0156],
            [-7.6416, 113.0182],
            [-7.6460, 113.0182],
            [-7.6460, 113.0156],
        ],
        "kedalaman_min_m": 1.15,
        "kedalaman_max_m": 2.27,
        "utm_grid": "722700–723100 E | 9154300–9154900 N",
        "karakter": "Dekat aliran outfall (perhatikan kenaikan suhu air & arus buangan)"
    },
    "AOI 2": {
        "nama": "AOI 2 — Sisi Barat Jetty",
        "luas_m2": 62818.74,
        "warna_nama": "Hijau",
        "hex": "#10b981",
        "folium_color": "green",
        "maps_url": "https://maps.app.goo.gl/Y3YMrPEDerSvccDSA",
        "marker": [-7.6418, 113.0205],
        "polygon": [
            [-7.6397, 113.0198],
            [-7.6397, 113.0212],
            [-7.6439, 113.0212],
            [-7.6439, 113.0198],
        ],
        "kedalaman_min_m": 0.15,
        "kedalaman_max_m": 2.15,
        "utm_grid": "723200–723700 E | 9154500–9155100 N",
        "karakter": "Sisi barat jetty (area perairan lebih terlindung, kedalaman landai di selatan)"
    },
    "AOI 3": {
        "nama": "AOI 3 — Sisi Timur Jetty",
        "luas_m2": 119846.99,
        "warna_nama": "Kuning",
        "hex": "#facc15",
        "folium_color": "orange",
        "maps_url": "https://maps.app.goo.gl/CV7NQBargzxHdvrJ6",
        "marker": [-7.6419, 113.0224],
        "polygon": [
            [-7.6397, 113.0218],
            [-7.6397, 113.0230],
            [-7.6441, 113.0230],
            [-7.6441, 113.0218],
        ],
        "kedalaman_min_m": 1.22,
        "kedalaman_max_m": 2.87,
        "utm_grid": "723500–724000 E | 9154500–9155100 N",
        "karakter": "Sisi timur jetty (kedalaman lebih dalam hingga ~2,87 m, eksposur gelombang lebih tinggi)"
    }
}

# ==============================================================================
# HEADER SCADA REAL-TIME WIB
# ==============================================================================
st.markdown(f"""
<div class="scada-header">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <div>
            <p class="scada-title">🌊 MARINE PV REAL-TIME SCADA — PLTGU GRATI</p>
            <p class="scada-sub">
                PT PLN Indonesia Power UBP Grati • 3 Zona Batimetri (AOI 1 Merah, AOI 2 Hijau, AOI 3 Kuning) • Total 352.242,45 m²
            </p>
        </div>
        <div>
            <span style="background:#070b14; border:1px solid #00f5d4; color:#00f5d4; padding:7px 14px; border-radius:6px; font-weight:700; font-size:14px;">
                🕒 {wib_str}
            </span>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# SIDEBAR: KONTROL ZONA, PARAMETER MARINE PV & SIMULASI TELEMETRI
# ==============================================================================
with st.sidebar:
    st.markdown("### 📍 Titik Lokasi & Zona AOI")
    for kode, d in AOI_DATA.items():
        st.markdown(
            f"- <span style='color:{d['hex']}; font-weight:700;'>● {d['nama']}</span> "
            f"(`{d['luas_m2']:,.2f} m²`) — [Buka Maps]({d['maps_url']})",
            unsafe_allow_html=True
        )

    aoi_aktif = st.multiselect(
        "Pilih AOI Aktif:",
        options=list(AOI_DATA.keys()),
        default=list(AOI_DATA.keys())
    )
    if not aoi_aktif:
        aoi_aktif = list(AOI_DATA.keys())

    st.markdown("---")
    st.markdown("### ⚙️ Parameter Desain Marine PV")
    gcr = st.slider("Ground Coverage Ratio (GCR %)", 45, 70, 56)
    modul_wp = st.selectbox("Kapasitas Modul Marine PV (Wp)", [550, 580, 600, 620], index=1)
    luas_per_modul = 2.58  # m2 per modul

    total_luas_aktif = sum(AOI_DATA[k]["luas_m2"] for k in aoi_aktif)
    total_modul_aktif = int((total_luas_aktif * (gcr / 100.0)) / luas_per_modul)
    total_mwp_aktif = (total_modul_aktif * modul_wp) / 1e6

    st.info(
        f"**Total Luas Aktif:** `{total_luas_aktif:,.2f} m²`\n\n"
        f"**Kapasitas Terpasang:** `{total_mwp_aktif:.2f} MWp` (`{total_modul_aktif:,}` modul)"
    )

    st.markdown("---")
    st.markdown("### 🚨 Simulasi & Alarm")
    skenario = st.selectbox(
        "Kondisi Telemetri Real-Time:",
        ["Normal", "Gelombang / Arus Tinggi", "Soiling / Biofouling"]
    )
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        if st.button("ACK Alarm"):
            st.session_state.alarm_acked = True
    with col_b2:
        if st.button("Reset Alarm"):
            st.session_state.alarm_acked = False

    auto_refresh = st.checkbox("Auto-Refresh (10 detik)", value=False)

# ==============================================================================
# TELEMETRI REAL-TIME & PERHITUNGAN
# ==============================================================================
rng = np.random.default_rng(int(now_wib.timestamp()) % 10000)

if skenario == "Normal":
    irradiance = float(rng.uniform(840, 930))
    wave_h = float(rng.uniform(0.15, 0.38))
    mooring_kn = float(rng.uniform(42.0, 60.0))
    pr_pct = float(rng.uniform(86.0, 89.8))
    t_air = float(rng.uniform(28.5, 29.8))
elif skenario == "Gelombang / Arus Tinggi":
    irradiance = float(rng.uniform(630, 760))
    wave_h = float(rng.uniform(0.85, 1.35))
    mooring_kn = float(rng.uniform(120.0, 150.0))
    pr_pct = float(rng.uniform(79.0, 83.0))
    t_air = float(rng.uniform(28.0, 29.3))
else:
    irradiance = float(rng.uniform(850, 920))
    wave_h = float(rng.uniform(0.20, 0.40))
    mooring_kn = float(rng.uniform(48.0, 66.0))
    pr_pct = float(rng.uniform(71.5, 76.2))
    t_air = float(rng.uniform(29.4, 30.8))

daya_mw = total_mwp_aktif * (irradiance / 1000.0) * (pr_pct / 100.0)
energi_mwh = total_mwp_aktif * 4.65 * (pr_pct / 100.0)

# ==============================================================================
# KPI BARIS ATAS
# ==============================================================================
k1, k2, k3, k4, k5 = st.columns(5)
k1.markdown(f"""<div class="kpi-box" style="border-top-color:#00f5d4;"><div class="kpi-title">Luas AOI Aktif</div><div class="kpi-num">{total_luas_aktif:,.2f} m²</div><div class="kpi-note">{total_luas_aktif/10000:.2f} Ha ({len(aoi_aktif)} Zona)</div></div>""", unsafe_allow_html=True)
k2.markdown(f"""<div class="kpi-box" style="border-top-color:#38bdf8;"><div class="kpi-title">Kapasitas Desain</div><div class="kpi-num">{total_mwp_aktif:.2f} MWp</div><div class="kpi-note">{total_modul_aktif:,} Modul ({modul_wp} Wp)</div></div>""", unsafe_allow_html=True)
k3.markdown(f"""<div class="kpi-box" style="border-top-color:#60a5fa;"><div class="kpi-title">Daya Real-Time</div><div class="kpi-num">{daya_mw:.2f} MW</div><div class="kpi-note">Irradiance: {irradiance:.0f} W/m²</div></div>""", unsafe_allow_html=True)
warna_pr = "#10b981" if pr_pct >= 85 else ("#f59e0b" if pr_pct >= 78 else "#ef4444")
k4.markdown(f"""<div class="kpi-box" style="border-top-color:{warna_pr};"><div class="kpi-title">Performance Ratio</div><div class="kpi-num" style="color:{warna_pr};">{pr_pct:.1f}%</div><div class="kpi-note">Est. {energi_mwh:.1f} MWh/hari</div></div>""", unsafe_allow_html=True)
warna_wv = "#10b981" if wave_h < 0.6 else "#ef4444"
k5.markdown(f"""<div class="kpi-box" style="border-top-color:{warna_wv};"><div class="kpi-title">Gelombang & Mooring</div><div class="kpi-num" style="color:{warna_wv};">{wave_h:.2f} m</div><div class="kpi-note">Beban: {mooring_kn:.1f} kN | Air {t_air:.1f}°C</div></div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ==============================================================================
# BANNER ALARM & SOUND ALERT
# ==============================================================================
if skenario == "Normal":
    st.markdown("""<div class="alarm-ok">🟢 NORMAL — Operasi Marine PV pada AOI 1, AOI 2, dan AOI 3 berjalan stabil sesuai batas batimetri dan mooring.</div>""", unsafe_allow_html=True)
elif skenario == "Gelombang / Arus Tinggi":
    st.markdown(f"""<div class="alarm-crit">🔴 ALARM HIDRODINAMIKA — Tinggi gelombang {wave_h:.2f} m & tegangan mooring {mooring_kn:.1f} kN! Cek anchor line pada AOI 1 (Outfall) & AOI 3 (Timur Jetty).</div>""", unsafe_allow_html=True)
    if not st.session_state.alarm_acked:
        play_alarm_beep(920)
else:
    st.markdown(f"""<div class="alarm-warn">🟡 PERINGATAN SOILING / BIOFOULING — PR turun ke {pr_pct:.1f}%. Jadwalkan pembilasan modul & inspeksi perimeter AOI 2 (Barat Jetty).</div>""", unsafe_allow_html=True)
    if not st.session_state.alarm_acked:
        play_alarm_beep(660)

st.markdown("<br>", unsafe_allow_html=True)

# ==============================================================================
# PETA TITIK LOKASI 3 AOI & GRAFIK PRODUKSI HARIAN
# ==============================================================================
col_peta, col_grafik = st.columns([1.15, 1.15])

with col_peta:
    st.markdown("#### 🗺️ Peta Titik Lokasi AOI 1, AOI 2 & AOI 3")
    m = folium.Map(
        location=[-7.6422, 113.0200],
        zoom_start=15,
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery"
    )

    for kode, d in AOI_DATA.items():
        aktif = kode in aoi_aktif
        kap_z = (int((d["luas_m2"] * (gcr / 100.0)) / luas_per_modul) * modul_wp) / 1e6
        folium.Polygon(
            locations=d["polygon"],
            color=d["hex"],
            weight=3 if aktif else 1,
            fill=True,
            fill_color=d["hex"],
            fill_opacity=0.38 if aktif else 0.10,
            tooltip=f"{d['nama']} ({d['luas_m2']:,.2f} m²) — {kap_z:.2f} MWp"
        ).add_to(m)

        folium.Marker(
            location=d["marker"],
            popup=folium.Popup(
                f"<b>{d['nama']}</b><br>"
                f"Warna: {d['warna_nama']}<br>"
                f"Luas: {d['luas_m2']:,.2f} m²<br>"
                f"Kedalaman: {d['kedalaman_min_m']:.2f} – {d['kedalaman_max_m']:.2f} m<br>"
                f"<a href='{d['maps_url']}' target='_blank'>Buka Google Maps</a>",
                max_width=240
            ),
            tooltip=f"{kode}: {d['luas_m2']:,.2f} m²",
            icon=folium.Icon(color=d["folium_color"], icon="bolt", prefix="fa")
        ).add_to(m)

    st_folium(m, width=None, height=420, use_container_width=True)

with col_grafik:
    st.markdown("#### 📈 Profil Daya Real-Time per Zona AOI (MW)")
    jam = np.arange(5, 19)
    irrad_prof = 920 * np.exp(-0.5 * ((jam - 12.0) / 2.4) ** 2)
    irrad_prof[0] = 35
    irrad_prof[-1] = 40

    fig = go.Figure()
    for kode in aoi_aktif:
        d = AOI_DATA[kode]
        kap_z = (int((d["luas_m2"] * (gcr / 100.0)) / luas_per_modul) * modul_wp) / 1e6
        faktor_aoi = 0.988 if kode == "AOI 1" else 1.0
        y_mw = kap_z * (irrad_prof / 1000.0) * (pr_pct / 100.0) * faktor_aoi
        fig.add_trace(go.Scatter(
            x=[f"{j:02d}:00" for j in jam],
            y=y_mw,
            mode="lines+markers",
            name=f"{kode} ({d['luas_m2']:,.0f} m²)",
            line=dict(color=d["hex"], width=3),
            stackgroup="one"
        ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0f172a",
        plot_bgcolor="#070b14",
        height=420,
        margin=dict(l=20, r=20, t=30, b=20),
        yaxis_title="Daya Output (MW)",
        xaxis_title="Waktu (WIB)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig, use_container_width=True)

# ==============================================================================
# TABEL REKAPITULASI 3 AOI & BATIMETRI
# ==============================================================================
st.markdown("#### 📋 Rekapitulasi Luas, Kedalaman Batimetri & Kapasitas per AOI")
rows = []
for kode, d in AOI_DATA.items():
    jml_m = int((d["luas_m2"] * (gcr / 100.0)) / luas_per_modul)
    kap_z = (jml_m * modul_wp) / 1e6
    rows.append({
        "Zona": d["nama"],
        "Warna": d["warna_nama"],
        "Luas (m²)": f"{d['luas_m2']:,.2f}",
        "Kedalaman Batimetri (m)": f"{d['kedalaman_min_m']:.2f} – {d['kedalaman_max_m']:.2f}",
        "Grid UTM": d["utm_grid"],
        "Jumlah Modul": f"{jml_m:,}",
        "Kapasitas (MWp)": round(kap_z, 2),
        "Link Maps": d["maps_url"]
    })

st.dataframe(
    pd.DataFrame(rows),
    column_config={"Link Maps": st.column_config.LinkColumn("Google Maps")},
    use_container_width=True,
    hide_index=True
)

if auto_refresh:
    time.sleep(10)
    st.rerun()
