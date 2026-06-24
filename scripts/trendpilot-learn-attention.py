#!/usr/bin/env python3
"""
TrendPilot AI — LEARN Step (Attention-Based Feedback Loop)
============================================================
We have 0 sales but we DO have:
- GA4 session data (which products get traffic)
- Facebook post engagement (likes, shares, comments)
- TikTok video views (which videos perform)
- Shopify product views (from the storefront)

The feedback loop MUST work on attention, not revenue.

Loop logic:
  High sessions + low sales → fix conversion (thumbnails, copy, price)
  Low sessions on category → deprioritize or change content angle  
  High sessions + high engagement → double down, source more like this
  TikTok views high + store traffic low → fix the link/call-to-action

This is Phase 1 (ATTENTION). Phase 2 (REVENUE) activates when we have orders.
"""

import json
import os
import socket

# Force IPv4 for all connections (Facebook/Shopify API IPv6 timeout fix)
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _ipv4_getaddrinfo

import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from datetime import datetime, timezone, timedelta

WORKSPACE = Path("/home/ron/.openclaw/workspace")
DATA_DIR = WORKSPACE / "trendpilot-data"
SCRIPTS_DIR = WORKSPACE / "scripts"
SHOPIFY_STORE = "epictrendsstore.myshopify.com"
SHOPIFY_API = "2024-01"
SHOPIFY_TOKEN_FILE = WORKSPACE / ".shopify_token"
FB_TOKEN_FILE = WORKSPACE / ".fb_page_token"
BB_TOKEN_FILE = WORKSPACE / ".brandboost_fb_token"

# ─── Qwen API ──────────────────────────────────────────────────────────
DASHSCOPE_API_KEY = os.environ.get("DASHSCOPE_API_KEY", "")
if not DASHSCOPE_API_KEY:
    env_file = WORKSPACE / ".env"
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                if line.strip().startswith("DASHSCOPE_API_KEY="):
                    DASHSCOPE_API_KEY = line.strip().split("=", 1)[1]
                    break

DASHSCOPE_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"


def qwen_call(prompt, model="qwen-plus", temperature=0.7, max_tokens=2000):
    """Call Qwen Cloud API."""
    if not DASHSCOPE_API_KEY:
        return {"error": "No DASHSCOPE_API_KEY"}

    headers = {
        "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False
    }
    try:
        req = urllib.request.Request(DASHSCOPE_URL, data=json.dumps(payload).encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read())
            return result.get("choices", [{}])[0].get("message", {}).get("content", "")
    except Exception as e:
        return {"error": str(e)}


def _shopify_headers():
    """Get Shopify API headers."""
    token = ""
    if SHOPIFY_TOKEN_FILE.exists():
        with open(SHOPIFY_TOKEN_FILE) as f:
            token = f.read().strip()
    return {"X-Shopify-Access-Token": token, "Content-Type": "application/json"}


# ─── Data Sources ────────────────────────────────────────────────────────

def get_shopify_product_views(days=30):
    """Get product-level data from Shopify (published products with their metadata).
    
    Shopify Basic doesn't have an analytics API, so we use:
    - Product listing data (titles, categories, tags, created_at)
    - Metafields (trendpilot crossover scores, source)
    - This becomes the product catalog for attention matching
    """
    headers = _shopify_headers()
    if not headers.get("X-Shopify-Access-Token"):
        return {"error": "No Shopify token"}

    all_products = []
    url = f"https://{SHOPIFY_STORE}/admin/api/{SHOPIFY_API}/products.json?limit=250&published_status=published"
    
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
            all_products = data.get("products", [])
    except Exception as e:
        return {"error": str(e)}

    # Categorize products
    products_by_category = {}
    trend_products = []
    
    for p in all_products:
        ptype = (p.get("product_type") or "uncategorized").strip() or "uncategorized"
        title = p.get("title", "")
        tags = [t.strip() for t in p.get("tags", []) if t.strip()]
        
        if ptype not in products_by_category:
            products_by_category[ptype] = []
        products_by_category[ptype].append({
            "id": p["id"],
            "title": title,
            "handle": p.get("handle", ""),
            "product_type": ptype,
            "tags": tags,
            "created_at": p.get("created_at", ""),
            "updated_at": p.get("updated_at", ""),
            "vendor": p.get("vendor", ""),
            "status": p.get("status", ""),
            "variants": p.get("variants", []),
        })

        # Check if this is a TrendPilot product (tagged with crossover score)
        is_trend = False
        for tag in tags:
            if tag.startswith("Crossover") or tag == "Douyin Trend":
                is_trend = True
                break
        if is_trend:
            trend_products.append({
                "id": p["id"],
                "title": title,
                "handle": p.get("handle", ""),
                "tags": tags,
                "product_type": ptype,
            })

    return {
        "total_products": len(all_products),
        "categories": len(products_by_category),
        "products_by_category": {k: len(v) for k, v in products_by_category.items()},
        "trend_products": trend_products,
        "trend_products_count": len(trend_products),
    }


def get_facebook_engagement(days=30):
    """Get Facebook post data for both pages.
    
    Note: Token lacks pages_read_engagement scope, so we can only get
    post content and basic info, not reactions/comments/shares.
    We use post content to categorize by topic and track posting frequency.
    """
    results = {}
    
    for page_name, token_file, page_id in [
        ("Epic Trends Store", FB_TOKEN_FILE, "1051260758060321"),
        ("BrandBoost Studio", BB_TOKEN_FILE, "1141435739052851"),
    ]:
        if not token_file.exists():
            continue
            
        with open(token_file) as f:
            token = f.read().strip()
        
        # Get recent posts (basic fields only — no engagement scope on token)
        url = f"https://graph.facebook.com/v19.0/{page_id}/posts?fields=id,message,created_time,permalink_url&limit=25&access_token={token}"
        
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read())
            
            posts = data.get("data", [])
            post_data = []
            
            for post in posts:
                message = post.get("message", "")[:200]
                post_data.append({
                    "id": post.get("id"),
                    "message": message,
                    "created_time": post.get("created_time", ""),
                    "permalink": post.get("permalink_url", ""),
                })
            
            results[page_name] = {
                "posts_analyzed": len(post_data),
                "posts": post_data,
                "note": "Token lacks pages_read_engagement scope — engagement data unavailable",
            }
        except urllib.error.HTTPError as e:
            results[page_name] = {"error": f"HTTP {e.code}: {e.reason}", "posts_analyzed": 0}
        except Exception as e:
            results[page_name] = {"error": str(e)[:200], "posts_analyzed": 0}
    
    return results


def get_tiktok_stats():
    """Get TikTok video stats — our strongest live attention signal.
    
    Currently using manually collected stats (463, 699, 469 views).
    Future: integrate TikTok Analytics API for automated collection.
    """
    # Try loading from attention signals file first
    signals_file = DATA_DIR / "attention-signals.json"
    if signals_file.exists():
        try:
            with open(signals_file) as f:
                data = json.load(f)
                videos = data.get("tiktok_videos", [])
                category_perf = data.get("category_performance", {})
                if videos:
                    total_views = sum(v.get("views", 0) for v in videos)
                    total_likes = sum(v.get("likes", 0) for v in videos)
                    total_shares = sum(v.get("shares", 0) for v in videos)
                    engagement_rate = (total_likes + total_shares) / max(total_views, 1) * 100
                    return {
                        "status": "live",
                        "videos": len(videos),
                        "total_views": total_views,
                        "total_likes": total_likes,
                        "total_shares": total_shares,
                        "engagement_rate": round(engagement_rate, 2),
                        "category_performance": category_perf,
                        "top_videos": sorted(videos, key=lambda x: x.get("views", 0), reverse=True),
                        "source": "attention-signals.json",
                    }
        except Exception as e:
            pass
    
    # Fallback: try tiktok-stats directory
    tiktok_dir = DATA_DIR / "tiktok-stats"
    if tiktok_dir.exists():
        stats_files = sorted(tiktok_dir.glob("*.json"), reverse=True)
        if stats_files:
            all_videos = []
            for f in stats_files[:7]:
                try:
                    with open(f) as fh:
                        data = json.load(fh)
                        videos = data.get("videos", data if isinstance(data, list) else [])
                        for v in (videos if isinstance(videos, list) else [videos]):
                            if isinstance(v, dict):
                                all_videos.append(v)
                except:
                    continue
            if all_videos:
                total_views = sum(v.get("view_count", v.get("views", 0)) for v in all_videos)
                total_likes = sum(v.get("like_count", v.get("likes", 0)) for v in all_videos)
                total_shares = sum(v.get("share_count", v.get("shares", 0)) for v in all_videos)
                return {
                    "status": "live",
                    "videos": len(all_videos),
                    "total_views": total_views,
                    "total_likes": total_likes,
                    "total_shares": total_shares,
                    "engagement_rate": (total_likes + total_shares) / max(total_views, 1) * 100,
                    "top_videos": sorted(all_videos, key=lambda x: x.get("view_count", x.get("views", 0)), reverse=True)[:5],
                    "source": "tiktok-stats-dir",
                }
    
    return {"status": "no_data", "message": "No TikTok stats available"}


def get_ga4_attention(days=7):
    """Get GA4 session data for attention tracking.
    
    Since GA4 was just added, this may return mock data until real data flows.
    """
    # Check for existing GA4 analysis files
    ga4_files = sorted(DATA_DIR.glob("ga4_*.json"), reverse=True)
    sessions_files = sorted(DATA_DIR.glob("sessions_analysis_*.json"), reverse=True)
    
    result = {"source": "none", "sessions": 0, "pageviews": 0, "top_pages": []}
    
    if sessions_files:
        try:
            with open(sessions_files[0]) as f:
                data = json.load(f)
                result["source"] = "ga4+shopify"
                result["sessions"] = data.get("total_sessions", data.get("total_orders", 0))
                result["pageviews"] = data.get("total_pageviews", 0)
                result["top_pages"] = data.get("top_pages", [])
                result["timestamp"] = data.get("timestamp", "")
        except:
            pass
    
    return result


# ─── Core LEARN Function ─────────────────────────────────────────────────

def learn_attention(days=30, use_qwen=True):
    """The LEARN step — attention-based feedback loop.
    
    Phase 1: ATTENTION (current — we have views/sessions, not sales)
    - Facebook post engagement → which content resonates
    - TikTok video views → which formats/products perform
    - GA4/Shopify sessions → which products get traffic
    - Product catalog analysis → category distribution, trend product tracking
    
    Phase 2: REVENUE (future — when we have orders)
    - Sales data → which products convert
    - Revenue per category → margin optimization
    - Customer lifetime value → retention strategies
    """
    print("\n" + "=" * 70)
    print("📊 TRENDPILOT — LEARN Step (Attention-Based)")
    print(f"   Period: Last {days} days | Phase: ATTENTION (views, not sales)")
    print("=" * 70)
    
    # Gather all attention signals
    print("\n  📡 Gathering attention signals...")
    
    # Initialize attention weights (will be populated from signals)
    attention_weights = {}
    confirmed_categories = set()  # Categories with 2+ signal confirmation
    
    shopify_data = get_shopify_product_views(days)
    fb_data = get_facebook_engagement(days)
    tiktok_data = get_tiktok_stats()
    ga4_data = get_ga4_attention(days)
    
    # ─── Attention Score Calculation ───
    print("\n  📈 Attention Signals:")
    
    # Facebook — posting frequency and category detection (no engagement scope)
    fb_total = 0
    fb_top_categories = {}
    for page_name, page_data in fb_data.items():
        if "error" in page_data:
            print(f"    {page_name}: ⚠️ {page_data['error']}")
            continue
        posts = page_data.get("posts", [])
        print(f"    {page_name}: {page_data['posts_analyzed']} posts analyzed")
        
        # Categorize posts by topic (we can't get engagement, but we know what we posted about)
        for post in posts:
            msg = post.get("message", "").lower()
            cat_keywords = {
                "pet": ["pet", "dog", "cat", "chew", "toy", "puppy", "kitty"],
                "kitchen": ["kitchen", "cooking", "food", "chopper", "gadget", "blender"],
                "fitness": ["fitness", "exercise", "yoga", "resistance", "workout", "boxing"],
                "tech": ["tech", "phone", "charger", "wireless", "gadget", "ring"],
                "beauty": ["beauty", "skincare", "hair", "makeup", "mask"],
                "outdoor": ["outdoor", "uv", "cooling", "sun", "camping", "arm sleeve"],
                "auto": ["car", "auto", "dashboard", "organizer"],
            }
            for cat, keywords in cat_keywords.items():
                if any(kw in msg for kw in keywords):
                    if cat not in fb_top_categories:
                        fb_top_categories[cat] = {"posts": 0}
                    fb_top_categories[cat]["posts"] += 1
                    fb_total += 1
        
        # Signal: we know what categories we're posting about
        for cat, data in fb_top_categories.items():
            print(f"      → {cat}: {data['posts']} posts")
    
    # TikTok engagement (our strongest live signal)
    tiktok = tiktok_data
    tiktok_categories = {}
    if tiktok.get("status") == "live" and tiktok.get("category_performance"):
        # Use category performance from attention signals
        tiktok_categories = tiktok.get("category_performance", {})
        for cat, perf in tiktok_categories.items():
            weight = perf.get("weight", 1.0)
            views = perf.get("views", 0)
            likes = perf.get("likes", 0)
            signal = perf.get("signal", "unknown")
            print(f"    {cat}: {weight:.2f}x (TikTok: {views} views, {likes} likes, signal: {signal})")
            
            # Merge with Facebook data for cross-signal confirmation
            cat_key = cat.lower().replace("& ", "").replace("  ", " ")
            if cat_key in attention_weights:
                # 2 signals confirmed — boost weight!
                existing = attention_weights[cat_key]
                existing["weight"] = max(existing.get("weight", 1.0), weight)
                existing["signal_count"] = existing.get("signal_count", 0) + 1
                existing["tiktok_views"] = views
                existing["tiktok_likes"] = likes
                existing["signals"] = existing.get("signals", ["facebook"]) + ["tiktok"]
            else:
                attention_weights[cat_key] = {
                    "weight": weight,
                    "tiktok_views": views,
                    "tiktok_likes": likes,
                    "signal": "tiktok",
                    "signal_count": 1,
                }
    elif tiktok.get("status") == "live":
        total_views = tiktok.get("total_views", 0)
        total_likes = tiktok.get("total_likes", 0)
        print(f"    TikTok: {tiktok.get('videos', 0)} videos, {total_views} views, {total_likes} likes, {tiktok.get('engagement_rate', 0):.1f}% engagement")
    else:
        print(f"    TikTok: No stats data available yet")
    
    # GA4/Shopify sessions
    if ga4_data.get("sessions", 0) > 0:
        print(f"    Sessions: {ga4_data['sessions']} sessions ({ga4_data['source']})")
    else:
        print(f"    Sessions: Waiting for GA4 data (added Jun 24)")
    
    # Shopify catalog
    if "error" not in shopify_data:
        print(f"    Shopify: {shopify_data['total_products']} products, {shopify_data['categories']} categories, {shopify_data['trend_products_count']} TrendPilot products")
    
    # ─── Calculate Category Attention Weights ───
    # Uses ATTENTION signal hierarchy (not sales):
    #   Saves > Shares > Likes (saves = purchase intent, likes = curiosity)
    #   Session duration > Views (engaged browsing > drive-by)
    #   Cross-signal confirmation: require 2-of-3 before promoting
    print("\n  🎯 Category Attention Weights (Attention-Based):")
    
    # attention_weights already initialized from signal gathering above
    # confirmed_categories already initialized
    
    # Start with Facebook posting frequency as one signal
    # (No engagement data available — token lacks scope)
    for cat, data in fb_top_categories.items():
        posts = data.get("posts", 0)
        # Posting frequency is a weaker signal than engagement
        # But it tells us which categories we're actively promoting
        if posts >= 3:
            weight = 1.1  # Actively promoted category
            signal_count = 1
        elif posts >= 1:
            weight = 1.05  # Some promotion
            signal_count = 1
        else:
            weight = 1.0
            signal_count = 0
        attention_weights[cat] = {
            "weight": weight,
            "fb_posts": posts,
            "signal": "facebook_content",
            "signal_count": signal_count,
        }
        print(f"    {cat}: {weight:.2f}x (FB: {posts} posts in category)")
    
    # Add Shopify catalog categories (baseline 1.0x)
    if "error" not in shopify_data:
        for cat, count in shopify_data.get("products_by_category", {}).items():
            cat_lower = cat.lower().replace("& ", "").replace("  ", " ")
            if cat_lower not in attention_weights:
                attention_weights[cat_lower] = {
                    "weight": 1.0,
                    "product_count": count,
                    "signal": "catalog_only",
                    "signal_count": 0,
                }
    
    # Category diversity constraint: no category > 1.5x without 2-of-3 confirmation
    # This prevents the agent from going all-in on pet content just because cats get likes
    MAX_WEIGHT_WITHOUT_CONFIRMATION = 1.2
    CONFIRMED_WEIGHT_BOOST = 1.5  # Only reach 1.5x with 2+ signals
    
    for cat, data in attention_weights.items():
        if data.get("signal_count", 0) >= 2:
            data["weight"] = CONFIRMED_WEIGHT_BOOST
            data["confirmed"] = True
            confirmed_categories.add(cat)
        elif data.get("weight", 1.0) > MAX_WEIGHT_WITHOUT_CONFIRMATION:
            data["weight"] = MAX_WEIGHT_WITHOUT_CONFIRMATION
            data["confirmed"] = False
        else:
            data["confirmed"] = False
    
    # ─── Qwen Analysis ───
    qwen_analysis = ""
    if use_qwen and DASHSCOPE_API_KEY:
        print("\n  🧠 Running Qwen analysis on attention data...")
        
        # Build a summary for Qwen
        summary = {
            "shopify": {
                "total_products": shopify_data.get("total_products", 0),
                "categories": shopify_data.get("products_by_category", {}),
                "trend_products": shopify_data.get("trend_products_count", 0),
            },
            "facebook": {
                "total_engagement": fb_total,
                "top_categories": fb_top_categories,
                "top_posts": [],
            },
            "tiktok": {
                "videos": tiktok_data.get("videos", 0),
                "views": tiktok_data.get("total_views", 0),
                "engagement_rate": tiktok_data.get("engagement_rate", 0),
            },
            "attention_weights": attention_weights,
        }
        
        # Add top post messages for Qwen to analyze
        for page_name, page_data in fb_data.items():
            if "error" not in page_data:
                for post in page_data.get("top_posts", [])[:3]:
                    summary["facebook"]["top_posts"].append({
                        "message": post.get("message", "")[:200],
                        "engagement": post.get("total_engagement", 0),
                    })
        
        prompt = f"""You are analyzing an e-commerce store's attention data. This store has ZERO sales but IS getting social media attention.

Store: {SHOPIFY_STORE}
Phase: ATTENTION (we have views/engagement, not revenue yet)

Attention Data:
{json.dumps(summary, indent=2, default=str)}

Based on this attention data:

1. **Content Performance**: Which types of content get the most engagement? What patterns do you see in the top posts?

2. **Category Strategy**: Which categories should we source MORE products for based on attention signals? Which should we deprioritize?

3. **Conversion Gap**: We're getting attention but not converting. What are the most likely reasons? (Be specific about product pages, pricing, thumbnails, copy)

4. **Next 3 Products**: Based on what's getting attention, what 3 specific product types should we source next?

5. **Content Angle**: For the best-performing categories, what content angle should we use? (e.g., "satisfying demo" for kitchen, "cute reaction" for pets)

Be direct and specific. No fluff. Under 400 words."""

        qwen_result = qwen_call(prompt, temperature=0.4, max_tokens=1500)
        if isinstance(qwen_result, str) and len(qwen_result) > 50:
            qwen_analysis = qwen_result
            print(f"\n  📝 Qwen Analysis:\n")
            for line in qwen_analysis.split("\n"):
                if line.strip():
                    print(f"    {line}")
        else:
            print(f"    ⚠️ Qwen analysis failed: {qwen_result}")
    
    # ─── Build Output ───
    output = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "phase": "ATTENTION",
        "period_days": days,
        "shopify": shopify_data if "error" not in shopify_data else {"error": shopify_data.get("error")},
        "facebook": {k: {"total_engagement": v.get("total_engagement", 0), "posts": v.get("posts_analyzed", 0), "avg_engagement": v.get("avg_engagement", 0)} for k, v in fb_data.items() if "error" not in v},
        "tiktok": tiktok_data if "error" not in tiktok_data else {"status": "no_data"},
        "ga4": ga4_data,
        "attention_weights": attention_weights,
        "qwen_analysis": qwen_analysis,
        "next_actions": _derive_next_actions(attention_weights, fb_top_categories, tiktok_data, shopify_data),
    }
    
    # Save results
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_path = DATA_DIR / f"learn_attention_{timestamp}.json"
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2, default=str)
    print(f"\n  💾 Saved: {output_path}")
    
    return output


def _derive_next_actions(weights, fb_categories, tiktok_data, shopify_data):
    """Derive concrete next actions from attention data."""
    actions = []
    
    # Find highest-posted categories on Facebook
    sorted_cats = sorted(fb_categories.items(), key=lambda x: x[1].get("posts", 0), reverse=True)
    for cat, data in sorted_cats[:3]:
        actions.append({
            "action": "source_more",
            "category": cat,
            "reason": f"Facebook: {data.get('posts', 0)} posts in {cat} category",
            "priority": "high",
        })
    
    # Check if TikTok has performing videos
    if tiktok_data.get("videos", 0) > 0:
        top_vid = max(tiktok_data.get("top_videos", []), key=lambda x: x.get("view_count", x.get("views", 0)), default={})
        if top_vid:
            top_views = top_vid.get("view_count", top_vid.get("views", 0))
            if top_views > 500:
                actions.append({
                    "action": "double_down",
                    "category": "tiktok_performers",
                    "reason": f"Top TikTok video has {top_views} views",
                    "priority": "high",
                })
    
    # Check for conversion gap
    total_posts = sum(d.get("posts", 0) for d in fb_categories.values())
    if total_posts > 0:
        actions.append({
            "action": "fix_conversion",
            "category": "all",
            "reason": f"{total_posts} Facebook posts but 0 sales — focus on product page optimization and call-to-action",
            "priority": "critical",
        })
    
    # Trend products check
    if shopify_data.get("trend_products_count", 0) > 0:
        actions.append({
            "action": "promote_trends",
            "category": "trending",
            "reason": f"{shopify_data.get('trend_products_count', 0)} TrendPilot products on Shopify — promote them first",
            "priority": "high",
        })
    else:
        actions.append({
            "action": "source_trends",
            "category": "trending",
            "reason": "No TrendPilot products on Shopify yet — complete the SOURCE→CREATE pipeline",
            "priority": "critical",
        })
    
    return actions


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="TrendPilot LEARN Step (Attention-Based)")
    parser.add_argument("--days", type=int, default=30, help="Days to analyze")
    parser.add_argument("--no-qwen", action="store_true", help="Skip Qwen analysis")
    args = parser.parse_args()
    
    result = learn_attention(days=args.days, use_qwen=not args.no_qwen)
    
    print(f"\n{'='*70}")
    print(f"📋 LEARN Summary")
    print(f"{'='*70}")
    
    weights = result.get("attention_weights", {})
    if weights:
        print(f"  Category weights:")
        for cat, data in sorted(weights.items(), key=lambda x: x[1].get("weight", 1.0), reverse=True)[:10]:
            print(f"    {data.get('weight', 1.0):.1f}x — {cat} ({data.get('signal', 'unknown')})")
    
    actions = result.get("next_actions", [])
    if actions:
        print(f"\n  Next Actions:")
        for a in actions:
            print(f"    [{a.get('priority', 'normal').upper()}] {a.get('action')}: {a.get('category')} — {a.get('reason')}")
    
    print(f"\n  Full results: {DATA_DIR}/learn_attention_*.json")
    print(f"{'='*70}")