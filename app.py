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

COLORS = {
    "Completed": "#38bdf8",
    "Overdue": "#f87171",
    "Planned": "#4ade80",
}

MIN_CYCLE = 7
HORIZON = 730  # 2 years past & 2 years future


def reliability(hours, eta, beta):
    return math.exp(-((hours / eta) ** beta))


def build_events(last, oem_cycle, future_cycle, today, man_hours):
    events = []
    start_limit = today - timedelta(days=HORIZON)
    end_limit = today + timedelta(days=HORIZON)

    # 1. CHECK B — Past 2 years (Always completed on time per OEM calendar)
    events.append((last, "Check B (PM)", "Completed", man_hours, "OEM calendar"))
    d = last - timedelta(days=oem_cycle)
    while d >= start_limit:
        events.insert(0, (d, "Check B (PM)", "Completed", man_hours, "OEM calendar"))
        d -= timedelta(days=oem_cycle)

    # 2. CHECK B — Future 2 years (Overdue if < today, Planned if >= today; R=0.90 if selected)
    rule_label = "R=0.90 target" if future_cycle < oem_cycle else "OEM calendar"
    due = last + timedelta(days=future_cycle)
    while due <= end_limit:
        status = "Overdue" if due < today else "Planned"
        events.append((due, "Check B (PM)", status, man_hours, rule_label))
        due += timedelta(days=future_cycle)

    # 3. CHECK A — Monthly (30-day Routine / QA & Phantom Test)
    a_past = last - timedelta(days=30)
    while a_past >= start_limit:
        events.append((a_past, "Check A (Monthly QA)", "Completed", 1.0, "30-day routine"))
        a_past -= timedelta(days=30)
    a_due = last + timedelta(days=30)
    while a_due <= end_limit:
        status = "Overdue" if a_due < today else "Planned"
        events.append((a_due, "Check A (Monthly QA)", status, 1.0, "30-day routine"))
        a_due += timedelta(days=30)

    # 4. CHECK C — Annual (365-day Full System Calibration)
    c_past = last - timedelta(days=365)
    while c_past >= start_limit:
        events.append((c_past, "Check C (12M Full)", "Completed", man_hours * 1.5, "Annual calibration"))
        c_past -= timedelta(days=365)
    c_due = last + timedelta(days=365)
    while c_due <= end_limit:
        status = "Overdue" if c_due < today else "Planned"
        events.append((c_due, "Check C (12M Full)", status, man_hours * 1.5, "Annual calibration"))
        c_due += timedelta(days=365)

    df = pd.DataFrame(events, columns=["Date", "Tier", "Status", "Hours", "Rule"])
    df = df.sort_values("Date").reset_index(drop=True)
    return df


def simulate(events_b, daily_hours, eta, beta, today):
    resets = set(events_b.loc[events_b["Status"] != "Overdue", "Date"])
    day, end = events_b["Date"].iloc[0], today + timedelta(days=HORIZON)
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
            x=quarters,
            name=status,
            marker_color=color,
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
    shorten_interval = st.checkbox("Shorten future interval to meet the reliability target (R=0.90)")

if None in (device, last, daily, total, failures):
    info_box(
        "Fill in all fields on the left and press Enter to run the simulation.",
        border_color="#38bdf8",
        target_col=right,
    )
    st.stop()

oem_interval, man_hours = DEVICES[device]
future_cycle, rule, eta, mtbf, fr_n, advice = oem_interval, "OEM calendar", None, None, None, None
predictive = None

if failures > 0:
    fr_n = failures / total
    mtbf = total / failures
    eta = mtbf / math.gamma(1 + 1 / beta)
    limit_hours = eta * (-math.log(target / 100)) ** (1 / beta)
    predictive = math.floor(limit_hours / daily)
    if predictive < oem_interval:
        if shorten_interval:
            future_cycle, rule = max(MIN_CYCLE, predictive), "R=0.90 target"
        else:
            advice = (
                f"Recommendation: reaching {target}% reliability needs Check B maintenance every "
                f"{predictive} days or less. Past 2 years are shown as completed per OEM calendar ({oem_interval} days); "
                f"check the box on the left to apply R={target}% to the future 2-year schedule."
            )

events_all = build_events(last, oem_interval, future_cycle, today, man_hours)
events_all["Quarter"] = pd.PeriodIndex(pd.to_datetime(events_all["Date"]), freq="Q").astype(str)
events_b = events_all[events_all["Tier"] == "Check B (PM)"].copy().reset_index(drop=True)

next_date = last + timedelta(days=future_cycle)
remaining = (next_date - today).days

with left:
    a, b = st.columns(2)
    with a:
        metric_card("MTBF (hours)", f"{mtbf:,.0f}" if mtbf else "Insufficient data")
        metric_card("Failure Rate (FRn)", f"{fr_n:.6f} /hr" if fr_n is not None else "0.000000 /hr")
        metric_card("Active Check B Interval", f"{future_cycle} days", rule, "#a8c7fa")
    with b:
        metric_card(
            "Component Reliability (30-Day CR)",
            f"{100 * reliability(30 * daily, eta, beta):.1f}%" if eta else "Insufficient data",
        )
        metric_card("Check B Workload", f"{man_hours} Man-Hours")
        rem_color = "#f87171" if remaining < 0 else "#4ade80"
        metric_card("Next Check B Maintenance", next_date.strftime("%d.%m.%Y"), f"{remaining} days", rem_color)

with right:
    if advice:
        info_box(advice, border_color="#fbbf24")
    if remaining < 0:
        info_box(f"Check B maintenance is {-remaining} days overdue.", border_color="#f87171")
    if failures > 0 and shorten_interval and predictive < MIN_CYCLE:
        info_box(
            f"Target reliability cannot be met with the {MIN_CYCLE}-day minimum interval.",
            border_color="#fbbf24",
        )

    sim = simulate(events_b, daily, eta, beta, today) if eta else None
    st.markdown("#### Component Reliability (CR) simulation — Past 2 Years (OEM) & Future 2 Years")
    if sim is not None:
        components.html(animated_line_html(sim, target, today), height=220)
    else:
        info_box(
            "Reliability cannot be estimated without failure records. The plan follows the OEM calendar.",
            border_color="#38bdf8",
        )

    st.markdown("#### Quarterly technician workload (Check B)")
    st.plotly_chart(bar_figure(events_b), use_container_width=True, key="bar_chart")

    st.markdown("#### 4-Year Maintenance Schedule (Check A / B / C)")
    tier_filter = st.multiselect(
        "Filter maintenance tiers",
        ["Check A (Monthly QA)", "Check B (PM)", "Check C (12M Full)"],
        default=["Check B (PM)", "Check C (12M Full)"],
    )
    filtered = events_all[events_all["Tier"].isin(tier_filter)].copy()
    table = filtered[["Date", "Tier", "Status", "Hours", "Rule"]].copy()
    table["Date"] = pd.to_datetime(table["Date"]).dt.strftime("%d.%m.%Y")
    st.dataframe(table, hide_index=True, use_container_width=True, height=220)
    st.download_button(
        "Download full A/B/C schedule as CSV",
        events_all.assign(Date=pd.to_datetime(events_all["Date"]).dt.strftime("%d.%m.%Y")).to_csv(index=False).encode("utf-8-sig"),
        "maintenance_schedule_4yr_ABC.csv",
        "text/csv",
    )
