
import streamlit as st
import pandas as pd
import sqlite3
import json
from io import StringIO

st.set_page_config(
    page_title="ForgeAI Industrial",
    page_icon="⚙️",
    layout="wide"
)

# DATABASE CONNECTION

DB_NAME = "forgeai.db"


def get_connection():
    return sqlite3.connect(DB_NAME)


def setup_database():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS machines (
            machine_id TEXT PRIMARY KEY,
            machine_name TEXT NOT NULL,
            equipment_type TEXT NOT NULL,
            location TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            machine_id TEXT PRIMARY KEY,
            vibration REAL,
            temperature REAL,
            status TEXT,
            report_csv TEXT,
            FOREIGN KEY(machine_id) REFERENCES machines(machine_id)
        )
    """)

    conn.commit()
    conn.close()


def get_machines():

    conn = get_connection()

    machines = pd.read_sql_query(
        "SELECT * FROM machines",
        conn
    )

    conn.close()

    return machines


def get_analysis(machine_id):

    conn = get_connection()

    result = pd.read_sql_query(
        "SELECT * FROM analyses WHERE machine_id = ?",
        conn,
        params=(machine_id,)
    )

    conn.close()

    if result.empty:
        return None

    return result.iloc[0]


def save_analysis(machine_id, vibration, temperature, status, report_csv):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR REPLACE INTO analyses
        (machine_id, vibration, temperature, status, report_csv)
        VALUES (?, ?, ?, ?, ?)
    """, (
        machine_id,
        vibration,
        temperature,
        status,
        report_csv
    ))

    conn.commit()
    conn.close()


setup_database()

# APP TITLE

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

        else:

            try:

                conn = get_connection()
                cursor = conn.cursor()

                cursor.execute("""
                    INSERT INTO machines
                    (machine_id, machine_name, equipment_type, location)
                    VALUES (?, ?, ?, ?)
                """, (
                    machine_id,
                    machine_name,
                    equipment_type,
                    location
                ))

                conn.commit()
                conn.close()

                st.success("Machine registered successfully!")
                st.rerun()

            except sqlite3.IntegrityError:

                st.error("This Machine ID already exists.")

# MACHINE REGISTRY

st.divider()
st.header("ForgeAI Equipment Registry")

machines = get_machines()

if machines.empty:

    st.info("No machines registered yet. Register your first machine.")

else:

    conn = get_connection()

    registry = pd.read_sql_query("""
        SELECT
            m.machine_id AS 'Machine ID',
            m.machine_name AS 'Machine Name',
            m.equipment_type AS 'Equipment Type',
            m.location AS 'Location',
            COALESCE(a.status, 'NOT ANALYSED') AS 'Latest Status'
        FROM machines m
        LEFT JOIN analyses a
        ON m.machine_id = a.machine_id
    """, conn)

    conn.close()

    col1, col2 = st.columns(2)

    col1.metric("Registered Machines", len(machines))

    col2.metric(
        "Machines Requiring Analysis",
        sum(registry["Latest Status"] == "NOT ANALYSED")
    )

    st.dataframe(
        registry,
        use_container_width=True
    )

    st.divider()

    # MACHINE SELECTION

    st.header("Select Machine for Analysis")

    selected_id = st.selectbox(
        "Choose a machine",
        machines["machine_id"].tolist()
    )

    selected_machine = machines[
        machines["machine_id"] == selected_id
    ].iloc[0]

    st.subheader("Selected Machine Profile")

    st.write("**Machine ID:**", selected_id)
    st.write("**Machine Name:**", selected_machine["machine_name"])
    st.write("**Equipment Type:**", selected_machine["equipment_type"])
    st.write("**Location:**", selected_machine["location"])

    # MACHINE DATA UPLOAD

    st.divider()
    st.header(f"Machine Data Upload — {selected_id}")

    uploaded_file = st.file_uploader(
        f"Upload CSV readings for {selected_id}",
        type=["csv"],
        key=f"upload_{selected_id}"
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

                    # HEALTHY BASELINE

                    st.header("Healthy Baseline Configuration")

                    default_baseline = min(
                        max(3, len(df) // 2),
                        len(df) - 1
                    )

                    baseline_count = st.slider(
                        "Number of healthy baseline readings",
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

                    # HEALTH CLASSIFICATION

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

                    # PREPARE REPORT

                    report = df.copy()

                    report.insert(0, "machine_id", selected_id)
                    report.insert(
                        1, "machine_name",
                        selected_machine["machine_name"]
                    )
                    report.insert(
                        2, "equipment_type",
                        selected_machine["equipment_type"]
                    )
                    report.insert(
                        3, "location",
                        selected_machine["location"]
                    )

                    report_csv = report.to_csv(index=False)

                    # SAVE TO DATABASE

                    save_analysis(
                        selected_id,
                        float(latest["vibration_rms"]),
                        float(latest["temperature"]),
                        latest["health_status"],
                        report_csv
                    )

                    st.success("Machine analysis saved to the database.")

        except Exception as error:

            st.error(f"Unable to process this file: {error}")

    # LOAD SAVED ANALYSIS FOR SELECTED MACHINE

    analysis = get_analysis(selected_id)

    if analysis is None:

        st.info(
            f"No saved analysis for {selected_id}. "
            "Upload its machine readings to begin."
        )

    else:

        st.divider()
        st.header(f"Machine Health Overview — {selected_id}")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Latest Vibration",
            round(analysis["vibration"], 2)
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

        # SAVED REPORT

        saved_report = pd.read_csv(
            StringIO(analysis["report_csv"])
        )

        st.subheader("Machine Health History")

        st.dataframe(
            saved_report,
            use_container_width=True
        )

        st.download_button(
            "Download Machine Analysis Report",
            analysis["report_csv"],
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
            

            

            
