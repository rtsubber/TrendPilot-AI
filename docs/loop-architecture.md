# TrendPilot AI — Architecture & Closed Loop

## What It Does
Autonomous e-commerce agent that:
1. OBSERVE: Scans Douyin for trending products (Qwen2.5-VL watches video frames)
2. ANALYZE: Scores crossover probability, margin, viral potential (Qwen-Plus)
3. SOURCE: Finds product on Zendrop, verifies cost + images
4. CREATE: Creates Shopify draft listing with SEO-optimized content (Qwen-generated)
5. PUBLISH: Posts to Facebook + TikTok with trend-aware captions
6. LEARN: Reads GA4 sessions + Shopify sales data, calculates category weights
7. ADJUST: Boosts performing categories, flags underperformers, deprioritizes dead ones

Each cycle feeds back into the next. Categories that sell get boosted. Products that get views but no sales get different thumbnails. Products nobody sees get deprioritized.

## What Only Qwen Enables
1. Chinese NLP for crossover prediction — processes "软糯麻薯包" natively, not as a translation
2. Visual product intelligence from video frames — identifies products that haven't been named in English yet
3. Semantic supplier matching across languages — matches "玫瑰盐棒棒糖" to a Zendrop SKU
4. Cross-modal strategy — sees competitor landing pages, generates marketing copy
5. Self-referential loop — uses its own analysis outputs to adjust scoring weights

## Current Status
- Pipeline runs end-to-end in dry-run mode
- OBSERVE + ANALYZE working with real Douyin data
- SOURCE needs Zendrop browser agent (requires manual trigger)
- CREATE creates Shopify drafts (needs manual publish + images)
- PUBLISH posts to Facebook (working), TikTok (working)
- LEARN reads Shopify orders (working), GA4 sessions (just added, data flowing in 24-48h)
- ADJUST calculates category weights (baseline 1.0x, will adjust as sales data comes in)

## Scripts
- trendpilot-loop.py — Full closed-loop engine (OBSERVE→ANALYZE→SOURCE→CREATE→PUBLISH→LEARN→ADJUST)
- trendpilot-autopilot.py — Standalone autopilot (simpler, SOURCE→CREATE→PUBLISH focus)
- trendpilot-connector.py — Douyin trend scanner
- trendpilot-feedback-v2.py — Performance analysis
- ga4-sessions-connector.py — GA4 + Shopify session data
- shopify-sessions-analyzer.py — Shopify-only analytics
- thumbnail-optimizer.py — Category→pattern→A/B test recommendations
- video-reel-pipeline.py — Product video → TikTok + Facebook Reels (now trend-aware)
- post-to-facebook.sh — Facebook post (now --trend-first flag)

## Key Gaps
1. Zendrop sourcing still needs browser agent (can't fully automate without Playwright/Puppeteer)
2. Product images need to come from Zendrop or supplier (can't generate from text)
3. Shopify listings start as drafts (need manual review before publishing)
4. GA4 session data is 24-48h behind (real-time adjustment needs order webhooks)

## Hackathon Submission
- Track: 4 (Autopilot Agent)
- GitHub: https://github.com/rtsubber/TrendPilot-AI
- Live demo: https://epictrendsstore.com
- Architecture diagram in repo