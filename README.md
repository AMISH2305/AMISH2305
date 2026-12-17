# Amish Nair

I’m a **Python backend engineer** in Bhopal, India. I build software for testing trading strategies and extracting data from financial reports.

At PickMyTrade, I built the website and backend for [Tradelyze](https://tradelyze.io/). I used RabbitMQ and Python workers to run long backtests on Linux and stream progress back to the app. PickMyTrade also licensed my Pine Script backtester.

## Doc AI · Financial tables from PDF to Excel

**[Run the open-source number verifier](https://github.com/AMISH2305/AMISH2305/tree/doc-ai-verifier)** · Python · 23 tests · Apache 2.0

I built Doc AI to turn financial reports into spreadsheets. In this synthetic test, all six amounts match the source, but the costs for two years have traded places. My verifier uses each amount’s position on the page to flag both cells.

[![Synthetic example showing the costs for 2024 and 2025 swapped in the extracted table. Both cells are flagged for review.](doc-ai/column-check.svg)](https://github.com/AMISH2305/AMISH2305/tree/main/doc-ai)

I fine-tuned Qwen3-VL-2B with LoRA. Across 100 held-out table images, mean exact-number recall rose from **79.4% to 95.1%**. I evaluate cell placement separately.

[Explore the Doc AI pipeline and evaluation](https://github.com/AMISH2305/AMISH2305/tree/main/doc-ai) · [Inspect the synthetic test](https://github.com/AMISH2305/AMISH2305/blob/main/doc-ai/example.json)

## Pine Script backtester · Order execution

A price bar crosses both a stop and a profit target. Which exit should a simulator record? I built a Python interpreter for Pine Script v5 and v6 and a broker emulator that makes the execution order explicit.

[Walk through three simulated trades](https://github.com/AMISH2305/Pine_Backtester) · [Compare the trade summaries](https://github.com/AMISH2305/Pine_Backtester/blob/main/examples/results.csv)

## More projects with public code

- [Python backtesting framework](https://github.com/AMISH2305/Back-testing-Framework-) — A separate project for testing FX and equity strategies, tracking portfolios and measuring risk.
- [Binance Futures testnet app](https://github.com/AMISH2305/Amish-Binance-Bot) — A Streamlit interface for placing simulated orders on the testnet.

**Tools I use** · Python, FastAPI, RabbitMQ, PostgreSQL, Linux, pytest, PyTorch, MLX
