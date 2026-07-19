# Demo Video Script — Sublett Labs Autopilot
## Qwen Cloud Global AI Hackathon | Track 4: Autopilot Agent
## Target: 3 minutes (180 seconds)

---

## Setup Before Recording
- Open these tabs in browser:
  1. `https://sublettlabs.com` (homepage)
  2. `https://epictrendsstore.com` (Shopify store — 106 products)
  3. Terminal showing a recent TrendPilot scan output
  4. The architecture diagram (`architecture-diagram.png`)
- Screen capture tool ready (OBS, Loom, or QuickTime)
- Microphone on, room quiet
- Have the Qwen VL script ready to run in terminal

---

## Script

### [0:00–0:15] — The Hook

**On screen:** Sublett Labs homepage — scroll down slowly to show product cards.

**Voice:**
> "What if an AI agent could discover trending products, source them, list them on your store, promote them on social media, and then learn from what worked — all on its own? We built that. It's called Sublett Labs Autopilot, and it's been running in production for months."

---

### [0:15–0:45] — Store Autopilot: OBSERVE + ANALYZE

**On screen:** Switch to terminal. Run a Douyin trend scan or show recent scan output.

**Voice:**
> "Here's the first loop — Store Autopilot. It starts by watching Douyin, the Chinese version of TikTok. Qwen2.5-VL analyzes actual video content — not text, not tags — the video itself. It sees the product, understands what it does, estimates the price range, and predicts whether this trend will crossover to the US market."

> "This is the part that only Qwen can do. A text model can't watch video. A Chinese-only model can't generate English product descriptions. Qwen VL does both — it thinks in Chinese and acts in English."

**On screen:** Show a crossover score output if available.

---

### [0:45–1:15] — Store Autopilot: SOURCE + CREATE + PUBLISH

**On screen:** Switch to Shopify store. Scroll through products.

**Voice:**
> "When a product scores high enough, the agent sources it from Zendrop or CJ Dropshipping — real supplier catalogs with real pricing. Then Qwen-Plus writes the SEO-optimized product description, and the agent publishes it to Shopify automatically."

> "We have 106 active products on Epic Trends Store right now. Real products, real margins, real supplier data. This isn't a demo store."

**On screen:** Show a Facebook post or TikTok video that was auto-posted.

> "Then it promotes them. These Facebook posts and TikTok videos were generated and posted autonomously — captions, hashtags, timing, all by the agent."

---

### [1:15–1:50] — Product Autopilot: The Self-Referential Loop

**On screen:** Show the product rankings table from `rankings-2026-06-28.json` or the architecture diagram.

**Voice:**
> "Here's where it gets wild. We built a second loop — Product Autopilot — that scores our own SaaS products against competitors using Qwen VL visual analysis. It scans competitor landing pages, extracts features, pricing, positioning, and ranks our products by market readiness."

> "Local-Eye scored 33 out of 40 — highest in the lineup. And then... our other agent automatically promoted Local-Eye on Facebook. The system decided WHAT to promote and HOW to promote it. Zero human input on that decision."

> "That's the self-referential loop. The agent that ranks products also feeds the agent that promotes them."

---

### [1:50–2:20] — PULSE + The Feedback Loop

**On screen:** Switch to architecture diagram. Point to the PULSE and LEARN sections.

**Voice:**
> "The agent also decides WHEN to run. PULSE is our adaptive scheduling system — it calculates a score from trend signals, channel health, and revenue data. If PULSE is cold, it skips. If it's hot, it runs immediately and schedules a follow-up in two hours."

> "And it learns. After every cycle, the agent analyzes attention signals — GA4 sessions, Facebook engagement, TikTok views. Even with zero sales, it learns from what people looked at. When we had 181 products and most weren't performing, the agent scored all of them, identified 75 with low trendability, and the operator approved archiving them. The store went from 181 to 106 products — focused, curated, better margins."

---

### [2:20–2:45] — Why Qwen

**On screen:** Text overlay or simple slide:

```
Qwen2.5-VL → watches video, analyzes competitors
Qwen-Plus → writes descriptions, scores, strategizes
DashScope API → one model, multimodal, cross-language
```

**Voice:**
> "Why Qwen specifically? Three reasons. Qwen2.5-VL sees video and landing pages — it extracts intelligence from visual content that text-only models fundamentally can't. Qwen-Plus generates English product descriptions from Chinese video analysis — cross-modal, cross-language. And it's all one API, one model family, one brain that can both see and write."

---

### [2:45–3:00] — Close

**On screen:** Sublett Labs homepage, zoom on the 6 product cards.

**Voice:**
> "Sublett Labs Autopilot — the self-driving business. It's not a demo. It's not a prototype. It's running right now, on real data, making real decisions, and learning every cycle. Built with Qwen2.5-VL and Qwen-Plus on DashScope."

> "This is what autopilot looks like."

**On screen:** End card — "Sublett Labs Autopilot | Qwen Cloud Global AI Hackathon 2026 | sublettlabs.com"

---

## Recording Tips

1. **Screen flow:** Homepage → Terminal (scan) → Shopify (products) → Facebook/TikTok (posts) → Architecture diagram → Homepage → End card
2. **Pace:** Don't rush. 3 minutes is plenty. Pause briefly between sections.
3. **Voice:** Conversational, not corporate. You're showing something you built, not pitching investors.
4. **If you stumble:** Just re-record that section. Edit it together in iMovie or CapCut (free).
5. **Zoom in** on the important data (scores, rankings, product counts) so judges can read it.
6. **Keep the architecture diagram on screen for at least 10 seconds** — judges pause and study these.

## What to Show on Screen (Quick Reference)

| Time | Screen | What to do |
|------|--------|------------|
| 0:00 | sublettlabs.com | Scroll slowly, show all 6 products |
| 0:15 | Terminal | Run scan or show recent output |
| 0:45 | epictrendsstore.com | Scroll products, show a few listings |
| 0:55 | Facebook page | Show an auto-posted product post |
| 1:00 | TikTok | Show an auto-posted video (463 views) |
| 1:15 | rankings JSON | Show the product scores table |
| 1:25 | Facebook | Show the Local-Eye auto-post |
| 1:50 | architecture-diagram.png | Point to PULSE + LEARN sections |
| 2:05 | Shopify admin | Show 106 active products (post-cull) |
| 2:20 | Text overlay | Qwen model list |
| 2:45 | sublettlabs.com | Zoom on products, end card |

## Tools for Recording

- **Mac:** QuickTime (File → New Screen Recording) + built-in mic
- **Windows:** OBS Studio (free) or Loom (free tier)
- **Editing:** CapCut (free, easy) or iMovie (Mac, free)
- **Upload:** YouTube unlisted or directly to Devpost

## After Recording

1. Upload to YouTube as **unlisted** (or directly to Devpost if they accept file upload)
2. Copy the video URL
3. Go to https://qwencloud-hackathon.devpost.com
4. Create new project
5. Paste `devpost-submission.md` content into description
6. Upload `architecture-diagram.png`
7. Paste video URL
8. Submit before deadline (July 20)

---

*Good luck, Ron. You've got this. The product is real — just show it.*