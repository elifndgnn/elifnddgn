from datetime import datetime, timedelta
import math
import streamlit as st

st.set_page_config(
    page_title="MedCare — Maintenance Decision Support",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        .stApp {
            background-color: #f4f7fb;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        .medcare-header {
            background: linear-gradient(135deg, #0b3c5d 0%, #1d6fa5 100%);
            color: white;
            padding: 2rem 2.5rem;
            border-radius: 16px;
            margin-bottom: 1.5rem;
            box-shadow: 0 8px 20px rgba(11, 60, 93, 0.15);
        }
        .medcare-header h1 {
            margin: 0;
            font-size: 2.1rem;
            font-weight: 700;
            letter-spacing: -0.5px;
        }
        .medcare-header p {
            margin: 0.4rem 0 0 0;
            opacity: 0.9;
            font-size: 1rem;
        }
        .card {
            background: white;
            padding: 1.5rem;
            border-radius: 14px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
            border: 1px solid #e6edf5;
            margin-bottom: 1rem;
        }
        .badge-overdue {
            background-color: #fde8e8; color: #b91c1c;
            padding: 1rem 1.2rem; border-radius: 12px;
            border-left: 6px solid #dc2626; font-weight: 600;
            font-size: 1.05rem; margin-bottom: 1rem;
        }
        .badge-critical {
            background-color: #fef3c7; color: #92400e;
            padding: 1rem 1.2rem; border-radius: 12px;
            border-left: 6px solid #f59e0b; font-weight: 600;
            font-size: 1.05rem; margin-bottom: 1rem;
        }
        .badge-normal {
            background-color: #dcfce7; color: #166534;
            padding: 1rem 1.2rem; border-radius: 12px;
            border-left: 6px solid #16a34a; font-weight: 600;
            font-size: 1.05rem; margin-bottom: 1rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

device_database = {
    "Siemens SOMATOM go.Top (CT)": {"interval": 180, "man_hours": 8},
    "GE SIGNA Explorer (MRI)": {"interval": 90, "man_hours": 6},
    "Philips DigitalDiagnost (X-Ray)": {"interval": 180, "man_hours": 3},
    "Siemens MAMMOMAT (Mammography)": {"interval": 180, "man_hours": 3},
    "GE LOGIQ E10 (Ultrasound)": {"interval": 180, "man_hours": 2},
    "GE OEC Elite (C-Arm)": {"interval": 180, "man_hours": 4},
}

if "logged_in" not in st.session_state:
  st.session_state.logged_in = False

if not st.session_state.logged_in:
  _, center, _ = st.columns([1, 2, 1])
  with center:
    st.markdown(
        """
            <div class="medcare-header" style="text-align:center; margin-top: 4rem;">
                <h1>🏥 MedCare</h1>
                <p>Medical Imaging Maintenance Decision Support System</p>
            </div>
            """,
        unsafe_allow_html=True,
    )
    with st.container():
      st.markdown(
          "<div class='card' style='text-align:center;'>"
          "<h3>Biomedical Engineering Portal</h3>"
          "<p style='color:#5c6b7a;'>Track preventive OEM intervals, MTBF,"
          " failure rates (FRn), 30-day component reliability (CR), and"
          " technician workload.</p>"
          "</div>",
          unsafe_allow_html=True,
      )
      if st.button(
          "Enter Dashboard →", type="primary", use_container_width=True
      ):
        st.session_state.logged_in = True
        st.rerun()
  st.stop()

st.markdown(
    """
    <div class="medcare-header">
        <h1>🏥 MedCare — Maintenance Decision Support</h1>
        <p>Dual-condition scheduling combining OEM preventive intervals with reliability-based predictive metrics</p>
    </div>
    """,
    unsafe_allow_html=True,
)

left_col, right_col = st.columns([1, 1.3], gap="large")

with left_col:
  st.markdown("### 1. Device & Operational Inputs")
  selected_device = st.selectbox(
      "Select Medical Imaging Device:", options=list(device_database.keys())
  )
  device = device_database[selected_device]

  st.info(
      f"**OEM Maintenance Interval:** {device['interval']} Days\n\n"
      f"**Required Technician Workload:** {device['man_hours']} Man-Hours"
  )

  last_maint_date = st.date_input(
      "Last Maintenance Date:",
      value=datetime(2026, 7, 15).date(),
      format="DD.MM.YYYY",
  )
  daily_hours = st.number_input(
      "Daily Operating Hours:", min_value=0.1, value=12.0, step=0.5
  )
  total_hours = st.number_input(
      "Total Operating Hours:", min_value=1.0, value=14500.0, step=100.0
  )
  num_failures = st.number_input(
      "Number of Failures:", min_value=0, value=3, step=1
  )

  if st.button("← Back to Portal", use_container_width=True):
    st.session_state.logged_in = False
    st.rerun()

today = datetime.now().date()
calendar_days = device["interval"]

if num_failures > 0:
  mtbf = total_hours / num_failures
  fr_n = num_failures / total_hours
  predictive_days = (0.85 * mtbf) / daily_hours
  selected_days = min(calendar_days, predictive_days)
  cr = math.exp(-fr_n * (daily_hours * 30)) * 100
  mtbf_display = f"{mtbf:,.2f} hrs"
  fr_display = f"{fr_n:.6f} /hr"
  cr_display = f"{cr:.2f}%"
  trigger = (
      "Predictive (MTBF)"
      if predictive_days < calendar_days
      else "OEM Calendar Interval"
  )
else:
  selected_days = calendar_days
  predictive_days = float("inf")
  mtbf_display = "∞ (0 Failures)"
  fr_display = "0.000000 /hr"
  cr_display = "100.00%"
  trigger = "OEM Calendar Interval"

next_maint_date = last_maint_date + timedelta(days=round(selected_days))
remaining_days = (next_maint_date - today).days

with right_col:
  st.markdown("### 2. Analysis & Early Warning Results")

  if remaining_days < 0:
    st.markdown(
        "<div class='badge-overdue'>🚨 STATUS: OVERDUE — Scheduled maintenance"
        f" is {abs(remaining_days)} days overdue!</div>",
        unsafe_allow_html=True,
    )
  elif remaining_days <= 15:
    st.markdown(
        "<div class='badge-critical'>⚠️ STATUS: CRITICAL — Only"
        f" {remaining_days} days remaining until maintenance.</div>",
        unsafe_allow_html=True,
    )
  else:
    st.markdown(
        f"<div class='badge-normal'>✅ STATUS: NORMAL — {remaining_days} days"
        " remaining until scheduled maintenance.</div>",
        unsafe_allow_html=True,
    )

  c1, c2, c3 = st.columns(3)
  c1.metric("Next Maintenance", next_maint_date.strftime("%d.%m.%Y"))
  c2.metric("Required Workload", f"{device['man_hours']} Man-Hours")
  c3.metric("OEM Interval", f"{device['interval']} Days")

  c4, c5, c6 = st.columns(3)
  c4.metric("MTBF", mtbf_display)
  c5.metric("Failure Rate (FRn)", fr_display)
  c6.metric("30-Day Reliability (CR)", cr_display)

  with st.expander(
      "📋 Registered Equipment Reference Database (6 Devices)", expanded=False
  ):
    st.table([
        {
            "Device (Brand & Model)": name,
            "Interval (Days)": info["interval"],
            "Workload (Man-Hours)": info["man_hours"],
        }
        for name, info in device_database.items()
    ])

  with st.expander("🔍 Technical Calculation Summary", expanded=True):
    st.write(f"- **Triggering Rule:** {trigger}")
    st.write(
        f"- **Comparison:** Calendar ({calendar_days} days) vs. Heuristic"
        " Predictive"
        f" ({'∞' if num_failures == 0 else f'{predictive_days:.1f} days'})"
    )
    st.write(
        "- *Note: The 0.85 × MTBF threshold is a heuristic prototype"
        " assumption.*"
    )
