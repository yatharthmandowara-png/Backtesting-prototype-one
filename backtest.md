# Backtesting Results & Analytics Specification

## Objective

The backtesting engine must generate a comprehensive, professional, and institutional-grade performance report after every backtest. The purpose of this report is to evaluate the strategy from every possible perspective, including profitability, risk, consistency, trade quality, capital efficiency, and robustness. Every metric should be calculated accurately and displayed in a clear, well-organized format with supporting visualizations wherever applicable.

---

# 1. Summary Dashboard

Display the following key performance metrics at the top of the report:

- Initial Capital
- Final Portfolio Value
- Net Profit (₹ and %)
- Total Return (%)
- CAGR (Compound Annual Growth Rate)
- Annualized Return
- Total Trading Days
- Total Bars Processed
- Total Trades
- Average Trades per Day
- Average Trades per Month
- Exposure (%)
- Time in Market (%)
- Benchmark Return
- Alpha
- Beta

---

# 2. Profitability Metrics

Calculate and display:

- Gross Profit
- Gross Loss
- Net Profit
- Average Profit per Trade
- Average Winning Trade
- Average Losing Trade
- Largest Winning Trade
- Largest Losing Trade
- Profit Factor
- Recovery Factor
- Payoff Ratio
- Expectancy
- Expectancy Ratio
- Average Return per Trade
- Median Return per Trade
- Geometric Mean Return
- Arithmetic Mean Return

---

# 3. Risk Metrics

Calculate:

- Maximum Drawdown (%)
- Maximum Drawdown (₹)
- Average Drawdown
- Drawdown Duration
- Longest Drawdown
- Average Recovery Time
- Ulcer Index
- Volatility
- Annualized Volatility
- Downside Volatility
- Value at Risk (VaR)
- Conditional Value at Risk (CVaR)
- Tail Risk

---

# 4. Risk-Adjusted Performance

Calculate:

- Sharpe Ratio
- Sortino Ratio
- Calmar Ratio
- Sterling Ratio
- MAR Ratio
- Omega Ratio
- Information Ratio
- Treynor Ratio
- Jensen's Alpha
- Kappa Ratio

---

# 5. Trade Statistics

Display:

- Total Trades
- Winning Trades
- Losing Trades
- Breakeven Trades
- Win Rate
- Loss Rate
- Average Win
- Average Loss
- Largest Win
- Largest Loss
- Profit Factor
- Payoff Ratio
- Consecutive Wins
- Consecutive Losses
- Longest Winning Streak
- Longest Losing Streak
- Average Consecutive Wins
- Average Consecutive Losses

---

# 6. Position Statistics

Calculate:

- Average Position Size
- Largest Position
- Smallest Position
- Average Capital Utilized
- Maximum Capital Utilized
- Average Margin Used
- Peak Margin Used

---

# 7. Holding Statistics

Display:

- Average Holding Period
- Median Holding Period
- Longest Holding Period
- Shortest Holding Period
- Average Holding Time (Winning Trades)
- Average Holding Time (Losing Trades)

---

# 8. Trade Quality Metrics

Calculate:

- Average Risk Reward Ratio
- Average R-Multiple
- Maximum R-Multiple
- Minimum R-Multiple
- MAE (Maximum Adverse Excursion)
- Average MAE
- Maximum MAE
- MFE (Maximum Favorable Excursion)
- Average MFE
- Maximum MFE
- Edge Ratio
- System Quality Number (SQN)

---

# 9. Capital Performance

Display:

- Daily Portfolio Value
- Weekly Portfolio Value
- Monthly Portfolio Value
- Yearly Portfolio Value
- Rolling Portfolio Growth
- Capital Utilization
- Cash Utilization
- Available Cash Over Time
- Portfolio Exposure

---

# 10. Return Analysis

Generate:

- Daily Returns
- Weekly Returns
- Monthly Returns
- Quarterly Returns
- Yearly Returns
- Rolling Returns
- Rolling CAGR
- Rolling Annual Return

---

# 11. Drawdown Analysis

Display:

- Current Drawdown
- Maximum Drawdown
- Average Drawdown
- Drawdown Frequency
- Drawdown Distribution
- Drawdown Recovery Time
- Longest Recovery Period
- Underwater Curve

---

# 12. Time-Based Performance

Analyze:

- Profit by Year
- Profit by Quarter
- Profit by Month
- Profit by Week
- Profit by Weekday
- Profit by Trading Session
- Profit by Hour (for intraday strategies)

---

# 13. Benchmark Comparison

Compare strategy against benchmark:

- Strategy Return
- Benchmark Return
- Excess Return
- Alpha
- Beta
- Tracking Error
- Correlation
- Information Ratio
- Relative Drawdown

---

# 14. Equity Analysis

Generate:

- Equity Curve
- Cumulative Returns
- Portfolio Growth
- Daily Equity
- Monthly Equity
- Rolling Equity

---

# 15. Graphical Analysis

Generate professional interactive charts for:

## Equity

- Portfolio Equity Curve
- Benchmark Comparison
- Cumulative Returns

## Drawdowns

- Underwater Chart
- Drawdown Timeline
- Drawdown Distribution

## Returns

- Daily Return Histogram
- Monthly Return Heatmap
- Yearly Return Bar Chart
- Return Distribution Curve

## Risk

- Rolling Sharpe Ratio
- Rolling Sortino Ratio
- Rolling Volatility
- Rolling Drawdown
- Rolling CAGR

## Trades

- Trade Distribution Histogram
- Winning vs Losing Trades
- Trade Duration Histogram
- MAE vs MFE Scatter Plot
- R-Multiple Distribution
- Trade Timeline

## Performance

- Monthly Profit Chart
- Weekly Profit Chart
- Weekday Performance
- Hourly Performance (Intraday)
- Consecutive Wins/Losses Distribution
- Profit Factor Trend
- Win Rate Trend
- Exposure Over Time
- Capital Utilization Over Time

## Strategy Visualization

Interactive candlestick chart displaying:

- Buy Entries
- Sell Exits
- Stop Loss Points
- Target Hits
- Position Duration
- Indicator Overlays
- Entry & Exit Labels

---

# 16. Trade Log

Generate a complete trade log containing:

- Trade ID
- Symbol
- Strategy Name
- Direction
- Entry Date & Time
- Exit Date & Time
- Entry Price
- Exit Price
- Quantity
- Position Size
- Gross PnL
- Net PnL
- Fees
- Slippage
- Holding Duration
- Return (%)
- R-Multiple
- MAE
- MFE
- Exit Reason

---

# 17. Monthly Performance Table

Generate a table with:

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Total |
|------|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|-------|

Include:

- Monthly Return
- Monthly Profit
- Monthly Drawdown
- Number of Trades
- Win Rate

---

# 18. Yearly Performance Table

For each year display:

- Annual Return
- CAGR
- Net Profit
- Maximum Drawdown
- Sharpe Ratio
- Sortino Ratio
- Profit Factor
- Win Rate
- Number of Trades

---

# 19. Exportable Results

The backtesting results should be exportable as:

- HTML Report (interactive)
- PDF Report
- CSV (Trade Log)
- CSV (Equity Curve)
- CSV (Daily Returns)
- CSV (Monthly Returns)
- CSV (Performance Metrics)
- JSON Summary
- Markdown Report

---

# 20. Final Strategy Scorecard

Provide a concise summary including:

- Overall Strategy Rating
- Profitability Rating
- Risk Rating
- Consistency Rating
- Capital Efficiency Rating
- Trade Quality Rating
- Robustness Rating

Highlight:

- Best-performing metrics
- Weakest-performing metrics
- Key strengths
- Key weaknesses
- Areas requiring further optimization

The report should be clean, visually appealing, easy to interpret, and suitable for quantitative research, strategy comparison, and long-term performance tracking.