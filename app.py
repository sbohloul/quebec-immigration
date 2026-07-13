"""
Quebec PSTQ Draw Results Dashboard
Run with: streamlit run app.py
"""
import pandas as pd
import plotly.express as px
import streamlit as st

import db
import scraper

STREAM_NAMES = {
    1: "Stream 1 — Highly Qualified",
    2: "Stream 2 — Intermediate & Manual",
    3: "Stream 3 — Regulated Professions",
    4: "Stream 4 — Exceptional Talent",
}

# Occupations to always track — add more NOC codes per entry if needed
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

YEARS = [2026, 2025]

st.set_page_config(
    page_title="Quebec PSTQ Draws",
    page_icon="🍁",
    layout="wide",
)

db.init_db()


# ── Sidebar ────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("🍁 Quebec PSTQ")
    st.caption("Skilled Worker Selection Program")

    st.divider()

    year = st.selectbox("Year", YEARS, index=0)

    selected_streams = st.multiselect(
        "Streams",
        options=list(STREAM_NAMES.keys()),
        default=list(STREAM_NAMES.keys()),
        format_func=lambda x: STREAM_NAMES[x],
    )

    st.divider()
    st.caption("**Quick occupation filter**")

    preset = st.selectbox(
        "Jump to occupation",
        options=["— show all —"] + list(WATCHLIST.keys()),
        label_visibility="collapsed",
    )

    if preset != "— show all —":
        noc_filter = WATCHLIST[preset]["nocs"][0]
        st.caption(f"Filtering: {WATCHLIST[preset]['description']}")
    else:
        noc_filter = st.text_input(
            "or search by NOC code / keyword",
            placeholder="e.g. 72310 or welder",
        ).strip()

    st.divider()

    last = db.get_last_scrape()
    if last:
        st.caption(f"Last updated: {last['ran_at'][:16].replace('T', ' ')} UTC")
        st.caption(f"Total draws in DB: {db.get_draw_count()}")
    else:
        st.caption("No data yet — click Update below.")

    if st.button("🔄 Check for Updates", use_container_width=True, type="primary"):
        with st.spinner(f"Fetching {year} draw results…"):
            try:
                draws = scraper.scrape(year)
                if draws:
                    n = db.upsert_draws(draws, year)
                    st.success(f"Updated {n} records from {year}.")
                else:
                    st.warning(
                        "Scraper returned 0 records. "
                        "The page structure may have changed — check the debug section."
                    )
            except Exception as e:
                st.error(f"Scrape failed: {e}")
        st.rerun()


# ── Load all draws (unfiltered) for watchlist, filtered for main view ──────────

all_draws = db.get_draws()
all_draws_year = [
    d for d in all_draws
    if pd.to_datetime(d["draw_date"]).year == year
]

filtered_draws = db.get_draws(
    stream_ids=selected_streams if selected_streams else None,
    noc_filter=noc_filter or None,
)

st.title("Quebec PSTQ — Invitation Draw Results")

if not all_draws_year:
    st.info("No data yet — click **Check for Updates** in the sidebar.")
    st.stop()


# ── Watchlist summary ──────────────────────────────────────────────────────────

st.subheader("Tracked Occupations")

watch_cols = st.columns(len(WATCHLIST))

for col, (occ_name, occ_info) in zip(watch_cols, WATCHLIST.items()):
    noc_codes = set(occ_info["nocs"])

    matches = [
        d for d in all_draws_year
        if any(n["code"] in noc_codes for n in d["noc_codes"])
    ]

    with col:
        st.markdown(f"**{occ_name}**")
        st.caption(occ_info["description"])

        if matches:
            latest = max(matches, key=lambda d: d["draw_date"])
            score = latest["min_score"]
            invites = latest["num_invitations"]
            stream_short = f"S{latest['stream_id']}" if latest["stream_id"] else "?"
            st.success(
                f"Last seen: **{latest['draw_date']}**  \n"
                f"Stream: {stream_short} · Score: {score or '—'} · Invites: {invites or '—'}  \n"
                f"Appeared in **{len(matches)}** draw(s) this year"
            )
        else:
            st.warning("Not found in any draw this year.")

st.divider()


# ── Main filtered view ─────────────────────────────────────────────────────────

if not filtered_draws:
    st.info("No draws match the current filters.")
    st.stop()

df = pd.DataFrame(filtered_draws)
df["draw_date"] = pd.to_datetime(df["draw_date"])
df["stream_label"] = df["stream_id"].map(STREAM_NAMES).fillna("Unknown")
df = df[df["draw_date"].dt.year == year]

if df.empty:
    st.info(f"No draws found for {year} with the current filters.")
    st.stop()


# ── KPI cards ──────────────────────────────────────────────────────────────────

latest_row = df.sort_values("draw_date").iloc[-1]
kpi_cols = st.columns(4)

with kpi_cols[0]:
    st.metric("Latest Draw Date", latest_row["draw_date"].strftime("%b %d, %Y"))
with kpi_cols[1]:
    score = latest_row["min_score"]
    st.metric("Min Score (latest)", f"{score:,}" if score else "N/A")
with kpi_cols[2]:
    invites = latest_row["num_invitations"]
    st.metric("Invitations (latest)", f"{invites:,}" if invites else "N/A")
with kpi_cols[3]:
    st.metric("Draw Rounds (filtered)", len(df))

st.divider()


# ── Score trend chart ──────────────────────────────────────────────────────────

chart_df = df[df["exercise_num"] == 1].dropna(subset=["min_score"]).sort_values("draw_date")

if not chart_df.empty:
    fig = px.line(
        chart_df,
        x="draw_date",
        y="min_score",
        color="stream_label",
        markers=True,
        labels={"draw_date": "Draw Date", "min_score": "Minimum Score", "stream_label": "Stream"},
        title=f"Minimum Score Trend — {year}",
    )
    fig.update_layout(legend_title_text="", height=380)
    st.plotly_chart(fig, use_container_width=True)

st.divider()


# ── Data table ─────────────────────────────────────────────────────────────────

st.subheader("Draw Records")

display_cols = ["draw_date", "stream_label", "exercise_num", "num_invitations", "min_score"]
table_df = df[display_cols].copy()
table_df.columns = ["Date", "Stream", "Exercise", "Invitations", "Min Score"]
table_df["Date"] = table_df["Date"].dt.strftime("%Y-%m-%d")
table_df = table_df.sort_values("Date", ascending=False)

st.dataframe(table_df, use_container_width=True, hide_index=True)


# ── NOC match breakdown (when a filter is active) ──────────────────────────────

if noc_filter:
    st.divider()
    st.subheader(f"NOC matches for: `{noc_filter}`")
    noc_rows = []
    for d in filtered_draws:
        draw_dt = pd.to_datetime(d["draw_date"])
        if draw_dt.year != year:
            continue
        for noc in d["noc_codes"]:
            if (
                noc_filter.lower() in noc["code"].lower()
                or noc_filter.lower() in noc["title"].lower()
            ):
                noc_rows.append({
                    "Date": d["draw_date"],
                    "Stream": STREAM_NAMES.get(d["stream_id"], "?"),
                    "Exercise": d["exercise_num"],
                    "NOC Code": noc["code"],
                    "Occupation": noc["title"],
                    "Min Score": d["min_score"],
                    "Invitations": d["num_invitations"],
                })
    if noc_rows:
        st.dataframe(pd.DataFrame(noc_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No NOC matches found. Try re-scraping for fresh data.")


# ── Debug expander ─────────────────────────────────────────────────────────────

with st.expander("🔍 Raw scraped data (debug)"):
    st.caption("Fetch without saving to verify the scraper is parsing correctly.")
    if st.button("Fetch raw data now (does not save)"):
        with st.spinner("Fetching…"):
            try:
                raw = scraper.scrape(year)
                st.caption(f"Total records returned: {len(raw)}")
                st.json(raw[:10])
            except Exception as e:
                st.error(str(e))
