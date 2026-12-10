# NVIDIA (NVDA): Draft Investment Memo

## Company snapshot
NVIDIA describes itself as "a data center scale AI infrastructure company." It sells GPUs, CPUs, networking and software (CUDA, AI Enterprise) into Data Center, Gaming, Professional Visualization and Automotive markets [FILING_TEXT.business]. It makes money mainly from hardware platforms sold to OEMs, ODMs, CSPs and AI model makers. Compute & Networking contributed $193,479 [FILING_TEXT.mdna] of $215,938 [FILING_TEXT.mdna] million in FY2026 revenue. At current scale, net income is $120,067m [COMPANY_DATA.net_income FY2026] and market capitalisation is $3,080,674.3m [COMPANY_DATA.market.market_cap_musd].

## Thesis
- **Cheap on earnings relative to peers.** P/E is 25.7x [COMPANY_DATA.current_pe] against a peer median of 55.35x [VALUATION.peer_stats.pe.median]. The price of $127.6 [COMPANY_DATA.market.price] sits near the 52-week low of $124.5 [COMPANY_DATA.market.week52_low] and well below the high of $243.37 [COMPANY_DATA.market.week52_high]. View: a sharp slowdown is already partly discounted.
- **Exceptional profitability and cash generation.** Operating margin was 60.4% [COMPANY_DATA.operating_margin_pct FY2026] and FCF was $96,676m [COMPANY_DATA.free_cash_flow FY2026]. The FY2022–FY2026 FCF CAGR was 85.7% [COMPANY_DATA.fcf_cagr_pct FY2022-FY2026].
- **Roadmap extends leadership.** Rubin promises "up to a 10x reduction" in cost per token [FILING_TEXT.business]. Data Center networking grew 142% [FILING_TEXT.mdna]. View: full-stack co-design widens the moat.

## Financial trend
- **Growth.** Revenue growth was flat at 0.2% [COMPANY_DATA.revenue_growth_pct FY2023], then 125.9% [COMPANY_DATA.revenue_growth_pct FY2024], 114.2% [COMPANY_DATA.revenue_growth_pct FY2025] and 65.5% [COMPANY_DATA.revenue_growth_pct FY2026]. The trend is decelerating, and FY2023 is a reminder of cyclicality.
- **Margins.** Operating margin expanded from 15.7% [COMPANY_DATA.operating_margin_pct FY2023] to 62.4% [COMPANY_DATA.operating_margin_pct FY2025], then eased. Gross margin fell from 75.0% to 71.1% [FILING_TEXT.mdna]. That decline includes a $4.5 billion H20 charge [FILING_TEXT.mdna].
- **Cash conversion.** FCF margin has held at 44.4% [COMPANY_DATA.fcf_margin_pct FY2024], 46.6% [COMPANY_DATA.fcf_margin_pct FY2025] and 44.8% [COMPANY_DATA.fcf_margin_pct FY2026]. Cash conversion slid from 90.8% [COMPANY_DATA.cash_conversion_pct FY2024] to 80.5% [COMPANY_DATA.cash_conversion_pct FY2026]. View: much of that slide reflects non-cash gains. Other income, net was 9,022 [FILING_TEXT.mdna], driven by unrealized gains, which flatters net income rather than signalling weak cash quality.
- **Data flag on cash.** The FY2026 liquid-investments figure of 10,605 [COMPANY_DATA.cash_and_liquid_investments FY2026] omits marketable securities of 51,951 [FILING_TEXT.mdna]. The 10-K reports $62.6 billion [FILING_TEXT.mdna] in total. Net cash is therefore understated at -2137 [VALUATION.net_debt_musd]. View: correcting this adds only a few dollars per share to the DCF values.

## Risks (ranked by severity)
1. **AI capex normalisation plus customer concentration.** Two direct customers accounted for 22% and 14% [FILING_TEXT.mdna] of revenue. The reverse DCF requires 39.1% [VALUATION.implied_growth_at_current_price_pct] annual FCF growth to justify the price, so any capex pause breaks the thesis. *Monitor:* hyperscaler capex guidance and customer mix in 10-Qs.
2. **Circular demand.** NVIDIA invested $17.5 billion [FILING_TEXT.mdna] in private companies, including AI model makers that buy its products. It also provided $3.5 billion [FILING_TEXT.mdna] in guarantees. The DCF's FCF does not deduct these commitments. *Monitor:* investment outflows relative to FCF, and impairments.
3. **China foreclosure and custom silicon.** NVIDIA says it is "effectively foreclosed" from China's data center market [FILING_TEXT.business]. Rivals are building ecosystems there, and H200 revenue to date is zero. *Monitor:* licensed China revenue and design wins for hyperscaler ASICs.
4. **Inventory and transition risk on an annual cadence.** Inventory provisions were $7.2 billion [FILING_TEXT.mdna]. *Monitor:* gross margin trajectory and purchase obligations.
5. **Asian supply concentration.** NVIDIA depends on TSMC and CoWoS packaging, and geopolitical tension is a live risk [FILING_TEXT.risk_factors]. *Monitor:* packaging capacity and progress on the U.S. manufacturing ramp.

## Catalysts
- **Rubin production shipments**, expected in the "second half of fiscal year 2027" [FILING_TEXT.business]. Timeframe: 0–3 months. View: execution is the swing factor.
- **FY2027 annual results and 10-K.** View: likely around late February, based on the prior filing date of 2026-02-25 [FILING_TEXT.source]. Timeframe: 3 months.
- **Finalisation of the OpenAI investment and partnership agreement** [FILING_TEXT.mdna]. Timeframe: 0–12 months, uncertain.
- **Buyback support.** $58.5 billion [FILING_TEXT.mdna] of authorisation remains. Timeframe: ongoing.

## Valuation view
- **DCF scenarios.** Bear is $47.48 [VALUATION.dcf.bear.value_per_share], base $66.19 [VALUATION.dcf.base.value_per_share] and bull $88.95 [VALUATION.dcf.bull.value_per_share]. The current price of $127.6 [VALUATION.current_price] implies -48.1% [VALUATION.upside_to_base_pct] to base. Even the most generous sensitivity cell, $93.67 [VALUATION.sensitivity_value_per_share.12.4%.24.0%], sits below the price.
- **View: the DCF is mechanically punitive.**
  - The growth rule clips the 68.3% [COMPANY_DATA.revenue_cagr_pct FY2022-FY2026] revenue CAGR down to 20% [VALUATION.dcf.base.growth].
  - WACC of 14.45% [VALUATION.wacc_base_pct] rests on an adjusted beta of 1.879 [VALUATION.beta_adjusted].
- **Peer multiples.** The median EV/sales implies $141.2 [VALUATION.implied_price_from_peers.ev_sales.median]. The median P/E implies $275.22 [VALUATION.implied_price_from_peers.pe.median], but that figure is inflated by AMD's 161.2x [VALUATION.peer_table.pe] multiple.
- **Where the price sits.** It falls between the intrinsic and relative valuations. The market is pricing roughly 39.1% [VALUATION.implied_growth_at_current_price_pct] five-year FCF growth at a mid-teens discount rate. Alternatively, it is applying EV/sales of 14.26x [COMPANY_DATA.current_ev_sales], slightly below the peer median of 15.78x [VALUATION.peer_stats.ev_sales.median], as a cyclicality discount.

## Draft view: **Hold**
View: The earnings multiple looks undemanding for this level of profitability. However, the reverse DCF still requires sustained hypergrowth, and a near-halving from the 52-week high is unexplained by the inputs provided. I would move to **Accumulate** if FY2027 results show growth tracking toward the implied rate with stable gross margins and contained ecosystem investments. I would move to **Avoid** if top customers cut orders or gross margin falls further.

## Open questions for diligence
1. **What drove the drawdown?** FY2027 quarterly results are Not provided. Verify the market data (as of 2026-12-07 [COMPANY_DATA.market.as_of]) and confirm that no corporate action has distorted the share count.
2. **How much revenue is self-financed?** Quantify revenue from investees and guaranteed partners against the $17.5 billion [FILING_TEXT.mdna] invested.
3. **Is the discount rate right?** Assess whether a raw beta of 2.318 [VALUATION.beta_raw_yahoo_5y_monthly] is appropriate. Then rerun the DCF with corrected net cash and an explicit deduction for ecosystem investments.