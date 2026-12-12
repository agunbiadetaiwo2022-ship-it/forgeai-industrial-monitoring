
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

st.write("Industrial Machine Monitoring System")

st.divider()

# MACHINE DATA UPLOAD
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

    elif df.empty:

        st.error("Your CSV file contains no machine readings.")

    else:

        # VALIDATE NUMERIC READINGS
        df["vibration_rms"] = pd.to_numeric(
            df["vibration_rms"], errors="coerce"
        )

        df["temperature"] = pd.to_numeric(
            df["temperature"], errors="coerce"
        )

        df = df.dropna(
            subset=["vibration_rms", "temperature"]
        )

        if len(df) < 5:

            st.error("At least 5 valid readings are required.")

        else:

            # ESTABLISH NORMAL BASELINE
            baseline = df.head(max(3, len(df) // 2))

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

            # CALCULATE THRESHOLDS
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
                    "CRITICAL: Both indicators exceed their critical thresholds."
                )

                st.write("**Detected observations:**")
                st.write("- Vibration exceeds its critical threshold.")
                st.write("- Temperature exceeds its critical threshold.")

                st.write("**Potential investigation areas:**")
                st.write("1. Inspect bearing condition.")
                st.write("2. Check lubrication.")
                st.write("3. Investigate shaft alignment.")
                st.write("4. Review operating speed and load.")

            elif latest["health_status"] == "WARNING":

                st.warning(
                    "WARNING: Unusual machine behaviour detected."
                )

                st.write("**Potential investigation areas:**")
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
                "ForgeAI provides decision support, not confirmed "
                "fault diagnosis. All findings require engineering verification."
            )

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

            # DOWNLOAD REPORT
            st.download_button(
                "Download Analysis Report",
                df.to_csv(index=False),
                file_name="forgeai_machine_report.csv",
                mime="text/csv"
            )

else:

    st.info(
        "Upload a CSV file to begin machine analysis."
    )

st.divider()

st.caption(
    "FORGEAI INDUSTRIAL | Intelligence for the Physical World"
)

st.caption(
    "Prototype using uploaded data. Not connected to real industrial equipment."
            )
            

            
