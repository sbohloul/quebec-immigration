"""
Generate a standalone HTML dashboard from the PSTQ database.
Used by GitHub Actions to create the static site.
"""
import json
import pandas as pd
import plotly.graph_objects as go
from pathlib import Path
import db

STREAM_NAMES = {
    1: "Stream 1 — Highly Qualified",
    2: "Stream 2 — Intermediate & Manual",
    3: "Stream 3 — Regulated Professions",
    4: "Stream 4 — Exceptional Talent",
}

WATCHLIST = {
    "Carpenters": {
        "nocs": ["72310"],
        "description": "Carpenters and joiners · NOC 72310 · TEER 2 · Stream 1",
    },
    "Construction Helpers": {
        "nocs": ["75110"],
        "description": "Construction trades helpers and labourers · NOC 75110 · TEER 5 · Stream 2",
    },
    "Daycare Workers": {
        "nocs": ["42202", "44100"],
        "description": (
            "Early childhood educators (NOC 42202, TEER 2, Stream 1) · "
            "Home child care providers (NOC 44100, TEER 4, Stream 2)"
        ),
    },
}

YEAR = 2026


def build_watchlist_html() -> str:
    """Build watchlist summary cards."""
    all_draws = db.get_draws()
    all_draws_year = [
        d for d in all_draws
        if pd.to_datetime(d["draw_date"]).year == YEAR
    ]

    html = '<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin: 20px 0;">\n'

    for occ_name, occ_info in WATCHLIST.items():
        noc_codes = set(occ_info["nocs"])
        matches = [
            d for d in all_draws_year
            if any(n["code"] in noc_codes for n in d["noc_codes"])
        ]

        if matches:
            latest = max(matches, key=lambda d: d["draw_date"])
            score = latest["min_score"]
            invites = latest["num_invitations"]
            stream_short = f"S{latest['stream_id']}" if latest["stream_id"] else "?"
            status_html = f"""
            <div style="border: 2px solid #10b981; padding: 15px; border-radius: 8px; background-color: #f0fdf4;">
                <h3 style="margin: 0 0 8px 0; color: #059669;">{occ_name}</h3>
                <p style="margin: 0 0 10px 0; font-size: 13px; color: #666;">{occ_info['description']}</p>
                <div style="background: white; padding: 10px; border-radius: 5px; font-size: 13px;">
                    <strong>Last seen:</strong> {latest['draw_date']}<br/>
                    <strong>Stream:</strong> {stream_short} · <strong>Score:</strong> {score or '—'} · <strong>Invites:</strong> {invites or '—'}<br/>
                    <strong>Draws:</strong> {len(matches)} this year
                </div>
            </div>
            """
        else:
            status_html = f"""
            <div style="border: 2px solid #f97316; padding: 15px; border-radius: 8px; background-color: #fff7ed;">
                <h3 style="margin: 0 0 8px 0; color: #c2410c;">{occ_name}</h3>
                <p style="margin: 0 0 10px 0; font-size: 13px; color: #666;">{occ_info['description']}</p>
                <div style="background: white; padding: 10px; border-radius: 5px; color: #d97706;">
                    Not found in any draw this year
                </div>
            </div>
            """

        html += status_html + "\n"

    html += "</div>\n"
    return html


def build_charts_html() -> str:
    """Build score trend and data table."""
    all_draws = db.get_draws()
    df = pd.DataFrame(all_draws)
    df["draw_date"] = pd.to_datetime(df["draw_date"])
    df["stream_label"] = df["stream_id"].map(STREAM_NAMES).fillna("Unknown")
    df = df[df["draw_date"].dt.year == YEAR]

    if df.empty:
        return "<p style='color: #666; font-size: 14px;'>No data available for this year.</p>"

    html = ""

    # KPI cards
    latest_row = df.sort_values("draw_date").iloc[-1]
    html += '<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 15px; margin: 20px 0;">\n'

    kpis = [
        ("Latest Draw Date", latest_row["draw_date"].strftime("%b %d, %Y")),
        ("Min Score", f"{latest_row['min_score']:,}" if latest_row["min_score"] else "N/A"),
        ("Invitations", f"{latest_row['num_invitations']:,}" if latest_row["num_invitations"] else "N/A"),
        ("Total Rounds", str(len(df))),
    ]

    for label, value in kpis:
        html += f"""
        <div style="background: white; border: 1px solid #e5e7eb; padding: 15px; border-radius: 8px; box-shadow: 0 1px 2px rgba(0,0,0,0.05);">
            <div style="font-size: 12px; color: #6b7280; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 8px;">{label}</div>
            <div style="font-size: 28px; font-weight: bold; color: #1f2937;">{value}</div>
        </div>
        """
    html += "</div>\n"

    # Score trend chart
    chart_df = df[df["exercise_num"] == 1].dropna(subset=["min_score"]).sort_values("draw_date")

    if not chart_df.empty:
        fig = go.Figure()

        for stream_id in sorted(chart_df["stream_id"].unique()):
            stream_data = chart_df[chart_df["stream_id"] == stream_id]
            fig.add_trace(go.Scatter(
                x=stream_data["draw_date"],
                y=stream_data["min_score"],
                mode="lines+markers",
                name=STREAM_NAMES.get(stream_id, f"Stream {stream_id}"),
                line=dict(width=2),
                marker=dict(size=8),
            ))

        fig.update_layout(
            title=f"Minimum Score Trend — {YEAR}",
            xaxis_title="Draw Date",
            yaxis_title="Minimum Score",
            hovermode="x unified",
            height=400,
            template="plotly_white",
            showlegend=True,
            legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01),
        )

        html += fig.to_html(include_plotlyjs="cdn", div_id="chart_score_trend")
        html += "\n"

    # Data table
    display_cols = ["draw_date", "stream_label", "exercise_num", "num_invitations", "min_score"]
    table_df = df[display_cols].copy()
    table_df.columns = ["Date", "Stream", "Exercise", "Invitations", "Min Score"]
    table_df["Date"] = table_df["Date"].dt.strftime("%Y-%m-%d")
    table_df = table_df.sort_values("Date", ascending=False)

    html += '<h3 style="margin-top: 30px;">Draw Records</h3>\n'
    html += table_df.to_html(index=False, classes="data-table", border=0)
    html += "\n"

    return html


def generate_index_html() -> str:
    """Generate the complete HTML page."""
    db.init_db()
    last_scrape = db.get_last_scrape()

    if last_scrape:
        updated_at = last_scrape["ran_at"][:16].replace("T", " ")
    else:
        updated_at = "Never"

    watchlist_html = build_watchlist_html()
    charts_html = build_charts_html()

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Quebec PSTQ — Invitation Draw Results</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            color: #1f2937;
            background: linear-gradient(135deg, #f5f7fa 0%, #f9fafb 100%);
            padding: 20px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 12px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.07);
            padding: 40px;
        }}
        header {{
            border-bottom: 2px solid #f3f4f6;
            margin-bottom: 30px;
            padding-bottom: 20px;
        }}
        h1 {{
            font-size: 32px;
            margin-bottom: 10px;
            color: #1f2937;
        }}
        .subtitle {{
            font-size: 14px;
            color: #6b7280;
        }}
        .last-updated {{
            background: #eff6ff;
            border-left: 4px solid #3b82f6;
            padding: 12px 16px;
            border-radius: 4px;
            font-size: 13px;
            color: #1e40af;
            margin-top: 10px;
        }}
        h2 {{
            font-size: 24px;
            margin: 30px 0 20px 0;
            color: #1f2937;
        }}
        h3 {{
            font-size: 18px;
            margin: 20px 0 15px 0;
            color: #374151;
        }}
        .data-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }}
        .data-table th {{
            background: #f3f4f6;
            padding: 12px;
            text-align: left;
            font-weight: 600;
            color: #374151;
            border-bottom: 2px solid #e5e7eb;
            font-size: 13px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .data-table td {{
            padding: 12px;
            border-bottom: 1px solid #f3f4f6;
            font-size: 14px;
        }}
        .data-table tr:hover {{
            background: #f9fafb;
        }}
        footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #f3f4f6;
            font-size: 12px;
            color: #6b7280;
            text-align: center;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🍁 Quebec PSTQ — Invitation Draw Results</h1>
            <p class="subtitle">Programme de sélection des travailleurs qualifiés (Skilled Worker Selection Program)</p>
            <div class="last-updated">Last updated: {updated_at} UTC</div>
        </header>

        <h2>Tracked Occupations</h2>
        {watchlist_html}

        <h2>Draw Analysis</h2>
        {charts_html}

        <footer>
            <p>Data automatically updated daily via GitHub Actions. Source: <a href="https://www.quebec.ca/en/immigration/" style="color: #3b82f6;">quebec.ca immigration</a></p>
        </footer>
    </div>
</body>
</html>
"""
    return html


if __name__ == "__main__":
    index_html = generate_index_html()
    output_path = Path(__file__).parent / "index.html"
    output_path.write_text(index_html)
    print(f"✓ Generated {output_path}")
