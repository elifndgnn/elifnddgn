import math
import time
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

DEVICES = {
    "Siemens SOMATOM go.Top (CT)": (180, 8),
    "GE SIGNA Explorer (MRI)": (90, 6),
    "Philips DigitalDiagnost (X-Ray)": (180, 3),
    "Siemens MAMMOMAT (Mammography)": (180, 3),
    "GE LOGIQ E10 (Ultrasound)": (180, 2),
    "GE OEC Elite (C-Arm)": (180, 4),
}
COLORS = {"Completed": "#38bdf8", "Overdue": "#f87171", "Planned": "#4ade80"}
MIN_CYCLE = 7
HORIZON = 730
FRAMES = 25


def reliability(hours, eta, beta):
    return math.exp(-((hours / eta) ** beta))


def build_events(last, cycle, today):
    events = [(last, "Completed")]
    d = last - timedelta(days=cycle)
    while d >= today - timedelta(days=HORIZON):
        events.insert(0, (d, "Completed"))
        d -= timedelta(days=cycle)

    due = last + timedelta(days=cycle)
    while due <= today + timedelta(days=HORIZON):
        status = "Overdue" if due < today else "Planned"
        events.append((due, status))
        due += timedelta(days=cycle)

    return pd.DataFrame(events, columns=["Date", "Status"])


def simulate(events, daily_hours, eta, beta, today):
    resets = set(events.loc[events["Status"] != "Overdue", "Date"])
    day, end = events["Date"].iloc[0], today + timedelta(days=HORIZON)
    age, rows = 0.0, []
    while day <= end:
        age = 0.0 if day in resets else age + daily_hours
        rows.append((day, 100 * reliability(age, eta, beta)))
        day += timedelta(days=1)
    return pd.DataFrame(rows, columns=["Date", "CR"])


def style(fig, height):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#112240",
        plot_bgcolor="#0f1e36",
        font=dict(color="#e6f1ff"),
        height=height,
        margin=dict(l=10, r=10, t=35, b=10),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"),
    )
    return fig


def line_figure(part, full, target, today):
    fig = go.Figure()
    past = part[part["Date"] <= today]
    future = part[part["Date"] >= today]
    for df, name, color, dash in (
        (past, "Past", "#38bdf8", "solid"),
        (future, "Projected", "#4ade80", "dash"),
    ):
        fig.add_scatter(
            x=df["Date"], y=df["CR"], name=name, mode="lines",
            line=dict(color=color, dash=dash, width=2),
        )
    tip = part.iloc[-1]
    fig.add_scatter(
        x=[tip["Date"]], y=[tip["CR"]], mode="markers+text",
        text=[f"{tip['CR']:.1f}%"], textposition="top center",
        marker=dict(size=10, color="#fbbf24"), showlegend=False,
    )
    fig.add_hline(y=target, line_dash="dot", line_color="#fbbf24")
    fig.add_vline(x=str(today), line_dash="dot", line_color="#f87171")
    fig.update_xaxes(range=[full["Date"].iloc[0], full["Date"].iloc[-1]], gridcolor="#1e3a5f")
    fig.update_yaxes(range=[0, 112], title="Reliability (%)", gridcolor="#1e3a5f")
    return style(fig, 280)


def bar_figure(load):
    fig = go.Figure()
    quarters = sorted(load["Quarter"].unique())
    for status, color in COLORS.items():
        sums = load[load["Status"] == status].groupby("Quarter")["Hours"].sum()
        fig.add_bar(
            x=quarters, name=status, marker_color=color,
            y=[sums.get(q, 0) for q in quarters],
        )
    top = load.groupby("Quarter")["Hours"].sum().max()
    fig.update_xaxes(gridcolor="#1e3a5f")
    fig.update_yaxes(range=[0, top * 1.15], title="Man-hours", gridcolor="#1e3a5f")
    fig.update_layout(barmode="stack")
    return style(fig, 230)


st.set_page_config(page_title="Imaging Devices Maintenance Tracking System", layout="wide")
components.html(
    """<script>
    const doc = window.parent.document;
    doc.documentElement.lang = "en";
    doc.documentElement.setAttribute("translate", "no");
    doc.body.classList.add("notranslate");
    </script>""",
    height=0,
)
st.markdown(
    """<style>
    .stApp, header[data-testid="stHeader"] {
        background-color: #0b1528 !important;
        color: #e6f1ff !important;
    }
    h1, h2, h3, h4,
    [data-testid="stWidgetLabel"] p,
    [data-testid="stCheckbox"] p {
        color: #e6f1ff !important;
    }
    div[data-testid="stMetric"] {
        background-color: #152b4f !important;
        border: 1px solid #2a558c !important;
        border-radius: 10px;
        padding: 0.7rem 0.9rem;
    }
    div[data-testid="stMetricLabel"] p,
    div[data-testid="stMetricLabel"] div {
        color: #a8c7fa !important;
        font-weight: 600 !important;
        opacity: 1 !important;
    }
    div[data-testid="stMetricValue"] div {
        color: #ffffff !important;
    }
    div[data-testid="stMetricDelta"] {
        background-color: #1e3a5f !important;
        padding: 2px 8px !important;
        border-radius: 6px !important;
    }
    div[data-testid="stMetricDelta"] * {
        color: #e6f1ff !important;
        fill: #e6f1ff !important;
    }
    [data-testid="stSelectbox"] div[data-baseweb="select"] span,
    [data-testid="stSelectbox"] div[data-baseweb="select"] div,
    [data-testid="stDateInput"] input,
    [data-testid="stNumberInput"] input,
    ul[role="listbox"] li {
        color: #0b1528 !important;
    }
    div[data-testid="stAlert"] p,
    div[data-testid="stAlert"] div {
        color: #0b1528 !important;
    }
    button[kind="primary"], button[kind="secondary"], .stDownloadButton button {
        background-color: #1e40af !important;
        color: #ffffff !important;
        border: 1px solid #3b82f6 !important;
    }
    </style>""",
    unsafe_allow_html=True,
)

st.title("Imaging Devices Maintenance Tracking System")
today = date.today()
left, right = st.columns([1, 1.6], gap="medium")

with left:
    st.subheader("Device and operational inputs")
    device = st.selectbox("Device", list(DEVICES), index=None, placeholder="Select a device")
    last = st.date_input("Last maintenance date", value=None, max_value=today, format="DD.MM.YYYY")
    daily = st.number_input("Daily operating hours", 0.1, 24.0, value=None, step=0.5, placeholder="Enter daily hours")
    total = st.number_input("Total operating hours", 1.0, value=None, step=100.0, placeholder="Enter total hours")
    failures = st.number_input("Failures to date", 0, value=None, step=1, placeholder="Enter failure count")
    target = st.slider("Target reliability (%)", 50, 99, 90)
    beta = st.number_input("Weibull β", 0.5, 5.0, 1.0, 0.1)
    shorten_interval = st.checkbox("Shorten the interval to meet the reliability target")

if None in (device, last, daily, total, failures):
    right.info("Fill in all fields on the left and press Enter to run the simulation.")
    st.stop()

interval, man_hours = DEVICES[device]
cycle, rule, eta, mtbf, advice = interval, "OEM calendar", None, None, None
predictive = None

if failures > 0:
    mtbf = total / failures
    eta = mtbf / math.gamma(1 + 1 / beta)
    limit_hours = eta * (-math.log(target / 100)) ** (1 / beta)
    predictive = math.floor(limit_hours / daily)
    if predictive < interval:
        if shorten_interval:
            cycle, rule = max(MIN_CYCLE, predictive), "Reliability target"
        else:
            advice = (
                f"Advice only: reaching {target}% reliability needs maintenance every "
                f"{predictive} days or less. The schedule currently follows the OEM interval."
            )

events = build_events(last, cycle, today)
events["Hours"] = man_hours
events["Quarter"] = pd.PeriodIndex(pd.to_datetime(events["Date"]), freq="Q").astype(str)
next_date = last + timedelta(days=cycle)
remaining = (next_date - today).days

with left:
    a, b = st.columns(2)
    a.metric("MTBF (hours)", f"{mtbf:,.0f}" if mtbf else "Insufficient data")
    b.metric("30-day reliability", f"{100 * reliability(30 * daily, eta, beta):.1f}%" if eta else "Insufficient data")
    a.metric("Maintenance interval", f"{cycle} days", rule, delta_color="off")
    b.metric("Next maintenance", next_date.strftime("%d.%m.%Y"), f"{remaining} days")

with right:
    if advice:
        st.warning(advice)
    if remaining < 0:
        st.error(f"Maintenance is {-remaining} days overdue.")
    if failures > 0 and shorten_interval and predictive < MIN_CYCLE:
        st.warning(f"Target reliability cannot be met with the {MIN_CYCLE}-day minimum interval.")

    sim = simulate(events, daily, eta, beta, today) if eta else None
    st.subheader("Reliability simulation")
    line_slot = st.empty()
    if sim is None:
        line_slot.info("Reliability cannot be estimated without failure records. The plan follows the OEM calendar.")

    st.subheader("Quarterly technician workload")
    st.plotly_chart(bar_figure(events), use_container_width=True)

    st.subheader("Maintenance schedule")
    table = events[["Date", "Status", "Hours"]].copy()
    table["Date"] = pd.to_datetime(table["Date"]).dt.strftime("%d.%m.%Y")
    st.dataframe(table, hide_index=True, use_container_width=True, height=240)
    st.download_button(
        "Download schedule as CSV",
        table.to_csv(index=False).encode("utf-8-sig"),
        "maintenance_schedule.csv",
        "text/csv",
    )

if sim is not None:
    step = max(1, len(sim) // FRAMES)
    for i in range(step, len(sim) + step, step):
        line_slot.plotly_chart(line_figure(sim.iloc[:i], sim, target, today), use_container_width=True)
        time.sleep(0.04)
