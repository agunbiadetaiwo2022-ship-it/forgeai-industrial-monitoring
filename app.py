
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="ForgeAI Industrial",
    page_icon="⚙️",
    layout="wide"
)

st.title("⚙️ FORGEAI INDUSTRIAL")
st.subheader("Intelligence for the Physical World")
st.write("Industrial Machine Monitoring System")

st.divider()

# MACHINE IDENTITY

st.header("Machine Identity")

machine_id = st.text_input(
    "Machine ID",
    value="PUMP-001"
)

machine_name = st.text_input(
    "Machine Name",
    value="Cooling Water Pump"
)

equipment_type = st.selectbox(
    "Equipment Type",
    ["Pump", "Electric Motor", "Gearbox", "Compressor", "Other"]
)

location = st.text_input(
    "Operating Location",
    value="Production Area A"
)

st.divider()

st.header("Machine Data Upload")

uploaded_file = st.file_uploader(
    "Upload your machine CSV file",
    type=["csv"]
)

if uploaded_file is not None:

    df = pd.read_csv(uploaded_file)

    required_columns = [
        "hour",
        "vibration_rms",
        "temperature"
    ]

    if not all(column in df.columns for column in required_columns):

        st.error(
            "Your CSV must contain: hour, vibration_rms, temperature"
        )

    else:

        df["vibration_rms"] = pd.to_numeric(
            df["vibration_rms"], errors="coerce"
        )

        df["temperature"] = pd.to_numeric(
            df["temperature"], errors="coerce"
        )

        df = df.dropna(
            subset=["vibration_rms", "temperature"]
        ).reset_index(drop=True)

        if len(df) < 5:

            st.error("At least 5 valid readings are required.")

        else:

            st.header("Healthy Baseline Configuration")

            default_baseline = min(
                max(3, len(df) // 2),
                len(df) - 1
            )

            baseline_count = st.slider(
                "Number of healthy baseline readings",
                min_value=3,
                max_value=len(df) - 1,
                value=default_baseline
            )

            baseline = df.iloc[:baseline_count]

            normal_vibration = baseline[
                "vibration_rms"
            ].mean()

            vibration_std = baseline[
                "vibration_rms"
            ].std()

            normal_temperature = baseline[
                "temperature"
            ].mean()

            temperature_std = baseline[
                "temperature"
            ].std()

            vibration_warning = (
                normal_vibration + vibration_std
            )

            vibration_critical = (
                normal_vibration + 2 * vibration_std
            )

            temperature_warning = (
                normal_temperature + temperature_std
            )

            temperature_critical = (
                normal_temperature + 2 * temperature_std
            )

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

            latest = df.iloc[-1]

            # MACHINE PROFILE

            st.divider()
            st.header("Machine Profile")

            col1, col2 = st.columns(2)

            col1.metric("Machine ID", machine_id or "Not entered")
            col2.metric("Equipment Type", equipment_type)

            st.write("**Machine Name:**", machine_name)
            st.write("**Operating Location:**", location)

            # HEALTH OVERVIEW

            st.header("Machine Health Overview")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Latest Vibration",
                round(latest["vibration_rms"], 2)
            )

            col2.metric(
                "Latest Temperature",
                f"{latest['temperature']:.1f} °C"
            )

            col3.metric(
                "Machine Status",
                latest["health_status"]
            )

            # ENGINEERING ANALYSIS

            st.subheader("ForgeAI Engineering Analysis")

            if latest["health_status"] == "CRITICAL":

                st.error(
                    "CRITICAL: Both indicators exceed "
                    "their critical thresholds."
                )

                st.write("Detected observations:")
                st.write("- Vibration exceeds its critical threshold.")
                st.write("- Temperature exceeds its critical threshold.")

                st.write("Potential investigation areas:")
                st.write("1. Inspect bearing condition.")
                st.write("2. Check lubrication.")
                st.write("3. Investigate shaft alignment.")
                st.write("4. Review operating speed and load.")

            elif latest["health_status"] == "WARNING":

                st.warning(
                    "WARNING: Unusual machine behaviour detected."
                )

                st.write("Potential investigation areas:")
                st.write("- Inspect unusual vibration or temperature.")
                st.write("- Review operating conditions.")
                st.write("- Check sensor reliability.")

            else:

                st.success(
                    "NORMAL: No threshold exceedance detected."
                )

                st.write(
                    "Continue routine machine monitoring."
                )

            st.caption(
                "ForgeAI provides statistical decision support, "
                "not confirmed fault diagnosis."
            )

            # GRAPHS

            st.subheader("Vibration Monitoring")

            st.line_chart(
                df.set_index("hour")[["vibration_rms"]]
            )

            st.subheader("Temperature Monitoring")

            st.line_chart(
                df.set_index("hour")[["temperature"]]
            )

            # HISTORY

            st.subheader("Machine Health History")

            st.dataframe(
                df,
                use_container_width=True
            )

            # REPORT

            report = df.copy()

            report.insert(0, "machine_id", machine_id)
            report.insert(1, "machine_name", machine_name)
            report.insert(2, "equipment_type", equipment_type)
            report.insert(3, "location", location)

            st.download_button(
                "Download Machine Analysis Report",
                report.to_csv(index=False),
                file_name="forgeai_machine_report.csv",
                mime="text/csv"
            )

else:

    st.info("Upload a CSV file to begin machine analysis.")

st.divider()

st.caption(
    "FORGEAI INDUSTRIAL | Intelligence for the Physical World"
)

st.caption(
    "Prototype using uploaded data. Not connected to real equipment."
)

            

            
