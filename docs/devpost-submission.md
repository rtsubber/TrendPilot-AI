# Sublett Labs Autopilot — The Self-Driving Business
## Track 4: Autopilot Agent

**Project Name:** Sublett Labs Autopilot

**Tagline:** An AI agent that discovers products, sources them, lists them, promotes them, and learns from the results — and uses itself to decide WHAT to promote and HOW to promote it.

---

### The Problem

Every e-commerce business and SaaS company faces the same challenge: **which product do you promote, where, and how?** Most founders guess based on gut feeling. Even with data, connecting trend discovery → product sourcing → marketing → performance analysis → strategy adjustment is manual, slow, and disconnected.

We built Sublett Labs Autopilot to solve this — not with a dashboard of recommendations, but with a **fully autonomous closed loop** that discovers, creates, promotes, learns, and adjusts without human intervention.

### What It Does

Sublett Labs Autopilot has two interconnected modes:

**🔍 Store Autopilot (TrendPilot AI)** — Discovers trending products from Chinese social media, sources them, lists on Shopify, promotes on Facebook & TikTok, and learns from performance data.

1. **OBSERVE** — Scans Douyin (Chinese TikTok) for trending products using Qwen2.5-VL to analyze actual video content
2. **ANALYZE** — Scores crossover potential (how likely is this Chinese trend to succeed in the US market?)
3. **SOURCE** — Searches supplier catalogs and Zendrop for the trending product; creates Shopify listing autonomously
4. **CREATE** — Generates SEO-optimized product descriptions with Qwen-Plus
5. **PUBLISH** — Posts to Facebook and TikTok with trend-optimized captions
6. **LEARN** — Analyzes attention signals (GA4 sessions, Facebook engagement, TikTok views)
7. **ADJUST** — Updates category weights and promotion strategy based on what's working

**🏆 Product Autopilot** — Scores your products against competitors, generates promotion strategies, and feeds them to marketing agents.

1. **SCAN** — Qwen2.5-VL visually analyzes competitor landing pages (layout, pricing, social proof, CTAs)
2. **ANALYZE** — Qwen-Plus extracts features, pricing tiers, weaknesses, and positioning
3. **SCORE** — Ranks products by market readiness: usability (25%), competitive gap (30%), market readiness (25%), distribution potential (20%)
4. **GENERATE** — Creates promotion strategies per product: comparison articles, outreach emails, SEO briefs, directory submissions
5. **FEED** — Routes the #1 ranked product to the Facebook posting agent (Sublett Labs Autopilot Post)
6. **MEASURE** — Tracks post performance, outreach reply rates, and sign-up conversions
7. **RE-RANK** — Adjusts product priorities based on real promotion outcomes

**The self-referential loop:** Product Autopilot ranked Local-Eye (our scam detection Chrome extension) as #1 with a score of 31.8/40. Then our Store Autopilot agent posted about Local-Eye on Facebook — automatically, without human input. The system decided WHAT to promote and HOW to promote it.

### Why Only Qwen Enables This

**1. Visual intelligence across languages.** Qwen2.5-VL watches Chinese Douyin videos and understands what the product IS, not just what the text says. It sees the product demonstration, identifies the mechanism, estimates the price range from visual quality, and predicts US crossover potential — all from video frames. Text-only models cannot do this. Chinese NLP models can't analyze video. Qwen VL does both.

**2. Visual competitor analysis.** When Product Autopilot scans competitor landing pages, Qwen2.5-VL sees what humans see — layout hierarchy, trust badges, testimonial placement, CTA design, pricing presentation. It extracts competitive positioning from visual design, not just from scraped text. This is information that traditional scraping fundamentally cannot access.

**3. Cross-modal strategy generation.** The same model that watches a Douyin video (visual input) can write an English product description (text output). The same model that analyzes a competitor's landing page (visual) can generate a comparison article (text). This visual-to-strategic pipeline is unique to multimodal Qwen.

**4. The self-referential decision.** Product Autopilot uses Qwen to score products and decide which one to promote. The scoring isn't a static algorithm — it's Qwen reasoning about competitive gaps, market readiness, and distribution potential. The "what to promote" decision is itself an AI judgment, not a hardcoded rule. And then the "how to promote" decision flows from that same judgment.

**5. PULSE adaptive scheduling.** The agent decides WHEN to run based on real market signals. PULSE calculates a score from trend data, channel health, and revenue signals. If PULSE is COLD (<30/100), it skips. If HOT (>60/100), it runs immediately and schedules a follow-up in 2 hours. This isn't cron-based automation — it's a quantitative-trader-style scheduling system that reacts to market conditions in real-time.

Without Qwen, we'd have cron jobs and spreadsheets. With Qwen, we have an autonomous agent that sees, thinks, decides, and acts.

### Validation: Real Production Data

**Store Autopilot (Epic Trends Store):**
- 178 active products on Shopify (real store: epictrendsstore.com)
- Real Facebook posts generated and published autonomously (both Epic Trends Store and Sublett Labs pages)
- Real TikTok videos posted (463, 699, 469 views on 3 test videos)
- Cooling UV Arm Sleeves discovered on Douyin → sourced on Zendrop (64.6% margin) → listed on Shopify (ID: 8819862569142) — full loop
- Douyin trend crossover scores generated by Qwen VL (not hardcoded)

**Product Autopilot (Sublett Labs):**
- 5 products scored against 20 competitors using Qwen-Plus AI
- Ranking output (from actual run, June 25, 2026):

| Product | Score | Distribution | Method |
|---------|-------|-------------|--------|
| Local-Eye | 31.8/40 | Chrome extension | 🧠 Qwen AI |
| Clozr | 30.2/40 | SaaS self-serve | 🧠 Qwen AI |
| ResumeForge | 29.8/40 | SaaS self-serve | 🧠 Qwen AI |
| Clara AI Phone Agent | 26.4/40 | Phone service | 🧠 Qwen AI |
| AgentSeek | 23.4/40 | Marketplace | 🧠 Qwen AI |

- Full competitive analysis generated for Local-Eye (20 competitors scanned)
- Qwen-generated outputs: competitive comparison article, podcast outreach email, journalist pitch, SEO content brief
- **The loop closes:** after ranking, Sublett Labs Autopilot Post automatically promoted Local-Eye (#1) on Facebook

**PULSE Scoring (real production data):**
- Trend signal: Douyin scan data + crossover scores
- Channel health: Facebook page engagement data
- Revenue signal: Shopify order count + GA4 session data
- Momentum detection: breakout acceleration (>15 points/check forces HOT override)
- Cold streak detection: 3+ consecutive COLD readings drops to 1/day for 48h

### Architecture

```
Sublett Labs Autopilot
├── Store Autopilot (TrendPilot AI)
│   ├── OBSERVE — Douyin trend scanning + Qwen VL video analysis
│   ├── ANALYZE — Crossover scoring + category weight adjustment
│   ├── SOURCE — Supplier catalog search + Zendrop browser automation
│   ├── CREATE — Shopify listing creation with Qwen-Plus descriptions
│   ├── PUBLISH — Facebook + TikTok posting with deduplication
│   ├── LEARN — Attention-based feedback (GA4, FB engagement, TikTok views)
│   ├── ADJUST — Category weight updates + 2-of-3 signal confirmation
│   └── PULSE — Adaptive scheduling based on market signals
│
├── Product Autopilot
│   ├── SCAN — Qwen2.5-VL competitor landing page analysis
│   ├── ANALYZE — Feature extraction, pricing, positioning
│   ├── SCORE — Weighted market readiness ranking (Qwen-Plus)
│   ├── GENERATE — Comparison articles, outreach emails, SEO briefs
│   ├── FEED — Route #1 product to Sublett Labs Facebook agent
│   ├── MEASURE — Track post performance and conversion outcomes
│   └── RE-RANK — Adjust priorities based on real results
│
└── Unified Dashboard
    ├── PULSE score + signal breakdown
    ├── Product rankings (live)
    ├── Recent Facebook posts (both pages)
    ├── Pipeline status (all 14 steps)
    └── "What the system did today" summary
```

**Tech Stack:**
- **Qwen2.5-VL** (DashScope API) — video analysis, competitor visual analysis, crossover prediction
- **Qwen-Plus** (DashScope API) — text generation, scoring, strategy, captions
- **Python** — scoring engine, pipeline orchestration, data collection
- **Shopify Admin API** — product listing, order data
- **Facebook Graph API** — autonomous posting
- **OpenClaw** — agent orchestration, scheduling, heartbeat monitoring

### What's Next

1. **Live outcome tracking** — Connect FEED → MEASURE → RE-RANK with real Facebook engagement data (needs pages_read_engagement permission)
2. **Multi-product rotation** — Sublett Labs Autopilot Post rotates through top 3 products based on ranking
3. **Weekly re-scanning** — Product Autopilot re-scans competitor pages weekly to detect pricing/feature changes
4. **GA4 conversion funnel** — Track full funnel from ad impression → site visit → product page → checkout
5. **AgentPay integration** — When agents transact on AgentSeek, factor payment volume into market readiness scoring

### Built With

qwen2.5-vl, qwen-plus, python, dashscope-api, shopify-api, facebook-graph-api, openclaw