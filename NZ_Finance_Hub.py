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

# ── Page Config & Mind-Map Light Theme ────────────────────────────────────────
st.set_page_config(
    page_title="NZ & Global Financial Hub",
    page_icon="🏡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    [data-testid="stAppViewContainer"],
    [data-testid="stHeader"],
    .stApp {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
    }
    section[data-testid="stSidebar"] {
        background-color: #F8FAFC !important;
        border-right: 1px solid #CBD5E1 !important;
    }
    button[data-baseweb="tab"] {
        color: #334155 !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        color: #1D4ED8 !important;
        border-bottom-color: #D96B43 !important;
    }
    .hero-box {
        background: linear-gradient(135deg, #FFFFFF 0%, #F8FAFC 100%) !important;
        border: 2px solid #1D4ED8 !important;
        border-radius: 16px;
        padding: 22px 26px;
        margin-bottom: 18px;
    }
    .kpi-card {
        background-color: #FFFFFF !important;
        border: 1.5px solid #D96B43 !important;
        border-radius: 14px;
        padding: 15px 16px;
        text-align: center;
    }
    .kpi-label {
        font-size: 0.78rem;
        color: #475569 !important;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .kpi-value {
        font-size: 1.45rem;
        font-weight: 700;
        color: #0F172A !important;
        margin-top: 4px;
    }
    .kpi-sub { font-size: 0.76rem; color: #1D4ED8 !important; margin-top: 4px; }
    .panel-box {
        background-color: #F8FAFC !important;
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 14px;
        padding: 16px 18px;
        margin-bottom: 12px;
    }
    .info-card {
        background-color: #F8FAFC !important;
        border: 1px dashed #93C5FD !important;
        border-left: 4px solid #1D4ED8 !important;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 12px;
        color: #0F172A !important;
    }
    .warn-card {
        background-color: #FFF7ED !important;
        border: 1px dashed #E08A70 !important;
        border-left: 4px solid #D96B43 !important;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 12px;
        color: #0F172A !important;
    }
    .good-card {
        background-color: #F0FDF4 !important;
        border: 1px dashed #86EFAC !important;
        border-left: 4px solid #15803D !important;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 12px;
        color: #0F172A !important;
    }
    .footer {
        text-align: center;
        color: #475569 !important;
        font-size: 0.85rem;
        padding: 22px 0 10px 0;
        border-top: 1px solid #CBD5E1 !important;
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
    <h1 style="margin:0; font-size:1.95rem; color:#0F172A;">🏡 NZ &amp; Global Financial Analytics Dashboard</h1>
    <p style="margin:6px 0 0 0; color:#334155;">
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
                    fig_s = go.Figure(go.Scatter(x=stock_df.index, y=stock_df["Close"], mode="lines", name=ticker, line=dict(color="#1D4ED8", width=2)))
                    fig_s.update_layout(paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", font=dict(color="#0F172A"), yaxis=dict(gridcolor="#E2E8F0", tickprefix="$"), xaxis=dict(gridcolor="#E2E8F0"))
                    st.plotly_chart(fig_s, use_container_width=True)
                else:
                    st.line_chart(stock_df["Close"])

                st.subheader("Recent OHLC & Volume-Price Data")
                display_df = stock_df[["Open", "High", "Low", "Close", "Volume", "Dollar_Volume"]].tail(10).sort_index(ascending=False)
                st.dataframe(display_df.style.format({
                    "Open": "${:.2f}", "High": "${:.2f}", "Low": "${:.2f}",
                    "Close": "${:.2f}", "Volume": "{:,.0f}", "Dollar_Volume": "${:,.0f}",
                }), use_container_width=True)
        except Exception as e:
            st.error(f"Error fetching market data: {e}")

# ==============================================================================
# TAB 2: FINANCIAL CALCULATOR SUITE
# ==============================================================================
with tab_calcs:
    st.header("🧮 Financial Calculator Suite")
    calc_mode = st.radio(
        "Select Financial Calculator",
        [
            "📈 Future Value & Compound Interest",
            "🏠 Loan / Mortgage EMI Calculator",
            "💸 Yearly Inflation & Purchasing Power",
            "⏳ Present Value (PV) & Discounting",
        ],
        horizontal=True,
    )
    st.divider()

    if calc_mode == "📈 Future Value & Compound Interest":
        c1, c2 = st.columns([1, 1.4])
        with c1:
            pv = st.number_input("Initial Principal ($)", value=10000.0, step=500.0)
            pmt = st.number_input("Regular Contribution ($)", value=500.0, step=50.0)
            contrib_freq = st.selectbox("Contribution Frequency", ["Monthly (12/yr)", "Fortnightly (26/yr)", "Weekly (52/yr)", "Annually (1/yr)"])
            comp_freq = st.selectbox("Compounding Frequency", ["Monthly (12/yr)", "Quarterly (4/yr)", "Semi-Annually (2/yr)", "Annually (1/yr)", "Daily (365/yr)"])
            c_rate = st.number_input("Annual Interest / Return Rate (%)", value=8.0, step=0.25) / 100
            years = st.number_input("Investment Period (Years)", value=15, min_value=1, max_value=50)
            timing = st.radio("Deposit Timing", ["End of Period (Ordinary)", "Beginning of Period (Annuity Due)"], horizontal=True)

        freq_map = {"Monthly (12/yr)": 12, "Fortnightly (26/yr)": 26, "Weekly (52/yr)": 52, "Quarterly (4/yr)": 4, "Semi-Annually (2/yr)": 2, "Annually (1/yr)": 1, "Daily (365/yr)": 365}
        p_per_yr, c_per_yr = freq_map[contrib_freq], freq_map[comp_freq]
        when = 1 if "Beginning" in timing else 0
        eff_rate = (1 + c_rate / c_per_yr) ** (c_per_yr / p_per_yr) - 1 if c_rate > 0 else 0

        schedule, balance, total_principal = [], pv, pv
        for yr in range(1, years + 1):
            for _ in range(p_per_yr):
                balance = (balance + pmt) * (1 + eff_rate) if when == 1 else balance * (1 + eff_rate) + pmt
                total_principal += pmt
            schedule.append({"Year": yr, "Total Principal ($)": round(total_principal, 2), "Compound Interest ($)": round(balance - total_principal, 2), "Ending Balance ($)": round(balance, 2)})
        sched_df = pd.DataFrame(schedule)

        with c2:
            m1, m2, m3 = st.columns(3)
            m1.metric("Future Value (FV)", f"${sched_df['Ending Balance ($)'].iloc[-1]:,.2f}")
            m2.metric("Total Principal Paid", f"${total_principal:,.2f}")
            m3.metric("Total Compound Interest", f"${sched_df['Compound Interest ($)'].iloc[-1]:,.2f}")
            st.line_chart(sched_df.set_index("Year")[["Total Principal ($)", "Ending Balance ($)"]])

    elif calc_mode == "🏠 Loan / Mortgage EMI Calculator":
        c1, c2 = st.columns([1, 1.4])
        with c1:
            l_amt = st.number_input("Loan Principal Amount ($)", value=500000.0, step=10000.0)
            l_rate = st.number_input("Annual Interest Rate (%)", value=5.75, step=0.10) / 100
            l_yrs = st.number_input("Loan Term (Years)", value=30, min_value=1, max_value=40)
            repay_freq = st.selectbox("Repayment Frequency", ["Monthly", "Fortnightly", "Weekly"], key="emi_freq")
            extra_p = st.number_input("Extra Payment per Period ($)", value=0.0, step=50.0)

        p_yr = {"Monthly": 12, "Fortnightly": 26, "Weekly": 52}[repay_freq]
        r_per, n_tot = l_rate / p_yr, l_yrs * p_yr
        base_emi = l_amt * (r_per * (1 + r_per) ** n_tot) / ((1 + r_per) ** n_tot - 1) if r_per > 0 else l_amt / n_tot
        actual_pmt = base_emi + extra_p

        bal, tot_int, elapsed, amort = l_amt, 0.0, 0, []
        yr_i = yr_p = 0.0
        while bal > 0.01 and elapsed < n_tot:
            elapsed += 1
            ich = bal * r_per
            ppd = min(bal, actual_pmt - ich)
            if ppd <= 0:
                break
            bal -= ppd
            tot_int += ich
            yr_i += ich
            yr_p += ppd
            if elapsed % p_yr == 0 or bal <= 0.01:
                amort.append({"Year": (elapsed - 1) // p_yr + 1, "Principal Paid ($)": round(yr_p, 2), "Interest Paid ($)": round(yr_i, 2), "Remaining Balance ($)": round(max(0.0, bal), 2)})
                yr_i = yr_p = 0.0
        amort_df = pd.DataFrame(amort)

        with c2:
            m1, m2, m3 = st.columns(3)
            m1.metric(f"{repay_freq} EMI", f"${actual_pmt:,.2f}")
            m2.metric("Total Interest Payable", f"${tot_int:,.2f}")
            m3.metric("Total Repayment", f"${(l_amt + tot_int):,.2f}")
            st.bar_chart(amort_df.set_index("Year")[["Principal Paid ($)", "Interest Paid ($)"]])

    elif calc_mode == "💸 Yearly Inflation & Purchasing Power":
        c1, c2 = st.columns([1, 1.4])
        with c1:
            curr_amt = st.number_input("Current Cash / Expense Amount ($)", value=100000.0, step=1000.0)
            inf_rate = st.number_input("Expected Annual Inflation Rate (%)", value=3.7, step=0.1) / 100
            inf_yrs = st.number_input("Number of Years", value=10, min_value=1, max_value=50, key="inf_yrs")
        inf_df = pd.DataFrame([{
            "Year": y,
            "Future Cost Equivalent ($)": round(curr_amt * ((1 + inf_rate) ** y), 2),
            "Purchasing Power in Today's $": round(curr_amt / ((1 + inf_rate) ** y), 2),
            "Cumulative Inflation (%)": round(((1 + inf_rate) ** y - 1) * 100, 2),
        } for y in range(1, inf_yrs + 1)])
        with c2:
            m1, m2, m3 = st.columns(3)
            m1.metric(f"Cost in {inf_yrs} Years", f"${inf_df['Future Cost Equivalent ($)'].iloc[-1]:,.2f}")
            m2.metric("Today's Purchasing Power", f"${inf_df['Purchasing Power in Today\'s $'].iloc[-1]:,.2f}")
            m3.metric("Cumulative Price Rise", f"{inf_df['Cumulative Inflation (%)'].iloc[-1]:.1f}%")
            st.line_chart(inf_df.set_index("Year")[["Future Cost Equivalent ($)", "Purchasing Power in Today's $"]])

    elif calc_mode == "⏳ Present Value (PV) & Discounting":
        c1, c2 = st.columns(2)
        with c1:
            fv_goal = st.number_input("Future Lump Sum Target ($)", value=250000.0, step=5000.0)
            ann_pmt = st.number_input("Plus Annual Cash Flow Received ($/yr)", value=0.0, step=1000.0)
            disc_rate = st.number_input("Discount Rate / Required Return (%)", value=7.5, step=0.25) / 100
            pv_years = st.number_input("Time Horizon (Years)", value=10, min_value=1, max_value=50, key="pv_horizon")
        pv_lump = fv_goal / ((1 + disc_rate) ** pv_years)
        pv_annuity = ann_pmt * ((1 - (1 + disc_rate) ** (-pv_years)) / disc_rate) if disc_rate > 0 else ann_pmt * pv_years
        with c2:
            st.metric("Total Present Value (PV) Today", f"${pv_lump + pv_annuity:,.2f}")
            st.info(f"PV of Lump Sum: **${pv_lump:,.2f}** · PV of Annuity: **${pv_annuity:,.2f}**")

# ==============================================================================
# TAB 3: NZ INCOME TAX (PAYE, ACC & KIWISAVER)
# ==============================================================================
with tab_tax:
    st.header("New Zealand Income Tax & Take-Home Pay Calculator")
    st.caption("NZ progressive income tax brackets (10.5% to 39%) + ACC Earners' Levy (1.60% up to cap).")
    tc1, tc2 = st.columns(2)
    with tc1:
        gross_income = st.number_input("Annual Gross Salary (NZD)", value=85000.0, step=1000.0)
        ks_rate = st.selectbox("KiwiSaver Employee Contribution", [0.0, 0.03, 0.04, 0.06, 0.08, 0.10], index=1, format_func=lambda x: f"{int(x*100)}%")
        has_sl = st.checkbox("Include Student Loan Repayment (12% over $24,128 threshold)")

    brackets = [(15600, 0.105), (53500, 0.175), (78100, 0.300), (180000, 0.330), (float("inf"), 0.390)]
    tax, prev_limit = 0.0, 0.0
    for limit, rate in brackets:
        if gross_income > prev_limit:
            tax += (min(gross_income, limit) - prev_limit) * rate
            prev_limit = limit
    acc_levy = min(gross_income, 142283.0) * 0.016
    ks_ded = gross_income * ks_rate
    sl_ded = max(0.0, (gross_income - 24128.0) * 0.12) if has_sl else 0.0
    net_ann = gross_income - tax - acc_levy - ks_ded - sl_ded

    with tc2:
        tax_df = pd.DataFrame({
            "Item": ["Gross Income", "PAYE Income Tax", "ACC Earners' Levy", "KiwiSaver Deduction", "Student Loan", "Net Take-Home Pay"],
            "Annual (NZD)": [gross_income, -tax, -acc_levy, -ks_ded, -sl_ded, net_ann],
            "Fortnightly (NZD)": [x / 26 for x in [gross_income, -tax, -acc_levy, -ks_ded, -sl_ded, net_ann]],
            "Weekly (NZD)": [x / 52 for x in [gross_income, -tax, -acc_levy, -ks_ded, -sl_ded, net_ann]],
        })
        st.dataframe(tax_df.style.format({"Annual (NZD)": "${:,.2f}", "Fortnightly (NZD)": "${:,.2f}", "Weekly (NZD)": "${:,.2f}"}), use_container_width=True)

# ==============================================================================
# TAB 4: LIVE SCRAPED FOREX & REMITTANCE (SELLING RATES + NPR CROSS-RATE)
# ==============================================================================
with tab_fx:
    st.header("💱 Live Forex & NZ Remittance Comparison (Selling Rates)")
    fc1, fc2, fc3 = st.columns([2, 2, 1])
    nzd_amount = fc1.number_input("Amount to Send (NZD)", value=1000.0, step=100.0)
    target_curr = fc2.selectbox("Target Currency", ["NPR", "USD", "AUD", "GBP", "EUR", "INR", "PHP"])
    with fc3:
        st.write("")
        st.write("")
        if st.button("🔄 Refresh FX"):
            _yf_last_close.clear()
            get_mid_fx_rate.clear()
            scrape_selling_rate.clear()

    with st.spinner(f"Fetching NZD -> {target_curr} rates..."):
        mid_rate, mid_source = get_mid_fx_rate(target_curr)
        if mid_rate is None:
            st.error(f"Could not fetch mid-market rate for NZD/{target_curr}. Try another currency or refresh.")
        else:
            lotus_rate, lotus_status = scrape_selling_rate("https://lotusfx.com", target_curr)
            no1_rate, no1_status = scrape_selling_rate("https://no1currency.co.nz", target_curr)

            lotus_sell = lotus_rate if lotus_rate is not None else mid_rate * (1 - 0.024)
            no1_sell = no1_rate if no1_rate is not None else mid_rate * (1 - 0.027)

            providers = [
                {"Provider": "Mid-Market Interbank (Benchmark)", "Rate": mid_rate, "Fee (NZD)": 0.0, "Source": mid_source, "URL": "https://wise.com"},
                {"Provider": "Wise (Selling Est. - Low Fee)", "Rate": mid_rate * (1 - 0.004), "Fee (NZD)": 6.50, "Source": "Mid - 0.40%", "URL": "https://wise.com"},
                {"Provider": "Lotus FX NZ (Selling Rate)", "Rate": lotus_sell, "Fee (NZD)": 0.0, "Source": lotus_status, "URL": "https://lotusfx.com"},
                {"Provider": "No. 1 Currency NZ (Selling Rate)", "Rate": no1_sell, "Fee (NZD)": 0.0, "Source": no1_status, "URL": "https://no1currency.co.nz"},
                {"Provider": "Major NZ Bank (Selling Est. TT)", "Rate": mid_rate * (1 - 0.035), "Fee (NZD)": 15.0, "Source": "Mid - 3.50%", "URL": "https://moneyhub.co.nz"},
            ]
            rows = [{
                "Provider": p["Provider"],
                f"Selling Rate (1 NZD = {target_curr})": f"{p['Rate']:.4f}",
                "Fee (NZD)": f"${p['Fee (NZD)']:.2f}",
                f"Recipient Gets ({target_curr})": f"{max(0.0, nzd_amount - p['Fee (NZD)']) * p['Rate']:,.2f}",
                "Data Status": p["Source"],
                "Official Rate Board": p["URL"],
            } for p in providers]

            st.dataframe(
                pd.DataFrame(rows),
                column_config={"Official Rate Board": st.column_config.LinkColumn("Official Rate Board")},
                use_container_width=True,
            )
            st.caption(
                "Lotus FX online rates are often under maintenance and No. 1 Currency frequently blocks direct scraping, so selling-rate spread fallbacks are used automatically. "
                "For NZD → NPR, verify final payout against NRB/agent board rates before sending."
            )

# ==============================================================================
# TAB 5: KIWISAVER & MANAGED FUNDS
# ==============================================================================
with tab_ks:
    st.header("🏦 KiwiSaver & Managed Funds Comparison Matrix")
    ks_data = pd.DataFrame([
        {"Provider & Fund": "Simplicity Growth KiwiSaver", "Type": "Passive / Index", "Growth Assets": "80%", "Annual Fee": "0.25%", "5-Yr Avg Return (p.a.)": "8.9%"},
        {"Provider & Fund": "Kernel High Growth KiwiSaver", "Type": "Passive / Index", "Growth Assets": "98%", "Annual Fee": "0.25%", "5-Yr Avg Return (p.a.)": "10.2%"},
        {"Provider & Fund": "Milford Active Growth KiwiSaver", "Type": "Active", "Growth Assets": "78%", "Annual Fee": "1.05%", "5-Yr Avg Return (p.a.)": "9.6%"},
        {"Provider & Fund": "Generate Focused Growth", "Type": "Active", "Growth Assets": "80%", "Annual Fee": "1.19%", "5-Yr Avg Return (p.a.)": "9.1%"},
        {"Provider & Fund": "ANZ Growth KiwiSaver", "Type": "Active / Bank", "Growth Assets": "80%", "Annual Fee": "0.95%", "5-Yr Avg Return (p.a.)": "7.8%"},
        {"Provider & Fund": "Milford Aggressive Managed Fund", "Type": "Non-KiwiSaver Fund", "Growth Assets": "95%", "Annual Fee": "1.15%", "5-Yr Avg Return (p.a.)": "11.1%"},
        {"Provider & Fund": "Smartshares US 500 ETF (USF.NZ)", "Type": "NZX Listed ETF", "Growth Assets": "100%", "Annual Fee": "0.34%", "5-Yr Avg Return (p.a.)": "13.4%"},
    ])
    fund_filter = st.multiselect("Filter by Fund Type", ks_data["Type"].unique(), default=ks_data["Type"].unique())
    st.dataframe(ks_data[ks_data["Type"].isin(fund_filter)], use_container_width=True)
    st.markdown("👉 Cross-check audited quarterly figures on [Sorted Smart Investor](https://sorted.org.nz).")

# ==============================================================================
# TAB 6: CENTRAL BANK OCR & CPI INFLATION
# ==============================================================================
with tab_macro:
    h_col, b_col = st.columns([4, 1])
    h_col.header("🏛️ Central Bank Policy Rates & Inflation (NZ, AU, US)")
    with b_col:
        st.write("")
        if st.button("🔄 Refresh Data"):
            scrape_macro_indicators.clear()

    with st.spinner("Fetching latest OCR and CPI inflation figures..."):
        macro = scrape_macro_indicators()

    st.subheader("1. Central Bank Policy Rates (OCR / Cash Rate)")
    r1, r2, r3 = st.columns(3)
    r1.metric("New Zealand (RBNZ OCR)", macro["NZ"]["ocr"], macro["NZ"]["ocr_note"], delta_color="off")
    r2.metric("Australia (RBA Cash Rate)", macro["AU"]["ocr"], macro["AU"]["ocr_note"], delta_color="off")
    r3.metric("United States (Fed Funds)", macro["US"]["ocr"], macro["US"]["ocr_note"], delta_color="off")

    st.divider()
    st.subheader("2. Annual Consumer Price Inflation (CPI YoY)")
    i1, i2, i3 = st.columns(3)
    i1.metric("New Zealand Inflation", macro["NZ"]["cpi"], macro["NZ"]["cpi_note"], delta_color="off")
    i2.metric("Australia Inflation", macro["AU"]["cpi"], macro["AU"]["cpi_note"], delta_color="off")
    i3.metric("United States Inflation", macro["US"]["cpi"], macro["US"]["cpi_note"], delta_color="off")

# ==============================================================================
# TAB 7: MORTGAGE ADVISER (CONTROLS & LVR/DTI DISPLAYED IN-TAB)
# ==============================================================================
with tab_mortgage:
    st.header("🏡 NZ Mortgage Adviser Suite")
    ctrl_col, main_col = st.columns([1.05, 2.35], gap="large")

    with ctrl_col:
        st.markdown('<div class="panel-box">', unsafe_allow_html=True)
        st.markdown("### ⚙️ Mortgage Controls")
        property_value = st.number_input("Property Value (NZ$)", 100_000, 5_000_000, 1_000_000, 25_000, key="adv_prop_val")
        deposit_amount = st.number_input("Deposit / Equity (NZ$)", 0, property_value, 100_000, 10_000, key="adv_deposit")
        loan_amount = max(0, property_value - deposit_amount)
        st.markdown(f"**Loan Amount:** `NZ${loan_amount:,.0f}`")

        m_annual_rate = st.slider("Interest Rate (% p.a.)", 2.0, 10.0, 4.99, 0.05, key="adv_rate")
        m_term_years = st.slider("Loan Term (Years)", 5, 30, 30, 1, key="adv_term")
        m_freq = st.selectbox("Repayment Frequency", ["Monthly", "Fortnightly", "Weekly"], index=1, key="adv_freq")
        m_extra_pmt = st.number_input("Extra Repayment / Period (NZ$)", 0, 10_000, 100, 25, key="adv_extra")

        st.markdown("---")
        st.markdown("### 🧾 LVR & DTI Check")
        buyer_type = st.radio("Buyer Type", ["Owner-Occupier", "Residential Investor"], index=1, horizontal=True, key="adv_buyer")
        is_new_build = st.checkbox("New Build (LVR exemption)", value=False, key="adv_new_build")
        household_income = st.number_input("Gross Annual Income (NZ$)", 20_000, 1_500_000, 140_000, 5_000, key="adv_income")
        existing_debt = st.number_input("Other Existing Debt (NZ$)", 0, 5_000_000, 0, 10_000, key="adv_debt")
        st.caption("LVR = Loan ÷ Property Value. Raw DTI = (Loan + Other Debt) ÷ Gross Income.")
        st.markdown("</div>", unsafe_allow_html=True)

    base_pmt, df_base, yrs_base, int_base = build_schedule(loan_amount, m_annual_rate, m_term_years, 0.0, m_freq)
    _, df_extra, yrs_extra, int_extra = build_schedule(loan_amount, m_annual_rate, m_term_years, float(m_extra_pmt), m_freq)
    interest_saved = max(0.0, int_base - int_extra)
    years_saved = max(0.0, yrs_base - yrs_extra)
    lvr = (loan_amount / property_value * 100.0) if property_value > 0 else 0.0
    dti = ((loan_amount + existing_debt) / household_income) if household_income > 0 else 0.0
    lvr_limit = 80.0 if buyer_type == "Owner-Occupier" else 70.0
    lvr_color = "#15803D" if (is_new_build or lvr <= lvr_limit) else "#D96B43"

    with main_col:
        k1, k2, k3, k4 = st.columns(4)
        k1.markdown(f'<div class="kpi-card"><div class="kpi-label">Min {m_freq} Payment</div><div class="kpi-value">NZ${base_pmt:,.0f}</div><div class="kpi-sub">{m_annual_rate:.2f}% · {m_term_years} yrs</div></div>', unsafe_allow_html=True)
        k2.markdown(f'<div class="kpi-card"><div class="kpi-label">Total Interest</div><div class="kpi-value">NZ${int_base:,.0f}</div><div class="kpi-sub">Standard schedule</div></div>', unsafe_allow_html=True)
        k3.markdown(f'<div class="kpi-card"><div class="kpi-label">Interest Saved</div><div class="kpi-value" style="color:#15803D;">NZ${interest_saved:,.0f}</div><div class="kpi-sub">{years_saved:.1f} yrs shaved</div></div>', unsafe_allow_html=True)
        k4.markdown(f'<div class="kpi-card"><div class="kpi-label">LVR | DTI</div><div class="kpi-value" style="color:{lvr_color};">{lvr:.1f}% | {dti:.1f}x</div><div class="kpi-sub">Deposit {(100-lvr):.1f}%</div></div>', unsafe_allow_html=True)

        st.write("")
        mt1, mt2, mt3 = st.tabs(["Charts & CSV", "Rate Stress Test", "LVR & DTI Check"])
        with mt1:
            c1, c2 = st.columns(2)
            with c1:
                if HAS_PLOTLY:
                    fig_bal = go.Figure()
                    fig_bal.add_trace(go.Scatter(x=df_base["Year"], y=df_base["Balance"], mode="lines", name="Standard", line=dict(color="#64748B", dash="dash")))
                    fig_bal.add_trace(go.Scatter(x=df_extra["Year"], y=df_extra["Balance"], mode="lines", name="+Extra", line=dict(color="#1D4ED8", width=3)))
                    fig_bal.update_layout(title="Remaining Balance", paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", font=dict(color="#0F172A"), yaxis=dict(gridcolor="#E2E8F0", tickprefix="$"), xaxis=dict(gridcolor="#E2E8F0"))
                    st.plotly_chart(fig_bal, use_container_width=True)
                else:
                    st.line_chart(pd.DataFrame({"Standard": df_base.set_index("Year")["Balance"], "+Extra": df_extra.set_index("Year")["Balance"]}))
            with c2:
                df_yr = df_extra.assign(WholeYear=np.ceil(df_extra["Year"]).astype(int)).groupby("WholeYear", as_index=False)[["Principal", "Interest"]].sum()
                if HAS_PLOTLY:
                    fig_mix = go.Figure()
                    fig_mix.add_trace(go.Bar(x=df_yr["WholeYear"], y=df_yr["Principal"], name="Principal", marker_color="#1D4ED8"))
                    fig_mix.add_trace(go.Bar(x=df_yr["WholeYear"], y=df_yr["Interest"], name="Interest", marker_color="#D96B43"))
                    fig_mix.update_layout(title="Annual Principal vs. Interest", barmode="stack", paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", font=dict(color="#0F172A"), yaxis=dict(gridcolor="#E2E8F0", tickprefix="$"), xaxis=dict(gridcolor="#E2E8F0"))
                    st.plotly_chart(fig_mix, use_container_width=True)
                else:
                    st.bar_chart(df_yr.set_index("WholeYear")[["Principal", "Interest"]])

            summary_df = df_extra.assign(YearInt=np.ceil(df_extra["Year"]).astype(int)).groupby("YearInt", as_index=False).agg(
                Principal=("Principal", "sum"), Interest=("Interest", "sum"), Ending_Balance=("Balance", "last")
            )
            st.download_button("Download Amortization CSV", summary_df.to_csv(index=False).encode("utf-8"), "mortgage_schedule.csv", "text/csv")

        with mt2:
            shocks = [-0.50, -0.25, 0.0, 0.25, 0.50, 1.00, 1.50]
            rows = []
            for s in shocks:
                r_test = max(0.5, m_annual_rate + s)
                pmt_t, _, _, tot_i = build_schedule(loan_amount, r_test, m_term_years, 0.0, m_freq)
                rows.append({"Shock": f"{s:+.2f}%", "Rate": r_test, "Payment": pmt_t, "Diff": pmt_t - base_pmt, "Total Interest": tot_i})
            st.dataframe(pd.DataFrame(rows).style.format({"Rate": "{:.2f}%", "Payment": "${:,.0f}", "Diff": "${:+,.0f}", "Total Interest": "${:,.0f}"}), use_container_width=True)

        with mt3:
            max_dti = 6.0 if buyer_type == "Owner-Occupier" else 7.0
            ca, cb = st.columns(2)
            ca.markdown(f'<div class="{"good-card" if (is_new_build or lvr <= lvr_limit) else "warn-card"}"><strong>LVR: {lvr:.1f}%</strong><br>Standard {buyer_type} cap: {lvr_limit:.0f}% (new builds exempt).</div>', unsafe_allow_html=True)
            cb.markdown(f'<div class="{"good-card" if dti <= max_dti else "warn-card"}"><strong>DTI: {dti:.2f}x</strong><br>Typical {buyer_type} guideline: {max_dti:.0f}x gross income.</div>', unsafe_allow_html=True)

# ==============================================================================
# TAB 8: VALUATION, CREDIT, DERIVATIVES, MONTE CARLO & LIBRARY
# ==============================================================================
with tab_quant:
    st.header("🔬 Valuation, Credit Risk, Derivatives & Reading Shelves")
    qt1, qt2, qt3, qt4 = st.tabs(["DCF & Leverage", "Credit, IRB & Market Risk", "Options, Forward & MC", "Tools & Reading"])

    with qt1:
        c1, c2, c3 = st.columns(3)
        fcf5 = c1.number_input("Year 5 FCF ($M)", value=104.5, step=5.0)
        wacc = c2.slider("WACC (%)", 5.0, 14.0, 8.0, 0.25) / 100
        g = c3.slider("Terminal Growth g (%)", 0.5, 5.0, 2.5, 0.25) / 100
        if wacc > g:
            st.metric("Terminal Value (Gordon Growth)", f"${fcf5 * (1 + g) / (wacc - g):,.1f}M")
        l1, l2, l3 = st.columns(3)
        d_sales = l1.slider("Sales Change (%)", -20.0, 30.0, 10.0, 1.0)
        dol = l2.number_input("DOL", 0.5, 6.0, 2.0, 0.25)
        dfl = l3.number_input("DFL", 0.5, 6.0, 1.5, 0.25)
        st.write(f"Implied **%Δ EBIT:** `{d_sales * dol:+.1f}%` · **%Δ EBT (DCL):** `{d_sales * dol * dfl:+.1f}%`")

    with qt2:
        c1, c2, c3, c4 = st.columns(4)
        ead = c1.number_input("EAD ($M)", 1.0, 500.0, 100.0, 5.0)
        pd_val = c2.number_input("PD (%)", 0.1, 25.0, 2.0, 0.1) / 100
        lgd = c3.number_input("LGD (%)", 5.0, 100.0, 45.0, 1.0) / 100
        ma = c4.number_input("Maturity Adj (MA)", 0.5, 2.5, 1.0, 0.05)
        el = pd_val * lgd * ead
        a_w = (1.0 - math.exp(-50.0 * pd_val)) / max(1e-9, (1.0 - math.exp(-50.0)))
        corr_r = 0.12 * a_w + 0.24 * (1.0 - a_w)
        st.metric("Expected Loss (EL)", f"${el:,.2f}M")
        st.caption(f"Asset correlation proxy R={corr_r*100:.1f}% · RWA proxy=${max(0.0, lgd * corr_r * ma) * 12.5 * ead:,.1f}M")
        st.dataframe(pd.DataFrame(RISK_MATRIX, columns=["Asset Class", "Market Risk Metrics"]), use_container_width=True, hide_index=True)

    with qt3:
        r1, r2 = st.columns(2)
        s1 = r1.number_input("1Y Spot Rate (%)", 0.0, 20.0, 6.0, 0.1) / 100
        s2 = r2.number_input("2Y Spot Rate (%)", 0.0, 20.0, 6.5, 0.1) / 100
        st.metric("Implied 1Y Forward Rate (1Y1Y)", f"{((((1 + s2) ** 2) / (1 + s1)) - 1) * 100:.2f}%")
        o1, o2, o3 = st.columns(3)
        strike = o1.number_input("Option Strike K", 50.0, 150.0, 100.0, 1.0)
        prem = o2.number_input("Option Premium", 0.0, 30.0, 5.0, 0.5)
        vol_mc = o3.slider("MC Volatility σ (%)", 5.0, 60.0, 20.0, 1.0) / 100
        grid = np.linspace(50.0, 150.0, 101)
        st.line_chart(pd.DataFrame({"S_T": grid, "Call P&L": np.maximum(grid - strike, 0) - prem, "Put P&L": np.maximum(strike - grid, 0) - prem}).set_index("S_T"))
        rng = np.random.default_rng(42)
        pay_mc = np.maximum(100.0 * np.exp(-0.5 * vol_mc**2 + vol_mc * rng.standard_normal(25000)) - strike, 0.0)
        st.caption(f"Monte Carlo (25k paths) undiscounted call payoff mean: **${pay_mc.mean():.2f}**")

    with qt4:
        q = st.text_input("Filter tools & agents", placeholder="e.g., filings, risk, DCF")
        rows_t = [{"Type": "Tool", "Group": c, "Name": n, "Notes": u} for c, n, u in TOOLS_DIRECTORY if q.lower() in (c + n + u).lower()]
        rows_a = [{"Type": "Agent", "Group": g_name, "Name": r_name, "Notes": "Workflow role"} for g_name, r_name in AGENT_ROLES if q.lower() in (g_name + r_name).lower()]
        st.dataframe(pd.DataFrame(rows_t + rows_a), use_container_width=True, hide_index=True)
        st.dataframe(pd.DataFrame(QUANT_MODELS, columns=["Category", "Models", "Role"]), use_container_width=True, hide_index=True)
        st.dataframe(pd.DataFrame(BOOK_SHELVES, columns=["Shelf", "Curated Titles"]), use_container_width=True, hide_index=True)

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="footer">
    Educational &amp; planning tool only — not formal personalised financial advice. Always verify terms with a licensed NZ Financial Adviser.<br>
    <strong>© 2026 Rajesh</strong>
</div>
""", unsafe_allow_html=True)
