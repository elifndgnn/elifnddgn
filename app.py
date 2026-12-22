import math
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
        font=dict(color="#e6f1ff", size=10),
        height=height,
        margin=dict(l=8, r=8, t=26, b=8),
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
        marker=dict(size=8, color="#fbbf24"), showlegend=False,
    )
    fig.add_hline(y=target, line_dash="dot", line_color="#fbbf24")
    fig.add_vline(x=str(today), line_dash="dot", line_color="#f87171")
    fig.update_xaxes(range=[full["Date"].iloc[0], full["Date"].iloc[-1]], gridcolor="#1e3a5f")
    fig.update_yaxes(range=[0, 112], title="CR (%)", gridcolor="#1e3a5f")
    return style(fig, 200)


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
    fig.update_yaxes(range=[0, top * 1.15], title="Hours", gridcolor="#1e3a5f")
    fig.update_layout(barmode="stack")
    return style(fig, 170)


def metric_card(label, value, sub=None, sub_color="#a8c7fa"):
    sub_html = (
        f'<div style="display:inline-block;margin-top:4px;padding:2px 7px;border-radius:5px;background:#1e3a5f;color:{sub_color};font-size:0.75rem;font-weight:600;">{sub}</div>'
        if sub else ""
    )
    html = (
        f'<div style="background:#152b4f;border:1px solid #2a558c;border-radius:8px;padding:10px 12px;margin-bottom:8px;">'
        f'<div style="color:#a8c7fa;font-size:0.8rem;font-weight:600;">{label}</div>'
        f'<div style="color:#ffffff;font-size:1.35rem;font-weight:700;margin-top:2px;">{value}</div>'
        f'{sub_html}'
        f'</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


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
    .main .block-container {
        max-width: 1120px !important;
        margin: 0 auto !important;
        padding-top: 1.5rem !important;
        padding-bottom: 1.5rem !important;
    }
    h1, h2, h3, h4,
    [data-testid="stWidgetLabel"] p,
    [data-testid="stCheckbox"] p {
        color: #e6f1ff !important;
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
left, right = st.columns([1.05, 1.35], gap="large")

with left:
    st.subheader("Device and operational inputs")
    device = st.selectbox("Device", list(DEVICES), index=None, placeholder="Select a device")
    last = st.date_input("Last maintenance date", value=None, max_value=today, format="DD.MM.YYYY")
    c_in1, c_in2 = st.columns(2)
    with c_in1:
        daily = st.number_input("Daily operating hours", 0.1, 24.0, value=None, step=0.5, placeholder="Enter hours")
        failures = st.number_input("Failures to date", 0, value=None, step=1, placeholder="Enter count")
    with c_in2:
        total = st.number_input("Total operating hours", 1.0, value=None, step=100.0, placeholder="Enter hours")
        beta = st.number_input("Weibull β", 0.5, 5.0, 1.0, 0.1)
    target = st.slider("Target reliability (%)", 50, 99, 90)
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
    with a:
        metric_card("MTBF (hours)", f"{mtbf:,.0f}" if mtbf else "Insufficient data")
        metric_card("Maintenance interval", f"{cycle} days", rule, "#a8c7fa")
    with b:
        metric_card("30-day reliability", f"{100 * reliability(30 * daily, eta, beta):.1f}%" if eta else "Insufficient data")
        rem_color = "#f87171" if remaining < 0 else "#4ade80"
        metric_card("Next maintenance", next_date.strftime("%d.%m.%Y"), f"{remaining} days", rem_color)

with right:
    if advice:
        st.warning(advice)
    if remaining < 0:
        st.error(f"Maintenance is {-remaining} days overdue.")
    if failures > 0 and shorten_interval and predictive < MIN_CYCLE:
        st.warning(f"Target reliability cannot be met with the {MIN_CYCLE}-day minimum interval.")

    sim = simulate(events, daily, eta, beta, today) if eta else None
    st.markdown("#### Reliability simulation")
    line_slot = st.empty()
    if sim is None:
        line_slot.info("Reliability cannot be estimated without failure records. The plan follows the OEM calendar.")

    st.markdown("#### Quarterly technician workload")
    st.plotly_chart(bar_figure(events), use_container_width=True, key="bar_chart")

    st.markdown("#### Maintenance schedule")
    table = events[["Date", "Status", "Hours"]].copy()
    table["Date"] = pd.to_datetime(table["Date"]).dt.strftime("%d.%m.%Y")
    st.dataframe(table, hide_index=True, use_container_width=True, height=180)
    st.download_button(
        "Download schedule as CSV",
        table.to_csv(index=False).encode("utf-8-sig"),
        "maintenance_schedule.csv",
        "text/csv",
    )

if sim is not None:
    fig = line_figure(sim, sim, target, today)
    step = max(1, len(sim) // FRAMES)
    fig.frames = [
        go.Frame(data=line_figure(sim.iloc[:i], sim, target, today).data)
        for i in [*range(step, len(sim), step), len(sim)]
    ]
    fig.update_layout(updatemenus=[dict(
        type="buttons", x=0, y=1.02, xanchor="left", yanchor="bottom",
        buttons=[dict(label="▶ Play", method="animate",
                      args=[None, {"frame": {"duration": 60, "redraw": True},
                                   "transition": {"duration": 0}}])])])
    line_slot.plotly_chart(fig, use_container_width=True)
