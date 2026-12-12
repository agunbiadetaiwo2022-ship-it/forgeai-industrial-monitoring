
import streamlit as st
import pandas as pd
import sqlite3
from io import StringIO

st.set_page_config(
    page_title="ForgeAI Industrial",
    page_icon="⚙️",
    layout="wide"
)

DB_NAME = "forgeai.db"


# ==========================================
# DATABASE CONNECTION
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


# ==========================================
# DATABASE FUNCTIONS
# ==========================================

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


def save_analysis(
    machine_id,
    vibration,
    temperature,
    status,
    baseline_count,
    report_csv
):
    conn = get_connection()
    cursor = conn.cursor()

    try:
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


def get_history(machine_id):
    conn = get_connection()

    history = pd.read_sql_query("""
        SELECT
            analysis_id,
            analyzed_at,
            vibration,
            temperature,
            status,
            baseline_count
        FROM analysis_history
        WHERE machine_id = ?
        ORDER BY analysis_id ASC
    """, conn, params=(machine_id,))

    conn.close()
    return history


# ==========================================
# DAY 16: TREND DETECTION ENGINE
# ==========================================

def detect_trend(values):

    values = pd.to_numeric(
        values,
        errors="coerce"
    ).dropna()

    if len(values) < 4:
        return {
            "trend": "INSUFFICIENT DATA",
            "change": None,
            "first_average": None,
            "second_average": None
        }

    midpoint = len(values) // 2

    first_half = values.iloc[:midpoint]
    second_half = values.iloc[midpoint:]

    first_average = first_half.mean()
    second_average = second_half.mean()

    if abs(first_average) < 0.000001:
        change = None
        trend = "UNABLE TO CALCULATE"
    else:
        change = (
            (second_average - first_average)
            / abs(first_average)
        ) * 100

        if change > 5:
            trend = "INCREASING"

        elif change < -5:
            trend = "DECREASING"

        else:
            trend = "RELATIVELY STABLE"

    return {
        "trend": trend,
        "change": change,
        "first_average": first_average,
        "second_average": second_average
    }


def display_trend(label, result):

    st.write(f"**{label}:** {result['trend']}")

    if result["change"] is not None:

        st.write(
            f"Change between the two periods: "
            f"{result['change']:.2f}%"
        )

        st.write(
            f"First-period average: "
            f"{result['first_average']:.2f}"
        )

        st.write(
            f"Second-period average: "
            f"{result['second_average']:.2f}"
        )


# ==========================================
# START DATABASE
# ==========================================

setup_database()


# ==========================================
# APP TITLE
# ==========================================

st.title("⚙️ FORGEAI INDUSTRIAL")

st.subheader("Intelligence for the Physical World")

st.write("Industrial Machine Monitoring System")

st.divider()


# ==========================================
# MACHINE REGISTRATION
# ==========================================

st.header("Machine Registration")

with st.form("machine_registration"):

    machine_id = st.text_input("Machine ID")
    machine_name = st.text_input("Machine Name")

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

    submitted = st.form_submit_button("Register Machine")

    if submitted:

        machine_id = machine_id.strip().upper()
        machine_name = machine_name.strip()
        location = location.strip()

        if not machine_id or not machine_name or not location:

            st.error("Please complete all machine details.")

        else:

            conn = get_connection()

            try:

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

                st.success("Machine registered successfully!")

                st.rerun()

            except sqlite3.IntegrityError:

                st.error("This Machine ID already exists.")

            finally:

                conn.close()


# ==========================================
# EQUIPMENT REGISTRY
# ==========================================

st.divider()

st.header("ForgeAI Equipment Registry")

machines = get_machines()

if machines.empty:

    st.info("Register your first machine to begin.")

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

    col1.metric(
        "Registered Machines",
        len(machines)
    )

    col2.metric(
        "Machines Requiring Analysis",
        sum(registry["Latest Status"] == "NOT ANALYSED")
    )

    st.dataframe(
        registry,
        width="stretch"
    )

    st.divider()

    # ======================================
    # SELECT MACHINE
    # ======================================

    st.header("Select Machine")

    selected_id = st.selectbox(
        "Choose a machine",
        machines["machine_id"].tolist()
    )

    selected_machine = machines[
        machines["machine_id"] == selected_id
    ].iloc[0]

    st.subheader("Machine Profile")

    st.write("**Machine ID:**", selected_id)

    st.write(
        "**Machine Name:**",
        selected_machine["machine_name"]
    )

    st.write(
        "**Equipment Type:**",
        selected_machine["equipment_type"]
    )

    st.write(
        "**Location:**",
        selected_machine["location"]
    )

    # ======================================
    # UPLOAD MACHINE DATA
    # ======================================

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

            if not all(
                column in df.columns
                for column in required_columns
            ):

                st.error(
                    "CSV must contain: hour, vibration_rms, temperature"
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

                    st.info(
                        "Choose readings from a period confirmed "
                        "to represent healthy machine operation."
                    )

                    # ==================================
                    # ANALYSE MACHINE
                    # ==================================

                    if st.button(
                        f"Analyse and Save — {selected_id}",
                        key=f"analyse_{selected_id}"
                    ):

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

                        # CLASSIFY MACHINE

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

                        df.loc[
                            warning,
                            "health_status"
                        ] = "WARNING"

                        df.loc[
                            critical,
                            "health_status"
                        ] = "CRITICAL"

                        latest = df.iloc[-1]

                        # PREPARE REPORT

                        report = df.copy()

                        report.insert(
                            0,
                            "machine_id",
                            selected_id
                        )

                        report.insert(
                            1,
                            "machine_name",
                            selected_machine["machine_name"]
                        )

                        report.insert(
                            2,
                            "equipment_type",
                            selected_machine["equipment_type"]
                        )

                        report.insert(
                            3,
                            "location",
                            selected_machine["location"]
                        )

                        report_csv = report.to_csv(index=False)

                        # SAVE ANALYSIS

                        save_analysis(
                            selected_id,
                            float(latest["vibration_rms"]),
                            float(latest["temperature"]),
                            latest["health_status"],
                            baseline_count,
                            report_csv
                        )

                        st.success(
                            "Analysis completed and historical record saved!"
                        )

                        st.rerun()

        except Exception as e:

            st.error(
                f"An error occurred while processing the CSV: {e}"
            )

    # ======================================
    # LATEST MACHINE ANALYSIS
    # ======================================

    analysis = get_analysis(selected_id)

    if analysis is None:

        st.info(
            "No analysis has been saved for this machine yet."
        )

    else:

        st.divider()

        st.header(
            f"Machine Health Overview — {selected_id}"
        )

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

        st.subheader("ForgeAI Engineering Analysis")

        if analysis["status"] == "CRITICAL":

            st.error(
                "CRITICAL: Both indicators exceed their "
                "critical thresholds."
            )

            st.write("Detected observations:")

            st.write(
                "- Vibration exceeds its critical threshold."
            )

            st.write(
                "- Temperature exceeds its critical threshold."
            )

            st.write("Potential investigation areas:")

            st.write("1. Inspect bearing condition.")

            st.write("2. Check lubrication.")

            st.write("3. Investigate shaft alignment.")

            st.write("4. Review operating speed and load.")

        elif analysis["status"] == "WARNING":

            st.warning(
                "WARNING: Unusual machine behaviour detected."
            )

            st.write("Potential investigation areas:")

            st.write(
                "- Inspect unusual vibration or temperature."
            )

            st.write(
                "- Review operating conditions."
            )

            st.write(
                "- Check sensor reliability."
            )

        else:

            st.success(
                "NORMAL: No threshold exceedance detected."
            )

            st.write(
                "Continue routine machine monitoring."
            )

        st.caption(
            "Statistical decision support only. "
            "Not a confirmed fault diagnosis or safety limit."
        )

        saved_report = pd.read_csv(
            StringIO(analysis["report_csv"])
        )

        st.subheader("Latest Machine Readings")

        st.dataframe(
            saved_report,
            width="stretch"
        )

        st.download_button(
            "Download Latest Analysis Report",
            analysis["report_csv"],
            file_name=f"{selected_id}_latest_report.csv",
            mime="text/csv",
            key=f"download_{selected_id}"
        )

        # ==================================
        # DAY 16: BEHAVIOUR TREND DETECTION
        # ==================================

        st.divider()

        st.header("ForgeAI Behaviour Trend Detection")

        st.write(
            "ForgeAI compares the first and second halves "
            "of the uploaded readings to identify changes."
        )

        vibration_trend = detect_trend(
            saved_report["vibration_rms"]
        )

        temperature_trend = detect_trend(
            saved_report["temperature"]
        )

        col1, col2 = st.columns(2)

        with col1:

            st.subheader("Vibration Behaviour")

            display_trend(
                "Vibration trend",
                vibration_trend
            )

            if vibration_trend["trend"] == "INCREASING":

                st.warning(
                    "Vibration is increasing. "
                    "Consider investigating the trend."
                )

            elif vibration_trend["trend"] == "DECREASING":

                st.success(
                    "Vibration is decreasing across the "
                    "two comparison periods."
                )

            elif vibration_trend["trend"] == "RELATIVELY STABLE":

                st.success(
                    "Vibration is relatively stable."
                )

            else:

                st.info(
                    "More valid readings are needed."
                )

        with col2:

            st.subheader("Temperature Behaviour")

            display_trend(
                "Temperature trend",
                temperature_trend
            )

            if temperature_trend["trend"] == "INCREASING":

                st.warning(
                    "Temperature is increasing. "
                    "Consider investigating the trend."
                )

            elif temperature_trend["trend"] == "DECREASING":

                st.success
            

            

            
