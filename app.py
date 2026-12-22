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
FRAMES = 40


def reliability(hours, eta, beta):
    return math.exp(-((hours / eta) ** beta))


def build_events(last, cycle, today):
    events = [(last, "Completed")]
    d = last - timedelta(days=cycle)
    while d >= today - timedelta(days=HORIZON):
        events.insert(0, (d, "Completed"))
        d -= timedelta(days=cycle)
    due = last + timedelta(days=cycle)
    if due < today:
        events.append((due, "Overdue"))
        due = today
    while due <= today + timedelta(days=HORIZON):
        events.append((due, "Planned"))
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
    fig.update_xaxes(range=[full["Date"].iloc[0], full["Date"].iloc[-1]])
    fig.update_yaxes(range=[0, 112], title="Reliability (%)")
    return style(fig, 280)


def bar_figure(load, progress):
    fig = go.Figure()
    quarters = sorted(load["Quarter"].unique())
    for status, color in COLORS.items():
        sums = load[load["Status"] == status].groupby("Quarter")["Hours"].sum()
        fig.add_bar(
            x=quarters, name=status, marker_color=color,
            y=[sums.get(q, 0) * progress for q in quarters],
        )
    top = load.groupby("Quarter")["Hours"].sum().max()
    fig.update_yaxes(range=[0, top * 1.15], title="Man-hours")
    fig.update_layout(barmode="stack")
    return style(fig, 230)


def with_play(figures):
    fig = figures[-1]
    fig.frames = [go.Frame(data=f.data) for f in figures]
    play = dict(
        label="▶ Play", method="animate",
        args=[None, {"frame": {"duration": 60, "redraw": True},
                     "transition": {"duration": 0}, "fromcurrent": False}],
    )
    fig.update_layout(updatemenus=[dict(
        type="buttons", buttons=[play], x=0, y=1.02, xanchor="left", yanchor="bottom",
        bgcolor="#152b4f", font=dict(color="#e6f1ff"),
    )])
    return fig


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
    .stApp, header[data-testid="stHeader"] {background:#0b1528; color:#e6f1ff;}
    h1, h3, label, .stMarkdown p, [data-testid="stMetric"] * {color:#e6f1ff !important;}
    div[data-testid="stMetric"] {background:#152b4f; border:1px solid #234b82;
        border-radius:8px; padding:.6rem .8rem;}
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

if None in (device, last, daily, total, failures):
    right.info("Fill in all fields on the left to run the simulation.")
    st.stop()

interval, man_hours = DEVICES[device]
cycle, rule, eta, mtbf = interval, "OEM calendar", None, None

if failures > 0:
    mtbf = total / failures
    eta = mtbf / math.gamma(1 + 1 / beta)
    limit_hours = eta * (-math.log(target / 100)) ** (1 / beta)
    predictive = math.floor(limit_hours / daily)
    if predictive < interval:
        cycle, rule = max(MIN_CYCLE, predictive), "Reliability target"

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
    if remaining < 0:
        st.error(f"Maintenance is {-remaining} days overdue. The projection assumes it is done today.")
    sim = simulate(events, daily, eta, beta, today) if eta else None
    st.subheader("Reliability simulation")
    line_slot = st.empty()
    if sim is None:
        line_slot.info("Reliability cannot be estimated without failure records.")
    st.subheader("Quarterly technician workload")
    bar_slot = st.empty()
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
    counts = [max(1, round(len(sim) * f / FRAMES)) for f in range(1, FRAMES + 1)]
    figures = [line_figure(sim.iloc[:c], sim, target, today) for c in counts]
    line_slot.plotly_chart(with_play(figures), use_container_width=True)
bar_slot.plotly_chart(
    with_play([bar_figure(events, f / FRAMES) for f in range(1, FRAMES + 1)]),
    use_container_width=True,
)
components.html(PAGE, height=1100, scrolling=True)
