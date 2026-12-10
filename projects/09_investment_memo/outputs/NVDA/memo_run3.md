# NVIDIA (NVDA): First-Draft Investment Memo

## Company snapshot
NVIDIA designs accelerated computing platforms: GPUs, CPUs, networking and the CUDA software stack. Its Data Center offerings are "typically delivered to customers as rack-scale systems" [FILING_TEXT.business]. It makes money by selling hardware through two segments, Compute & Networking ($193,479m [FILING_TEXT.mdna]) and Graphics ($22,459m [FILING_TEXT.mdna]), plus some paid software licences. Scale: FY2026 revenue was $215,938m [COMPANY_DATA.revenue FY2026], and market cap is $3,080,674.3m [COMPANY_DATA.market.market_cap_musd].

## Thesis
- **Growth has compounded at very high rates.** Revenue CAGR was 68.3% [COMPANY_DATA.revenue_cagr_pct.FY2022-FY2026] and FCF CAGR was 85.7% [COMPANY_DATA.fcf_cagr_pct.FY2022-FY2026]. The next platform, Rubin, promises "up to a 10x reduction" in cost per token versus Blackwell [FILING_TEXT.business].
- **The earnings multiple is low against peers.** NVIDIA trades at 25.7x P/E [COMPANY_DATA.current_pe] versus a peer median of 55.35x [VALUATION.peer_stats.pe.median]. View: that is a discount despite structurally higher margins.
- **The market implies growth well below recent results.** The reverse DCF implies 39.1% [VALUATION.implied_growth_at_current_price_pct] five-year FCF growth, against FY2026 revenue growth of 65.5% [COMPANY_DATA.revenue_growth_pct FY2026]. View: the bar is below recent delivery, but it is not low in absolute terms.

## Financial trend

| FY | Revenue $m | Op margin % | FCF margin % | FCF/NI % |
|---|---|---|---|---|
| 2022 | 26,914 [COMPANY_DATA.revenue FY2022] | 37.3 [COMPANY_DATA.operating_margin_pct FY2022] | 30.2 [COMPANY_DATA.fcf_margin_pct FY2022] | 83.4 [COMPANY_DATA.cash_conversion_pct FY2022] |
| 2023 | 26,974 [COMPANY_DATA.revenue FY2023] | 15.7 [COMPANY_DATA.operating_margin_pct FY2023] | 14.1 [COMPANY_DATA.fcf_margin_pct FY2023] | 87.2 [COMPANY_DATA.cash_conversion_pct FY2023] |
| 2024 | 60,922 [COMPANY_DATA.revenue FY2024] | 54.1 [COMPANY_DATA.operating_margin_pct FY2024] | 44.4 [COMPANY_DATA.fcf_margin_pct FY2024] | 90.8 [COMPANY_DATA.cash_conversion_pct FY2024] |
| 2025 | 130,497 [COMPANY_DATA.revenue FY2025] | 62.4 [COMPANY_DATA.operating_margin_pct FY2025] | 46.6 [COMPANY_DATA.fcf_margin_pct FY2025] | 83.5 [COMPANY_DATA.cash_conversion_pct FY2025] |
| 2026 | 215,938 [COMPANY_DATA.revenue FY2026] | 60.4 [COMPANY_DATA.operating_margin_pct FY2026] | 44.8 [COMPANY_DATA.fcf_margin_pct FY2026] | 80.5 [COMPANY_DATA.cash_conversion_pct FY2026] |

**Growth is decelerating.** It peaked at 125.9% [COMPANY_DATA.revenue_growth_pct FY2024] and slowed to 65.5% [COMPANY_DATA.revenue_growth_pct FY2026]. FY2023 shows the business can stall: growth was 0.2% [COMPANY_DATA.revenue_growth_pct FY2023].

**Margins have plateaued.**
- Gross margin fell to 71.1% from 75.0% [FILING_TEXT.mdna].
- That figure includes a $4.5 billion H20 charge [FILING_TEXT.mdna].

**Cash conversion is drifting lower.** View: part of the decline is a denominator effect. FY2026 net income includes $9,022m of "other income, net" [FILING_TEXT.mdna], mostly unrealised investment gains.

**FCF may be flattered.** Equity investments and the Groq licence sit in investing cash flow [FILING_TEXT.mdna], so they are not deducted from FCF.

## Risks (ranked by severity)
1. **AI capex digestion combined with customer concentration (challenges the thesis).** Two direct customers accounted for 22% and 14% of revenue [FILING_TEXT.mdna]. The company's own filing says it has had supply/demand mismatches "significantly harmed our financial results" [FILING_TEXT.risk_factors]. A capex pause would hit a cost base built on prepaid supply commitments.
   *Monitor:* hyperscaler capex commentary, NVIDIA purchase obligations, and inventory provisions.
2. **Circularity in revenue quality.** NVIDIA invested $17.5 billion in private companies, including AI model makers that buy its products [FILING_TEXT.mdna]. It also provided $3.5 billion in guarantees to early-stage companies [FILING_TEXT.mdna]. View: some demand may be vendor-financed.
   *Monitor:* the investment ledger versus customer lists, and guarantee draws.
3. **Export controls and China.** The company states it is "effectively foreclosed" from China data center [FILING_TEXT.business]. It has generated no H200 revenue to date [FILING_TEXT.mdna], and any H200 sales face a 25% tariff [FILING_TEXT.mdna].
   *Monitor:* USG replacement rule and GAIN AI Act status.
4. **Competition from custom ASICs and other GPU vendors.** Hyperscalers design in-house chips [FILING_TEXT.business], and gross margin has already slipped 3.9 points [FILING_TEXT.mdna].
   *Monitor:* gross-margin trajectory through the Rubin ramp.
5. **Supply-chain concentration in Asia.** NVIDIA depends on TSMC, CoWoS packaging and Taiwan-concentrated manufacturing [FILING_TEXT.business]. Lead times have exceeded 12 months [FILING_TEXT.risk_factors].
   *Monitor:* geopolitical events and progress of US-based capacity.

## Catalysts
- **Rubin production shipments**, expected in the "second half of fiscal year 2027" [FILING_TEXT.business]. Timeframe: now through roughly early 2027.
- **FY2027 annual results.** View: likely around February 2027, based on the prior filing date of 2026-02-25 [FILING_TEXT.source]. This would test whether the 39.1% implied growth [VALUATION.implied_growth_at_current_price_pct] is conservative.
- **Buyback support.** $58.5 billion of authorization remains [FILING_TEXT.mdna]. Timeframe: ongoing.
- **OpenAI investment and partnership agreement.** Not yet finalized [FILING_TEXT.mdna]. Timing not provided.

## Valuation view
The DCF yields three scenarios:

| Scenario | Value/share | Growth | WACC |
|---|---|---|---|
| Bear | $47.48 [VALUATION.dcf.bear.value_per_share] | 14% [VALUATION.dcf.bear.growth] | 15.45% [VALUATION.dcf.bear.wacc] |
| Base | $66.19 [VALUATION.dcf.base.value_per_share] | 20% [VALUATION.dcf.base.growth] | 14.45% [VALUATION.dcf.base.wacc] |
| Bull | $88.95 [VALUATION.dcf.bull.value_per_share] | 26% [VALUATION.dcf.bull.growth] | 13.95% [VALUATION.dcf.bull.wacc] |

**Where the price sits.** The current price is $127.6 [COMPANY_DATA.market.price], which is -48.1% [VALUATION.upside_to_base_pct] versus base. It is above even the most optimistic sensitivity cell of $93.67 [VALUATION.sensitivity_value_per_share.12.4%.24.0%].

**What is priced in.** The market implies 39.1% [VALUATION.implied_growth_at_current_price_pct] five-year FCF growth.

**Caveats on the DCF:**
- The base growth rate is mechanically capped at 20% [VALUATION.base_growth_rule].
- The WACC of 14.45% [VALUATION.wacc_base_pct] is high because it rests on an adjusted beta of 1.879 [VALUATION.beta_adjusted].
- Net debt of -2,137 [VALUATION.net_debt_musd] omits FY2026 marketable securities of 51,951 [FILING_TEXT.mdna], a known data gap [COMPANY_DATA.data_gaps]. View: correcting this raises value only modestly relative to the gap to price.

**Peers point the other way.**
- Median EV/sales implies $141.2 [VALUATION.implied_price_from_peers.ev_sales.median].
- Median P/E implies $275.22 [VALUATION.implied_price_from_peers.pe.median].
- View: the peer set is noisy, since AMD trades at 161.2x [VALUATION.peer_table.AMD.pe]. NVIDIA's EV/sales of 14.26 [COMPANY_DATA.current_ev_sales] sits near the peer median of 15.78 [VALUATION.peer_stats.ev_sales.median].

**Price context.** The stock is near its 52-week low of $124.5 [COMPANY_DATA.market.week52_low], versus a high of $243.37 [COMPANY_DATA.market.week52_high]. The cause is not provided.

## Draft view
**Hold.**

View: the stock is cheap on earnings versus peers, and the implied growth is below recent delivery. However, the DCF cannot justify the price even at bull inputs. The drawdown toward the 52-week low is unexplained by the inputs, and revenue-quality concerns (concentration and vendor financing) are unresolved.

**What would change my mind:**
- Toward Accumulate: FY2027 data showing growth sustainably above 39.1% [VALUATION.implied_growth_at_current_price_pct] with stable margins, plus a clean explanation for the price decline.
- Toward Avoid: evidence of customer capex cuts or investee-driven revenue.

## Open questions for diligence
1. **Why has the stock fallen?** What drove the decline from $243.37 [COMPANY_DATA.market.week52_high]? Interim FY2027 results, guidance and news are not provided.
2. **Rerun the DCF on corrected inputs.**
   - Use full cash plus marketable securities of $62.6 billion [FILING_TEXT.mdna].
   - Test FCF after strategic investments and the Groq payment.
   - Test a WACC that is less beta-driven.
3. **Quantify vendor-financed revenue.** How much revenue traces to the $17.5 billion [FILING_TEXT.mdna] of investees, to the guaranteed partners, and to the unnamed "AI research and deployment company" [FILING_TEXT.mdna]?