# TrendPilot AI — Current State (Jun 24, 2026)

## What We Built Today
- `trendpilot-loop.py` — Full OBSERVE→ANALYZE→SOURCE→CREATE→PUBLISH→LEARN→ADJUST closed loop
- `trendpilot-learn-attention.py` — Attention-based feedback (not sales-based)
- `trendpilot-autopilot.py` — Standalone SOURCE→CREATE→PUBLISH pipeline
- Updated `video-reel-pipeline.py` — now prioritizes trend-matched products
- Updated `post-to-facebook.sh` — now has `--trend-first` flag

## The Closed Loop
```
OBSERVE (Douyin scan) → ANALYZE (crossover score) → SOURCE (Zendrop)
  → CREATE (Shopify listing) → PUBLISH (FB + TikTok) → LEARN (attention data)
  → ADJUST (category weights) → back to OBSERVE
```

## What Makes This an Autopilot (Not Just Automation)
1. LEARN reads attention signals (GA4 sessions, FB engagement, TikTok views)
2. ADJUST changes which products/categories to promote based on what's working
3. Cross-signal confirmation (2-of-3 required before major budget shifts)
4. Category diversity constraint (max 40% budget per category)
5. 20% increment rule (no wholesale pivots on noisy data)

## Claude's Key Recommendations
1. **Don't fake the Zendrop automation** — Call it a "supervised handoff node." The agent prepares everything, pauses for human approval before committing money. That's good system design.
2. **Demo the Chinese-to-English "wow" moment** — Show Douyin video → Qwen VL identifies unnamed product → English crossover score → Shopify listing. 90 seconds.
3. **Run LEARN against real Shopify order history** for non-1.0x weights. Even 0 sales, we have attention data.
4. **Why Qwen specifically** — The product doesn't exist in English when we find it. We're not translating. We're thinking in Chinese and acting in English. That's architecturally different.
5. **Alibaba Cloud** — DashScope is Alibaba Cloud. Deploy loop script on Function Compute for insurance.

## Current Status
- ✅ Full loop runs end-to-end in dry-run mode
- ✅ Cooling UV Arm Sleeves found on Zendrop (64.6% margin)
- ✅ Cooling UV Arm Sleeves pushed to Shopify (ID: 8819862569142)
- ⚠️ Product images not added yet (need from Zendrop)
- ⚠️ Facebook token lacks `pages_read_engagement` scope → can't pull engagement data
- ⚠️ GA4 data starts flowing in 24-48 hours (just added Jun 24)
- ⚠️ TikTok stats not populated yet
- ⚠️ All category weights are 1.0x (no signal data yet)

## Hackathon Submission
- Track: 4 (Autopilot Agent)
- Key differentiator: Autonomous closed loop with attention-based learning
- What depends on Qwen: Chinese video understanding, crossover prediction, semantic supplier matching, content generation, strategy analysis