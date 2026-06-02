"""
Discount Optimization Dashboard — Mars Light Theme

A production-grade Streamlit dashboard for discount strategy analysis with
portfolio-level simulation, edge-case validation, and product-level action plans.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="Discount Optimizer · Mars",
    page_icon="🔴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# MARS LIGHT THEME — CSS
# ─────────────────────────────────────────────
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Exo+2:wght@300;400;600;700;900&family=Barlow:wght@300;400;500;600&display=swap');

:root {
    --mars-rust:    #C1440E;
    --mars-burnt:   #E8622A;
    --mars-sand:    #D9A87C;
    --mars-dusk:    #8B3A1F;
    --mars-pebble:  #F2E4D6;
    --mars-sky:     #F9F1EA;
    --mars-crater:  #6B2B10;
    --mars-glow:    #FF7043;
    --mars-ice:     #D4E4F7;
    --text-dark:    #1C1008;
    --text-mid:     #5C3620;
    --text-light:   #9E6B50;
    --card-bg:      #FFFFFF;
    --border:       #EDD9C8;
}

html, body, [class*="css"] {
    font-family: 'Barlow', sans-serif;
    background-color: var(--mars-sky);
    color: var(--text-dark);
}
.block-container { padding-top: 1.5rem; padding-bottom: 2rem; }

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #2A0D04 0%, #6B2B10 60%, #8B3A1F 100%) !important;
    border-right: 2px solid var(--mars-rust);
}
section[data-testid="stSidebar"] * {
    color: var(--mars-pebble) !important;
    font-family: 'Exo 2', sans-serif !important;
}
section[data-testid="stSidebar"] .stSlider > div { filter: brightness(1.25); }
section[data-testid="stSidebar"] label { font-weight: 600 !important; letter-spacing: 0.04em; }

.mars-header {
    background: linear-gradient(135deg, #C1440E 0%, #E8622A 50%, #FF7043 100%);
    border-radius: 18px;
    padding: 30px 38px;
    margin-bottom: 22px;
    box-shadow: 0 8px 32px rgba(193,68,14,0.25);
    position: relative;
    overflow: hidden;
}
.mars-header::before {
    content: '⬤';
    position: absolute; right: -20px; top: -36px;
    font-size: 190px; color: rgba(255,255,255,0.07);
    line-height: 1;
}
.mars-header h1 {
    font-family: 'Exo 2', sans-serif !important;
    font-weight: 900 !important;
    font-size: 2.45rem !important;
    color: #fff !important;
    margin: 0 0 6px 0 !important;
    letter-spacing: -0.02em;
    text-shadow: 0 2px 12px rgba(0,0,0,0.25);
}
.mars-header p { color: rgba(255,255,255,0.88) !important; margin: 0 !important; font-size: 1.05rem; font-weight: 300; }
.header-pill {
    display: inline-flex;
    gap: 8px;
    align-items: center;
    background: rgba(255,255,255,0.16);
    border: 1px solid rgba(255,255,255,0.26);
    border-radius: 999px;
    padding: 6px 12px;
    margin-top: 14px;
    color: #fff;
    font-family: 'Exo 2', sans-serif;
    font-size: 0.82rem;
    letter-spacing: 0.05em;
}

.section-title {
    font-family: 'Exo 2', sans-serif;
    font-weight: 700;
    font-size: 1.13rem;
    color: var(--mars-crater);
    letter-spacing: 0.08em;
    text-transform: uppercase;
    border-left: 4px solid var(--mars-rust);
    padding-left: 10px;
    margin: 24px 0 14px 0;
}

.metric-card {
    background: var(--card-bg);
    border: 1.5px solid var(--border);
    border-radius: 14px;
    padding: 19px 20px;
    text-align: center;
    box-shadow: 0 2px 12px rgba(193,68,14,0.07);
    transition: transform 0.2s, box-shadow 0.2s;
    position: relative;
    overflow: hidden;
    min-height: 118px;
}
.metric-card::after {
    content: '';
    position: absolute; top: 0; left: 0; right: 0;
    height: 4px;
    background: linear-gradient(90deg, var(--mars-rust), var(--mars-burnt));
    border-radius: 14px 14px 0 0;
}
.metric-card:hover { transform: translateY(-3px); box-shadow: 0 8px 24px rgba(193,68,14,0.14); }
.metric-label {
    font-family: 'Exo 2', sans-serif;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-light);
    margin-bottom: 7px;
}
.metric-value {
    font-family: 'Exo 2', sans-serif;
    font-size: 1.9rem;
    font-weight: 900;
    color: var(--mars-rust);
    line-height: 1;
}
.metric-delta { font-size: 0.82rem; color: var(--text-light); margin-top: 8px; }
.metric-delta.positive { color: #2E7D32; }
.metric-delta.negative { color: #C62828; }

.insight-card {
    background: linear-gradient(135deg, #FFFFFF 0%, #FFF7F0 100%);
    border: 1.5px solid var(--border);
    border-radius: 14px;
    padding: 16px 18px;
    box-shadow: 0 2px 12px rgba(193,68,14,0.07);
    height: 100%;
}
.insight-card h4 {
    font-family: 'Exo 2', sans-serif;
    color: var(--mars-crater);
    margin: 0 0 8px 0;
    font-size: 0.98rem;
}
.insight-card p { color: var(--text-mid); margin: 0; font-size: 0.92rem; line-height: 1.35; }

.alert-box {
    border-radius: 10px;
    padding: 12px 16px;
    margin: 10px 0;
    font-size: 0.9rem;
    font-weight: 500;
    display: flex;
    align-items: flex-start;
    gap: 10px;
}
.alert-warning { background: #FFF3E0; border-left: 4px solid #FF8F00; color: #6D4C00; }
.alert-danger  { background: #FFEBEE; border-left: 4px solid #C62828; color: #7B1515; }
.alert-success { background: #E8F5E9; border-left: 4px solid #2E7D32; color: #1B5E20; }
.alert-info    { background: #E3F2FD; border-left: 4px solid #1565C0; color: #0D3A72; }

.stDataFrame { border-radius: 10px; overflow: hidden; }
.stTabs [data-baseweb="tab-list"] {
    gap: 4px;
    background: var(--mars-pebble) !important;
    border-radius: 10px;
    padding: 4px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px !important;
    font-family: 'Exo 2', sans-serif !important;
    font-weight: 600 !important;
    color: var(--text-mid) !important;
}
.stTabs [aria-selected="true"] { background: var(--mars-rust) !important; color: #fff !important; }
.stButton > button, .stDownloadButton > button {
    background: linear-gradient(135deg, var(--mars-rust), var(--mars-burnt)) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 8px !important;
    font-family: 'Exo 2', sans-serif !important;
    font-weight: 700 !important;
    letter-spacing: 0.05em !important;
    box-shadow: 0 4px 14px rgba(193,68,14,0.3) !important;
    transition: all 0.2s !important;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 20px rgba(193,68,14,0.4) !important;
}
footer { visibility: hidden; }
</style>
""",
    unsafe_allow_html=True,
)

# ─────────────────────────────────────────────
# PLOTLY THEME
# ─────────────────────────────────────────────
MARS_COLORS = [
    "#C1440E",
    "#E8622A",
    "#FF7043",
    "#D9A87C",
    "#8B3A1F",
    "#F4A460",
    "#6B2B10",
    "#FF8A65",
    "#FFAB91",
    "#A0522D",
]
PLOTLY_LAYOUT = dict(
    font=dict(family="Barlow, sans-serif", color="#1C1008"),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FDF5EE",
    colorway=MARS_COLORS,
    margin=dict(l=40, r=20, t=44, b=40),
    legend=dict(bgcolor="rgba(255,255,255,0.9)", bordercolor="#EDD9C8", borderwidth=1),
    xaxis=dict(gridcolor="#EDD9C8", linecolor="#D9A87C"),
    yaxis=dict(gridcolor="#EDD9C8", linecolor="#D9A87C"),
)

SCENARIOS = {
    "Balanced growth": {"target_margin": 20, "max_discount": 50, "elasticity": 0.85, "inventory": 0},
    "Margin defense": {"target_margin": 32, "max_discount": 35, "elasticity": 0.55, "inventory": -10},
    "Inventory clearance": {"target_margin": 12, "max_discount": 70, "elasticity": 1.25, "inventory": 20},
    "Premium posture": {"target_margin": 40, "max_discount": 25, "elasticity": 0.40, "inventory": -20},
}

@dataclass(frozen=True)
class PortfolioSummary:
    current_revenue: float
    optimized_revenue: float
    current_profit: float
    optimized_profit: float
    current_units: float
    optimized_units: float
    avg_discount: float
    avg_optimized_discount: float
    loss_skus: int
    high_risk_skus: int

# ─────────────────────────────────────────────
# SYNTHETIC DATA GENERATION
# ─────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def generate_data(n_products: int = 80, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    categories = ["Electronics", "Apparel", "Home & Kitchen", "Sports", "Books", "Toys", "Beauty", "Automotive"]
    regions = ["North America", "Europe", "Asia-Pacific", "Latin America", "Middle East"]
    lifecycle = ["Launch", "Growth", "Mature", "Markdown", "End-of-life"]

    products = [f"SKU-{i:04d}" for i in range(1, n_products + 1)]
    base_price = np.round(rng.uniform(10, 500, n_products), 2)
    cost = np.round(base_price * rng.uniform(0.35, 0.65, n_products), 2)
    discount_pct = np.round(rng.uniform(0, 60, n_products), 1)
    units_sold = np.round(rng.integers(1, 2000, n_products)).astype(float)
    inventory = rng.integers(50, 5000, n_products)
    elasticity = np.round(rng.uniform(0.35, 1.7, n_products), 2)

    # Inject edge cases so validators and recommendations are meaningful.
    discount_pct[rng.integers(0, n_products, 4)] = 0
    discount_pct[rng.integers(0, n_products, 3)] = 100
    units_sold[rng.integers(0, n_products, 3)] = 0
    base_price[rng.integers(0, n_products, 1)] = 0
    cost[rng.integers(0, n_products, 1)] = 0

    sale_price = np.round(base_price * (1 - discount_pct / 100), 2)
    revenue = np.round(sale_price * units_sold, 2)
    profit = np.round((sale_price - cost) * units_sold, 2)

    with np.errstate(divide="ignore", invalid="ignore"):
        margin_pct = np.where(sale_price > 0, np.round((sale_price - cost) / sale_price * 100, 1), np.nan)
        stock_cover = np.where(units_sold > 0, np.round(inventory / np.maximum(units_sold, 1), 1), np.nan)

    df = pd.DataFrame(
        {
            "Product": products,
            "Category": rng.choice(categories, n_products),
            "Region": rng.choice(regions, n_products),
            "Lifecycle": rng.choice(lifecycle, n_products, p=[0.14, 0.24, 0.34, 0.18, 0.10]),
            "Base Price ($)": base_price,
            "Cost ($)": cost,
            "Discount (%)": discount_pct,
            "Sale Price ($)": sale_price,
            "Units Sold": units_sold.astype(int),
            "Inventory Units": inventory,
            "Elasticity": elasticity,
            "Revenue ($)": revenue,
            "Profit ($)": profit,
            "Margin (%)": margin_pct,
            "Stock Cover": stock_cover,
        }
    )
    return df

@st.cache_data(show_spinner=False)
def generate_time_series(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = pd.date_range("2025-01-01", periods=365, freq="D")
    base_rev = 55_000 + np.cumsum(rng.normal(0, 760, len(days)))
    seasonality = 10 + 15 * np.sin(np.linspace(0, 4 * np.pi, len(days)))
    discount = np.clip(seasonality + rng.normal(0, 2, len(days)), 0, 55)
    revenue = base_rev * (1 + discount * 0.008) + rng.normal(0, 1800, len(days))
    profit = revenue * (0.20 - discount * 0.003) + rng.normal(0, 900, len(days))
    conversion = np.clip(2.8 + discount * 0.05 + rng.normal(0, 0.15, len(days)), 1.0, 8.0)
    return pd.DataFrame(
        {
            "Date": days,
            "Revenue ($)": np.round(revenue, 2),
            "Profit ($)": np.round(profit, 2),
            "Avg Discount (%)": np.round(discount, 1),
            "Conversion (%)": np.round(conversion, 2),
        }
    )

# ─────────────────────────────────────────────
# BUSINESS LOGIC
# ─────────────────────────────────────────────
def validate_df(df: pd.DataFrame) -> list[dict[str, str]]:
    checks = [
        ((df["Base Price ($)"] == 0).sum(), "danger", "🚫", "product(s) have Base Price = $0 — invalid for revenue calculation."),
        ((df["Cost ($)"] == 0).sum(), "warning", "⚠️", "product(s) have Cost = $0 — margin calculations may be inflated."),
        ((df["Discount (%)"] >= 100).sum(), "danger", "🚫", "product(s) have Discount ≥ 100% — sale price is zero or negative."),
        ((df["Units Sold"] == 0).sum(), "warning", "⚠️", "product(s) have 0 units sold — consider removing from active catalogue."),
        ((df["Profit ($)"] < 0).sum(), "danger", "📉", "product(s) are selling at a loss — discount exceeds margin."),
        ((df["Discount (%)"] > 50).sum(), "warning", "💡", "product(s) have discount > 50% — verify intentional pricing strategy."),
        (df["Margin (%)"].isna().sum(), "info", "ℹ️", "product(s) have undefined margin because sale price equals $0."),
    ]
    issues = [
        {"type": kind, "icon": icon, "msg": f"{count} {message}"}
        for count, kind, icon, message in checks
        if count > 0
    ]
    return issues or [{"type": "success", "icon": "✅", "msg": "No data quality issues detected — all products pass validation."}]

def safe_optimized_discount(row: pd.Series, target_margin: float, max_discount: float) -> float:
    if row["Base Price ($)"] <= 0 or row["Cost ($)"] < 0:
        return np.nan
    max_margin_safe_discount = (1 - row["Cost ($)"] / row["Base Price ($)"] * (1 + target_margin / 100)) * 100
    inventory_push = 8 if row.get("Stock Cover", 0) and row.get("Stock Cover", 0) > 4 else 0
    lifecycle_push = {"Launch": -6, "Growth": -2, "Mature": 0, "Markdown": 8, "End-of-life": 12}.get(row["Lifecycle"], 0)
    demand_push = min(10, max(-8, (row["Elasticity"] - 0.8) * 10))
    candidate = max_margin_safe_discount + inventory_push + lifecycle_push + demand_push
    return round(float(np.clip(candidate, 0, max_discount)), 1)

def demand_multiplier(current_discount: pd.Series, optimized_discount: pd.Series, elasticity: pd.Series, global_elasticity: float) -> pd.Series:
    discount_delta = (optimized_discount.fillna(0) - current_discount.fillna(0)) / 100
    sku_elasticity = elasticity.fillna(0.8) * global_elasticity
    return np.clip(1 + sku_elasticity * discount_delta, 0.25, 2.5)

def enrich_with_optimizer(df: pd.DataFrame, target_margin: float, max_discount: float, global_elasticity: float, inventory_bias: int) -> pd.DataFrame:
    enriched = df.copy()
    enriched["Stock Cover"] = enriched["Stock Cover"].fillna(enriched["Stock Cover"].max(skipna=True) or 0)
    adjusted_max = max(0, min(80, max_discount + inventory_bias))
    enriched["Opt Discount (%)"] = enriched.apply(lambda row: safe_optimized_discount(row, target_margin, adjusted_max), axis=1)
    enriched["Opt Sale Price ($)"] = np.where(
        enriched["Base Price ($)"] > 0,
        np.round(enriched["Base Price ($)"] * (1 - enriched["Opt Discount (%)"].fillna(0) / 100), 2),
        np.nan,
    )
    multiplier = demand_multiplier(enriched["Discount (%)"], enriched["Opt Discount (%)"], enriched["Elasticity"], global_elasticity)
    enriched["Opt Units Sold"] = np.round(enriched["Units Sold"] * multiplier).astype(int)
    enriched["Opt Revenue ($)"] = np.round(enriched["Opt Sale Price ($)"].fillna(0) * enriched["Opt Units Sold"], 2)
    enriched["Opt Profit ($)"] = np.round((enriched["Opt Sale Price ($)"].fillna(0) - enriched["Cost ($)"]) * enriched["Opt Units Sold"], 2)
    enriched["Revenue Δ ($)"] = (enriched["Opt Revenue ($)"] - enriched["Revenue ($)"]).round(2)
    enriched["Profit Δ ($)"] = (enriched["Opt Profit ($)"] - enriched["Profit ($)"]).round(2)
    enriched["Discount Δ (pp)"] = (enriched["Opt Discount (%)"] - enriched["Discount (%)"]).round(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        enriched["Opt Margin (%)"] = np.where(
            enriched["Opt Sale Price ($)"] > 0,
            np.round((enriched["Opt Sale Price ($)"] - enriched["Cost ($)"]) / enriched["Opt Sale Price ($)"] * 100, 1),
            np.nan,
        )
    enriched["Risk Score"] = np.clip(
        25 * (enriched["Profit ($)"] < 0).astype(int)
        + 20 * (enriched["Discount (%)"] >= max_discount).astype(int)
        + 20 * enriched["Margin (%)"].fillna(-20).lt(target_margin).astype(int)
        + 15 * enriched["Stock Cover"].fillna(0).gt(5).astype(int)
        + 20 * enriched["Base Price ($)"].eq(0).astype(int),
        0,
        100,
    )
    enriched["Status"] = np.select(
        [
            enriched["Base Price ($)"].eq(0),
            enriched["Opt Discount (%)"].isna(),
            enriched["Discount (%)"].ge(100),
            enriched["Profit ($)"].lt(0),
            enriched["Units Sold"].eq(0),
            enriched["Risk Score"].ge(60),
        ],
        ["🚫 No Price", "⚠️ Unoptimizable", "🚫 Full Disc", "🔴 Loss", "⚠️ No Sales", "🟠 High Risk"],
        default="✅ OK",
    )
    enriched["Action"] = np.select(
        [
            enriched["Base Price ($)"].eq(0),
            enriched["Discount Δ (pp)"].lt(-5),
            enriched["Discount Δ (pp)"].gt(5),
            enriched["Stock Cover"].gt(5),
            enriched["Profit Δ ($)"].gt(0),
        ],
        ["Fix list price", "Reduce discount", "Increase promo", "Clear inventory", "Adopt optimized price"],
        default="Monitor",
    )
    return enriched

def pct_delta(new: float, old: float) -> float:
    if old == 0 or pd.isna(old):
        return 0.0
    return round((new - old) / abs(old) * 100, 1)

def summarize(df: pd.DataFrame) -> PortfolioSummary:
    valid = df[df["Base Price ($)"] > 0]
    return PortfolioSummary(
        current_revenue=float(valid["Revenue ($)"].sum()),
        optimized_revenue=float(valid["Opt Revenue ($)"].sum()),
        current_profit=float(valid["Profit ($)"].sum()),
        optimized_profit=float(valid["Opt Profit ($)"].sum()),
        current_units=float(valid["Units Sold"].sum()),
        optimized_units=float(valid["Opt Units Sold"].sum()),
        avg_discount=float(valid["Discount (%)"].mean()),
        avg_optimized_discount=float(valid["Opt Discount (%)"].dropna().mean()),
        loss_skus=int(valid["Profit ($)"].lt(0).sum()),
        high_risk_skus=int(valid["Risk Score"].ge(60).sum()),
    )

def metric_card(label: str, value: str, delta: float | None = None, danger: bool = False) -> None:
    if delta is None:
        delta_html = ""
    else:
        klass = "positive" if delta >= 0 else "negative"
        arrow = f"▲ {delta:+.1f}%" if delta >= 0 else f"▼ {delta:.1f}%"
        delta_html = f'<div class="metric-delta {klass}">{arrow}</div>'
    warn = ' style="border-top: 4px solid #C62828 !important;"' if danger else ""
    st.markdown(
        f"""
        <div class="metric-card"{warn}>
          <div class="metric-label">{label}</div>
          <div class="metric-value">{value}</div>
          {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

def build_frontier(base_df: pd.DataFrame, target_margin: float, global_elasticity: float) -> pd.DataFrame:
    rows = []
    for ceiling in range(10, 85, 5):
        temp = enrich_with_optimizer(base_df, target_margin, ceiling, global_elasticity, 0)
        valid = temp[temp["Base Price ($)"] > 0]
        rows.append(
            {
                "Max Discount (%)": ceiling,
                "Revenue ($)": valid["Opt Revenue ($)"].sum(),
                "Profit ($)": valid["Opt Profit ($)"].sum(),
                "Avg Opt Discount (%)": valid["Opt Discount (%)"].mean(),
                "High Risk SKUs": valid["Risk Score"].ge(60).sum(),
            }
        )
    return pd.DataFrame(rows)

# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────
raw_df = generate_data(80)
ts_df = generate_time_series()

with st.sidebar:
    st.markdown("## 🔴 MARS OPTIMIZER")
    st.markdown("---")

    st.markdown("### 🧭 Scenario")
    scenario_choice = st.selectbox("Strategy preset", list(SCENARIOS.keys()), index=0)
    scenario = SCENARIOS[scenario_choice]

    st.markdown("### 🎯 Filters")
    all_cats = sorted(raw_df["Category"].unique())
    all_regs = sorted(raw_df["Region"].unique())
    all_lifecycles = ["Launch", "Growth", "Mature", "Markdown", "End-of-life"]

    sel_cats = st.multiselect("Category", all_cats, default=all_cats, key="cats")
    sel_regs = st.multiselect("Region", all_regs, default=all_regs, key="regs")
    sel_lifecycles = st.multiselect("Lifecycle", all_lifecycles, default=all_lifecycles, key="lifecycles")

    st.markdown("### ⚙️ Optimization Controls")
    target_margin = st.slider("Target Margin (%)", 5, 60, scenario["target_margin"], 1, help="Minimum gross margin to maintain after discount")
    max_discount = st.slider("Max Allowed Discount (%)", 10, 80, scenario["max_discount"], 5, help="Hard ceiling on any discount offer")
    demand_elasticity = st.slider("Demand Elasticity Multiplier", 0.2, 2.0, float(scenario["elasticity"]), 0.05, help="Higher values assume shoppers respond more strongly to price cuts")
    inventory_bias = st.slider("Inventory Bias (pp)", -20, 25, scenario["inventory"], 5, help="Positive values permit deeper discounts for clearance; negative values protect premium positioning")
    min_profit = st.number_input("Min Optimized Profit per SKU ($)", value=0, step=100, help="Filter out products below this optimized profit threshold")

    st.markdown("### 📊 Display")
    show_edge_cases = st.toggle("Highlight Edge Cases", value=True)
    n_top = st.slider("Top N Products", 5, 25, 12)

    st.markdown("---")
    st.markdown(
        "<div style='font-size:0.75rem;opacity:0.7;text-align:center;padding-top:8px'>"
        "Discount Optimizer v2.0<br>Mars Edition 🔴</div>",
        unsafe_allow_html=True,
    )

if not sel_cats or not sel_regs or not sel_lifecycles:
    st.warning("⚠️ Please select at least one Category, Region, and Lifecycle in the sidebar.")
    st.stop()

base_filtered = raw_df[
    raw_df["Category"].isin(sel_cats)
    & raw_df["Region"].isin(sel_regs)
    & raw_df["Lifecycle"].isin(sel_lifecycles)
].copy()

if base_filtered.empty:
    st.error("No data matches the current filters. Please broaden your selection.")
    st.stop()

df = enrich_with_optimizer(base_filtered, target_margin, max_discount, demand_elasticity, inventory_bias)
df_filtered = df[df["Opt Profit ($)"] >= min_profit].copy()
if df_filtered.empty:
    st.warning(f"No products exceed the minimum optimized profit threshold of ${min_profit:,.0f}. Showing all products.")
    df_filtered = df.copy()

valid_df = df[df["Base Price ($)"] > 0].copy()
issues = validate_df(df)
summary = summarize(df)

# ─────────────────────────────────────────────
# HEADER
# ─────────────────────────────────────────────
st.markdown(
    f"""
<div class="mars-header">
  <h1>🔴 Discount Optimization Dashboard</h1>
  <p>Mars Edition · Real-time pricing intelligence, margin protection, and demand simulation.</p>
  <div class="header-pill">ACTIVE SCENARIO · {scenario_choice.upper()}</div>
</div>
""",
    unsafe_allow_html=True,
)

# ─────────────────────────────────────────────
# KPI ROW
# ─────────────────────────────────────────────
d_rev = pct_delta(summary.optimized_revenue, summary.current_revenue)
d_profit = pct_delta(summary.optimized_profit, summary.current_profit)
d_units = pct_delta(summary.optimized_units, summary.current_units)
d_disc = pct_delta(summary.avg_optimized_discount, summary.avg_discount)

k1, k2, k3, k4, k5, k6 = st.columns(6)
for col, label, val, delta, danger in [
    (k1, "Current Revenue", f"${summary.current_revenue:,.0f}", d_rev, False),
    (k2, "Optimized Revenue", f"${summary.optimized_revenue:,.0f}", d_rev, False),
    (k3, "Optimized Profit", f"${summary.optimized_profit:,.0f}", d_profit, summary.optimized_profit < summary.current_profit),
    (k4, "Opt Units", f"{summary.optimized_units:,.0f}", d_units, False),
    (k5, "Avg Opt Discount", f"{summary.avg_optimized_discount:.1f}%", d_disc, False),
    (k6, "High-Risk SKUs", f"{summary.high_risk_skus:.0f}", None, summary.high_risk_skus > 0),
]:
    with col:
        metric_card(label, val, delta, danger)

# ─────────────────────────────────────────────
# EXECUTIVE INSIGHTS
# ─────────────────────────────────────────────
st.markdown('<div class="section-title">Mission Control Insights</div>', unsafe_allow_html=True)
profitable_actions = int(df["Profit Δ ($)"].gt(0).sum())
reduce_actions = int(df["Action"].eq("Reduce discount").sum())
clearance_actions = int(df["Action"].eq("Clear inventory").sum())
insight_cols = st.columns(3)
insights = [
    ("🚀 Profit opportunity", f"{profitable_actions} SKUs improve profit under the active constraints, producing a net profit delta of ${df['Profit Δ ($)'].sum():,.0f}."),
    ("🛡 Margin defense", f"{reduce_actions} SKUs should receive smaller discounts to protect the {target_margin}% target margin."),
    ("📦 Inventory signal", f"{clearance_actions} SKUs show elevated stock cover and are candidates for controlled clearance offers."),
]
for col, (title, body) in zip(insight_cols, insights):
    with col:
        st.markdown(f'<div class="insight-card"><h4>{title}</h4><p>{body}</p></div>', unsafe_allow_html=True)

if show_edge_cases:
    st.markdown('<div class="section-title">🛡 Data Validation & Edge Cases</div>', unsafe_allow_html=True)
    for issue in issues:
        st.markdown(f'<div class="alert-box alert-{issue["type"]}">{issue["icon"]} {issue["msg"]}</div>', unsafe_allow_html=True)

# ─────────────────────────────────────────────
# TABS
# ─────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Analysis", "📈 Trends", "🧪 Simulation", "🧮 Optimizer", "🗃 Data"])

with tab1:
    c1, c2 = st.columns([1.35, 1])
    with c1:
        st.markdown('<div class="section-title">Revenue vs Discount — Current vs Optimized</div>', unsafe_allow_html=True)
        top_n = df_filtered.nlargest(n_top, "Revenue ($)") if not df_filtered.empty else df_filtered
        fig = go.Figure()
        fig.add_trace(go.Bar(name="Current Revenue", x=top_n["Product"], y=top_n["Revenue ($)"], marker_color=MARS_COLORS[0], opacity=0.84, hovertemplate="<b>%{x}</b><br>Revenue: $%{y:,.0f}<extra></extra>"))
        fig.add_trace(go.Bar(name="Optimized Revenue", x=top_n["Product"], y=top_n["Opt Revenue ($)"], marker_color=MARS_COLORS[2], opacity=0.84, hovertemplate="<b>%{x}</b><br>Opt Revenue: $%{y:,.0f}<extra></extra>"))
        fig.add_trace(go.Scatter(name="Opt Discount %", x=top_n["Product"], y=top_n["Opt Discount (%)"], mode="lines+markers", yaxis="y2", line=dict(color=MARS_COLORS[4], width=2.5, dash="dot"), marker=dict(size=7), hovertemplate="Opt Discount: %{y:.1f}%<extra></extra>"))
        fig.update_layout(**PLOTLY_LAYOUT, barmode="group", height=380, yaxis=dict(title="Revenue ($)", gridcolor="#EDD9C8"), yaxis2=dict(title="Discount (%)", overlaying="y", side="right", range=[0, 100], showgrid=False), legend=dict(orientation="h", y=1.13))
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown('<div class="section-title">Profit by Category</div>', unsafe_allow_html=True)
        cat_grp = valid_df.groupby("Category").agg(Profit=("Profit ($)", "sum"), OptProfit=("Opt Profit ($)", "sum"), Count=("Product", "count")).reset_index().sort_values("OptProfit", ascending=True)
        if cat_grp.empty:
            st.info("No category data available.")
        else:
            fig2 = go.Figure()
            fig2.add_trace(go.Bar(x=cat_grp["Profit"], y=cat_grp["Category"], orientation="h", name="Current", marker_color=MARS_COLORS[0], opacity=0.8))
            fig2.add_trace(go.Bar(x=cat_grp["OptProfit"], y=cat_grp["Category"], orientation="h", name="Optimized", marker_color=MARS_COLORS[2], opacity=0.8))
            fig2.update_layout(**PLOTLY_LAYOUT, barmode="group", height=380, xaxis=dict(title="Total Profit ($)", gridcolor="#EDD9C8"), yaxis=dict(title=""))
            st.plotly_chart(fig2, use_container_width=True)

    s1, s2 = st.columns([1, 1])
    with s1:
        st.markdown('<div class="section-title">Discount % vs Margin % (Bubble = Revenue)</div>', unsafe_allow_html=True)
        scatter_df = valid_df.dropna(subset=["Margin (%)"]).copy()
        scatter_df["Bubble"] = scatter_df["Revenue ($)"].clip(lower=1)
        if scatter_df.empty:
            st.info("No valid margin data for scatter plot.")
        else:
            fig3 = px.scatter(scatter_df, x="Discount (%)", y="Margin (%)", size="Bubble", color="Category", hover_name="Product", hover_data={"Revenue ($)": ":,.0f", "Discount (%)": ":.1f", "Margin (%)": ":.1f", "Risk Score": True, "Bubble": False}, color_discrete_sequence=MARS_COLORS, size_max=45, opacity=0.74)
            fig3.add_hline(y=0, line_dash="dash", line_color="#C62828", annotation_text="Break-even")
            fig3.add_hline(y=target_margin, line_dash="dot", line_color="#2E7D32", annotation_text=f"Target {target_margin}%")
            fig3.add_vline(x=max_discount, line_dash="dot", line_color="#FF8F00", annotation_text=f"Max {max_discount}%")
            fig3.update_layout(**PLOTLY_LAYOUT, height=410)
            st.plotly_chart(fig3, use_container_width=True)
    with s2:
        st.markdown('<div class="section-title">Risk Score Distribution</div>', unsafe_allow_html=True)
        fig_risk = px.histogram(valid_df, x="Risk Score", color="Status", nbins=12, color_discrete_sequence=MARS_COLORS, hover_data=["Status"])
        fig_risk.update_layout(**PLOTLY_LAYOUT, height=410, bargap=0.08, xaxis=dict(title="Risk Score", gridcolor="#EDD9C8"), yaxis=dict(title="SKU Count", gridcolor="#EDD9C8"))
        st.plotly_chart(fig_risk, use_container_width=True)

with tab2:
    st.markdown('<div class="section-title">Revenue, Profit & Conversion Over Time</div>', unsafe_allow_html=True)
    agg_opt = st.selectbox("Aggregation", ["Daily", "7-Day Rolling", "30-Day Rolling"], index=1)
    ts = ts_df.copy().set_index("Date")
    if agg_opt == "7-Day Rolling":
        ts = ts.rolling(7).mean().dropna()
    elif agg_opt == "30-Day Rolling":
        ts = ts.rolling(30).mean().dropna()
    ts = ts.reset_index()
    if ts.empty:
        st.info("No trend data after aggregation.")
    else:
        fig4 = make_subplots(rows=3, cols=1, shared_xaxes=True, subplot_titles=("Revenue & Profit ($)", "Avg Discount (%)", "Conversion (%)"), vertical_spacing=0.10)
        fig4.add_trace(go.Scatter(x=ts["Date"], y=ts["Revenue ($)"], fill="tozeroy", line=dict(color=MARS_COLORS[0], width=2), fillcolor="rgba(193,68,14,0.12)", name="Revenue"), row=1, col=1)
        fig4.add_trace(go.Scatter(x=ts["Date"], y=ts["Profit ($)"], fill="tozeroy", line=dict(color=MARS_COLORS[4], width=2), fillcolor="rgba(139,58,31,0.10)", name="Profit"), row=1, col=1)
        fig4.add_trace(go.Scatter(x=ts["Date"], y=ts["Avg Discount (%)"], line=dict(color=MARS_COLORS[2], width=2), name="Avg Discount %"), row=2, col=1)
        fig4.add_trace(go.Scatter(x=ts["Date"], y=ts["Conversion (%)"], line=dict(color="#1565C0", width=2), name="Conversion %"), row=3, col=1)
        fig4.update_layout(**PLOTLY_LAYOUT, height=600, yaxis=dict(gridcolor="#EDD9C8"), yaxis2=dict(gridcolor="#EDD9C8"), yaxis3=dict(gridcolor="#EDD9C8"))
        st.plotly_chart(fig4, use_container_width=True)

    st.markdown('<div class="section-title">Category × Region Discount Heatmap</div>', unsafe_allow_html=True)
    pivot = valid_df.pivot_table(values="Discount (%)", index="Category", columns="Region", aggfunc="mean")
    if pivot.empty:
        st.info("Insufficient data for heatmap.")
    else:
        fig5 = px.imshow(pivot.round(1), text_auto=True, color_continuous_scale=["#FDF5EE", "#D9A87C", "#E8622A", "#C1440E", "#6B2B10"], aspect="auto")
        fig5.update_layout(**PLOTLY_LAYOUT, height=360, coloraxis_colorbar=dict(title="Avg Disc %"))
        st.plotly_chart(fig5, use_container_width=True)

with tab3:
    st.markdown('<div class="section-title">Discount Ceiling Efficient Frontier</div>', unsafe_allow_html=True)
    frontier = build_frontier(base_filtered, target_margin, demand_elasticity)
    f1, f2 = st.columns([1.3, 1])
    with f1:
        fig_frontier = go.Figure()
        fig_frontier.add_trace(go.Scatter(x=frontier["Max Discount (%)"], y=frontier["Profit ($)"], mode="lines+markers", name="Optimized Profit", line=dict(color=MARS_COLORS[0], width=3)))
        fig_frontier.add_trace(go.Scatter(x=frontier["Max Discount (%)"], y=frontier["Revenue ($)"], mode="lines+markers", name="Optimized Revenue", line=dict(color=MARS_COLORS[2], width=3), yaxis="y2"))
        fig_frontier.add_vline(x=max_discount, line_dash="dot", line_color="#6B2B10", annotation_text="Current ceiling")
        fig_frontier.update_layout(**PLOTLY_LAYOUT, height=420, yaxis=dict(title="Profit ($)", gridcolor="#EDD9C8"), yaxis2=dict(title="Revenue ($)", overlaying="y", side="right", showgrid=False), legend=dict(orientation="h", y=1.12))
        st.plotly_chart(fig_frontier, use_container_width=True)
    with f2:
        st.markdown('<div class="section-title">Risk vs Reward</div>', unsafe_allow_html=True)
        fig_reward = px.scatter(frontier, x="High Risk SKUs", y="Profit ($)", size="Revenue ($)", color="Max Discount (%)", color_continuous_scale=["#D9A87C", "#E8622A", "#6B2B10"], hover_data={"Revenue ($)": ":,.0f", "Avg Opt Discount (%)": ":.1f"})
        fig_reward.update_layout(**PLOTLY_LAYOUT, height=420, xaxis=dict(title="High-Risk SKUs", gridcolor="#EDD9C8"), yaxis=dict(title="Profit ($)", gridcolor="#EDD9C8"))
        st.plotly_chart(fig_reward, use_container_width=True)

    st.markdown('<div class="section-title">Scenario Comparison</div>', unsafe_allow_html=True)
    compare_rows = []
    for name, values in SCENARIOS.items():
        scenario_df = enrich_with_optimizer(base_filtered, values["target_margin"], values["max_discount"], values["elasticity"], values["inventory"])
        scenario_summary = summarize(scenario_df)
        compare_rows.append({"Scenario": name, "Revenue Δ ($)": scenario_summary.optimized_revenue - scenario_summary.current_revenue, "Profit Δ ($)": scenario_summary.optimized_profit - scenario_summary.current_profit, "Avg Opt Discount (%)": scenario_summary.avg_optimized_discount, "High-Risk SKUs": scenario_summary.high_risk_skus})
    compare_df = pd.DataFrame(compare_rows)
    fig_compare = px.bar(compare_df, x="Scenario", y=["Revenue Δ ($)", "Profit Δ ($)"], barmode="group", color_discrete_sequence=[MARS_COLORS[2], MARS_COLORS[0]])
    fig_compare.update_layout(**PLOTLY_LAYOUT, height=360, yaxis=dict(title="Delta ($)", gridcolor="#EDD9C8"), legend=dict(orientation="h", y=1.13))
    st.plotly_chart(fig_compare, use_container_width=True)

with tab4:
    st.markdown('<div class="section-title">Optimization Recommendations</div>', unsafe_allow_html=True)
    opt_df = df_filtered[
        [
            "Product", "Category", "Region", "Lifecycle", "Base Price ($)", "Cost ($)", "Discount (%)",
            "Opt Discount (%)", "Discount Δ (pp)", "Sale Price ($)", "Opt Sale Price ($)", "Units Sold",
            "Opt Units Sold", "Inventory Units", "Stock Cover", "Revenue ($)", "Opt Revenue ($)", "Revenue Δ ($)",
            "Profit ($)", "Opt Profit ($)", "Profit Δ ($)", "Margin (%)", "Opt Margin (%)", "Risk Score", "Status", "Action",
        ]
    ].copy()

    sa, sb, sc, sd = st.columns(4)
    with sa:
        metric_card("Total Revenue Uplift", f"${opt_df['Revenue Δ ($)'].sum():,.0f}", None, opt_df["Revenue Δ ($)"].sum() < 0)
    with sb:
        metric_card("Total Profit Uplift", f"${opt_df['Profit Δ ($)'].sum():,.0f}", None, opt_df["Profit Δ ($)"].sum() < 0)
    with sc:
        metric_card("Products Optimized", f"{opt_df['Action'].ne('Monitor').sum()} / {len(opt_df)}")
    with sd:
        metric_card("Median Risk Score", f"{opt_df['Risk Score'].median():.0f}", None, opt_df["Risk Score"].median() >= 60)

    st.markdown('<div class="section-title">Profit Uplift by Category</div>', unsafe_allow_html=True)
    wf_cat = opt_df.groupby("Category")["Profit Δ ($)"].sum().sort_values()
    if not wf_cat.empty:
        colors_wf = ["#C62828" if value < 0 else "#2E7D32" for value in wf_cat.values]
        fig6 = go.Figure(go.Bar(x=wf_cat.index, y=wf_cat.values, marker_color=colors_wf, opacity=0.85, hovertemplate="%{x}: $%{y:,.0f}<extra></extra>"))
        fig6.add_hline(y=0, line_color="#888", line_width=1)
        fig6.update_layout(**PLOTLY_LAYOUT, height=320, yaxis=dict(title="Profit Δ ($)", gridcolor="#EDD9C8"))
        st.plotly_chart(fig6, use_container_width=True)

    st.markdown('<div class="section-title">Product-Level Action Plan</div>', unsafe_allow_html=True)
    p1, p2 = st.columns([1, 1])
    with p1:
        status_filter = st.multiselect("Filter by Status", opt_df["Status"].unique().tolist(), default=opt_df["Status"].unique().tolist())
    with p2:
        action_filter = st.multiselect("Filter by Action", opt_df["Action"].unique().tolist(), default=opt_df["Action"].unique().tolist())
    show_df = opt_df[opt_df["Status"].isin(status_filter) & opt_df["Action"].isin(action_filter)] if status_filter and action_filter else opt_df

    if show_df.empty:
        st.info("No products match the selected filters.")
    else:
        display_cols = ["Product", "Category", "Lifecycle", "Status", "Action", "Risk Score", "Discount (%)", "Opt Discount (%)", "Discount Δ (pp)", "Revenue Δ ($)", "Profit Δ ($)", "Margin (%)", "Opt Margin (%)", "Stock Cover"]
        st.dataframe(
            show_df[display_cols].sort_values(["Risk Score", "Profit Δ ($)"], ascending=[False, False]),
            use_container_width=True,
            height=430,
            column_config={
                "Revenue Δ ($)": st.column_config.NumberColumn(format="$%.2f"),
                "Profit Δ ($)": st.column_config.NumberColumn(format="$%.2f"),
                "Discount (%)": st.column_config.NumberColumn(format="%.1f%%"),
                "Opt Discount (%)": st.column_config.NumberColumn(format="%.1f%%"),
                "Discount Δ (pp)": st.column_config.NumberColumn(format="%.1f pp"),
                "Margin (%)": st.column_config.NumberColumn(format="%.1f%%"),
                "Opt Margin (%)": st.column_config.NumberColumn(format="%.1f%%"),
                "Risk Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
            },
        )
        csv = show_df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇ Download Recommendations CSV", csv, "discount_recommendations.csv", "text/csv")

with tab5:
    st.markdown('<div class="section-title">Raw Dataset</div>', unsafe_allow_html=True)
    col_a, col_b, col_c = st.columns([2, 1, 1])
    with col_a:
        search = st.text_input("🔍 Search by Product, Category, Region, or Action", "")
    with col_b:
        sort_col = st.selectbox("Sort by", ["Revenue ($)", "Profit ($)", "Opt Profit ($)", "Risk Score", "Discount (%)", "Units Sold"])
    with col_c:
        sort_direction = st.radio("Direction", ["Descending", "Ascending"], horizontal=True)

    view = df.copy()
    if search.strip():
        query = search.strip()
        mask = (
            view["Product"].str.contains(query, case=False, na=False)
            | view["Category"].str.contains(query, case=False, na=False)
            | view["Region"].str.contains(query, case=False, na=False)
            | view["Action"].str.contains(query, case=False, na=False)
        )
        view = view[mask]
        if view.empty:
            st.warning(f"No results found for '{query}'.")

    view = view.sort_values(sort_col, ascending=sort_direction == "Ascending")
    st.dataframe(
        view,
        use_container_width=True,
        height=500,
        column_config={
            "Base Price ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Cost ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Sale Price ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Opt Sale Price ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Discount (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Opt Discount (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Revenue ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Opt Revenue ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Profit ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Opt Profit ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Margin (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Opt Margin (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Risk Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
        },
    )
    full_csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇ Download Full Dataset CSV", full_csv, "discount_data_full.csv", "text/csv")

st.markdown(
    """
<div style="text-align:center;padding:28px 0 8px;color:#9E6B50;font-size:0.8rem;
            font-family:'Exo 2',sans-serif;letter-spacing:0.08em;">
  🔴 DISCOUNT OPTIMIZER · MARS EDITION · BUILT WITH STREAMLIT
</div>
""",
    unsafe_allow_html=True,
)
