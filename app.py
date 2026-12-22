from datetime import date, timedelta
import math
import time
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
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
            background-color: #0b1528;
            color: #e6f1ff;
        }
        header[data-testid="stHeader"] {
            background-color: #0b1528;
        }
        .main .block-container {
            padding-top: 1.5rem;
            padding-bottom: 1.5rem;
            max-width: 1320px;
        }
        .medcare-banner {
            background: linear-gradient(135deg, #0f2547 0%, #163a6b 100%);
            border: 1px solid #234b82;
            border-radius: 12px;
            padding: 1rem 1.4rem;
            margin-bottom: 1rem;
        }
        .medcare-banner h1 {
            margin: 0;
            font-size: 1.5rem;
            font-weight: 700;
            color: #ffffff;
        }
        .medcare-banner p {
            margin: 0.25rem 0 0 0;
            font-size: 0.85rem;
            color: #a8c7fa;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #112240;
            border: 1px solid #1e3a5f;
            border-radius: 12px;
            padding: 0.8rem 1rem;
        }
        div[data-testid="stMetric"] {
            background-color: #152b4f;
            border: 1px solid #234b82;
            border-radius: 10px;
            padding: 0.6rem 0.8rem;
        }
        div[data-testid="stMetricLabel"] p {
            color: #a8c7fa !important;
            font-size: 0.78rem !important;
        }
        div[data-testid="stMetricValue"] {
            color: #ffffff !important;
            font-size: 1.15rem !important;
        }
        h2, h3, h4, label, .stMarkdown p {
            color: #e6f1ff !important;
        }
        div[data-testid="stAlert"] {
            background-color: #152b4f;
            border: 1px solid #2a558c;
            color: #e6f1ff;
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

st.markdown(
    """
    <div class="medcare-banner">
        <h1>🏥 MedCare — 4-Year Maintenance Simulation & Decision Support</h1>
        <p>Past 2 years (2024–2026) & next 2 years (2026–2028) reliability tracking and predictive maintenance dashboard</p>
    </div>
    """,
    unsafe_allow_html=True,
)

today = date(2026, 12, 22)

left_col, right_col = st.columns([1, 1.45], gap="medium")

with left_col:
    with st.container(border=True):
        st.markdown("#### 1. Device & Operational Inputs")
        selected_device = st.selectbox(
            "Select Device:",
            options=list(device_database.keys()),
            index=0,
        )
        info = device_database[selected_device]
        st.info(
            f"**OEM Interval:** {info['interval']} Days  |  "
            f"**Workload:** {info['man_hours']} Man-Hours"
        )

        in1, in2 = st.columns(2)
        with in1:
            last_maint_date = st.date_input(
                "Last Maintenance Date:",
                value=date(2026, 7, 15),
                format="DD.MM.YYYY",
            )
            total_hours = st.number_input(
                "Total Operating Hours:", min_value=100.0, value=14500.0, step=100.0
            )
        with in2:
            daily_hours = st.number_input(
                "Daily Operating Hours:", min_value=0.5, max_value=24.0, value=12.0, step=0.5
            )
            num_failures = st.number_input(
                "Failures to Date:", min_value=1, value=3, step=1
            )

        run_live = st.button(
            "▶️ Run Live Simulation (4 Years)",
            type="primary",
            use_container_width=True,
        )

    mtbf = total_hours / num_failures
    fr_n = num_failures / total_hours
    calendar_days = info["interval"]
    predictive_days = (0.85 * mtbf) / daily_hours
    effective_cycle_days = max(15, round(min(calendar_days, predictive_days)))
    next_maint_date = last_maint_date + timedelta(days=effective_cycle_days)
    remaining_days = (next_maint_date - today).days
    cr_30 = math.exp(-fr_n * (daily_hours * 30)) * 100

    with st.container(border=True):
        st.markdown("#### 2. Key Reliability Metrics")
        k1, k2 = st.columns(2)
        k1.metric("MTBF (Hours)", f"{mtbf:,.0f} hrs")
        k2.metric("Failure Rate (FRn)", f"{fr_n:.6f} /hr")
        k3, k4 = st.columns(2)
        k3.metric("30-Day Reliability (CR)", f"{cr_30:.2f}%")
        k4.metric(
            "Next Maintenance",
            next_maint_date.strftime("%d.%m.%Y"),
            f"{abs(remaining_days)}d {'left' if remaining_days >= 0 else 'overdue'}",
        )

start_date = today - timedelta(days=730)
end_date = today + timedelta(days=730)
rng = np.random.default_rng(abs(hash(selected_device)) % (2**32))
dates = pd.date_range(start=start_date, end=end_date, freq="7D")

maint_events = []
curr_maint = last_maint_date
while curr_maint >= start_date:
    maint_events.append({
        "Date": curr_maint,
        "Type": "Past Maintenance" if curr_maint <= today else "Scheduled Future",
        "Man_Hours": info["man_hours"],
        "Trigger_Rule": "MTBF Triggered" if predictive_days < calendar_days else "OEM Calendar",
    })
    curr_maint -= timedelta(days=effective_cycle_days)

curr_maint = last_maint_date + timedelta(days=effective_cycle_days)
while curr_maint <= end_date:
    maint_events.append({
        "Date": curr_maint,
        "Type": "Past Maintenance" if curr_maint <= today else "Scheduled Future",
        "Man_Hours": info["man_hours"],
        "Trigger_Rule": "MTBF Triggered" if predictive_days < calendar_days else "OEM Calendar",
    })
    curr_maint += timedelta(days=effective_cycle_days)

maint_df = pd.DataFrame(maint_events).sort_values("Date").reset_index(drop=True)
maint_dates_sorted = sorted(maint_df["Date"].tolist())

records = []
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
        "Period": "Past 2 Years" if d <= today else "Next 2 Years",
        "CR_Percent": round(cr_val, 2),
    })

sim_df = pd.DataFrame(records)

def build_reliability_figure(df_plot):
    fig = go.Figure()
    past_df = df_plot[df_plot["Period"] == "Past 2 Years"]
    future_df = df_plot[df_plot["Period"] == "Next 2 Years"]

    fig.add_trace(go.Scatter(
        x=past_df["Date"], y=past_df["CR_Percent"],
        mode="lines", name="Past 2Y (CR%)",
        line=dict(color="#38bdf8", width=2.2),
    ))
    fig.add_trace(go.Scatter(
        x=future_df["Date"], y=future_df["CR_Percent"],
        mode="lines", name="Next 2Y (CR%)",
        line=dict(color="#4ade80", width=2.2, dash="dash"),
    ))
    fig.add_vline(x=str(today), line_width=1.5, line_dash="dot", line_color="#f87171")
    fig.add_trace(go.Scatter(
        x=maint_df["Date"], y=[100] * len(maint_df),
        mode="markers", name="Maintenance Reset",
        marker=dict(color="#fbbf24", size=7, symbol="diamond"),
    ))

    fig.update_layout(
        paper_bgcolor="#112240",
        plot_bgcolor="#0f1e36",
        font=dict(color="#e6f1ff", size=11),
        xaxis=dict(title="", gridcolor="#1e3a5f"),
        yaxis=dict(title="CR (%)", range=[50, 105], gridcolor="#1e3a5f"),
        hovermode="x unified",
        height=250,
        margin=dict(l=10, r=10, t=25, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig

with right_col:
    with st.container(border=True):
        st.markdown("#### 📊 4-Year Active Reliability (CR%)")
        chart_placeholder = st.empty()
        if run_live:
            step = max(1, len(sim_df) // 30)
            for i in range(step, len(sim_df) + step, step):
                chart_placeholder.plotly_chart(
                    build_reliability_figure(sim_df.iloc[:i]), use_container_width=True
                )
                time.sleep(0.05)
        else:
            chart_placeholder.plotly_chart(
                build_reliability_figure(sim_df), use_container_width=True
            )

    with st.container(border=True):
        st.markdown("#### 🛠️ Quarterly Technician Workload (Man-Hours)")
        maint_df["Quarter"] = pd.to_datetime(maint_df["Date"]).dt.to_period("Q").astype(str)
        workload_q = maint_df.groupby(["Quarter", "Type"], as_index=False)["Man_Hours"].sum()
        fig_bar = px.bar(
            workload_q,
            x="Quarter",
            y="Man_Hours",
            color="Type",
            color_discrete_map={
                "Past Maintenance": "#38bdf8",
                "Scheduled Future": "#4ade80",
            },
            labels={"Man_Hours": "Hours", "Quarter": ""},
            height=220,
        )
        fig_bar.update_layout(
            paper_bgcolor="#112240",
            plot_bgcolor="#0f1e36",
            font=dict(color="#e6f1ff", size=10),
            xaxis=dict(gridcolor="#1e3a5f"),
            yaxis=dict(gridcolor="#1e3a5f"),
            margin=dict(l=10, r=10, t=10, b=10),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title=""),
        )
        st.plotly_chart(fig_bar, use_container_width=True)

with st.expander("📅 4-Year Maintenance Records & Projection Table", expanded=False):
    st.dataframe(
        maint_df[["Date", "Type", "Man_Hours", "Trigger_Rule"]].assign(
            Date=lambda x: pd.to_datetime(x["Date"]).dt.strftime("%d.%m.%Y")
        ),
        use_container_width=True,
        hide_index=True,
    )
