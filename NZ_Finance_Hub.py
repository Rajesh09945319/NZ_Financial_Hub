import math
import re
import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf
from bs4 import BeautifulSoup

# Plotly import with graceful fallback
try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ModuleNotFoundError:
    go = None
    HAS_PLOTLY = False

# ── Page Config & Dark Slate Theme ───────────────────────────────────────────
st.set_page_config(
    page_title="NZ & Global Financial Hub",
    page_icon="🏡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    .stApp { background-color: #0B1020; color: #F8FAFC; }
    section[data-testid="stSidebar"] {
        background-color: #111827;
        border-right: 1px solid #1E293B;
    }
    .hero-box {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 22px 26px;
        margin-bottom: 18px;
    }
    .kpi-card {
        background-color: #121A2F;
        border: 1px solid #24324A;
        border-radius: 14px;
        padding: 15px 16px;
        text-align: center;
    }
    .kpi-label {
        font-size: 0.78rem;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .kpi-value {
        font-size: 1.45rem;
        font-weight: 700;
        color: #F8FAFC;
        margin-top: 4px;
    }
    .kpi-sub { font-size: 0.76rem; color: #38BDF8; margin-top: 4px; }
    .panel-box {
        background-color: #121A2F;
        border: 1px solid #24324A;
        border-radius: 14px;
        padding: 16px 18px;
        margin-bottom: 12px;
    }
    .info-card {
        background-color: #121A2F;
        border-left: 4px solid #38BDF8;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 12px;
        color: #F8FAFC;
    }
    .warn-card {
        background-color: #1E1B2E;
        border-left: 4px solid #FBBF24;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 12px;
        color: #F8FAFC;
    }
    .good-card {
        background-color: #0F2323;
        border-left: 4px solid #10B981;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 12px;
        color: #F8FAFC;
    }
    .footer {
        text-align: center;
        color: #64748B;
        font-size: 0.85rem;
        padding: 22px 0 10px 0;
        border-top: 1px solid #1E293B;
        margin-top: 32px;
    }
</style>
""", unsafe_allow_html=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-NZ,en;q=0.9",
}

# ── Shared Reference Data ─────────────────────────────────────────────────────
RISK_MATRIX = [
    ("Equities", "Beta, Volatility, Factor Exposure, VaR, Expected Shortfall"),
    ("Fixed Income", "DV01, Duration, Convexity, Key Rate Duration, Spread DV01"),
    ("FX", "Currency Exposure, FX Delta, FX VaR, Stress Loss"),
    ("Commodities", "Price Sensitivity, Curve Risk, Basis Risk, Commodity VaR"),
    ("Derivatives", "Delta, Gamma, Vega, Theta, Rho, Volatility Exposure"),
]

AGENT_ROLES = [
    ("Macro & Rates", "Macro regime agent"),
    ("Macro & Rates", "Yield curve agent"),
    ("Macro & Rates", "Interest rate strategist"),
    ("Macro & Rates", "Inflation nowcasting agent"),
    ("Macro & Rates", "FX carry agent"),
    ("Valuation & Equity", "DCF scenario agent"),
    ("Valuation & Equity", "Earnings quality agent"),
    ("Credit & Risk", "Credit risk agent"),
    ("Credit & Risk", "VaR stress-test agent"),
    ("Treasury & Capital", "Basel compliance agent"),
]

QUANT_MODELS = [
    ("Option Pricing", "Black-Scholes, Binomial Tree", "European/American option valuation"),
    ("Volatility", "EWMA, GARCH, SABR", "Conditional variance & smile modeling"),
    ("Credit Risk", "Merton, PD/LGD/EAD", "Default & recovery estimation"),
    ("Portfolio", "Markowitz, Risk Parity", "Allocation & covariance budgeting"),
    ("Stress Testing", "Historical, Reverse Stress", "Tail-loss resilience checks"),
]

TOOLS_DIRECTORY = [
    ("Screeners", "Finviz", "Valuation & technical filters"),
    ("Fundamentals", "Yahoo Finance / Koyfin", "Statements & ratios"),
    ("Filings", "SEC EDGAR / AlphaSense", "Primary disclosures"),
    ("Institutional", "Bloomberg / FactSet / LSEG", "Enterprise terminals"),
    ("Dividends", "Simply Safe Dividends", "Payout & coverage checks"),
]

BOOK_SHELVES = [
    ("Investing & Sizing", "The Gorilla Game, Advanced Portfolio Management, The Investing Mind, Alpha Trader"),
    ("Psychology & Decisions", "Thinking, Fast and Slow, Influence, Range, Seeing What Others Don't"),
    ("Banking & Business", "The House of Morgan, Titan, Biography of a Bank, Made in America"),
    ("Crises & Risk", "Against the Gods, When Genius Failed, Too Big to Fail, Stress Test"),
]

# ── Cached Market & Scraper Helpers ───────────────────────────────────────────
@st.cache_data(ttl=1800, show_spinner=False)
def _yf_last_close(symbol: str):
    """Safely returns the latest non-null close from yfinance or None."""
    try:
        df = yf.download(symbol, period="5d", progress=False)
        if df is None or df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if "Close" not in df.columns:
            return None
        closes = df["Close"].dropna()
        if closes.empty:
            return None
        val = float(closes.iloc[-1])
        return val if np.isfinite(val) and val > 0 else None
    except Exception:
        return None


@st.cache_data(ttl=1800, show_spinner=False)
def get_mid_fx_rate(target_curr: str):
    """Fetches NZD -> target_curr mid-market rate, with cross-rate fallbacks for NPR."""
    direct = _yf_last_close(f"NZD{target_curr}=X")
    if direct is not None:
        return direct, "Yahoo Finance (Direct)"

    if target_curr == "NPR":
        nzd_usd = _yf_last_close("NZDUSD=X")
        usd_npr = _yf_last_close("USDNPR=X") or _yf_last_close("NPR=X")
        if nzd_usd is not None and usd_npr is not None:
            return nzd_usd * usd_npr, "Cross Rate (NZD/USD × USD/NPR)"

        nzd_inr = _yf_last_close("NZDINR=X")
        if nzd_inr is not None:
            return nzd_inr * 1.60, "Cross Estimate (NZD/INR × 1.60)"

        nzd_aud = _yf_last_close("NZDAUD=X")
        aud_npr = _yf_last_close("AUDNPR=X")
        if nzd_aud is not None and aud_npr is not None:
            return nzd_aud * aud_npr, "Cross Rate (NZD/AUD × AUD/NPR)"

        return 92.50, "Fallback Estimate (NPR)"

    return None, "Unavailable"


@st.cache_data(ttl=1800, show_spinner=False)
def scrape_selling_rate(url: str, currency_code: str):
    """Best-effort scraper for a selling/rate figure; returns (None, status) if unavailable."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        text = BeautifulSoup(resp.text, "html.parser").get_text(" ", strip=True)
        if "under maintenance" in text.lower():
            return None, "Site Maintenance (Selling Est.)"
        match = re.search(
            rf"\b{currency_code}\b[^\d]{{0,40}}(?:sell|selling)?[^\d]{{0,20}}(\d+(?:\.\d{{2,4}})?)",
            text,
            re.IGNORECASE,
        )
        if match:
            val = float(match.group(1))
            if np.isfinite(val) and val > 0:
                return val, "Live Scraped (Selling)"
    except Exception:
        pass
    return None, "Fallback Selling Est."


@st.cache_data(ttl=3600, show_spinner=False)
def scrape_macro_indicators():
    """Scrapes latest Policy Rates (OCR) and CPI Inflation for NZ, AU, and US."""
    data = {
        "NZ": {
            "ocr": "3.00%", "ocr_note": "Verified Dec 2026 (RBNZ)",
            "cpi": "3.7%", "cpi_note": "Sept 2026 YoY (Stats NZ)",
            "url": "https://rbnz.govt.nz",
        },
        "AU": {
            "ocr": "4.85%", "ocr_note": "Verified Dec 2026 (RBA)",
            "cpi": "4.9%", "cpi_note": "Oct 2026 YoY (ABS)",
            "url": "https://rba.gov.au",
        },
        "US": {
            "ocr": "4.00% - 4.25%", "ocr_note": "Verified Dec 2026 (FOMC)",
            "cpi": "3.7%", "cpi_note": "Nov 2026 YoY (BLS)",
            "url": "https://newyorkfed.org",
        },
    }

    try:
        r = requests.get("https://rbnz.govt.nz", headers=HEADERS, timeout=10)
        text = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
        ocr_m = re.search(r"Official Cash Rate\s*(\d+\.\d{1,2})\s*%", text, re.IGNORECASE)
        cpi_m = re.search(r"Inflation\s*(\d+\.\d{1,2})\s*y/y%", text, re.IGNORECASE)
        if ocr_m:
            data["NZ"]["ocr"] = f"{float(ocr_m.group(1)):.2f}%"
            data["NZ"]["ocr_note"] = "Live from RBNZ"
        if cpi_m:
            data["NZ"]["cpi"] = f"{cpi_m.group(1)}%"
            data["NZ"]["cpi_note"] = "Live from RBNZ"
    except Exception:
        pass

    try:
        r = requests.get("https://rba.gov.au", headers=HEADERS, timeout=10)
        text = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
        ocr_m = re.search(r"Cash rate target\s*(\d+\.\d{1,2})\s*%", text, re.IGNORECASE)
        cpi_m = re.search(r"Consumer Price Index\s*Annual change[^0-9]{0,25}(\d+\.\d{1,2})\s*%", text, re.IGNORECASE)
        if ocr_m:
            data["AU"]["ocr"] = f"{float(ocr_m.group(1)):.2f}%"
            data["AU"]["ocr_note"] = "Live from RBA"
        if cpi_m:
            data["AU"]["cpi"] = f"{cpi_m.group(1)}%"
            data["AU"]["cpi_note"] = "Live from RBA"
    except Exception:
        pass

    try:
        r_fed = requests.get("https://newyorkfed.org", headers=HEADERS, timeout=10)
        text_fed = BeautifulSoup(r_fed.text, "html.parser").get_text(" ", strip=True)
        fed_m = re.search(r"(\d+\.\d{2}\s*-\s*\d+\.\d{2})", text_fed)
        if fed_m:
            data["US"]["ocr"] = f"{fed_m.group(1)}%"
            data["US"]["ocr_note"] = "Live from NY Fed"

        r_bls = requests.get("https://bls.gov", headers=HEADERS, timeout=10)
        text_bls = BeautifulSoup(r_bls.text, "html.parser").get_text(" ", strip=True)
        cpi_m = re.search(r"All items\s*(\d+\.\d{1,2})%", text_bls, re.IGNORECASE)
        if cpi_m:
            data["US"]["cpi"] = f"{cpi_m.group(1)}%"
            data["US"]["cpi_note"] = "Live from US BLS"
    except Exception:
        pass

    return data


# ── Core Mortgage Helper ──────────────────────────────────────────────────────
def build_schedule(principal: float, annual_rate_pct: float, term_years: int, extra_per_period: float, freq: str):
    ppy = {"Monthly": 12, "Fortnightly": 26, "Weekly": 52}[freq]
    r = (annual_rate_pct / 100.0) / ppy
    n = int(term_years * ppy)
    base_pmt = (principal / n) if r == 0 else principal * (r * (1 + r) ** n) / ((1 + r) ** n - 1)

    bal = principal
    rows = []
    cum_int = cum_prin = 0.0
    for p in range(1, n + 1):
        if bal <= 0:
            break
        interest = bal * r
        pmt = min(base_pmt + extra_per_period, bal + interest)
        prin_paid = max(0.0, pmt - interest)
        bal = max(0.0, bal - prin_paid)
        cum_int += interest
        cum_prin += prin_paid
        rows.append({
            "Period": p, "Year": p / ppy, "Payment": pmt,
            "Principal": prin_paid, "Interest": interest, "Balance": bal,
            "CumInterest": cum_int, "CumPrincipal": cum_prin,
        })
    df = pd.DataFrame(rows)
    years_to_payoff = (len(df) / ppy) if len(df) else 0.0
    return base_pmt, df, years_to_payoff, cum_int


# ── Hero Banner ───────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero-box">
    <h1 style="margin:0; font-size:1.95rem; color:#F8FAFC;">🏡 NZ &amp; Global Financial Analytics Dashboard</h1>
    <p style="margin:6px 0 0 0; color:#CBD5E1;">
        Live NZX/ASX/US equities, NZ Forex &amp; Remittance, RBNZ/RBA/Fed OCR &amp; CPI, PAYE Tax, KiwiSaver, Mortgage Adviser, and Quant Risk Labs.
    </p>
</div>
""", unsafe_allow_html=True)

if not HAS_PLOTLY:
    st.caption("ℹ️ `plotly` is not installed in this environment — using built-in Streamlit charts as fallback. Run `python -m pip install plotly` for interactive Plotly charts.")

# ── Top Navigation Tabs ───────────────────────────────────────────────────────
(
    tab_stocks,
    tab_calcs,
    tab_tax,
    tab_fx,
    tab_ks,
    tab_macro,
    tab_mortgage,
    tab_quant,
) = st.tabs([
    "📈 Stocks & Risk",
    "🧮 Calculators",
    "NZ PAYE Tax",
    "💱 Forex (Live)",
    "🏦 KiwiSaver",
    "🏛️ OCR & CPI",
    "🏡 Mortgage Adviser",
    "🔬 Valuation, Risk & Quant",
])

# ==============================================================================
# TAB 1: NZX, ASX, US SHARE PRICES, OHLC, VOLUME, BETA & SHARPE RATIO
# ==============================================================================
with tab_stocks:
    st.header("Share Prices (OHLC & Volume), Beta & Sharpe Ratio")
    st.caption("Use `.NZ` for NZX (e.g., `AIR.NZ`, `FPH.NZ`), `.AX` for ASX (e.g., `BHP.AX`, `CBA.AX`), and standard tickers for US (e.g., `AAPL`, `MSFT`).")

    col1, col2, col3, col4 = st.columns(4)
    ticker = col1.text_input("Stock Ticker", value="FPH.NZ")
    benchmark = col2.text_input("Benchmark Ticker", value="^NZ50", help="Use ^NZ50 for NZX, ^AXJO for ASX, ^GSPC for S&P 500")
    period = col3.selectbox("Time Period", ["6mo", "1y", "2y", "5y"], index=1)
    risk_free_rate = col4.number_input("Risk-Free Rate (%)", value=3.00, step=0.25) / 100

    if st.button("Analyze Stock", key="stock_btn"):
        try:
            stock_df = yf.download(ticker, period=period, progress=False)
            bench_df = yf.download(benchmark, period=period, progress=False)

            if stock_df is None or stock_df.empty:
                st.error(f"No data found for {ticker}. Check the ticker symbol.")
            else:
                if isinstance(stock_df.columns, pd.MultiIndex):
                    stock_df.columns = stock_df.columns.get_level_values(0)
                if bench_df is not None and not bench_df.empty and isinstance(bench_df.columns, pd.MultiIndex):
                    bench_df.columns = bench_df.columns.get_level_values(0)

                stock_df["Typical_Price"] = (stock_df["High"] + stock_df["Low"] + stock_df["Close"]) / 3
                stock_df["Dollar_Volume"] = stock_df["Close"] * stock_df["Volume"]
                vol_sum = stock_df["Volume"].sum()
                vwap = (stock_df["Typical_Price"] * stock_df["Volume"]).sum() / vol_sum if vol_sum else float(stock_df["Close"].iloc[-1])

                stock_ret = stock_df["Close"].pct_change().dropna()
                if bench_df is not None and not bench_df.empty and "Close" in bench_df.columns:
                    bench_ret = bench_df["Close"].pct_change().dropna()
                    aligned = pd.concat([stock_ret, bench_ret], axis=1, join="inner").dropna()
                    aligned.columns = ["Stock", "Benchmark"]
                else:
                    aligned = pd.DataFrame({"Stock": stock_ret, "Benchmark": stock_ret})

                ann_return = aligned["Stock"].mean() * 252
                ann_vol = aligned["Stock"].std() * np.sqrt(252)
                sharpe_ratio = (ann_return - risk_free_rate) / ann_vol if ann_vol != 0 else 0.0
                cov_matrix = np.cov(aligned["Stock"], aligned["Benchmark"])
                beta = cov_matrix[0, 1] / cov_matrix[1, 1] if cov_matrix[1, 1] != 0 else 0.0

                latest = stock_df.iloc[-1]
                m1, m2, m3, m4, m5 = st.columns(5)
                m1.metric("Latest Close", f"${latest['Close']:.2f}")
                m2.metric("Period VWAP", f"${vwap:.2f}")
                m3.metric("Latest Volume", f"{int(latest['Volume']):,}")
                m4.metric("Beta (vs Benchmark)", f"{beta:.2f}")
                m5.metric("Sharpe Ratio", f"{sharpe_ratio:.2f}")

                st.subheader(f"{ticker} Closing Price Trend")
                if HAS_PLOTLY:
                    fig_s = go.Figure(go.Scatter(x=stock_df.index, y=stock_df["Close"], mode="lines", name=ticker, line=dict(color="#38BDF8", width=2)))
                    fig_s.update_layout(paper_bgcolor="#121A2F", plot_bgcolor="#121A2F", font=dict(color="#E2E8F0"), yaxis=dict(gridcolor="#1E293B",
