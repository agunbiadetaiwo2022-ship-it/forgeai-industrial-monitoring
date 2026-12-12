
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="ForgeAI Industrial",
    page_icon="⚙️",
    layout="wide"
)

# FORGEAI BRANDING
st.title("⚙️ FORGEAI INDUSTRIAL")
st.subheader("Intelligence for the Physical World")

st.write("Industrial Machine Monitoring Dashboard")

# SIMULATED MACHINE DATA
data = {
    "hour": list(range(1, 21)),
    "vibration_rms": [
        2.0, 2.1, 2.2, 2.0, 2.1,
        2.2, 2.1, 2.3, 2.0, 2.3,
        2.5, 2.7, 2.9, 3.2, 3.5,
        3.8, 4.1, 4.3, 4.6, 4.8
    ],
    "temperature": [
        48, 48, 49, 48, 49,
        48, 49, 48, 48, 49,
        50, 51, 52, 54, 55,
        57, 59, 60, 61, 62
    ]
}

df = pd.DataFrame(data)

# ESTABLISH NORMAL BASELINE
baseline = df.iloc[:10]

normal_vibration = baseline["vibration_rms"].mean()
vibration_std = baseline["vibration_rms"].std()

normal_temperature = baseline["temperature"].mean()
temperature_std = baseline["temperature"].std()

# DEFINE THRESHOLDS
vibration_warning = normal_vibration + vibration_std
vibration_critical = normal_vibration + (2 * vibration_std)

temperature_warning = normal_temperature + temperature_std
temperature_critical = normal_temperature + (2 * temperature_std)

# CLASSIFY MACHINE HEALTH
df["health_status"] = "NORMAL"

warning = (
    (df["vibration_rms"] > vibration_warning) |
    (df["temperature"] > temperature_warning)
)

critical = (
    (df["vibration_rms"] > vibration_critical) &
    (df["temperature"] > temperature_critical)
)

df.loc[warning, "health_status"] = "WARNING"
df.loc[critical, "health_status"] = "CRITICAL"

# LATEST MACHINE CONDITION
latest = df.iloc[-1]

st.divider()

# DASHBOARD METRICS
st.subheader("Machine Health Overview")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric(
        "Latest Vibration",
        f"{latest['vibration_rms']:.2f}"
    )

with col2:
    st.metric(
        "Latest Temperature",
        f"{latest['temperature']:.1f} °C"
    )

with col3:
    st.metric(
        "Machine Status",
        latest["health_status"]
    )

# MACHINE CONDITION
st.subheader("Current Machine Condition")

if latest["health_status"] == "CRITICAL":
    st.error("CRITICAL: Both indicators exceed their critical thresholds.")

elif latest["health_status"] == "WARNING":
    st.warning("WARNING: Unusual machine behaviour detected.")

else:
    st.success("NORMAL: Readings are within the defined limits.")

# VIBRATION GRAPH
st.subheader("Vibration Monitoring")
st.line_chart(
    df.set_index("hour")[["vibration_rms"]]
)

# TEMPERATURE GRAPH
st.subheader("Temperature Monitoring")
st.line_chart(
    df.set_index("hour")[["temperature"]]
)

# MACHINE HEALTH HISTORY
st.subheader("Machine Health History")

st.dataframe(
    df,
    use_container_width=True
)

st.caption(
    "ForgeAI prototype demonstration using simulated machine data. "
    "Not connected to real industrial equipment."
)
