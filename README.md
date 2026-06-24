# TrendPilot AI

> An autonomous e-commerce agent that spots trends on Douyin before they hit TikTok — then sources, lists, and markets the product while everyone else is still searching English keywords.

**Qwen Cloud Global AI Hackathon · Track 4: Autopilot Agent**

🔗 **Live Demo:** [epictrendsstore.com](https://epictrendsstore.com) (175+ real products, real Shopify store)

---

## What It Does

TrendPilot AI watches Chinese social media (Douyin) for emerging product trends, interprets visual and linguistic signals that English-only models cannot process, and autonomously executes the full commerce loop: **OBSERVE → ANALYZE → SOURCE → CREATE → PUBLISH → LEARN**.

**The core insight:** Douyin trends migrate to TikTok US with a **4–18 week lag**. That lag is a commercial window. Most sellers miss it because they search English hashtags. TrendPilot watches Douyin videos directly — the actual visual content, not metadata — and acts on what it finds before the trend surfaces in Western markets.

---

## Architecture

![TrendPilot Architecture Diagram](architecture/architecture-diagram.png)

### The Pipeline

| Step | What Happens | Qwen's Role |
|------|-------------|-------------|
| **OBSERVE** | Pulls trending Douyin content | Qwen2.5-VL ingests real video/image frames, identifies products visually |
| **ANALYZE** | Scores trend viability + crossover probability | Chinese NLP + visual extraction + cultural context scoring (0–100) |
| **SOURCE** | Matches to supplier inventory | Semantic bridge: "what I see in this video" → "which SKU matches it" |
| **CREATE** | Drafts listings and social content | Copywriting grounded in trend origin and cultural translation |
| **PUBLISH** | Posts to Shopify + social channels | Autonomous execution with margin guardrails (≥30% floor) |
| **LEARN** | Sales outcomes reshape future scoring | Shopify orders → metrics → Qwen evaluates → scoring weights adjust |

### Three Learning Surfaces

TrendPilot doesn't just "learn from sales." It has three distinct feedback loops:

#### 1. Sales Loop 📈
Shopify order webhooks → product performance metrics → Qwen-Plus evaluates which products work and why → scoring model adjusts weights (trend confidence, margin, crossover probability) → next trend evaluation is measurably smarter.

#### 2. Session Loop 👁️
Google Analytics 4 (live on Shopify) → which products get views, which traffic sources convert, which pages bounce → Qwen identifies pattern mismatches (500 views + 0 sales = thumbnail problem, not product problem) → ad hook and targeting adjustments.

#### 3. Thumbnail Loop 🖼️
Product category → research-backed thumbnail pattern (emotion face for pets, comparison split for beauty, lifestyle action for fitness) → generate A/B variants → measure click-through rates via GA4 → learn which patterns convert → apply winning patterns to new products.

Each cycle tightens the gap between prediction and outcome. A product that gets attention but doesn't convert gets different treatment than one that nobody sees — and the system knows the difference because it measures both.

---

## What Only Qwen Enables

This project is **architecturally dependent on Qwen** in ways that no alternative can replicate:

### 1. Chinese Cultural NLP at the Semantic Layer
Douyin content doesn't just use Chinese words — it carries cultural context that translation strips out. "软糯麻薯包" isn't just "chewy mochi bread"; it signals an entire aesthetic movement around texture-focused food content. Qwen processes this natively. An English-only model sees a translated label; Qwen sees the trend.

### 2. Crossover Probability Scoring
Qwen doesn't just identify a trend — it evaluates whether that trend will cross from Chinese to Western markets. This requires understanding: Is this product visually novel for a US audience? Is it easy to replicate? Does it have a cultural signature that travels?

### 3. Visual Product Intelligence Without Metadata
We don't scrape hashtags or captions. Qwen2.5-VL analyzes actual video frames — form factor, color palette, use case, demographic signals — to identify products that haven't been named in English yet. A trend that exists only as a visual phenomenon on Douyin is invisible to text-only pipelines.

### 4. The Semantic Sourcing Bridge
Qwen converts visual product intelligence into supplier catalog matches across a language and description gap. "This video shows a rose-gold magnetic vanity mirror with LED ring lighting" → matching a Zendrop SKU described in sparse English. This cross-language, cross-modal matching is where most pipelines break.

**Without Qwen**, the system could watch English TikTok and react to trends that already exist. **With Qwen**, it can predict which Chinese trends will arrive next — and that's a fundamentally different business.

---

## Live Douyin→TikTok Prediction Tracking

Three documented historical crossovers validate the hypothesis:

| Trend | Douyin Start | TikTok US Arrival | Lag | Crossover Score |
|-------|-------------|-------------------|-----|----------------|
| Mochi Bread (软糯麻薯包) | Dec 2023 | Jan 2024 | 6–7 weeks | 94/100 |
| Claw Hair Clips (叠戴发夹) | Nov 2023 | Dec 2023 | 4–5 weeks | 91/100 |
| Mini Fridge Drawers (桌面小冰箱抽屉) | Oct 2023 | Feb 2024 | 16–18 weeks | 87/100 |

**Live experiment (started June 22, 2026):** Tracking 5 active Douyin predictions through TrendPilot's pipeline. Current predictions include UV-Protective Arm Sleeves (92/100), Magnetic Vanity Mirrors (87/100), and Rose Salt Lollipops (81/100). Results published as they develop in the [`prediction-tracking/`](prediction-tracking/) directory.

---

## Project Structure

```
TrendPilot-AI/
├── README.md                          # This file
├── LICENSE                             # MIT
├── requirements.txt                    # Python dependencies
├── .gitignore                          # Standard Python gitignore
├── architecture/
│   ├── architecture-diagram.html       # Interactive architecture diagram
│   └── architecture-diagram.png        # Static architecture image
├── scripts/
│   ├── trendpilot-feedback-loop.py      # Sales feedback → scoring adjustment
│   ├── trendpilot-feedback-v2.py        # Video performance primary signal
│   ├── ga4-sessions-connector.py        # GA4 session data → Qwen analysis
│   ├── shopify-sessions-analyzer.py     # Shopify order data → ad optimization
│   └── thumbnail-optimizer.py           # Thumbnail A/B testing with Qwen VL
├── docs/
│   └── devpost-submission-v2.md         # Full hackathon submission text
├── prediction-tracking/
│   ├── douyin_trends_*.json             # Douyin trend snapshots
│   ├── feedback_*.json                  # Feedback loop results
│   ├── sessions_analysis_*.json         # GA4/Shopify session analyses
│   └── thumbnail_analysis_*.json        # Thumbnail optimization analyses
└── alibaba-cloud-deployment/
    ├── deploy-to-alibaba-cloud.md       # Deployment guide
    └── index.py                         # Function Compute handler (Qwen via DashScope)
```

---

## Setup

### Prerequisites

- Python 3.10+
- Shopify store with API access
- Qwen Cloud API key (via Alibaba Cloud DashScope)
- GA4 property with service account access (optional, for session loop)

### Installation

```bash
git clone https://github.com/ronsublett/TrendPilot-AI.git
cd TrendPilot-AI
pip install -r requirements.txt
```

### Configuration

Create a `.env` file in the project root:

```env
# Qwen Cloud API (required)
DASHSCOPE_API_KEY=<your-dashscope-api-key>

# Shopify (required for publish + sales loop)
SHOPIFY_STORE=your-store.myshopify.com
SHOPIFY_TOKEN=<your-shopify-access-token>

# GA4 (optional, for session loop)
GA4_PROPERTY_ID=your_property_id
GOOGLE_APPLICATION_CREDENTIALS=path/to/service-account.json

# Zendrop (optional, for sourcing)
ZENDROP_EMAIL=your@email.com
ZENDROP_PASSWORD=<your-zendrop-password>

# Social media APIs (optional, for publish step)
FB_PAGE_TOKEN=<your-facebook-page-token>
TIKTOK_SESSION_ID=your_tiktok_session
```

### Running the Pipeline

```bash
# Full feedback loop (sales + scoring adjustment)
python scripts/trendpilot-feedback-loop.py

# Video performance analysis (primary signal for early-stage stores)
python scripts/trendpilot-feedback-v2.py

# GA4 session analysis → ad optimization recommendations
python scripts/ga4-sessions-connector.py --days 7

# Shopify order analysis → product recommendations
python scripts/shopify-sessions-analyzer.py --ad-tips

# Thumbnail optimization with Qwen VL
python scripts/thumbnail-optimizer.py --generate
```

---

## Alibaba Cloud Deployment

TrendPilot can run as a serverless function on Alibaba Cloud Function Compute 3.0, using Qwen models via DashScope API. See [`alibaba-cloud-deployment/deploy-to-alibaba-cloud.md`](alibaba-cloud-deployment/deploy-to-alibaba-cloud.md) for full deployment instructions.

The sample handler in [`alibaba-cloud-deployment/index.py`](alibaba-cloud-deployment/index.py) demonstrates calling Qwen2.5-VL and Qwen-Plus via DashScope for trend analysis and product scoring.

---

## Key Design Decisions

### Adaptive Scheduling
Not a cron job — the agent evaluates trend signal strength, current inventory exposure, and recent performance before initiating a run. It can trigger an extra run when a trend scores ≥85 crossover or ≥8.0 viability, but never exceeds 3 runs/day.

### Margin Guardrails
Every product must meet a minimum 30% margin threshold before auto-approval. Products below threshold are flagged for human review. Typical margins run 62–67% with verified supplier costs.

### Uncertainty Handling
The agent flags low-confidence runs for human review rather than skipping or forcing. When it's uncertain, it says so — and provides the reasoning so humans can make informed decisions.

---

## Real Production Numbers

- **175+ products** live on Shopify through the existing pipeline
- Heatless curlers scored 8.45/10 viability, listed at $24.99 with 62% margin
- Boxing headgear scored 6.85/10, below auto-approval threshold, flagged for human review
- Typical margins: 62–67% (Zendrop supplier costs verified per-product)
- False positive rate reduced from ~40% to under 10% with crossover probability scoring

---

## Built With

- **Qwen2.5-VL** — Visual product intelligence, video frame analysis, thumbnail optimization
- **Qwen-Plus** — Trend scoring, crossover probability, cultural NLP
- **Qwen-Turbo** — Fast routing decisions, format validation
- **Shopify API** — Product management, order webhooks
- **Zendrop API** — Supplier catalog matching, product sourcing
- **Google Analytics 4** — Session data, conversion tracking
- **Facebook Graph API** — Automated social publishing
- **TikTok Creative Center** — Trend validation
- **Python** — Pipeline orchestration

---

## Challenges We Overcame

1. **Chinese cultural context false positives** — Early versions flagged regionally-specific trends with zero US crossover potential. Built a crossover probability layer (engagement velocity, product universality, Western lifestyle compatibility) reducing false positives from ~40% to under 10%.

2. **Visual-to-SKU matching precision** — Supplier catalogs are sparse and inconsistent. Built a multi-pass semantic matching system cross-referencing visual attributes, translated descriptions, and category taxonomies.

3. **The prediction window is wide** — 4–18 weeks is a big range. Built timing-aware supplier selection: fast-crossover products get dropshipped for speed; slow-crossover products need pre-positioned inventory.

---

## What's Next

- **Expand the prediction corpus** — More documented Douyin→TikTok crossovers, refined by product category
- **Category-specific scoring weights** — Fashion trends move differently than kitchen gadgets
- **Agent Suite integration** — TrendPilot plugs into existing infrastructure (AgentSeek, Local-Eye, AgentPay)
- **Public prediction tracking** — Open the live experiment so results are auditable
- **Thumbnail A/B optimizer** — Research-backed patterns → generate variants → measure clicks → learn

---

## License

MIT — see [LICENSE](LICENSE)

---

*Submitted for the Qwen Cloud Global AI Hackathon, Track 4: Autopilot Agent*
*Last updated: June 2026*