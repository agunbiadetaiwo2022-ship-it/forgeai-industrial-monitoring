
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="ForgeAI Industrial",
    page_icon="⚙️",
    layout="wide"
)

# INITIALISE MACHINE REGISTRY
if "machines" not in st.session_state:
    st.session_state.machines = {}

st.title("⚙️ FORGEAI INDUSTRIAL")
st.subheader("Intelligence for the Physical World")
st.write("Industrial Machine Monitoring System")

st.divider()

# MACHINE REGISTRATION
st.header("Machine Registration")

with st.form("machine_registration"):

    machine_id = st.text_input("Machine ID")
    machine_name = st.text_input("Machine Name")

    equipment_type = st.selectbox(
        "Equipment Type",
        ["Pump", "Electric Motor", "Gearbox", "Compressor", "Other"]
    )

    location = st.text_input("Operating Location")

    submitted = st.form_submit_button("Register Machine")

    if submitted:

        machine_id = machine_id.strip().upper()
        machine_name = machine_name.strip()
        location = location.strip()

        if not machine_id or not machine_name or not location:
            st.error("Please complete all machine details.")

        elif machine_id in st.session_state.machines:
            st.error("This Machine ID already exists.")

        else:

            st.session_state.machines[machine_id] = {
                "name": machine_name,
                "type": equipment_type,
                "location": location,
                "status": "NOT ANALYSED",
                "analysis": None
            }

            st.success("Machine registered successfully!")
            st.rerun()

st.divider()

# EQUIPMENT REGISTRY
st.header("ForgeAI Equipment Registry")

if not st.session_state.machines:

    st.info("Register your first machine to begin.")

else:

    registry_data = []

    for mid, details in st.session_state.machines.items():

        registry_data.append({
            "Machine ID": mid,
            "Machine Name": details["name"],
            "Equipment Type": details["type"],
            "Location": details["location"],
            "Latest Status": details["status"]
        })

    registry_df = pd.DataFrame(registry_data)

    col1, col2 = st.columns(2)

    col1.metric(
        "Registered Machines",
        len(st.session_state.machines)
    )

    col2.metric(
        "Machines Requiring Analysis",
        sum(
            1 for details in st.session_state.machines.values()
            if details["status"] == "NOT ANALYSED"
        )
    )

    st.dataframe(
        registry_df,
        use_container_width=True
    )

    st.divider()

    # MACHINE SELECTION
    st.header("Select Machine for Analysis")

    selected_id = st.selectbox(
        "Choose a machine",
        list(st.session_state.machines.keys())
    )

    selected_machine = st.session_state.machines[selected_id]

    st.subheader("Selected Machine Profile")

    st.write("**Machine ID:**", selected_id)
    st.write("**Machine Name:**", selected_machine["name"])
    st.write("**Equipment Type:**", selected_machine["type"])
    st.write("**Location:**", selected_machine["location"])

    st.divider()

    # INDIVIDUAL MACHINE CSV UPLOAD
    st.header(f"Data Upload — {selected_id}")

    uploaded_file = st.file_uploader(
        f"Upload CSV readings for {selected_id}",
        type=["csv"],
        key=f"machine_csv_{selected_id}"
    )

    if uploaded_file is not None:

        try:

            df = pd.read_csv(uploaded_file)

            required_columns = [
                "hour",
                "vibration_rms",
                "temperature"
            ]

            if not all(column in df.columns for column in required_columns):

                st.error(
                    "CSV must contain: hour, vibration_rms, temperature"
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

                    # BASELINE CONFIGURATION
                    st.header("Healthy Baseline Configuration")

                    default_baseline = min(
                        max(3, len(df) // 2),
                        len(df) - 1
                    )

                    baseline_count = st.slider(
                        f"Healthy baseline readings for {selected_id}",
                        min_value=3,
                        max_value=len(df) - 1,
                        value=default_baseline,
                        key=f"baseline_{selected_id}"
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

                    # MACHINE CLASSIFICATION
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
                    latest_status = latest["health_status"]

                    # SAVE THIS MACHINE'S ANALYSIS
                    report = df.copy()

                    report.insert(0, "machine_id", selected_id)
                    report.insert(
                        1, "machine_name", selected_machine["name"]
                    )
                    report.insert(
                        2, "equipment_type", selected_machine["type"]
                    )
                    report.insert(
                        3, "location", selected_machine["location"]
                    )

                    st.session_state.machines[selected_id]["status"] = (
                        latest_status
                    )

                    st.session_state.machines[selected_id]["analysis"] = {
                        "report": report,
                        "vibration": round(latest["vibration_rms"], 2),
                        "temperature": round(latest["temperature"], 2),
                        "status": latest_status
                    }

        except Exception as error:

            st.error(f"Unable to process this file: {error}")

    # DISPLAY ONLY THE SELECTED MACHINE'S SAVED ANALYSIS
    analysis = st.session_state.machines[selected_id]["analysis"]

    if analysis is None:

        st.info(
            f"No analysis available for {selected_id}. "
            "Upload its machine data to begin."
        )

    else:

        st.divider()
        st.header(f"Machine Health Overview — {selected_id}")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Latest Vibration",
            analysis["vibration"]
        )

        col2.metric(
            "Latest Temperature",
            f'{analysis["temperature"]:.1f} °C'
        )

        col3.metric(
            "Machine Status",
            analysis["status"]
        )

        # ENGINEERING ANALYSIS
        st.subheader("ForgeAI Engineering Analysis")

        if analysis["status"] == "CRITICAL":

            st.error(
                "CRITICAL: Both indicators exceed their "
                "critical thresholds."
            )

            st.write("Detected observations:")
            st.write("- Vibration exceeds its critical threshold.")
            st.write("- Temperature exceeds its critical threshold.")

            st.write("Potential investigation areas:")
            st.write("1. Inspect bearing condition.")
            st.write("2. Check lubrication.")
            st.write("3. Investigate shaft alignment.")
            st.write("4. Review operating speed and load.")

        elif analysis["status"] == "WARNING":

            st.warning("WARNING: Unusual machine behaviour detected.")

            st.write("Potential investigation areas:")
            st.write("- Inspect unusual vibration or temperature.")
            st.write("- Review operating conditions.")
            st.write("- Check sensor reliability.")

        else:

            st.success(
                "NORMAL: No threshold exceedance detected."
            )

            st.write("Continue routine machine monitoring.")

        st.caption(
            "Statistical decision support only. "
            "Not a confirmed fault diagnosis or safety limit."
        )

        # GRAPHS
        st.subheader("Vibration Monitoring")

        st.line_chart(
            analysis["report"].set_index("hour")[["vibration_rms"]]
        )

        st.subheader("Temperature Monitoring")

        st.line_chart(
            analysis["report"].set_index("hour")[["temperature"]]
        )

        # MACHINE HISTORY
        st.subheader("Machine Health History")

        st.dataframe(
            analysis["report"],
            use_container_width=True
        )

        # DOWNLOAD REPORT
        st.download_button(
            "Download Machine Analysis Report",
            analysis["report"].to_csv(index=False),
            file_name=f"{selected_id}_analysis_report.csv",
            mime="text/csv",
            key=f"download_{selected_id}"
        )

st.divider()

st.caption(
    "FORGEAI INDUSTRIAL | Intelligence for the Physical World"
)

st.caption(
    "Prototype using uploaded data. Not connected to real equipment."
    )
        

            

            
