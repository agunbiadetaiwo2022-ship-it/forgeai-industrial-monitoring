
import streamlit as st
import pandas as pd
import sqlite3
import json
from io import StringIO, BytesIO
from datetime import datetime

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="ForgeAI | Industrial Intelligence",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_NAME = "forgeai.db"


# ==========================================
# 2. DATABASE
# ==========================================

def get_connection():
    return sqlite3.connect(DB_NAME)


def setup_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS machines (
            machine_id TEXT PRIMARY KEY,
            machine_name TEXT,
            equipment_type TEXT,
            location TEXT,
            date_added TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            machine_id TEXT PRIMARY KEY,
            vibration REAL,
            temperature REAL,
            status TEXT,
            observation TEXT,
            recommendation TEXT,
            analysis_time TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id TEXT,
            vibration REAL,
            temperature REAL,
            status TEXT,
            observation TEXT,
            recommendation TEXT,
            analysis_time TEXT
        )
    """)

    conn.commit()
    conn.close()


def get_machines():
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM machines ORDER BY date_added DESC",
        conn
    )
    conn.close()
    return df


def get_analysis(machine_id):
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM analyses WHERE machine_id = ?",
        conn,
        params=(machine_id,)
    )
    conn.close()

    if df.empty:
        return None

    return df.iloc[0].to_dict()


def get_history(machine_id=None):
    conn = get_connection()

    if machine_id:
        df = pd.read_sql_query(
            """
            SELECT * FROM analysis_history
            WHERE machine_id = ?
            ORDER BY id DESC
            """,
            conn,
            params=(machine_id,)
        )
    else:
        df = pd.read_sql_query(
            """
            SELECT * FROM analysis_history
            ORDER BY id DESC
            """,
            conn
        )

    conn.close()
    return df


def save_analysis(
    machine_id,
    vibration,
    temperature,
    status,
    observation,
    recommendation
):
    conn = get_connection()
    cursor = conn.cursor()

    analysis_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("""
        INSERT OR REPLACE INTO analyses
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        machine_id,
        vibration,
        temperature,
        status,
        observation,
        recommendation,
        analysis_time
    ))

    cursor.execute("""
        INSERT INTO analysis_history (
            machine_id,
            vibration,
            temperature,
            status,
            observation,
            recommendation,
            analysis_time
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        machine_id,
        vibration,
        temperature,
        status,
        observation,
        recommendation,
        analysis_time
    ))

    conn.commit()
    conn.close()


def get_fleet_data():
    conn = get_connection()

    df = pd.read_sql_query("""
        SELECT
            machines.machine_id,
            machines.machine_name,
            machines.equipment_type,
            machines.location,
            analyses.vibration,
            analyses.temperature,
            analyses.status,
            analyses.analysis_time
        FROM machines
        LEFT JOIN analyses
        ON machines.machine_id = analyses.machine_id
    """, conn)

    conn.close()
    return df


# ==========================================
# 3. MACHINE ANALYSIS
# ==========================================

def analyse_readings(df, baseline_count):

    df = df.copy()

    baseline_count = max(
        2,
        min(int(baseline_count), len(df) - 1)
    )

    baseline = df.iloc[:baseline_count]
    recent = df.iloc[baseline_count:]

    if recent.empty:
        recent = df.tail(1)

    vibration_mean = baseline["vibration_rms"].mean()
    vibration_std = baseline["vibration_rms"].std()

    temperature_mean = baseline["temperature"].mean()
    temperature_std = baseline["temperature"].std()

    vibration_std = vibration_std if pd.notna(vibration_std) else 0
    temperature_std = temperature_std if pd.notna(temperature_std) else 0

    vibration_limit = vibration_mean + vibration_std
    temperature_limit = temperature_mean + temperature_std

    vibration_critical = vibration_mean + (2 * vibration_std)
    temperature_critical = temperature_mean + (2 * temperature_std)

    latest = df.iloc[-1]

    vibration = float(latest["vibration_rms"])
    temperature = float(latest["temperature"])

    vibration_warning = vibration > vibration_limit
    temperature_warning = temperature > temperature_limit

    vibration_high = vibration > vibration_critical
    temperature_high = temperature > temperature_critical

    if vibration_high and temperature_high:
        status = "CRITICAL"
        observation = (
            "Both vibration and temperature are significantly "
            "above their calculated baseline thresholds."
        )
        recommendation = (
            "Prioritise an engineering inspection. Review bearing "
            "condition, lubrication, alignment, loading and cooling."
        )

    elif vibration_warning or temperature_warning:
        status = "WARNING"

        if vibration_warning and temperature_warning:
            observation = (
                "Vibration and temperature are both above "
                "their calculated baseline thresholds."
            )
        elif vibration_warning:
            observation = (
                "Vibration is above its calculated baseline threshold."
            )
        else:
            observation = (
                "Temperature is above its calculated baseline threshold."
            )

        recommendation = (
            "Review recent operating conditions and inspect the "
            "relevant machine components. Confirm findings with an engineer."
        )

    else:
        status = "NORMAL"
        observation = (
            "The latest readings are within the calculated "
            "baseline thresholds."
        )
        recommendation = (
            "Continue routine monitoring and compare future readings "
            "against a verified healthy operating baseline."
        )

    return {
        "status": status,
        "vibration": vibration,
        "temperature": temperature,
        "observation": observation,
        "recommendation": recommendation,
        "vibration_mean": vibration_mean,
        "temperature_mean": temperature_mean,
        "vibration_limit": vibration_limit,
        "temperature_limit": temperature_limit,
        "baseline_count": baseline_count
    }


def detect_trend(df):

    if len(df) < 4:
        return "Insufficient readings to identify a trend."

    midpoint = len(df) // 2

    first = df.iloc[:midpoint]
    second = df.iloc[midpoint:]

    first_vibration = first["vibration_rms"].mean()
    second_vibration = second["vibration_rms"].mean()

    first_temperature = first["temperature"].mean()
    second_temperature = second["temperature"].mean()

    vibration_change = (
        (second_vibration - first_vibration)
        / max(abs(first_vibration), 0.000001)
    ) * 100

    temperature_change = (
        (second_temperature - first_temperature)
        / max(abs(first_temperature), 0.000001)
    ) * 100

    messages = []

    if vibration_change > 5:
        messages.append(
            "Vibration increased by {:.1f}%.".format(vibration_change)
        )
    elif vibration_change < -5:
        messages.append(
            "Vibration decreased by {:.1f}%.".format(abs(vibration_change))
        )
    else:
        messages.append("Vibration remained relatively stable.")

    if temperature_change > 5:
        messages.append(
            "Temperature increased by {:.1f}%.".format(temperature_change)
        )
    elif temperature_change < -5:
        messages.append(
            "Temperature decreased by {:.1f}%.".format(abs(temperature_change))
        )
    else:
        messages.append("Temperature remained relatively stable.")

    return " ".join(messages)


# ==========================================
# 4. INTERFACE HELPERS
# ==========================================

def page_header(title, description):
    st.title(title)
    st.caption(description)
    st.divider()


def machine_selector(machines, key="machine_selector"):

    if machines.empty:
        st.warning("No equipment has been registered yet.")
        return None

    options = machines["machine_id"].tolist()

    selected = st.selectbox(
        "Select equipment",
        options,
        format_func=lambda x: (
            x + " — " +
            str(
                machines.loc[
                    machines["machine_id"] == x,
                    "machine_name"
                ].iloc[0]
            )
        ),
        key=key
    )

    return selected


def show_status(status):

    if status == "CRITICAL":
        st.error("CRITICAL STATUS")

    elif status == "WARNING":
        st.warning("WARNING STATUS")

    else:
        st.success("NORMAL STATUS")


def show_machine_profile(machine_id, machines):

    result = machines[machines["machine_id"] == machine_id]

    if result.empty:
        return

    machine = result.iloc[0]

    col1, col2, col3 = st.columns(3)

    col1.metric("Machine ID", machine["machine_id"])
    col2.metric("Equipment", machine["equipment_type"])
    col3.metric("Location", machine["location"])


def show_report_download(analysis, machine_id):

    report = pd.DataFrame([analysis])

    csv = report.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Analysis Report",
        data=csv,
        file_name="ForgeAI_{}_report.csv".format(machine_id),
        mime="text/csv"
    )


# ==========================================
# 5. INITIALISE
# ==========================================

setup_database()

machines = get_machines()
fleet = get_fleet_data()


# ==========================================
# 6. SIDEBAR
# ==========================================

st.sidebar.title("⚙️ FORGEAI")
st.sidebar.caption("Intelligence for the physical world")
st.sidebar.divider()

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Equipment Registry",
        "Live Monitoring",
        "Engineering Intelligence",
        "Historical Analysis",
        "Fleet Intelligence"
    ]
)

st.sidebar.divider()
st.sidebar.caption("Industrial Intelligence Platform")
st.sidebar.caption("Prototype Version 1.0")


# ==========================================
# 7. OVERVIEW
# ==========================================

if page == "Overview":

    page_header(
        "Industrial Overview",
        "A central view of registered equipment and its latest recorded analysis."
    )

    machines = get_machines()
    fleet = get_fleet_data()

    total_machines = len(machines)

    analysed = fleet["status"].notna().sum() if not fleet.empty else 0

    critical = (
        (fleet["status"] == "CRITICAL").sum()
        if not fleet.empty else 0
    )

    warning = (
        (fleet["status"] == "WARNING").sum()
        if not fleet.empty else 0
    )

    normal = (
        (fleet["status"] == "NORMAL").sum()
        if not fleet.empty else 0
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Registered Equipment", total_machines)
    col2.metric("Analysed Equipment", int(analysed))
    col3.metric("Warnings", int(warning))
    col4.metric("Critical", int(critical))

    st.divider()

    st.subheader("Equipment Status Distribution")

    if analysed > 0:

        chart_data = pd.DataFrame({
            "Status": ["Normal", "Warning", "Critical"],
            "Equipment": [normal, warning, critical]
        })

        st.bar_chart(
            chart_data.set_index("Status")
        )

    else:
        st.info(
            "No equipment analysis is available yet. "
            "Register equipment and upload readings to begin."
        )

    st.subheader("Equipment Overview")

    if not fleet.empty:
        st.dataframe(
            fleet,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No equipment has been registered.")


# ==========================================
# 8. EQUIPMENT REGISTRY
# ==========================================

elif page == "Equipment Registry":

    page_header(
        "Equipment Registry",
        "Register and manage equipment monitored by ForgeAI."
    )

    with st.form("machine_registration"):

        st.subheader("Register New Equipment")

        machine_id = st.text_input("Machine ID")
        machine_name = st.text_input("Machine Name")

        equipment_type = st.selectbox(
            "Equipment Type",
            [
                "Pump",
                "Electric Motor",
                "Gearbox",
                "Compressor",
                "Fan",
                "Other"
            ]
        )

        location = st.text_input("Equipment Location")

        submitted = st.form_submit_button("Register Equipment")

        if submitted:

            if not machine_id.strip() or not machine_name.strip():
                st.error("Machine ID and Machine Name are required.")

            else:
                try:
                    conn = get_connection()

                    conn.execute("""
                        INSERT INTO machines
                        VALUES (?, ?, ?, ?, ?)
                    """, (
                        machine_id.strip(),
                        machine_name.strip(),
                        equipment_type,
                        location.strip(),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    ))

                    conn.commit()
                    conn.close()

                    st.success("Equipment registered successfully.")
                    st.rerun()

                except sqlite3.IntegrityError:
                    st.error("This Machine ID already exists.")

    st.divider()

    st.subheader("Registered Equipment")

    machines = get_machines()

    if not machines.empty:

        st.dataframe(
            machines,
            use_container_width=True,
            hide_index=True
        )

        selected = machine_selector(
            machines,
            key="registry_machine"
        )

        if selected:
            st.subheader("Equipment Profile")
            show_machine_profile(selected, machines)

            latest = get_analysis(selected)

            if latest:
                st.subheader("Latest Recorded Analysis")
                show_status(latest["status"])

                c1, c2 = st.columns(2)
                c1.metric(
                    "Vibration",
                    "{:.2f}".format(latest["vibration"])
                )
                c2.metric(
                    "Temperature",
                    "{:.1f} °C".format(latest["temperature"])
                )

    else:
        st.info("No equipment registered yet.")


# ==========================================
# 9. LIVE MONITORING
# ==========================================

elif page == "Live Monitoring":

    page_header(
        "Machine Monitoring",
        "Upload machine readings for analysis. Live sensor integration is a future development."
    )

    machines = get_machines()

    selected = machine_selector(
        machines,
        key="monitoring_machine"
    )

    if selected:

        show_machine_profile(selected, machines)

        st.divider()

        st.subheader("Upload Machine Readings")

        uploaded_file = st.file_uploader(
            "Upload CSV file",
            type=["csv"],
            key="machine_csv_upload"
        )

        if uploaded_file:

            try:
                df = pd.read_csv(uploaded_file)

                required_columns = [
                    "hour",
                    "vibration_rms",
                    "temperature"
                ]

                missing = [
                    col for col in required_columns
                    if col not in df.columns
                ]

                if missing:
                    st.error(
                        "Missing required columns: " +
                        ", ".join(missing)
                    )

                else:

                    df["vibration_rms"] = pd.to_numeric(
                        df["vibration_rms"],
                        errors="coerce"
                    )

                    df["temperature"] = pd.to_numeric(
                        df["temperature"],
                        errors="coerce"
                    )

                    df = df.dropna(
                        subset=["vibration_rms", "temperature"]
                    )

                    if len(df) < 3:
                        st.error(
                            "At least three valid readings are required."
                        )

                    else:

                        st.success(
                            "{} valid readings loaded.".format(len(df))
                        )

                        st.subheader("Uploaded Readings")

                        st.dataframe(
                            df,
                            use_container_width=True,
                            hide_index=True
                        )

                        st.subheader("Readings Visualisation")

                        chart_df = df[
                            ["vibration_rms", "temperature"]
                        ]

                        st.line_chart(chart_df)

                        max_baseline = len(df) - 1

                        baseline_count = st.slider(
                            "Baseline readings",
                            min_value=2,
                            max_value=max_baseline,
                            value=max(
                                2,
                                min(10, max_baseline)
                            ),
                            help=(
                                "Choose readings from a known healthy "
                                "period where possible."
                            )
                        )

                        if st.button(
                            "Analyse Machine",
                            type="primary"
                        ):

                            analysis = analyse_readings(
                                df,
                                baseline_count
                            )

                            save_analysis(
                                selected,
                                analysis["vibration"],
                                analysis["temperature"],
                                analysis["status"],
                                analysis["observation"],
                                analysis["recommendation"]
                            )

                            st.session_state[
                                "latest_analysis_" + selected
                            ] = analysis

                            st.success("Analysis saved successfully.")

                            st.rerun()

            except Exception as e:
                st.error("Unable to proces
