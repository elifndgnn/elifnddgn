from datetime import date, timedelta
import math
import time
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="MedCare — 4-Year Maintenance Simulation & Active Dashboard",
    page_icon="🏥",
    layout="wide",
)

device_database = {
    "Siemens SOMATOM go.Top (CT)": {"interval": 180, "man_hours": 8},
    "GE SIGNA Explorer (MRI)": {"interval": 90, "man_hours": 6},
    "Philips DigitalDiagnost (X-Ray)": {"interval": 180, "man_hours": 3},
    "Siemens MAMMOMAT (Mammography)": {"interval": 180, "man_hours": 3},
    "GE LOGIQ E10 (Ultrasound)": {"interval": 180, "man_hours": 2},
    "GE OEC Elite (C-Arm)": {"interval": 180, "man_hours": 4},
}

st.title("🏥 MedCare — 4-Year Maintenance Simulation & Decision Support")
st.caption(
    "Past 2 years (2024–2026) and next 2 years (2026–2028) maintenance simulation and active reliability charts"
)
st.markdown("---")

with st.sidebar:
    st.header("1. Device & Input Parameters")
    selected_device = st.selectbox(
        "Select Device:",
        options=list(device_database.keys()),
        index=0,
    )
    info = device_database[selected_device]
    st.info(
        f"**OEM Maintenance Interval:** {info['interval']} Days\n\n"
        f"**Technician Workload:** {info['man_hours']} Man-Hours"
    )

    today = date(2026, 12, 22)
    last_maint_date = st.date_input(
        "Last Maintenance Date:",
        value=date(2026, 7, 15),
        format="DD.MM.YYYY",
    )
    daily_hours = st.number_input(
        "Daily Operating Hours:", min_value=0.5, max_value=24.0, value=12.0, step=0.5
    )
    total_hours = st.number_input(
        "Total Operating Hours:", min_value=100.0, value=14500.0, step=100.0
    )
    num_failures = st.number_input(
        "Number of Failures to Date:", min_value=1, value=3, step=1
    )

    st.markdown("---")
    st.header("2. Simulation Controls")
    run_live = st.button("▶️ Run Live Simulation (4 Years)", type="primary", use_container_width=True)

mtbf = total_hours / num_failures
fr_n = num_failures / total_hours
calendar_days = info["interval"]
predictive_days = (0.85 * mtbf) / daily_hours
effective_cycle_days = max(15, round(min(calendar_days, predictive_days)))
next_maint_date = last_maint_date + timedelta(days=effective_cycle_days)
remaining_days = (next_maint_date - today).days
cr_30 = math.exp(-fr_n * (daily_hours * 30)) * 100

c1, c2, c3, c4 = st.columns(4)
c1.metric("MTBF (Hours)", f"{mtbf:,.0f} hrs")
c2.metric("Failure Rate (FRn)", f"{fr_n:.6f} /hr")
c3.metric("30-Day Reliability (CR)", f"{cr_30:.2f}%")
c4.metric(
    "Next Maintenance",
    next_maint_date.strftime("%d.%m.%Y"),
    f"{abs(remaining_days)} days {'remaining' if remaining_days >= 0 else 'overdue'}",
)

start_date = today - timedelta(days=730)
end_date = today + timedelta(days=730)

rng = np.random.default_rng(abs(hash(selected_device)) % (2**32))

dates = pd.date_range(start=start_date, end=end_date, freq="7D")
records = []
maint_events = []

curr_maint = last_maint_date
while curr_maint >= start_date:
    maint_events.append({
        "Date": curr_maint,
        "Type": "Past Maintenance (Completed)" if curr_maint <= today else "Scheduled Maintenance (Future)",
        "Man_Hours": info["man_hours"],
        "Trigger_Rule": "MTBF Triggered" if predictive_days < calendar_days else "OEM Calendar",
    })
    curr_maint -= timedelta(days=effective_cycle_days)

curr_maint = last_maint_date + timedelta(days=effective_cycle_days)
while curr_maint <= end_date:
    maint_events.append({
        "Date": curr_maint,
        "Type": "Past Maintenance (Completed)" if curr_maint <= today else "Scheduled Maintenance (Future)",
        "Man_Hours": info["man_hours"],
        "Trigger_Rule": "MTBF Triggered" if predictive_days < calendar_days else "OEM Calendar",
    })
    curr_maint += timedelta(days=effective_cycle_days)

maint_df = pd.DataFrame(maint_events).sort_values("Date").reset_index(drop=True)
maint_dates_sorted = sorted(maint_df["Date"].tolist())

cum_hours_since_maint = 0.0
last_m = start_date
for d_ts in dates:
    d = d_ts.date()
    passed = [m for m in maint_dates_sorted if last_m < m <= d]
    if passed:
        last_m = passed[-1]
        cum_hours_since_maint = 0.0
    else:
        cum_hours_since_maint += daily_hours * 7 * rng.uniform(0.92, 1.08)

    cr_val = math.exp(-fr_n * cum_hours_since_maint) * 100
    records.append({
        "Date": d,
        "Period": "Past 2 Years (Actual)" if d <= today else "Next 2 Years (Simulation)",
        "CR_Percent": round(cr_val, 2),
        "Cycle_Hours": round(cum_hours_since_maint, 1),
    })

sim_df = pd.DataFrame(records)

st.markdown("### 📊 4-Year Active Reliability (CR%) & Maintenance Simulation (2024 – 2028)")
chart_placeholder = st.empty()

def build_reliability_figure(df_plot):
    fig = go.Figure()
    past_df = df_plot[df_plot["Period"] == "Past 2 Years (Actual)"]
    future_df = df_plot[df_plot["Period"] == "Next 2 Years (Simulation)"]

    fig.add_trace(go.Scatter(
        x=past_df["Date"], y=past_df["CR_Percent"],
        mode="lines", name="Past 2 Years (CR %)",
        line=dict(color="#1d6fa5", width=2.5),
    ))
    fig.add_trace(go.Scatter(
        x=future_df["Date"], y=future_df["CR_Percent"],
        mode="lines", name="Next 2 Years Simulation (CR %)",
        line=dict(color="#16a34a", width=2.5, dash="dash"),
    ))
    fig.add_vline(
        x=str(today), line_width=2, line_dash="dot", line_color="#dc2626"
    )
    fig.add_annotation(
        x=str(today), y=102, text="TODAY (22.12.2026)",
        showarrow=False, font=dict(color="#dc2626", size=11)
    )
    fig.add_trace(go.Scatter(
        x=maint_df["Date"],
        y=[100] * len(maint_df),
        mode="markers",
        name="Maintenance Trigger (Reset)",
        marker=dict(color="#f59e0b", size=9, symbol="diamond"),
    ))

    fig.update_layout(
        xaxis_title="Date (Past 2 Years — Next 2 Years)",
        yaxis_title="Component Reliability CR (%)",
        yaxis=dict(range=[50, 105]),
        hovermode="x unified",
        height=400,
        margin=dict(l=20, r=20, t=30, b=20),
    )
    return fig

if run_live:
    step = max(1, len(sim_df) // 35)
    for i in range(step, len(sim_df) + step, step):
        chart_placeholder.plotly_chart(
            build_reliability_figure(sim_df.iloc[:i]), use_container_width=True
        )
        time.sleep(0.06)
else:
    chart_placeholder.plotly_chart(build_reliability_figure(sim_df), use_container_width=True)

col_left, col_right = st.columns(2)

with col_left:
    st.markdown("### 🛠️ Quarterly Technician Workload (Man-Hours)")
    maint_df["Quarter"] = pd.to_datetime(maint_df["Date"]).dt.to_period("Q").astype(str)
    workload_q = maint_df.groupby(["Quarter", "Type"], as_index=False)["Man_Hours"].sum()
    fig_bar = px.bar(
        workload_q,
        x="Quarter",
        y="Man_Hours",
        color="Type",
        color_discrete_map={
            "Past Maintenance (Completed)": "#1d6fa5",
            "Scheduled Maintenance (Future)": "#16a34a",
        },
        labels={"Man_Hours": "Total Man-Hours"},
        height=320,
    )
    fig_bar.update_layout(margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig_bar, use_container_width=True)

with col_right:
    st.markdown("### 📅 4-Year Maintenance Records & Projection Table")
    st.dataframe(
        maint_df[["Date", "Type", "Man_Hours", "Trigger_Rule"]].assign(
            Date=lambda x: pd.to_datetime(x["Date"]).dt.strftime("%d.%m.%Y")
        ),
        use_container_width=True,
        height=320,
        hide_index=True,
    )
