# Prediction Tracking — Live Douyin→TikTok Experiment

This directory contains real prediction data from TrendPilot AI's live experiment, started June 22, 2026.

## What's Here

### Douyin Trend Snapshots (`douyin_trends_*.json`)
Raw trend data pulled from Douyin at various timestamps. Each snapshot contains trending products identified by Qwen, with crossover probability scores and cultural context analysis.

### Feedback Loop Results (`feedback_*.json`)
Scoring adjustments from the feedback loop — when products over/underperform, Qwen evaluates why and adjusts future selection weights.

### Session Analyses (`sessions_analysis_*.json`)
GA4 and Shopify session data analyzed by Qwen to identify which products get views, which traffic sources convert, and pattern mismatches (high views + low sales = thumbnail problem).

### Thumbnail Analyses (`thumbnail_analysis_*.json`)
Qwen VL analysis of product thumbnails against research-backed patterns, with optimization recommendations.

## Active Predictions (as of June 24, 2026)

| Product | Crossover Score | Status |
|---------|----------------|--------|
| UV-Protective Arm Sleeves | 92/100 | Tracking |
| Magnetic Vanity Mirrors | 87/100 | Tracking |
| Rose Salt Lollipops | 81/100 | Tracking |

## Historical Validation

| Trend | Douyin Start | TikTok US | Lag | Score |
|-------|-------------|-----------|-----|-------|
| Mochi Bread (软糯麻薯包) | Dec 2023 | Jan 2024 | 6-7 weeks | 94/100 |
| Claw Hair Clips (叠戴发夹) | Nov 2023 | Dec 2023 | 4-5 weeks | 91/100 |
| Mini Fridge Drawers (桌面小冰箱抽屉) | Oct 2023 | Feb 2024 | 16-18 weeks | 87/100 |

We are running this experiment transparently. Predictions and outcomes will be updated as they develop.