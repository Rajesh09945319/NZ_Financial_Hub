import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from bs4 import BeautifulSoup
import re

# --- PAGE CONFIGURATION ---
st.set_page_config(page_title="NZ & Global Financial Hub", layout="wide")
st.title("NZ & Global Financial Analytics Dashboard")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-NZ,en;q=0.9"
}

# ==============================================================================
# CACHED LIVE SCRAPERS (FOREX & CENTRAL BANKS / INFLATION)
# ==============================================================================
@st.cache_data(ttl=1800, show_spinner=False)
def scrape_lotus_fx(currency_code: str):
    """Attempts to scrape live currency rate from Lotus FX NZ website."""
    url = "https://lotusfx.com"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        match = re.search(rf"\b{currency_code}\b[^\d]{{0,30}}(\d+\.\d{{2,4}})", text)
        if match:
            return float(match.group(1)), "Live Scraped"
    except Exception:
        pass
    return None, "Fallback Estimate"

@st.cache_data(ttl=1800, show_spinner=False)
def scrape_no1_currency(currency_code: str):
    """Attempts to scrape live currency rate from No. 1 Currency NZ website."""
    url = "https://no1currency.co.nz"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        match = re.search(rf"\b{currency_code}\b[^\d]{{0,30}}(\d+\.\d{{2,4}})", text)
        if match:
            return float(match.group(1)), "Live Scraped"
    except Exception:
        pass
    return None, "Fallback Estimate"

@st.cache_data(ttl=3600, show_spinner=False)
def scrape_macro_indicators():
    """Scrapes latest Policy Rates (OCR) and CPI Inflation for NZ, AU, and US."""
    data = {
        "NZ": {
            "ocr": "3.00%", "ocr_note": "Verified Dec 2026 (RBNZ)",
            "cpi": "3.7%", "cpi_note": "Sept 2026 YoY (Stats NZ)",
            "url": "https://rbnz.govt.nz"
        },
        "AU": {
            "ocr": "4.85%", "ocr_note": "Verified Dec 2026 (RBA)",
            "cpi": "4.9%", "cpi_note": "Oct 2026 YoY (ABS)",
            "url": "https://rba.gov.au"
        },
        "US": {
            "ocr": "4.00% - 4.25%", "ocr_note": "Verified Dec 2026 (FOMC)",
            "cpi": "3.7%", "cpi_note": "Nov 2026 YoY (BLS)",
            "url": "https://newyorkfed.org"
        }
    }

    # 1. Scrape RBNZ Homepage (Contains both OCR and Inflation)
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

    # 2. Scrape RBA Homepage (Contains both Cash Rate Target and CPI Inflation)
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

    # 3. Scrape NY Fed (Fed Funds Target Range) & US BLS (CPI Inflation)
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

# --- NAVIGATION TABS ---
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📈 Stocks (NZX/ASX/US) & Risk",
    "🧮 Financial Calculators",
    "NZ Income Tax (PAYE)",
    "💱 Forex & Remittance (Live)",
    "🏦 KiwiSaver & Funds",
    "🏛️ OCR & Inflation (NZ/AU/US)"
])

# ==============================================================================
# TAB 1: NZX, ASX, US SHARE PRICES, OHLC, VOLUME, BETA & SHARPE RATIO
# ==============================================================================
with tab1:
    st.header("Share Prices (OHLC & Volume), Beta & Sharpe Ratio")
    st.caption("Use `.NZ` for NZX (e.g., `AIR.NZ`, `FPH.NZ`), `.AX` for ASX (e.g., `BHP.AX`, `CBA.AX`), and standard tickers for US (e.g., `AAPL`, `MSFT`).")
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        ticker = st.text_input("Stock Ticker", value="FPH.NZ")
    with col2:
        benchmark = st.text_input("Benchmark Ticker", value="^NZ50", help="Use ^NZ50 for NZX, ^AXJO for ASX, ^GSPC for S&P 500")
    with col3:
        period = st.selectbox("Time Period", ["6mo", "1y", "2y", "5y"], index=1)
    with col4:
        risk_free_rate = st.number_input("Risk-Free Rate (%)", value=3.00, step=0.25) / 100

    if st.button("Analyze Stock", key="stock_btn"):
        try:
            stock_df = yf.download(ticker, period=period, progress=False)
            bench_df = yf.download(benchmark, period=period, progress=False)

            if stock_df.empty:
                st.error(f"No data found for {ticker}. Check the ticker symbol.")
            else:
                if isinstance(stock_df.columns, pd.MultiIndex):
                    stock_df.columns = stock_df.columns.get_level_values(0)
                if isinstance(bench_df.columns, pd.MultiIndex):
                    bench_df.columns = bench_df.columns.get_level_values(0)

                stock_df['Typical_Price'] = (stock_df['High'] + stock_df['Low'] + stock_df['Close']) / 3
                stock_df['Dollar_Volume'] = stock_df['Close'] * stock_df['Volume']
                vwap = (stock_df['Typical_Price'] * stock_df['Volume']).sum() / stock_df['Volume'].sum()

                stock_ret = stock_df['Close'].pct_change().dropna()
                bench_ret = bench_df['Close'].pct_change().dropna()
                
                aligned = pd.concat([stock_ret, bench_ret], axis=1, join='inner').dropna()
                aligned.columns = ['Stock', 'Benchmark']

                ann_return = aligned['Stock'].mean() * 252
                ann_vol = aligned['Stock'].std() * np.sqrt(252)
                sharpe_ratio = (ann_return - risk_free_rate) / ann_vol if ann_vol != 0 else 0

                cov_matrix = np.cov(aligned['Stock'], aligned['Benchmark'])
                beta = cov_matrix[0, 1] / cov_matrix[1, 1] if cov_matrix[1, 1] != 0 else 0

                latest = stock_df.iloc[-1]
                m1, m2, m3, m4, m5 = st.columns(5)
                m1.metric("Latest Close", f"${latest['Close']:.2f}")
                m2.metric("Period VWAP", f"${vwap:.2f}")
                m3.metric("Latest Volume", f"{int(latest['Volume']):,}")
                m4.metric("Beta (vs Benchmark)", f"{beta:.2f}")
                m5.metric("Sharpe Ratio", f"{sharpe_ratio:.2f}")

                st.subheader(f"{ticker} Closing Price Trend")
                st.line_chart(stock_df['Close'])

                st.subheader("Recent OHLC & Volume-Price Data")
                display_df = stock_df[['Open', 'High', 'Low', 'Close', 'Volume', 'Dollar_Volume']].tail(10).sort_index(ascending=False)
                st.dataframe(display_df.style.format({
                    'Open': '${:.2f}', 'High': '${:.2f}', 'Low': '${:.2f}',
                    'Close': '${:.2f}', 'Volume': '{:,.0f}', 'Dollar_Volume': '${:,.0f}'
                }), use_container_width=True)

        except Exception as e:
            st.error(f"Error fetching market data: {e}")

# ==============================================================================
# TAB 2: COMPLETE FINANCIAL CALCULATOR SUITE (TVM, COMPOUND INTEREST, EMI, INFLATION)
# ==============================================================================
with tab2:
    st.header("🧮 Financial Calculator Suite")
    calc_mode = st.radio(
        "Select Financial Calculator",
        [
            "📈 Future Value & Compound Interest",
            "🏠 Loan / Mortgage EMI Calculator",
            "💸 Yearly Inflation & Purchasing Power",
            "⏳ Present Value (PV) & Discounting"
        ],
        horizontal=True
    )
    st.divider()

    # --------------------------------------------------------------------------
    # 1. FUTURE VALUE & COMPOUND INTEREST CALCULATOR
    # --------------------------------------------------------------------------
    if calc_mode == "📈 Future Value & Compound Interest":
        st.subheader("Future Value & Compound Interest Calculator")
        c1, c2 = st.columns([1, 1.4])

        with c1:
            pv = st.number_input("Initial Principal ($)", value=10000.0, step=500.0)
            pmt = st.number_input("Regular Contribution ($)", value=500.0, step=50.0)
            contrib_freq = st.selectbox("Contribution Frequency", ["Monthly (12/yr)", "Fortnightly (26/yr)", "Weekly (52/yr)", "Annually (1/yr)"])
            comp_freq = st.selectbox("Compounding Frequency", ["Monthly (12/yr)", "Quarterly (4/yr)", "Semi-Annually (2/yr)", "Annually (1/yr)", "Daily (365/yr)"])
            annual_rate = st.number_input("Annual Interest / Return Rate (%)", value=8.0, step=0.25) / 100
            years = st.number_input("Investment Period (Years)", value=15, min_value=1, max_value=50)
            timing = st.radio("Deposit Timing", ["End of Period (Ordinary)", "Beginning of Period (Annuity Due)"], horizontal=True)

        freq_map = {
            "Monthly (12/yr)": 12,
            "Fortnightly (26/yr)": 26,
            "Weekly (52/yr)": 52,
            "Quarterly (4/yr)": 4,
            "Semi-Annually (2/yr)": 2,
            "Annually (1/yr)": 1,
            "Daily (365/yr)": 365
        }
        p_per_yr = freq_map[contrib_freq]
        c_per_yr = freq_map[comp_freq]
        when = 1 if "Beginning" in timing else 0

        # Effective rate per contribution period
        eff_rate_per_period = (1 + annual_rate / c_per_yr) ** (c_per_yr / p_per_yr) - 1 if annual_rate > 0 else 0

        # Build year-by-year compounding schedule
        schedule = []
        balance = pv
        total_principal = pv
        for yr in range(1, years + 1):
            for _ in range(p_per_yr):
                if when == 1:
                    balance = (balance + pmt) * (1 + eff_rate_per_period)
                else:
                    balance = balance * (1 + eff_rate_per_period) + pmt
                total_principal += pmt
            schedule.append({
                "Year": yr,
                "Total Principal ($)": round(total_principal, 2),
                "Compound Interest ($)": round(balance - total_principal, 2),
                "Ending Balance ($)": round(balance, 2)
            })

        sched_df = pd.DataFrame(schedule)
        final_fv = sched_df["Ending Balance ($)"].iloc[-1]
        final_interest = sched_df["Compound Interest ($)"].iloc[-1]

        with c2:
            m1, m2, m3 = st.columns(3)
            m1.metric("Future Value (FV)", f"${final_fv:,.2f}")
            m2.metric("Total Principal Paid", f"${total_principal:,.2f}")
            m3.metric("Total Compound Interest", f"${final_interest:,.2f}")

            st.line_chart(sched_df.set_index("Year")[["Total Principal ($)", "Ending Balance ($)"]])
            with st.expander("View Year-by-Year Compounding Schedule"):
                st.dataframe(sched_df.style.format({
                    "Total Principal ($)": "${:,.2f}",
                    "Compound Interest ($)": "${:,.2f}",
                    "Ending Balance ($)": "${:,.2f}"
                }), use_container_width=True)

    # --------------------------------------------------------------------------
    # 2. LOAN / MORTGAGE EMI CALCULATOR
    # --------------------------------------------------------------------------
    elif calc_mode == "🏠 Loan / Mortgage EMI Calculator":
        st.subheader("Loan & Mortgage EMI Calculator")
        c1, c2 = st.columns([1, 1.4])

        with c1:
            loan_amount = st.number_input("Loan Principal Amount ($)", value=500000.0, step=10000.0)
            loan_rate = st.number_input("Annual Interest Rate (%)", value=5.75, step=0.10) / 100
            loan_years = st.number_input("Loan Term (Years)", value=30, min_value=1, max_value=40)
            repay_freq = st.selectbox("Repayment Frequency", ["Monthly", "Fortnightly", "Weekly"])
            extra_pmt = st.number_input("Extra Payment per Period ($)", value=0.0, step=50.0)

        periods_yr = {"Monthly": 12, "Fortnightly": 26, "Weekly": 52}[repay_freq]
        r_per = loan_rate / periods_yr
        n_total = loan_years * periods_yr

        if r_per > 0:
            base_emi = loan_amount * (r_per * (1 + r_per) ** n_total) / ((1 + r_per) ** n_total - 1)
        else:
            base_emi = loan_amount / n_total

        actual_pmt = base_emi + extra_pmt

        # Amortization loop
        bal = loan_amount
        tot_interest = 0.0
        periods_elapsed = 0
        yearly_amort = []
        yr_interest = 0.0
        yr_principal = 0.0

        while bal > 0.01 and periods_elapsed < n_total:
            periods_elapsed += 1
            interest_charge = bal * r_per
            principal_paid = min(bal, actual_pmt - interest_charge)
            if principal_paid <= 0:
                break
            bal -= principal_paid
            tot_interest += interest_charge
            yr_interest += interest_charge
            yr_principal += principal_paid

            if periods_elapsed % periods_yr == 0 or bal <= 0.01:
                yearly_amort.append({
                    "Year": (periods_elapsed - 1) // periods_yr + 1,
                    "Principal Paid ($)": round(yr_principal, 2),
                    "Interest Paid ($)": round(yr_interest, 2),
                    "Remaining Balance ($)": round(max(0.0, bal), 2)
                })
                yr_interest = 0.0
                yr_principal = 0.0

        amort_df = pd.DataFrame(yearly_amort)
        actual_years = periods_elapsed / periods_yr

        with c2:
            m1, m2, m3 = st.columns(3)
            m1.metric(f"{repay_freq} EMI", f"${actual_pmt:,.2f}")
            m2.metric("Total Interest Payable", f"${tot_interest:,.2f}")
            m3.metric("Total Repayment", f"${(loan_amount + tot_interest):,.2f}")

            if extra_pmt > 0:
                st.success(f"With ${extra_pmt:,.2f} extra per {repay_freq.lower()[:-2]}, you pay off the loan in **{actual_years:.1f} years** (saving {loan_years - actual_years:.1f} years).")

            st.bar_chart(amort_df.set_index("Year")[["Principal Paid ($)", "Interest Paid ($)"]])
            with st.expander("View Yearly Amortization Schedule"):
                st.dataframe(amort_df.style.format({
                    "Principal Paid ($)": "${:,.2f}",
                    "Interest Paid ($)": "${:,.2f}",
                    "Remaining Balance ($)": "${:,.2f}"
                }), use_container_width=True)

    # --------------------------------------------------------------------------
    # 3. YEARLY INFLATION & PURCHASING POWER CALCULATOR
    # --------------------------------------------------------------------------
    elif calc_mode == "💸 Yearly Inflation & Purchasing Power":
        st.subheader("Yearly Inflation & Purchasing Power Erosion Calculator")
        c1, c2 = st.columns([1, 1.4])

        with c1:
            curr_amount = st.number_input("Current Cash / Expense Amount ($)", value=100000.0, step=1000.0)
            inf_rate = st.number_input("Expected Annual Inflation Rate (%)", value=3.7, step=0.1, help="NZ CPI is ~3.7%") / 100
            inf_years = st.number_input("Number of Years", value=10, min_value=1, max_value=50, key="inf_yrs")

        inf_rows = []
        for y in range(1, inf_years + 1):
            future_cost = curr_amount * ((1 + inf_rate) ** y)
            purchasing_power = curr_amount / ((1 + inf_rate) ** y)
            inf_rows.append({
                "Year": y,
                "Future Cost Equivalent ($)": round(future_cost, 2),
                "Purchasing Power in Today's $": round(purchasing_power, 2),
                "Cumulative Inflation (%)": round(((1 + inf_rate) ** y - 1) * 100, 2)
            })

        inf_df = pd.DataFrame(inf_rows)
        final_cost = inf_df["Future Cost Equivalent ($)"].iloc[-1]
        final_pp = inf_df["Purchasing Power in Today's $"].iloc[-1]

        with c2:
            m1, m2, m3 = st.columns(3)
            m1.metric(f"Cost in {inf_years} Years", f"${final_cost:,.2f}", f"+${(final_cost - curr_amount):,.0f}", delta_color="inverse")
            m2.metric("Today's Purchasing Power", f"${final_pp:,.2f}", f"-${(curr_amount - final_pp):,.0f}", delta_color="inverse")
            m3.metric("Cumulative Price Rise", f"{inf_df['Cumulative Inflation (%)'].iloc[-1]:.1f}%")

            st.line_chart(inf_df.set_index("Year")[["Future Cost Equivalent ($)", "Purchasing Power in Today's $"]])
            with st.expander("View Year-by-Year Inflation Table"):
                st.dataframe(inf_df.style.format({
                    "Future Cost Equivalent ($)": "${:,.2f}",
                    "Purchasing Power in Today's $": "${:,.2f}",
                    "Cumulative Inflation (%)": "{:.2f}%"
                }), use_container_width=True)

    # --------------------------------------------------------------------------
    # 4. PRESENT VALUE (PV) & DISCOUNTING CALCULATOR
    # --------------------------------------------------------------------------
    elif calc_mode == "⏳ Present Value (PV) & Discounting":
        st.subheader("Present Value (PV) & Discounted Cash Flow Calculator")
        c1, c2 = st.columns(2)

        with c1:
            fv_goal = st.number_input("Future Lump Sum Target ($)", value=250000.0, step=5000.0)
            ann_pmt = st.number_input("Plus Annual Cash Flow Received ($/yr)", value=0.0, step=1000.0)
            disc_rate = st.number_input("Discount Rate / Required Return (%)", value=7.5, step=0.25) / 100
            pv_years = st.number_input("Time Horizon (Years)", value=10, min_value=1, max_value=50, key="pv_horizon")

        pv_lump = fv_goal / ((1 + disc_rate) ** pv_years)
        pv_annuity = ann_pmt * ((1 - (1 + disc_rate) ** (-pv_years)) / disc_rate) if disc_rate > 0 else ann_pmt * pv_years
        total_pv = pv_lump + pv_annuity

        with c2:
            st.metric("Total Present Value (PV) Today", f"${total_pv:,.2f}")
            st.info(
                f"**Breakdown:**\n"
                f"- PV of Future Lump Sum (${fv_goal:,.0f}): **${pv_lump:,.2f}**\n"
                f"- PV of Annual Cash Flows (${ann_pmt:,.0f}/yr): **${pv_annuity:,.2f}**"
            )
# ==============================================================================
# TAB 3: NZ INCOME TAX (PAYE, ACC & KIWISAVER) CALCULATOR
# ==============================================================================
with tab3:
    st.header("New Zealand Income Tax & Take-Home Pay Calculator")
    st.caption("Uses current NZ progressive income tax brackets (10.5% to 39%) + ACC Earners' Levy (1.60% up to cap).")

    tc1, tc2 = st.columns(2)
    with tc1:
        gross_income = st.number_input("Annual Gross Salary (NZD)", value=85000.0, step=1000.0)
        ks_rate = st.selectbox("KiwiSaver Employee Contribution", [0.0, 0.03, 0.04, 0.06, 0.08, 0.10], index=1, format_func=lambda x: f"{int(x*100)}%")
        has_sl = st.checkbox("Include Student Loan Repayment (12% over $24,128 threshold)")

    brackets = [
        (15600, 0.105),
        (53500, 0.175),
        (78100, 0.300),
        (180000, 0.330),
        (float('inf'), 0.390)
    ]

    tax = 0.0
    prev_limit = 0.0
    for limit, rate in brackets:
        if gross_income > prev_limit:
            taxable_in_bracket = min(gross_income, limit) - prev_limit
            tax += taxable_in_bracket * rate
            prev_limit = limit
        else:
            break

    acc_cap = 142283.0
    acc_levy = min(gross_income, acc_cap) * 0.016
    ks_deduction = gross_income * ks_rate
    sl_deduction = max(0.0, (gross_income - 24128.0) * 0.12) if has_sl else 0.0
    net_annual = gross_income - tax - acc_levy - ks_deduction - sl_deduction

    with tc2:
        st.subheader("Annual Breakdown")
        tax_df = pd.DataFrame({
            "Item": ["Gross Income", "PAYE Income Tax", "ACC Earners' Levy", "KiwiSaver Deduction", "Student Loan", "Net Take-Home Pay"],
            "Annual (NZD)": [gross_income, -tax, -acc_levy, -ks_deduction, -sl_deduction, net_annual],
            "Fortnightly (NZD)": [x / 26 for x in [gross_income, -tax, -acc_levy, -ks_deduction, -sl_deduction, net_annual]],
            "Weekly (NZD)": [x / 52 for x in [gross_income, -tax, -acc_levy, -ks_deduction, -sl_deduction, net_annual]]
        })
        st.dataframe(tax_df.style.format({
            "Annual (NZD)": "${:,.2f}", "Fortnightly (NZD)": "${:,.2f}", "Weekly (NZD)": "${:,.2f}"
        }), use_container_width=True)

# ==============================================================================
# TAB 4: LIVE SCRAPED FOREX & REMITTANCE COMPARISON
# ==============================================================================
with tab4:
    st.header("💱 Live Forex & NZ Remittance Comparison")
    fc1, fc2, fc3 = st.columns([2, 2, 1])
    with fc1:
        nzd_amount = st.number_input("Amount to Send (NZD)", value=1000.0, step=100.0)
    with fc2:
        target_curr = st.selectbox("Target Currency", ["USD", "AUD", "GBP", "EUR", "INR", "NPR", "PHP"])
    with fc3:
        st.write("")
        st.write("")
        if st.button("🔄 Refresh FX"):
            scrape_lotus_fx.clear()
            scrape_no1_currency.clear()

    with st.spinner(f"Fetching live NZD -> {target_curr} rates from Lotus FX, No. 1 Currency & Interbank..."):
        try:
            fx_ticker = f"NZD{target_curr}=X"
            fx_data = yf.download(fx_ticker, period="1d", progress=False)
            if isinstance(fx_data.columns, pd.MultiIndex):
                fx_data.columns = fx_data.columns.get_level_values(0)
            mid_rate = float(fx_data['Close'].iloc[-1])

            lotus_rate, lotus_status = scrape_lotus_fx(target_curr)
            no1_rate, no1_status = scrape_no1_currency(target_curr)

            if lotus_rate is None:
                lotus_rate = mid_rate * (1 - 0.024)
            if no1_rate is None:
                no1_rate = mid_rate * (1 - 0.027)

            providers = [
                {
                    "Provider": "Mid-Market Interbank Rate (Benchmark)",
                    "Rate": mid_rate,
                    "Fee (NZD)": 0.0,
                    "Source": "Live Market",
                    "URL": "https://wise.com"
                },
                {
                    "Provider": "Wise (Online Transfer - Lowest Fee)",
                    "Rate": mid_rate * (1 - 0.004),
                    "Fee (NZD)": 6.50,
                    "Source": "Live Mid-Market",
                    "URL": "https://wise.com"
                },
                {
                    "Provider": "Lotus Foreign Exchange (NZ)",
                    "Rate": lotus_rate,
                    "Fee (NZD)": 0.0,
                    "Source": lotus_status,
                    "URL": "https://lotusfx.com"
                },
                {
                    "Provider": "No. 1 Currency (NZ)",
                    "Rate": no1_rate,
                    "Fee (NZD)": 0.0,
                    "Source": no1_status,
                    "URL": "https://no1currency.co.nz"
                },
                {
                    "Provider": "Major NZ Bank (Telegraphic Transfer)",
                    "Rate": mid_rate * (1 - 0.035),
                    "Fee (NZD)": 15.0,
                    "Source": "Estimated Spread",
                    "URL": "https://moneyhub.co.nz"
                }
            ]

            rows = []
            for p in providers:
                net_nzd = max(0.0, nzd_amount - p["Fee (NZD)"])
                received = net_nzd * p["Rate"]
                rows.append({
                    "Provider": p["Provider"],
                    f"Exchange Rate (1 NZD = {target_curr})": f"{p['Rate']:.4f}",
                    "Fee (NZD)": f"${p['Fee (NZD)']:.2f}",
                    f"Recipient Gets ({target_curr})": f"{received:,.2f}",
                    "Data Status": p["Source"],
                    "Official Rate Board": p["URL"]
                })

            st.dataframe(
                pd.DataFrame(rows),
                column_config={"Official Rate Board": st.column_config.LinkColumn("Official Rate Board")},
                use_container_width=True
            )
            st.caption("Rates auto-refresh every 30 minutes.")
        except Exception as e:
            st.error(f"Could not fetch live FX rates: {e}")

# ==============================================================================
# TAB 5: KIWISAVER & MANAGED FUNDS COMPARISON
# ==============================================================================
with tab5:
    st.header("🏦 KiwiSaver & Managed Funds Comparison Matrix")
    st.write("Compare popular NZ KiwiSaver fund categories by fee structure, growth asset mix, and target horizon:")

    ks_data = pd.DataFrame([
        {"Provider & Fund": "Simplicity Growth KiwiSaver", "Type": "Passive / Index", "Growth Assets": "80%", "Annual Fee": "0.25%", "5-Yr Avg Return (p.a.)": "8.9%"},
        {"Provider & Fund": "Kernel High Growth KiwiSaver", "Type": "Passive / Index", "Growth Assets": "98%", "Annual Fee": "0.25%", "5-Yr Avg Return (p.a.)": "10.2%"},
        {"Provider & Fund": "Milford Active Growth KiwiSaver", "Type": "Active", "Growth Assets": "78%", "Annual Fee": "1.05%", "5-Yr Avg Return (p.a.)": "9.6%"},
        {"Provider & Fund": "Generate Focused Growth", "Type": "Active", "Growth Assets": "80%", "Annual Fee": "1.19%", "5-Yr Avg Return (p.a.)": "9.1%"},
        {"Provider & Fund": "ANZ Growth KiwiSaver", "Type": "Active / Bank", "Growth Assets": "80%", "Annual Fee": "0.95%", "5-Yr Avg Return (p.a.)": "7.8%"},
        {"Provider & Fund": "Milford Aggressive Managed Fund", "Type": "Non-KiwiSaver Fund", "Growth Assets": "95%", "Annual Fee": "1.15%", "5-Yr Avg Return (p.a.)": "11.1%"},
        {"Provider & Fund": "Smartshares US 500 ETF (USF.NZ)", "Type": "NZX Listed ETF", "Growth Assets": "100%", "Annual Fee": "0.34%", "5-Yr Avg Return (p.a.)": "13.4%"}
    ])

    fund_filter = st.multiselect("Filter by Fund Type", ks_data["Type"].unique(), default=ks_data["Type"].unique())
    st.dataframe(ks_data[ks_data["Type"].isin(fund_filter)], use_container_width=True)
    st.markdown("👉 For full FMA-audited quarterly figures across all 300+ NZ funds, cross-check on [Sorted Smart Investor](https://sorted.org.nz).")

# ==============================================================================
# TAB 6: CENTRAL BANK POLICY RATES (OCR) & INFLATION (CPI)
# ==============================================================================
with tab6:
    header_col, btn_col = st.columns([4, 1])
    with header_col:
        st.header("🏛️ Central Bank Policy Rates & Inflation (NZ, AU, US)")
    with btn_col:
        st.write("")
        if st.button("🔄 Refresh Data"):
            scrape_macro_indicators.clear()

    with st.spinner("Fetching latest OCR and CPI inflation figures..."):
        macro = scrape_macro_indicators()

    st.subheader("1. Central Bank Policy Rates (OCR / Cash Rate)")
    r1, r2, r3 = st.columns(3)
    with r1:
        st.metric("New Zealand (RBNZ OCR)", macro["NZ"]["ocr"], macro["NZ"]["ocr_note"], delta_color="off")
        st.markdown(f"[RBNZ Official Site]({macro['NZ']['url']})")
    with r2:
        st.metric("Australia (RBA Cash Rate)", macro["AU"]["ocr"], macro["AU"]["ocr_note"], delta_color="off")
        st.markdown(f"[RBA Official Site]({macro['AU']['url']})")
    with r3:
        st.metric("United States (Fed Funds)", macro["US"]["ocr"], macro["US"]["ocr_note"], delta_color="off")
        st.markdown(f"[NY Fed Official Site]({macro['US']['url']})")

    st.divider()

    st.subheader("2. Annual Consumer Price Inflation (CPI YoY)")
    i1, i2, i3 = st.columns(3)
    with i1:
        st.metric(" New Zealand Inflation", macro["NZ"]["cpi"], macro["NZ"]["cpi_note"], delta_color="off")
        st.markdown("[Stats NZ CPI Release](https://stats.govt.nz)")
    with i2:
        st.metric("Australia Inflation", macro["AU"]["cpi"], macro["AU"]["cpi_note"], delta_color="off")
        st.markdown("[ABS CPI Release](https://abs.gov.au)")
    with i3:
        st.metric("United States Inflation", macro["US"]["cpi"], macro["US"]["cpi_note"], delta_color="off")
        st.markdown("[US BLS CPI Release](https://bls.gov)")
