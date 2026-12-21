from datetime import datetime, timedelta
import math
import streamlit as st


st.set_page_config(
    page_title="Medical Imaging Maintenance DSS",
    page_icon="🏥",
    layout="centered",
)


device_database = {
    "Siemens SOMATOM go.Top (CT)": {"interval": 180, "man_hours": 8},
    "GE SIGNA Explorer (MRI)": {"interval": 90, "man_hours": 6},
    "Philips DigitalDiagnost (X-Ray)": {"interval": 180, "man_hours": 3},
    "Siemens MAMMOMAT (Mammography)": {"interval": 180, "man_hours": 3},
    "GE LOGIQ E10 (Ultrasound)": {"interval": 180, "man_hours": 2},
    "GE OEC Elite (C-Arm)": {"interval": 180, "man_hours": 4},
}

st.title("🏥 Medical Imaging Maintenance Decision Support System")
st.markdown(
    "A dual-condition maintenance tracking tool combining **OEM preventive"
    " intervals** with **reliability-based predictive metrics** ($MTBF$, $FR_n$,"
    " and 30-day $CR$)."
)


with st.expander(
    "📋 Registered Equipment Reference Database (6 Devices)", expanded=False
):
  table_data = [
      {
          "Device (Brand & Model)": name,
          "Interval (Days)": info["interval"],
          "Workload (Man-Hours)": info["man_hours"],
      }
      for name, info in device_database.items()
  ]
  st.table(table_data)

st.divider()


st.subheader("1. Select Device & Enter Operational Parameters")

selected_device = st.selectbox(
    "Select Medical Imaging Device:", options=list(device_database.keys())
)
device = device_database[selected_device]

col1, col2 = st.columns(2)
with col1:
  last_maint_date = st.date_input(
      "Last Maintenance Date:",
      value=datetime(2026, 7, 15).date(),
      format="DD.MM.YYYY",
  )
  total_hours = st.number_input(
      "Total Operating Hours:",
      min_value=1.0,
      value=14500.0,
      step=100.0,
  )

with col2:
  daily_hours = st.number_input(
      "Daily Operating Hours:",
      min_value=0.1,
      value=12.0,
      step=0.5,
  )
  num_failures = st.number_input(
      "Number of Failures:",
      min_value=0,
      value=3,
      step=1,
  )

st.divider()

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
else:
  # Handle zero-failure case gracefully
  selected_days = calendar_days
  mtbf_display = "∞ (0 Failures)"
  fr_display = "0.000000 /hr"
  cr_display = "100.00%"

next_maint_date = last_maint_date + timedelta(days=round(selected_days))
remaining_days = (next_maint_date - today).days

st.subheader("2. Maintenance Schedule & Reliability Results")

if remaining_days < 0:
  st.error(
      f"🚨 **STATUS: OVERDUE** — Maintenance is"
      f" **{abs(remaining_days)} days** overdue!"
  )
elif remaining_days <= 15:
  st.warning(
      f"⚠️ **STATUS: CRITICAL** — **{remaining_days} days** remaining until"
      " scheduled maintenance."
  )
else:
  st.success(
      f"✅ **STATUS: NORMAL** — **{remaining_days} days** remaining until"
      " scheduled maintenance."
  )

m1, m2, m3 = st.columns(3)
m1.metric(
    "Scheduled Next Maintenance",
    next_maint_date.strftime("%d.%m.%Y"),
)
m2.metric("Required Workload", f"{device['man_hours']} Man-Hours")
m3.metric("OEM Interval", f"{device['interval']} Days")

# Key Metrics Row 2
m4, m5, m6 = st.columns(3)
m4.metric("MTBF", mtbf_display)
m5.metric("Failure Rate (FRn)", fr_display)
m6.metric("Component Reliability (30-Day CR)", cr_display)

st.caption(
    "Formula applied: Next Maintenance = Last Date + min(OEM Interval, 0.85 ×"
    " MTBF / Daily Hours)"
)
