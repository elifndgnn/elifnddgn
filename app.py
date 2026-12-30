import json
import math
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

# (OEM Check B interval in days, Check B man-hours)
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
    "Planned": "#4ade80",
}

TIER_COLORS = {
    "Check A": "#a78bfa",
    "Check B": "#38bdf8",
    "Check C": "#fbbf24",
    "Check D": "#f472b6",
}

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

MIN_CYCLE = 7
HORIZON_PAST = 730    # 2 years past
HORIZON_FUTURE = 730  # 2 years future


def reliability(hours, eta, beta):
    return math.exp(-((hours / eta) ** beta))


def get_last_and_next(ref_date, cycle_days, today):
    """
    ref_date'den baslayarak cycle_days adimlariyla:
    - today'den onceki veya esit EN SON tarih = last_dt (Completed)
    - today'den sonraki ILK tarih = next_dt (Planned)
    """
    dt = ref_date
    while dt + timedelta(days=cycle_days) <= today:
        dt += timedelta(days=cycle_days)
    last_dt = dt
    next_dt = dt + timedelta(days=cycle_days)
    return last_dt, next_dt


def build_tier_events(tier_name, ref_date, past_cycle, future_cycle, today, hours, past_rule, future_rule):
    events = []
    start_limit = today - timedelta(days=HORIZON_PAST)
    end_limit = today + timedelta(days=HORIZON_FUTURE)

    last_done, next_due = get_last_and_next(ref_date, future_cycle, today)

    # Past events (<= today -> ALWAYS Completed)
    d = last_done
    while d >= start_limit:
        rule_used = past_rule if d <= ref_date else future_rule
        events.insert(0, (d, tier_name, "Completed", hours, rule_used))
        d -= timedelta(days=past_cycle if d <= ref_date else future_cycle)

    # Future events (> today -> ALWAYS Planned)
    due = next_due
    while due <= end_limit:
        events.append((due, tier_name, "Planned", hours, future_rule))
        due += timedelta(days=future_cycle)

    return events, last_done, next_due


def build_all_events(last_b, oem_b, future_b, today, man_hours):
    rule_b_future = "R=0.90 target" if future_b < oem_b else "OEM calendar"
    all_rows = []
    summary = {}

    hrs_a = 1.0
    hrs_b = float(man_hours)
    hrs_c = round(man_hours * 1.5, 1)
    hrs_d = round(man_hours * 5.0, 1)

    rows_a, last_a, next_a = build_tier_events(
        "Check A", last_b, 30, 30, today, hrs_a, "30-day routine", "30-day routine"
    )
    all_rows.extend(rows_a)
    summary["Check A"] = (last_a, next_a, 30, hrs_a, "Monthly QA / Phantom")

    rows_b, last_b_done, next_b = build_tier_events(
        "Check B", last_b, oem_b, future_b, today, hrs_b, "OEM calendar", rule_b_future
    )
    all_rows.extend(rows_b)
    summary["Check B"] = (last_b_done, next_b, future_b, hrs_b, f"PM ({rule_b_future})")

    rows_c, last_c, next_c = build_tier_events(
        "Check C", last_b, 365, 365, today, hrs_c, "Annual (12M)", "Annual (12M)"
    )
    all_rows.extend(rows_c)
    summary["Check C"] = (last_c, next_c, 365, hrs_c, "Annual Calibration")

    last_d, next_d = get_last_and_next(last_b, 2190, today)
    all_rows.append((last_d, "Check D", "Completed", hrs_d, "Major overhaul (6Y)"))
    if next_d <= today + timedelta(days=HORIZON_FUTURE):
        all_rows.append((next_d, "Check D", "Planned", hrs_d, "Major overhaul (6Y)"))
    summary["Check D"] = (last_d, next_d, 2190, hrs_d, "Major Overhaul (6Y)")

    df = pd.DataFrame(all_rows, columns=["Date", "Tier", "Status", "Hours", "Rule"])
    df["Date_dt"] = pd.to_datetime(df["Date"])
    df["Year"] = df["Date_dt"].dt.year
    df["Month"] = df["Date_dt"].dt.month
    df = df.sort_values(["Date", "Tier"]).reset_index(drop=True)
    return df, summary


def tier_summary_card(tier, desc, last_dt, next_dt, cycle_days, workload_hrs, today):
    diff = (next_dt - today).days
    if diff <= 15:
        badge_txt = f"CRITICAL ({diff}d left)"
        badge_color = "#fbbf24"
    else:
        badge_txt = f"PLANNED ({diff}d left)"
        badge_color = "#4ade80"

    border_col = TIER_COLORS.get(tier, "#38bdf8")
    html = (
        f'<div style="background:#152b4f;border:1px solid #2a558c;border-top:4px solid {border_col};'
        f'border-radius:8px;padding:10px 12px;margin-bottom:8px;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;">'
        f'<span style="color:{border_col};font-size:0.95rem;font-weight:700;">{tier}</span>'
        f'<span style="color:#a8c7fa;font-size:0.72rem;">Every {cycle_days}d</span>'
        f'</div>'
        f'<div style="color:#94a3b8;font-size:0.72rem;margin-bottom:6px;">{desc}</div>'
        f'<div style="color:#e6f1ff;font-size:0.79rem;"><b>Last:</b> {last_dt.strftime("%d.%m.%Y")}</div>'
        f'<div style="color:#ffffff;font-size:0.83rem;margin-top:2px;"><b>Next:</b> {next_dt.strftime("%d.%m.%Y")}</div>'
        f'<div style="color:#fbbf24;font-size:0.79rem;margin-top:3px;"><b>Workload:</b> {workload_hrs:.1f} hrs</div>'
        f'<div style="display:inline-block;margin-top:6px;padding:2px 7px;border-radius:5px;'
        f'background:#0f1e36;color:{badge_color};font-size:0.72rem;font-weight:700;">{badge_txt}</div>'
        f'</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def animated_timeline_html(df, today, device_name):
    tier_y = {"Check A": 175, "Check B": 135, "Check C": 95, "Check D": 55}
    min_d = df["Date"].min()
    max_d = max(df["Date"].max(), today + timedelta(days=HORIZON_FUTURE))
    total_days = max(1, (max_d - min_d).days)

    pts = []
    for _, row in df.iterrows():
        d = row["Date"]
        pts.append({
            "t": (d - min_d).days / total_days,
            "d": d.strftime("%d.%m.%Y"),
            "tier": row["Tier"],
            "y": tier_y[row["Tier"]],
            "status": row["Status"],
            "hours": row["Hours"],
            "rule": row["Rule"],
            "color": COLORS[row["Status"]],
        })

    today_t = (today - min_d).days / total_days
    data_json = json.dumps(pts)
    start_lbl = min_d.strftime("%d.%m.%Y")
    end_lbl = max_d.strftime("%d.%m.%Y")

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {{ margin:0; padding:0; background:#112240; font-family:system-ui,sans-serif; color:#e6f1ff; overflow:hidden; }}
  .bar {{ display:flex; justify-content:space-between; align-items:center; padding:8px 12px 0; font-size:12px; }}
  button {{ background:#1e3a5f; color:#e6f1ff; border:1px solid #38bdf8; border-radius:6px; padding:3px 10px; cursor:pointer; font-size:11px; }}
  button:hover {{ background:#2a558c; }}
  svg {{ width:100%; height:225px; display:block; }}
</style>
</head>
<body>
<div class="bar">
  <span><b>Animated Maintenance Timeline</b> — {device_name}</span>
  <button id="replay">↻ Replay</button>
</div>
<svg id="tl" viewBox="0 0 680 225"></svg>
<script>
const pts = {data_json};
const todayT = {today_t};
const svg = document.getElementById("tl");
const X = t => 68 + t * 586;

let animId = null;
function play() {{
  if (animId) cancelAnimationFrame(animId);
  const start = performance.now();
  function draw(now) {{
    const f = Math.min(1, (now - start) / 3200);
    let html = "";

    const labels = [["Check D", 55], ["Check C", 95], ["Check B", 135], ["Check A", 175]];
    labels.forEach(([name, y]) => {{
      html += `<line x1="68" y1="${{y}}" x2="654" y2="${{y}}" stroke="#1e3a5f" stroke-width="1"/>`;
      html += `<text x="58" y="${{y + 4}}" text-anchor="end" fill="#a8c7fa" font-size="11" font-weight="600">${{name}}</text>`;
    }});

    if (todayT >= 0 && todayT <= 1) {{
      const tx = X(todayT);
      html += `<line x1="${{tx}}" y1="30" x2="${{tx}}" y2="195" stroke="#f87171" stroke-dasharray="4" stroke-width="1.6"/>`;
      html += `<text x="${{tx}}" y="22" text-anchor="middle" fill="#f87171" font-size="10" font-weight="700">TODAY</text>`;
    }}

    const cx = X(f);
    html += `<line x1="${{cx}}" y1="30" x2="${{cx}}" y2="195" stroke="#fbbf24" stroke-width="1.5" opacity="0.7"/>`;

    pts.forEach(p => {{
      if (p.t <= f) {{
        const px = X(p.t);
        if (p.status === "Completed") {{
          html += `<rect x="${{px - 4.5}}" y="${{p.y - 4.5}}" width="9" height="9" fill="${{p.color}}" stroke="#0f1e36" stroke-width="1"><title>${{p.tier}} | ${{p.d}} | ${{p.status}} | ${{p.hours}}h | ${{p.rule}}</title></rect>`;
        }} else {{
          html += `<circle cx="${{px}}" cy="${{p.y}}" r="5" fill="${{p.color}}" stroke="#0f1e36" stroke-width="1"><title>${{p.tier}} | ${{p.d}} | ${{p.status}} | ${{p.hours}}h | ${{p.rule}}</title></circle>`;
        }}
      }}
    }});

    html += `<text x="68" y="212" text-anchor="start" fill="#a8c7fa" font-size="10">{start_lbl}</text>`;
    html += `<text x="654" y="212" text-anchor="end" fill="#a8c7fa" font-size="10">{end_lbl}</text>`;

    svg.innerHTML = html;
    if (f < 1) animId = requestAnimationFrame(draw);
  }}
  animId = requestAnimationFrame(draw);
}}

document.getElementById("replay").onclick = play;
play();
</script>
</body>
</html>"""


def monthly_bar_figure(df_year, selected_year, device_name):
    fig = go.Figure()
    months = list(range(1, 13))

    for status, color in COLORS.items():
        sums = df_year[df_year["Status"] == status].groupby("Month")["Hours"].sum()
        y_vals = [float(sums.get(m, 0.0)) for m in months]
        fig.add_bar(
            x=MONTH_NAMES,
            y=y_vals,
            name=status,
            marker_color=color,
            text=[f"{v:.1f}" if v > 0 else "" for v in y_vals],
            textposition="inside",
            hovertemplate=f"<b>%{{x}} {selected_year}</b><br>Status: {status}<br>Hours: %{{y:.1f}} hrs<extra></extra>",
        )

    monthly_totals = df_year.groupby("Month")["Hours"].sum()
    top = float(monthly_totals.max()) if not monthly_totals.empty else 1.0

    fig.update_layout(
        title=dict(text=f"Monthly Technician Workload ({selected_year}) — {device_name}", font=dict(size=13, color="#e6f1ff")),
        template="plotly_dark",
        paper_bgcolor="#112240",
        plot_bgcolor="#0f1e36",
        font=dict(color="#e6f1ff", size=10.5),
        height=230,
        barmode="stack",
        margin=dict(l=12, r=12, t=42, b=16),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"),
    )
    fig.update_xaxes(gridcolor="#1e3a5f", categoryorder="array", categoryarray=MONTH_NAMES)
    fig.update_yaxes(range=[0, max(top * 1.2, 2)], title="Man-Hours", gridcolor="#1e3a5f")
    return fig


def simulate(events_b, daily_hours, eta, beta, today):
    resets = set(events_b["Date"])
    day, end = events_b["Date"].iloc[0], today + timedelta(days=HORIZON_FUTURE)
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
  svg {{ width:100%; height:200px; display:block; }}
</style>
</head>
<body>
<svg id="chart" viewBox="0 0 640 200"></svg>
<script>
const pts = {data_json};
const target = {target};
const todayStr = "{today_str}";
const todayIdx = pts.findIndex(p => p.d >= todayStr);
const svg = document.getElementById("chart");

const X = i => 42 + (i / Math.max(1, pts.length - 1)) * 580;
const Y = v => 172 - (v / 110) * 148;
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
    html += `<line x1="${{X(todayIdx)}}" y1="18" x2="${{X(todayIdx)}}" y2="172" stroke="#f87171" stroke-dasharray="4" stroke-width="1.4"/>`;
    html += txt(X(todayIdx), 12, "TODAY", "middle", "#f87171");
  }}
  if (pastPts) html += `<polyline fill="none" stroke="#38bdf8" stroke-width="2" points="${{pastPts}}"/>`;
  if (futPts) html += `<polyline fill="none" stroke="#4ade80" stroke-width="2" stroke-dasharray="5,3" points="${{futPts}}"/>`;
  html += `<circle cx="${{lx}}" cy="${{ly}}" r="4" fill="#fbbf24"/>`;
  html += txt(Math.min(lx, 595), ly - 8, last.v.toFixed(1) + "%", "middle", "#fbbf24");
  html += txt(42, 190, "{start_lbl}", "start", "#a8c7fa");
  html += txt(622, 190, "{end_lbl}", "end", "#a8c7fa");

  svg.innerHTML = html;
  if (f < 1) requestAnimationFrame(draw);
}}
requestAnimationFrame(draw);
</script>
</body>
</html>"""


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
left, right = st.columns([1.0, 1.45], gap="large")

with left:
    st.subheader("Device and operational inputs")
    device = st.selectbox("Device", list(DEVICES), index=None, placeholder="Select a device")
    last = st.date_input("Last maintenance date (reference)", value=None, max_value=today, format="DD.MM.YYYY")
    c_in1, c_in2 = st.columns(2)
    with c_in1:
        daily = st.number_input("Daily operating hours", 0.1, 24.0, value=None, step=0.5, placeholder="Enter hours")
        failures = st.number_input("Failures to date", 0, value=None, step=1, placeholder="Enter count")
    with c_in2:
        total = st.number_input("Total operating hours", 1.0, value=None, step=100.0, placeholder="Enter hours")
        beta = st.number_input("Weibull β", 0.5, 5.0, 1.0, 0.1)
    target = st.slider("Target reliability (%)", 50, 99, 90)
    shorten_interval = st.checkbox("Shorten Check B future interval to meet target reliability (R=0.90)")

if None in (device, last, daily, total, failures):
    info_box(
        "Fill in all fields on the left and press Enter to view Check A / B / C / D dates, animated timeline, CR simulation, and monthly technician workload.",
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
            future_cycle, rule = max(MIN_CYCLE, predictive), f"R={target}% target"
        else:
            advice = (
                f"Recommendation: reaching {target}% reliability needs Check B every "
                f"{predictive} days or less. Check the box on the left to apply this to the future timeline."
            )

events_all, summary = build_all_events(last, oem_interval, future_cycle, today, man_hours)
events_b = events_all[events_all["Tier"] == "Check B"].copy().reset_index(drop=True)

with left:
    a, b = st.columns(2)
    with a:
        metric_card("MTBF (hours)", f"{mtbf:,.0f}" if mtbf else "Insufficient data")
        metric_card("Failure Rate (FRn)", f"{fr_n:.6f} /hr" if fr_n is not None else "0.000000 /hr")
        metric_card("Check B Interval", f"{future_cycle} days", rule, "#a8c7fa")
    with b:
        metric_card(
            "30-Day Reliability (CR)",
            f"{100 * reliability(30 * daily, eta, beta):.1f}%" if eta else "Insufficient data",
        )
        metric_card("Check B Workload", f"{man_hours} Man-Hours")
        metric_card("OEM Reference Cycle", f"{oem_interval} days", "Fixed schedule", "#a8c7fa")

with right:
    if advice:
        info_box(advice, border_color="#fbbf24")

    # 1. CHECK A / B / C / D SUMMARY CARDS (Last, Next, and Workload)
    st.markdown("#### Last & Next Maintenance Summary (Check A / B / C / D)")
    t1, t2, t3, t4 = st.columns(4)
    for col, tier in zip((t1, t2, t3, t4), ("Check A", "Check B", "Check C", "Check D")):
        l_dt, n_dt, cyc, w_hrs, desc = summary[tier]
        with col:
            tier_summary_card(tier, desc, l_dt, n_dt, cyc, w_hrs, today)

    # 2. ANIMATED DEVICE TIMELINE
    components.html(animated_timeline_html(events_all, today, device), height=265)

    # 3. CR SIMULATION (Animated - Check B)
    sim = simulate(events_b, daily, eta, beta, today) if eta else None
    st.markdown("#### Component Reliability (CR) simulation — Check B")
    if sim is not None:
        components.html(animated_line_html(sim, target, today), height=205)
    else:
        info_box(
            "Reliability cannot be estimated without failure records. The plan follows the OEM calendar.",
            border_color="#38bdf8",
        )

    # 4. YEARLY FILTERABLE MONTHLY WORKLOAD (12 Months: Jan - Dec)
    st.markdown("#### Monthly Technician Workload (Filter by Year)")
    available_years = sorted(events_all["Year"].unique())
    default_idx = available_years.index(today.year) if today.year in available_years else 0
    selected_year = st.selectbox("Select Year", available_years, index=default_idx, key="workload_year")

    df_year = events_all[events_all["Year"] == selected_year].copy()
    total_yr_hours = df_year["Hours"].sum()
    st.caption(f"Total required technician workload in **{selected_year}** for **{device}**: **{total_yr_hours:.1f} Man-Hours**")

    st.plotly_chart(monthly_bar_figure(df_year, selected_year, device), use_container_width=True, key="monthly_bar_chart")

    # 5. FILTERABLE SCHEDULE TABLE
    st.markdown("#### Detailed Maintenance Schedule (A / B / C / D)")
    selected_tiers = st.multiselect(
        "Filter tiers",
        ["Check A", "Check B", "Check C", "Check D"],
        default=["Check A", "Check B", "Check C", "Check D"],
    )
    table = events_all[events_all["Tier"].isin(selected_tiers)][["Date", "Tier", "Status", "Hours", "Rule"]].copy()
    table["Date"] = pd.to_datetime(table["Date"]).dt.strftime("%d.%m.%Y")
    st.dataframe(table, hide_index=True, use_container_width=True, height=200)
    st.download_button(
        "Download full A/B/C/D schedule as CSV",
        events_all.assign(Date=pd.to_datetime(events_all["Date"]).dt.strftime("%d.%m.%Y")).to_csv(index=False).encode("utf-8-sig"),
        "maintenance_schedule_ABCD.csv",
        "text/csv",
    )
