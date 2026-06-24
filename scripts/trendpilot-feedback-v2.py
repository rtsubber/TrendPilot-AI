#!/usr/bin/env python3
"""
TrendPilot Feedback Loop — Video Performance Primary Signal
===========================================================

In the attention phase (where we are now), video performance is the PRIMARY
signal, not sales. We have 0 consistent sales data, but we DO have views,
likes, comments, shares, and watch time.

The loop works in two layers:
1. CONTENT QUALITY: Did this video work? What should we change?
2. TREND VALIDATION: Does this category have legs? Make more or skip?

Primary signal: Video performance (views, engagement, watch time)
Secondary signal: Sales data (kicks in when we have real volume)
Tertiary signal: Douyin trends (early warning for TikTok crossover)
"""

import os
import json
import requests
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Qwen Cloud API
DASHSCOPE_API_KEY = os.environ.get("DASHSCOPE_API_KEY", "")
if not DASHSCOPE_API_KEY:
    env_file = Path(__file__).parent.parent / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("DASHSCOPE_API_KEY="):
                DASHSCOPE_API_KEY = line.split("=", 1)[1].strip()
                break

QWEN_API_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"

# Performance thresholds (configurable)
THRESHOLDS = {
    "views_high": 500,       # Above this = good reach
    "views_medium": 200,    # Above this = decent, below = underperforming
    "engagement_rate_high": 0.05,  # 5% like/comment rate = strong engagement
    "engagement_rate_low": 0.02,   # Below 2% = weak engagement
    "save_rate_high": 0.01,  # 1% save rate = strong intent
    "share_rate_high": 0.005,  # 0.5% share rate = viral potential
    "sales_high": 3,          # 3+ sales = real demand
    "sales_low": 1,           # 1 sale = marginal
}

# Category scoring adjustments
CATEGORY_ADJUSTMENTS = {
    "double_down": 1.5,     # High views + high engagement → make MORE of this
    "adjust_angle": 1.0,    # High views + low engagement → try different approach
    "moderate": 0.8,        # Medium views → keep going but don't over-invest
    "deprioritize": 0.5,    # Low views + low engagement → pause this category
    "kill": 0.2,            # Very low everything → stop making content for this
}

def analyze_video_performance(performance_data):
    """
    Analyze video performance and return content quality insights.
    
    performance_data should include:
    - views, likes, comments, shares, saves
    - watch_time_pct (percentage of video watched on average)
    - product_category, product_name
    - video_url (for Qwen VL analysis)
    """
    views = performance_data.get("views", 0)
    likes = performance_data.get("likes", 0)
    comments = performance_data.get("comments", 0)
    shares = performance_data.get("shares", 0)
    saves = performance_data.get("saves", 0)
    watch_time_pct = performance_data.get("watch_time_pct", 0)
    
    total_engagement = likes + comments + shares + saves
    engagement_rate = total_engagement / views if views > 0 else 0
    save_rate = saves / views if views > 0 else 0
    share_rate = shares / views if views > 0 else 0
    
    # Determine performance tier
    if views >= THRESHOLDS["views_high"]:
        if engagement_rate >= THRESHOLDS["engagement_rate_high"]:
            tier = "viral"  # High views, high engagement
            action = "double_down"
        elif save_rate >= THRESHOLDS["save_rate_high"]:
            tier = "useful"  # High views, high saves (people find it useful)
            action = "double_down"
        elif share_rate >= THRESHOLDS["share_rate_high"]:
            tier = "shareable"  # High views, high shares (shareworthy)
            action = "double_down"
        else:
            tier = "meh"  # High views but people don't care
            action = "adjust_angle"
    elif views >= THRESHOLDS["views_medium"]:
        if engagement_rate >= THRESHOLDS["engagement_rate_high"]:
            tier = "sleeper"  # Medium views but high engagement = niche audience loves it
            action = "double_down"
        else:
            tier = "average"  # Just okay
            action = "moderate"
    else:
        if engagement_rate >= THRESHOLDS["engagement_rate_low"]:
            tier = "weak"  # Low views, barely any engagement
            action = "deprioritize"
        else:
            tier = "dead"  # Nothing worked
            action = "kill"
    
    # Watch time analysis (separate from engagement)
    if watch_time_pct >= 0.7:
        retention = "strong"  # People watched most of it
    elif watch_time_pct >= 0.4:
        retention = "okay"   # Lost people midway
    else:
        retention = "weak"    # People bounced early
    
    return {
        "views": views,
        "total_engagement": total_engagement,
        "engagement_rate": round(engagement_rate, 4),
        "save_rate": round(save_rate, 4),
        "share_rate": round(share_rate, 4),
        "watch_time_pct": watch_time_pct,
        "performance_tier": tier,
        "retention": retention,
        "recommended_action": action,
        "category_multiplier": CATEGORY_ADJUSTMENTS[action],
    }

def adjust_trend_scoring(category_scores, video_performances):
    """
    Adjust trend category scores based on video performance data.
    
    category_scores: dict of {category: current_score}
    video_performances: list of performance_data dicts
    
    Returns: updated category_scores
    """
    # Group performances by category
    category_perfs = {}
    for perf in video_performances:
        cat = perf.get("product_category", "default")
        if cat not in category_perfs:
            category_perfs[cat] = []
        analysis = analyze_video_performance(perf)
        category_perfs[cat].append(analysis)
    
    # Calculate adjustment for each category
    for cat, perfs in category_perfs.items():
        if cat not in category_scores:
            continue
        
        # Average the multipliers from all videos in this category
        avg_multiplier = sum(p["category_multiplier"] for p in perfs) / len(perfs)
        
        # Check retention (watch time) — this affects content quality, not trend quality
        avg_retention = sum(p["watch_time_pct"] for p in perfs) / len(perfs)
        
        # Apply multiplier to category score
        old_score = category_scores[cat]
        new_score = old_score * avg_multiplier
        
        # If retention is weak, that's a content problem, not a trend problem
        # Reduce the penalty — the trend might be good, just the video wasn't
        if avg_retention < 0.4 and avg_multiplier < 1.0:
            # Content quality issue — don't kill the category, flag for video improvement
            new_score = max(new_score, old_score * 0.7)  # Soften the penalty
            retention_note = "⚠️ Low retention — trend may be valid, video needs improvement"
        else:
            retention_note = None
        
        category_scores[cat] = round(new_score, 1)
        
        print(f"  {cat}: {old_score} → {category_scores[cat]} (x{avg_multiplier:.1f})")
        if retention_note:
            print(f"    {retention_note}")
    
    return category_scores

def generate_content_recommendations(video_performances):
    """
    Use Qwen to analyze video performance and generate content improvement recommendations.
    """
    prompt = f"""You are a TikTok content strategist. Analyze the following video performance data and give specific, actionable recommendations for improving future videos.

Video Performance Data:
{json.dumps(video_performances, indent=2)}

For each product category, analyze:
1. What worked (high engagement = good hook, good product angle)
2. What didn't work (low retention = bad pacing, weak opening, unclear value prop)
3. Specific improvements for the next video (better hook, different angle, text overlay changes)
4. Whether to continue this category or try something different

Format as JSON with keys: category, performance_tier, what_worked, what_didnt, next_video_tips, continue_category"""

    headers = {
        "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "model": "qwen-plus",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 2000,
        "temperature": 0.4,
    }
    
    try:
        response = requests.post(QWEN_API_URL, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        return result["choices"][0]["message"]["content"]
    except Exception as e:
        return f"ERROR: {str(e)}"

def run_feedback_loop(category_scores_file=None, video_performances_file=None, output_dir="trendpilot-data"):
    """
    Run the complete feedback loop.
    
    Phase 1 (current): Video performance is PRIMARY signal
    Phase 2 (later): Sales data becomes PRIMARY when we have volume
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print("🔄 TrendPilot Feedback Loop")
    print("=" * 60)
    print("Phase: ATTENTION (video performance is primary signal)")
    print()
    
    # Load or create default category scores
    if category_scores_file and Path(category_scores_file).exists():
        with open(category_scores_file) as f:
            data = json.load(f)
            category_scores = data.get("category_scores", data)
    else:
        # Default scores based on what we know
        category_scores = {
            "pet": 75,       # Cat toy got 463 views, pet content is our top performer
            "kitchen": 70,   # Kitchen chopper got 699 views, strong category
            "fitness": 55,   # Boxing got 469 views, decent
            "beauty": 50,    # Untested
            "tech": 45,      # AI glasses posted, results TBD
            "default": 50,   # Unknown categories start at 50
        }
    
    print("📊 Current Category Scores:")
    for cat, score in sorted(category_scores.items(), key=lambda x: x[1], reverse=True):
        print(f"  {cat}: {score}/100")
    print()
    
    # Load video performances
    if video_performances_file and Path(video_performances_file).exists():
        with open(video_performances_file) as f:
            video_performances = json.load(f)
    else:
        # Use what we know from TikTok stats
        video_performances = [
            {
                "product_name": "Cat Toy",
                "product_category": "pet",
                "views": 463,
                "likes": 14,
                "comments": 2,
                "shares": 0,
                "saves": 5,
                "watch_time_pct": 0.65,
                "platform": "tiktok",
            },
            {
                "product_name": "Kitchen Chopper",
                "product_category": "kitchen",
                "views": 699,
                "likes": 18,
                "comments": 3,
                "shares": 1,
                "saves": 8,
                "watch_time_pct": 0.72,
                "platform": "tiktok",
            },
            {
                "product_name": "Boxing Trainer",
                "product_category": "fitness",
                "views": 469,
                "likes": 12,
                "comments": 1,
                "shares": 0,
                "saves": 3,
                "watch_time_pct": 0.55,
                "platform": "tiktok",
            },
        ]
    
    print("📈 Video Performance Analysis:")
    for perf in video_performances:
        analysis = analyze_video_performance(perf)
        print(f"\n  {perf['product_name']} ({perf['product_category']}):")
        print(f"    Views: {perf['views']} | Engagement: {analysis['engagement_rate']:.1%} | Tier: {analysis['performance_tier']}")
        print(f"    Save rate: {analysis['save_rate']:.1%} | Share rate: {analysis['share_rate']:.1%} | Retention: {analysis['retention']}")
        print(f"    Action: {analysis['recommended_action']} (x{analysis['category_multiplier']})")
    
    # Adjust category scores based on video performance
    print("\n🔄 Adjusted Category Scores (based on video performance):")
    updated_scores = adjust_trend_scoring(category_scores, video_performances)
    
    # Generate content recommendations
    print("\n💡 Content Recommendations:")
    recommendations = generate_content_recommendations(video_performances)
    print(recommendations[:1000])  # Print first 1000 chars
    
    # Save everything
    output = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "phase": "attention",
        "primary_signal": "video_performance",
        "secondary_signal": "sales_data",
        "thresholds": THRESHOLDS,
        "original_scores": category_scores,
        "updated_scores": updated_scores,
        "video_performances": video_performances,
        "performance_analyses": [analyze_video_performance(p) for p in video_performances],
        "content_recommendations": recommendations,
    }
    
    output_file = output_path / f"feedback-loop-{datetime.now().strftime('%Y-%m-%d')}.json"
    with open(output_file, "w") as f:
        json.dump(output, f, indent=2, default=str)
    
    print(f"\n✅ Feedback loop complete. Results saved to {output_file}")
    
    return output

if __name__ == "__main__":
    run_feedback_loop()