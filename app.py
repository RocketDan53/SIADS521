"""
Dashboard for SIADS-521 — Defense Startup Lifecycle
Tracks how defense startups grow from SBIR grants to DoD contracts.
"""


import pandas as pd
import plotly.express as px
from dash import Dash, Input, Output, dcc, html
from pathlib import Path

# Load the data
DATA_DIR = Path(__file__).parent / "data"

# Read each table
entities = pd.read_csv(DATA_DIR / "entities.csv")
funding = pd.read_csv(DATA_DIR / "funding_events.csv")
contracts = pd.read_csv(DATA_DIR / "contracts.csv")

# Filter for startups only (defined by entity type in the original database)
startup_ids = entities[entities["entity_type"] == "STARTUP"]["entity_id"]
funding = funding[funding["entity_id"].isin(startup_ids)].copy()
contracts = contracts[contracts["entity_id"].isin(startup_ids)].copy()

# Convert dates to datetime so we can extract and filter by year
funding["event_date"] = pd.to_datetime(funding["event_date"], errors="coerce")
funding["year"] = funding["event_date"].dt.year
contracts["award_date"] = pd.to_datetime(contracts["award_date"], errors="coerce")
contracts["year"] = contracts["award_date"].dt.year

# Define the date range (by year) that we want to filter
funding = funding[(funding["year"] >= 2018) & (funding["year"] <= 2023)]
contracts = contracts[(contracts["year"] >= 2018) & (contracts["year"] <= 2023)]

# Write the dash app
app = Dash(__name__)
server = app.server  # needed for deployment on Render

app.layout = html.Div([
    html.H1("Dashboard - Defense Startup Lifecycle"),
    html.Label('Select Year Range:'),
    dcc.RangeSlider(
        id="year-slider",
        min=2018, max=2023, step=1,
        value=[2018, 2023],
        marks={y: str(y) for y in range(2018, 2024)},
    ),

    dcc.Graph(id="line-chart"),
    dcc.Graph(id="bar-chart"),
    dcc.Graph(id="scatter-chart"),
    dcc.Graph(id="donut-chart"),
])

# Write the callback function to update all four charts with the slider
@app.callback(
    Output("line-chart", "figure"),
    Output("bar-chart", "figure"),
    Output("scatter-chart", "figure"),
    Output("donut-chart", "figure"),
    Input("year-slider", "value"),
)

def update_charts(year_range):
    start, end = year_range

    # Filter tyears that are selected by the slider
    f = funding[(funding["year"] >= start) & (funding["year"] <= end)]
    c = contracts[(contracts["year"] >= start) & (contracts["year"] <= end)]

    # Update line chart
    funding_by_year = f.groupby(["year", "event_type"]).size().reset_index(name="count")
    fig_line = px.line(
        funding_by_year, x="year", y="count", color="event_type",
        markers=True, title="Funding Events Over Time",
        labels={"year": "Year", "count": "Number of Events", "event_type": "Funding Type"},
    )

    # Update Bar Chart
    top_agencies = (
        c.groupby("contracting_agency").size().reset_index(name="count")
        .sort_values("count", ascending=False).head(10)
    )
    fig_bar = px.bar(
        top_agencies, x="count", y="contracting_agency", orientation="h",
        title="Top 10 Contracting Agencies",
        labels={"count": "Number of Contracts", "contracting_agency": "Agency"},
    )

    # Update scatter plot
    sbir_totals = (
        f[f["event_type"].isin(["SBIR_PHASE_1", "SBIR_PHASE_2"])]
        .groupby("entity_id")["amount"].sum().reset_index(name="total_sbir")
    )
    contract_totals = (
        c.groupby("entity_id")["contract_value"].sum()
        .reset_index(name="total_contracts")
    )
    scatter_data = sbir_totals.merge(contract_totals, on="entity_id", how="inner")
    scatter_data = scatter_data.merge(
        entities[["entity_id", "name"]],
        on="entity_id", how="left",
    )
    fig_scatter = px.scatter(
        scatter_data, x="total_sbir", y="total_contracts",
        hover_name="name",
        title="SBIR Funding vs. Contract Value by Company",
        labels={"total_sbir": "Total SBIR Funding ($)", "total_contracts": "Total Contract Value ($)"},
    )

    # Update pie chart
    funding_counts = f.groupby("event_type").size().reset_index(name="count")
    fig_donut = px.pie(
        funding_counts, values="count", names="event_type",
        title="Funding Events by Type", hole=0.4,
    )

    return fig_line, fig_bar, fig_scatter, fig_donut


if __name__ == "__main__":
    app.run(debug=False, port=8050)
