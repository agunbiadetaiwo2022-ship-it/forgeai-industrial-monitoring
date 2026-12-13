
import streamlit as st
import pandas as pd
import sqlite3
from io import StringIO

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="ForgeAI | Industrial Intelligence",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_NAME = "forgeai.db"


# ==========================================
# DATABASE
# ==========================================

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

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_history (
            analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id TEXT NOT NULL,
            analyzed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            vibration REAL,
            temperature REAL,
            status TEXT,
            baseline_count INTEGER,
            report_csv TEXT,
            FOREIGN KEY(machine_id) REFERENCES machines(machine_id)
        )
    """)

    conn.commit()
    conn.close()


def get_machines():
    conn = get_connection()
    data = pd.read_sql_query(
        "SELECT * FROM machines ORDER BY machine_name",
        conn
    )
    conn.close()
    return data


def get_analysis(machine_id):
    conn = get_connection()

    data = pd.read_sql_query(
        "SELECT * FROM analyses WHERE machine_id = ?",
        conn,
        params=(machine_id,)
    )

    conn.close()

    if data.empty:
        return None

    return data.iloc[0]


def get_history(machine_id):
    conn = get_connection()

    data = pd.read_sql_query("""
        SELECT
            analysis_id,
            analyzed_at,
            vibration,
            temperature,
            status,
            baseline_count
        FROM analysis_history
        WHERE machine_id = ?
        ORDER BY analysis_id DESC
    """, conn, params=(machine_id,))

    conn.close()
    return data


def save_analysis(
    machine_id,
    vibration,
    temperature,
    status,
    baseline_count,
    report_csv
):
    conn = get_connection()

    try:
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

        cursor.execute("""
            INSERT INTO analysis_history
            (
                machine_id,
                vibration,
                temperature,
                status,
                baseline_count,
                report_csv
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            machine_id,
            vibration,
            temperature,
            status,
            baseline_count,
            report_csv
        ))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_fleet_data():
    conn = get_connection()

    data = pd.read_sql_query("""
        SELECT
            m.machine_id AS 'Machine ID',
            m.machine_name AS 'Machine Name',
            m.equipment_type AS 'Equipment Type',
            m.location AS 'Location',
            COALESCE(a.status, 'NOT ANALYSED') AS 'Status',
            a.vibration AS 'Vibration',
            a.temperature AS 'Temperature'
        FROM machines m
        LEFT JOIN analyses a
        ON m.machine_id = a.machine_id
        ORDER BY m.machine_name
    """, conn)

    conn.close()
    return data


# ==========================================
# ENGINEERING ANALYSIS
# ==========================================

def detect_trend(values):

    values = pd.to_numeric(
        values,
        errors="coerce"
    ).dropna()

    if len(values) < 4:
        return "INSUFFICIENT DATA", None

    midpoint = len(values) // 2

    first = values.iloc[:midpoint].mean()
    second = values.iloc[midpoint:].mean()

    if abs(first) < 0.000001:
        return "UNABLE TO CALCULATE", None

    change = ((second - first) / abs(first)) * 100

    if change > 5:
        trend = "INCREASING"
    elif change < -5:
        trend = "DECREASING"
    else:
        trend = "RELATIVELY STABLE"

    return trend, change


def analyse_readings(df, baseline_count):

    df = df.copy()

    baseline = df.iloc[:baseline_count]

    vibration_mean = baseline["vibration_rms"].mean()
    vibration_std = baseline["vibration_rms"].std()

    temperature_mean = baseline["temperature"].mean()
    temperature_std = baseline["temperature"].std()

    vibration_warning = vibration_mean + vibration_std
    vibration_critical = vibration_mean + 2 * vibration_std

    temperature_warning = temperature_mean + temperature_std
    temperature_critical = temperature_mean + 2 * temperature_std

    df["health_status"] = "NORMAL"

    warning = (
        (df["vibration_rms"] > vibration_warning)
        |
        (df["temperature"] > temperature_warning)
    )

    critical = (
        (df["vibration_rms"] > vibration_critical)
        &
        (df["temperature"] > temperature_critical)
    )

    df.loc[warning, "health_status"] = "WARNING"
    df.loc[critical, "health_status"] = "CRITICAL"

    return df


# ==========================================
# REUSABLE INTERFACE FUNCTIONS
# ==========================================

def page_header(title, description):
    st.title(title)
    st.caption(description)
    st.divider()


def status_message(status):

    if status == "CRITICAL":
        st.error("CRITICAL — Both monitored indicators exceed their critical thresholds.")

    elif status == "WARNING":
        st.warning("WARNING — At least one monitored indicator exceeds its warning threshold.")

    elif status == "NORMAL":
        st.success("NORMAL — No threshold exceedance detected.")

    else:
        st.info("No analysis available yet.")


def machine_selector(machines, key="machine_selector"):

    if machines.empty:
        st.info("Register a machine first.")
        return None

    selected_id = st.selectbox(
        "Select equipment",
        machines["machine_id"].tolist(),
        format_func=lambda x: (
            f"{x} — "
            f"{machines.loc[machines['machine_id'] == x, 'machine_name'].iloc[0]}"
        ),
        key=key
    )

    return selected_id


def show_machine_profile(machine):

    col1, col2, col3 = st.columns(3)

    col1.metric("Machine ID", machine["machine_id"])
    col2.metric("Equipment Type", machine["equipment_type"])
    col3.metric("Location", machine["location"])


def show_report_download(analysis, machine_id):

    if analysis is None:
        return

    st.download_button(
        "Download Analysis Report",
        data=analysis["report_csv"],
        file_name=f"{machine_id}_analysis_report.csv",
        mime="text/csv",
        key=f"report_{machine_id}"
    )


# ==========================================
# START APPLICATION
# ==========================================

setup_database()

machines = get_machines()
fleet = get_fleet_data()


# ==========================================
# SIDEBAR NAVIGATION
# ==========================================

with st.sidebar:

    st.title("⚙️ FORGEAI")

    st.caption("INDUSTRIAL INTELLIGENCE")

    st.divider()

    page = st.radio(
        "MAIN NAVIGATION",
        [
            "Overview",
            "Equipment Registry",
            "Live Monitoring",
            "Engineering Intelligence",
            "Historical Analysis",
            "Fleet Intelligence"
        ],
        label_visibility="visible"
    )

    st.divider()

    st.caption("FORGEAI INDUSTRIAL PLATFORM")
    st.caption("Intelligence for the Physical World")


# ==========================================
# PAGE 1: OVERVIEW
# ==========================================

if page == "Overview":

    page_header(
        "Industrial Overview",
        "A central view of your registered equipment and latest recorded machine conditions."
    )

    if fleet.empty:

        st.info(
            "Welcome to ForgeAI. Register your first machine "
            "to begin building your equipment intelligence dashboard."
        )

        st.button(
            "Go to Equipment Registry",
            on_click=lambda: st.session_state.update(
                {"_unused_navigation": "Equipment Registry"}
            ),
            disabled=True
        )

    else:

        total = len(fleet)

        critical_count = int(
            (fleet["Status"] == "CRITICAL").sum()
        )

        warning_count = int(
            (fleet["Status"] == "WARNING").sum()
        )

        normal_count = int(
            (fleet["Status"] == "NORMAL").sum()
        )

        unanalysed_count = int(
            (fleet["Status"] == "NOT ANALYSED").sum()
        )

        st.subheader("Fleet Health Summary")

        c1, c2, c3, c4 = st.columns(4)

        c1.metric("Total Equipment", total)
        c2.metric("Normal", normal_count)
        c3.metric("Warning", warning_count)
        c4.metric("Critical", critical_count)

        st.divider()

        c1, c2 = st.columns(2)

        c1.metric(
            "Awaiting First Analysis",
            unanalysed_count
        )

        c2.metric(
            "Analysed Equipment",
            total - unanalysed_count
        )

        st.subheader("Equipment Health Distribution")

        distribution = pd.DataFrame({
            "Status": [
                "NORMAL",
                "WARNING",
                "CRITICAL",
                "NOT ANALYSED"
            ],
            "Machines": [
                normal_count,
                warning_count,
                critical_count,
                unanalysed_count
            ]
        })

        st.bar_chart(
            distribution.set_index("Status")
        )

        st.subheader("Latest Equipment Status")

        st.dataframe(
            fleet,
            width="stretch",
            hide_index=True
        )

        st.caption(
            "Status figures reflect the latest saved analysis "
            "for each registered machine."
        )


# ==========================================
# PAGE 2: EQUIPMENT REGISTRY
# ==========================================

elif page == "Equipment Registry":

    page_header(
        "Equipment Registry",
        "Register, identify and manage the machines monitored by ForgeAI."
    )

    st.subheader("Register New Equipment")

    with st.form("machine_registration"):

        col1, col2 = st.columns(2)

        with col1:
            machine_id = st.text_input("Machine ID")
            machine_name = st.text_input("Machine Name")

        with col2:
            equipment_type = st.selectbox(
                "Equipment Type",
                [
                    "Pump",
                    "Electric Motor",
                    "Gearbox",
                    "Compressor",
                    "Other"
                ]
            )

            location = st.text_input("Operating Location")

        submitted = st.form_submit_button(
            "Register Machine",
            use_container_width=True
        )

        if submitted:

            machine_id = machine_id.strip().upper()
            machine_name = machine_name.strip()
            location = location.strip()

            if not machine_id or not machine_name or not location:

                st.error("Please complete all machine details.")

            else:

                conn = get_connection()

                try:

                    conn.execute("""
                        INSERT INTO machines
                        (
                            machine_id,
                            machine_name,
                            equipment_type,
                            location
                        )
                        VALUES (?, ?, ?, ?)
                    """, (
                        machine_id,
                        machine_name,
                        equipment_type,
                        location
                    ))

                    conn.commit()

                    st.success("Machine registered successfully!")
                    st.rerun()

                except sqlite3.IntegrityError:

                    st.error("This Machine ID already exists.")

                finally:
                    conn.close()

    st.divider()

    st.subheader("Registered Equipment")

    machines = get_machines()
    fleet = get_fleet_data()

    if machines.empty:

        st.info("No equipment registered yet.")

    else:

        st.metric("Total Registered Equipment", len(machines))

        st.dataframe(
            fleet,
            width="stretch",
            hide_index=True
        )

        st.subheader("Equipment Profile")

        selected_id = machine_selector(
            machines,
            "registry_machine"
        )

        if selected_id:

            machine = machines[
                machines["machine_id"] == selected_id
            ].iloc[0]

            show_machine_profile(machine)


# ==========================================
# PAGE 3: LIVE MONITORING
# ==========================================

elif page == "Live Monitoring":

    page_header(
        "Machine Monitoring",
        "Upload machine readings and run an analysis against a selected healthy baseline."
    )

    machines = get_machines()

    selected_id = machine_selector(
        machines,
        "monitoring_machine"
    )

    if selected_id:

        machine = machines[
            machines["machine_id"] == selected_id
        ].iloc[0]

        show_machine_profile(machine)

        st.divider()

        st.subheader("Machine Data Acquisition")

        st.info(
            "Current data acquisition method: CSV upload. "
            "Live PLC, SCADA and sensor connections have not yet been implemented."
        )

        uploaded_file = st.file_uploader(
            "Upload machine readings",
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

                if not all(
                    column in df.columns
                    for column in required_columns
                ):

                    st.error(
                        "CSV must contain these columns: "
                        "hour, vibration_rms, temperature"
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
                        subset=[
                            "vibration_rms",
                            "temperature"
                        ]
                    ).reset_index(drop=True)

                    if len(df) < 5:

                        st.error(
                            "At least 5 valid readings are required."
                        )

                    else:

                        st.success(
                            f"{len(df)} valid readings loaded."
                        )

                        st.subheader("Uploaded Data Preview")

                        st.dataframe(
                            df.head(10),
                            width="stretch",
                            hide_index=True
                        )

                        st.subheader("Healthy Baseline Configuration")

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

                        st.caption(
                            "Select readings from a period confirmed "
                            "to represent healthy machine operation."
                        )

                        if st.button(
                            "Analyse and Save Readings",
                            key=f"analyse_{selected_id}",
                            use_container_width=True
                        ):

                            analysed_df = analyse_readings(
                                df,
                                baseline_count
                            )

                            latest = analysed_df.iloc[-1]

                            report = analysed_df.copy()

                            report.insert(
                                0,
                                "machine_id",
                                selected_id
                            )

                            report.insert(
                                1,
                                "machine_name",
                                machine["machine_name"]
                            )

                            report.insert(
                                2,
                                "equipment_type",
                                machine["equipment_type"]
                            )

                            report.insert(
                                3,
                                "location",
                                machine["location"]
                            )

                            report_csv = report.to_csv(
                                index=False
                            )

                            save_analysis(
                                selected_id,
                                float(latest["vibration_rms"]),
                                float(latest["temperature"]),
                                latest["health_status"],
                                baseline_count,
                                report_csv
                            )

                            st.success(
                                "Analysis completed and saved successfully!"
                            )

                            st.rerun()

            except Exception as e:

                st.error(
                    f"CSV processing error: {e}"
                )

        st.divider()

        st.subheader("Latest Recorded Machine Condition")

        analysis = get_analysis(selected_id)

        if analysis is None:

            st.info(
                "No analysis has been saved for this machine yet."
            )

        else:

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Vibration RMS",
                f"{analysis['vibration']:.2f}"
            )

            c2.metric(
                "Temperature",
                f"{analysis['temperature']:.1

            

            
