import json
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


def animated_line_html(sim_df, target, today):
    pts = [
        {"d": d.strftime("%Y-%m-%d"), "v": round(float(v), 2)}
        for d, v in zip(sim_df["Date"], sim_df["CR"])
    ]
    today_str = today.strftime("%Y-%m-%d")
    start_lbl = sim_df["Date"].iloc[0].strftime("%d.%m.%Y")
    end_lbl = sim_df["Date"].iloc[-1].strftime("%d.%m.%Y")
    data_json = json.dumps(pts)

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {{ margin:0; padding:0; background:#112240; font-family:system-ui,sans-serif; color:#e6f1ff; overflow:hidden; }}
  svg {{ width:100%; height:210px; display:block; }}
</style>
</head>
<body>
<svg id="chart" viewBox="0 0 640 210"></svg>
<script>
const pts = {data_json};
const target = {target};
const todayStr = "{today_str}";
const todayIdx = pts.findIndex(p => p.d >= todayStr);
const svg = document.getElementById("chart");

const X = i => 42 + (i / Math.max(1, pts.length - 1)) * 580;
const Y = v => 180 - (v / 110) * 155;
const txt = (x, y, s, a="middle", c="#a8c7fa") => `<text x="${{x}}" y="${{y}}" text-anchor="${{a}}" fill="${{c}}" font-size="10">${{s}}</text>`;

const start = performance.now();
function draw(now) {{
  const f = Math.min(1, (now - start) / 2800);
  const count = Math.max(1, Math.round(pts.length * f));
  const shown = pts.slice(0, count);

  const pastPts = shown.filter((_, i) => todayIdx === -1 || i <= todayIdx).map((p, i) => `${{X(i)}},${{Y(p.v)}}`).join(" ");
  const futStart = todayIdx === -1 ? count : todayIdx;
  const futPts = shown.slice(futStart).map((p, j) => `${{X(futStart + j)}},${{Y(p.v)}}`).join(" ");
  const last = shown[shown.length - 1];
  const lx = X(count - 1);
  const ly = Y(last.v);

  let html = "";
  [0, 50, 100].forEach(n => {{
    html += `<line x1="42" y1="${{Y(n)}}" x2="622" y2="${{Y(n)}}" stroke="#1e3a5f" stroke-width="1"/>`;
    html += txt(36, Y(n) + 3, n + "%", "end", "#a8c7fa");
  }});
  html += `<line x1="42" y1="${{Y(target)}}" x2="622" y2="${{Y(target)}}" stroke="#fbbf24" stroke-dasharray="4" stroke-width="1.2"/>`;
  if (todayIdx >= 0) {{
    html += `<line x1="${{X(todayIdx)}}" y1="20" x2="${{X(todayIdx)}}" y2="180" stroke="#f87171" stroke-dasharray="4" stroke-width="1.4"/>`;
    html += txt(X(todayIdx), 14, "TODAY", "middle", "#f87171");
  }}
  if (pastPts) html += `<polyline fill="none" stroke="#38bdf8" stroke-width="2" points="${{pastPts}}"/>`;
  if (futPts) html += `<polyline fill="none" stroke="#4ade80" stroke-width="2" stroke-dasharray="5,3" points="${{futPts}}"/>`;
  html += `<circle cx="${{lx}}" cy="${{ly}}" r="4" fill="#fbbf24"/>`;
  html += txt(Math.min(lx, 595), ly - 8, last.v.toFixed(1) + "%", "middle", "#fbbf24");
  html += txt(42, 198, "{start_lbl}", "start", "#a8c7fa");
  html += txt(622, 198, "{end_lbl}", "end", "#a8c7fa");

  svg.innerHTML = html;
  if (f < 1) requestAnimationFrame(draw);
}}
requestAnimationFrame(draw);
</script>
</body>
</html>"""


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
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#112240",
        plot_bgcolor="#0f1e36",
        font=dict(color="#e6f1ff", size=10),
        height=175,
        barmode="stack",
        margin=dict(l=8, r=8, t=26, b=8),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"),
    )
    fig.update_xaxes(gridcolor="#1e3a5f")
    fig.update_yaxes(range=[0, top * 1.15], title="Hours", gridcolor="#1e3a5f")
    return fig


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


def info_box(message, border_color="#38bdf8", target_col=None):
    html = (
        f'<div style="background:#152b4f;border:1px solid #2a558c;border-left:5px solid {border_color};'
        f'border-radius:8px;padding:12px 16px;margin-bottom:10px;color:#e6f1ff;font-size:0.92rem;">'
        f'{message}'
        f'</div>'
    )
    if target_col is not None:
        target_col.markdown(html, unsafe_allow_html=True)
    else:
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
    [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
    [data-testid="stDateInput"] div[data-baseweb="input"],
    [data-testid="stNumberInput"] div[data-baseweb="input"] {
        background-color: #152b4f !important;
        border-color: #2a558c !important;
        color: #ffffff !important;
    }
   [data-testid="stSelectbox"] div[data-baseweb="select"],
    [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
    [data-testid="stSelectbox"] div[data-baseweb="select"] > div > div {
        background-color: #152b4f !important;
        border-color: #2a558c !important;
        color: #ffffff !important;
    }
    [data-testid="stSelectbox"] input,
    [data-testid="stSelectbox"] span,
    [data-testid="stSelectbox"] div[value] {
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }
    [data-baseweb="popover"],
    [data-baseweb="popover"] > div,
    ul[role="listbox"],
    ul[role="listbox"] li {
        background-color: #152b4f !important;
        color: #ffffff !important;
    }
    ul[role="listbox"] li:hover,
    ul[role="listbox"] li[aria-selected="true"] {
        background-color: #2563eb !important;
        color: #ffffff !important;
    }
        background-color: #1e3a5f !important;
    }
    div[data-testid="stAlert"],
    div[data-testid="stAlertContainer"] {
        background-color: #152b4f !important;
        border: 1px solid #2a558c !important;
    }
    div[data-testid="stAlert"] p,
    div[data-testid="stAlert"] span,
    div[data-testid="stAlert"] div {
        color: #ffffff !important;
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
    info_box(
        "Fill in all fields on the left and press Enter to run the simulation.",
        border_color="#38bdf8",
        target_col=right,
    )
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
        info_box(advice, border_color="#fbbf24")
    if remaining < 0:
        info_box(f"Maintenance is {-remaining} days overdue.", border_color="#f87171")
    if failures > 0 and shorten_interval and predictive < MIN_CYCLE:
        info_box(
            f"Target reliability cannot be met with the {MIN_CYCLE}-day minimum interval.",
            border_color="#fbbf24",
        )

    sim = simulate(events, daily, eta, beta, today) if eta else None
    st.markdown("#### Reliability simulation")
    if sim is not None:
        components.html(animated_line_html(sim, target, today), height=220)
    else:
        info_box(
            "Reliability cannot be estimated without failure records. The plan follows the OEM calendar.",
            border_color="#38bdf8",
        )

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
