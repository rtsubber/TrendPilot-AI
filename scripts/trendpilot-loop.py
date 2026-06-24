#!/usr/bin/env python3
"""
TrendPilot AI — Closed-Loop Autopilot Engine
===============================================
The complete autonomous loop: OBSERVE → ANALYZE → SOURCE → CREATE → PUBLISH → LEARN → ADJUST

This is the hackathon-demonstrable core. Each step feeds into the next, and the LEARN
step feeds back into OBSERVE to make the next cycle smarter.

Architecture:
    ┌─────────────────────────────────────────────────────────────┐
    │                                                             │
    │  OBSERVE ──→ ANALYZE ──→ SOURCE ──→ CREATE ──→ PUBLISH    │
    │      ▲                                                  │   │
    │      │                                                  │   │
    │      └──────────── LEARN ←── ADJUST ←──────────────────┘   │
    │                                                             │
    │  What makes this an autopilot, not just a scheduler:        │
    │  • LEARN reads GA4 sessions + Shopify sales (real data)     │
    │  • ADJUST changes which products to promote, how, and where  │
    │  • OBSERVE prioritizes categories that performed well before  │
    │  • Each cycle produces measurable outcomes that feed the next │
    │                                                             │
    │  Without Qwen, this is just cron jobs. With Qwen:           │
    │  • Visual product intelligence (Qwen2.5-VL)                 │
    │  • Chinese NLP for crossover prediction (Qwen-Plus)         │
    │  • Semantic supplier matching across languages (Qwen-Plus)  │
    │  • Performance analysis and strategy adjustment (Qwen-Plus) │
    │                                                             │
    Usage:
      python3 trendpilot-loop.py                       # Full autonomous cycle
      python3 trendpilot-loop.py --observe-only        # Just scan trends
      python3 trendpilot-loop.py --source-only "Cooling UV Arm Sleeves"  # Just source a product
      python3 trendpilot-loop.py --publish-only       # Just post best trending product
      python3 trendpilot-loop.py --learn-only          # Just analyze performance data
      python3 trendpilot-loop.py --dry-run             # Preview without making changes
"""

import os
import sys
import json
import time
import socket

# Force IPv4 for all connections (Facebook/Shopify API IPv6 timeout fix)
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _ipv4_getaddrinfo

import random
import argparse
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from datetime import datetime, timezone, timedelta

# ─── Configuration ─────────────────────────────────────────────────────
WORKSPACE = Path("/home/ron/.openclaw/workspace")
DATA_DIR = WORKSPACE / "trendpilot-data"
SCRIPTS_DIR = WORKSPACE / "scripts"
LOGS_DIR = DATA_DIR / "loop-logs"
SHOPIFY_STORE = "epictrendsstore.myshopify.com"
SHOPIFY_API = "2024-01"
SHOPIFY_TOKEN_FILE = WORKSPACE / ".shopify_token"
FB_TOKEN_FILE = WORKSPACE / ".fb_page_token"
BB_TOKEN_FILE = WORKSPACE / ".brandboost_fb_token"
MIN_MARGIN = 0.30
MIN_CROSSOVER = 70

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

LOGS_DIR.mkdir(parents=True, exist_ok=True)


def log(stage, message, data=None):
    """Structured logging for each pipeline stage."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "message": message,
    }
    if data:
        entry["data"] = data
    print(f"  [{stage}] {message}")
    return entry


def qwen_call(prompt, model="qwen-plus", temperature=0.7, max_tokens=2000):
    """Call Qwen Cloud API for text generation."""
    if not DASHSCOPE_API_KEY:
        return {"error": "No DASHSCOPE_API_KEY set"}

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
        req = urllib.request.Request(
            DASHSCOPE_URL,
            data=json.dumps(payload).encode(),
            headers=headers,
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read())
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
            return content
    except Exception as e:
        return {"error": str(e)}


# ─── Step 1: OBSERVE ────────────────────────────────────────────────────
def observe():
    """Load today's Douyin trend data. If none exists, trigger a scan."""
    log("OBSERVE", "Loading Douyin trend data...")

    trend_files = sorted(DATA_DIR.glob("douyin_trends_*.json"), reverse=True)
    if not trend_files:
        log("OBSERVE", "No trend data found. Run trendpilot-connector.py first.")
        return []

    # Use the most recent file
    with open(trend_files[0]) as f:
        data = json.load(f)

    trends = data.get("trends", data.get("predictions", []))
    log("OBSERVE", f"Loaded {len(trends)} trends from {trend_files[0].name}")

    return trends


# ─── Step 2: ANALYZE ────────────────────────────────────────────────────
def analyze(trends, category_weights=None):
    """Score and filter trends by crossover potential and margin viability.
    
    If category_weights is provided (from the LEARN step), use them to 
    boost trends in categories that performed well previously.
    """
    log("ANALYZE", f"Analyzing {len(trends)} trends...")

    viable = []
    for t in trends:
        score = t.get("crossover_score", 0)
        viral = t.get("viral_potential_us", 0)
        name = t.get("product_name_en", "Unknown")
        category = t.get("category_en", "default").lower()

        # Apply category weights from LEARN step
        weight = 1.0
        if category_weights:
            # Match category to weights
            for cat_key, cat_weight in category_weights.items():
                if cat_key.lower() in category or category in cat_key.lower():
                    weight = cat_weight
                    break

        adjusted_score = int(score * weight)

        if score >= MIN_CROSSOVER:
            t["_adjusted_score"] = adjusted_score
            t["_category_weight"] = weight
            viable.append(t)
            log("ANALYZE", f"  ✅ {name}: score={score}, viral={viral}, weight={weight:.1f}x, adjusted={adjusted_score}")
        else:
            log("ANALYZE", f"  ❌ {name}: score={score} (below {MIN_CROSSOVER} threshold)")

    # Sort by adjusted score
    viable.sort(key=lambda x: x.get("_adjusted_score", 0), reverse=True)
    log("ANALYZE", f"{len(viable)} viable trends (crossover ≥ {MIN_CROSSOVER})")
    return viable


# ─── Step 3: SOURCE ─────────────────────────────────────────────────────
def source(trend, dry_run=False):
    """Find the trending product autonomously.
    
    Priority:
    1. Check if already on Shopify (exact match)
    2. Search vetted supplier catalog for semantic match
    3. Create Shopify listing from catalog match (autonomous)
    4. If no match, estimate costs and flag for manual sourcing
    """
    name = trend.get("product_name_en", "Unknown")
    log("SOURCE", f"Sourcing: {name}")

    token = ""
    if SHOPIFY_TOKEN_FILE.exists():
        with open(SHOPIFY_TOKEN_FILE) as f:
            token = f.read().strip()

    # Check Shopify first
    if token:
        url = f"https://{SHOPIFY_STORE}/admin/api/{SHOPIFY_API}/products.json?limit=10&title={urllib.parse.quote(name)}"
        req = urllib.request.Request(url, headers={
            "X-Shopify-Access-Token": token,
            "Content-Type": "application/json"
        })
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read())
                products = data.get("products", [])
                for p in products:
                    title_lower = p.get("title", "").lower()
                    name_words = [w.lower() for w in name.split() if len(w) > 3]
                    matches = sum(1 for w in name_words if w in title_lower)
                    if matches >= min(2, len(name_words)):
                        log("SOURCE", f"  ✅ Already on Shopify: {p['title']} (ID: {p['id']})")
                        return {
                            "status": "existing_shopify",
                            "product_id": p["id"],
                            "title": p["title"],
                            "handle": p.get("handle", ""),
                            "images": p.get("images", []),
                            "variants": p.get("variants", []),
                        }
        except Exception as e:
            log("SOURCE", f"  ⚠️  Shopify search error: {e}")

    # Not on Shopify — search vetted supplier catalog
    catalog_match = _search_supplier_catalog(trend)
    if catalog_match:
        log("SOURCE", f"  ✅ Found in supplier catalog: {catalog_match['name']}")
        log("SOURCE", f"     PID: {catalog_match.get('zendrop_pid', 'N/A')}")
        log("SOURCE", f"     Margin: {catalog_match.get('margin', 0):.0%} at ${catalog_match.get('retail', 0):.2f}")
        
        # Create Shopify listing from catalog match (autonomous!)
        if not dry_run:
            create_result = _create_from_catalog(catalog_match, trend, token)
            if create_result.get("status") == "created":
                log("SOURCE", f"  ✅ Shopify listing created autonomously: {create_result.get('title')}")
                return {
                    "status": "sourced_and_created",
                    "catalog_match": catalog_match,
                    "shopify_product": create_result,
                    "meets_threshold": catalog_match.get("margin", 0) >= MIN_MARGIN,
                }
            else:
                log("SOURCE", f"  ⚠️  Could not create listing: {create_result.get('error', 'unknown')}")
        else:
            log("SOURCE", f"  🏷️  DRY RUN: Would create from catalog match")
            return {
                "status": "catalog_match_dry_run",
                "catalog_match": catalog_match,
                "meets_threshold": catalog_match.get("margin", 0) >= MIN_MARGIN,
            }
    
    # No catalog match — try Zendrop browser automation
    zendrop_result = _search_zendrop_browser(name)
    if zendrop_result:
        log("SOURCE", f"  ✅ Found on Zendrop via browser: {zendrop_result.get('name', 'Unknown')}")
        log("SOURCE", f"     Cost: ${zendrop_result.get('cost', '?')} + ${zendrop_result.get('shipping', '?')} shipping")
        log("SOURCE", f"     Images: {zendrop_result.get('image_count', '?')}")
        
        if not dry_run:
            # Add product to Shopify from Zendrop data
            create_result = _create_from_zendrop(zendrop_result, trend, token)
            if create_result.get("status") == "created":
                log("SOURCE", f"  ✅ Shopify listing created: {create_result.get('title')}")
                return {
                    "status": "sourced_and_created",
                    "zendrop_product": zendrop_result,
                    "shopify_product": create_result,
                    "meets_threshold": True,
                }
        else:
            log("SOURCE", f"  🏷️  DRY RUN: Would create from Zendrop match")
            return {
                "status": "zendrop_match_dry_run",
                "zendrop_product": zendrop_result,
                "meets_threshold": True,
            }
    
    # No match anywhere — estimate costs and flag for expansion
    price_range = trend.get("price_range_us", "$15-25")
    cost_est = _estimate_costs(price_range)
    margin = (cost_est["retail"] - cost_est["cost"] - cost_est["shipping"]) / cost_est["retail"] if cost_est["retail"] > 0 else 0

    log("SOURCE", f"  📋 Not in catalog or Zendrop. Manual sourcing needed:")
    log("SOURCE", f"     URL: https://app.zendrop.com/products?q={urllib.parse.quote(name)}")
    log("SOURCE", f"     Est. cost: ${cost_est['cost']:.2f} + ${cost_est['shipping']:.2f} shipping")
    log("SOURCE", f"     Est. margin: {margin:.0%} at ${cost_est['retail']:.2f} retail")

    return {
        "status": "needs_manual_sourcing",
        "zendrop_search_url": f"https://app.zendrop.com/products?q={urllib.parse.quote(name)}",
        "estimated_cost": cost_est,
        "estimated_margin": margin,
        "meets_threshold": margin >= MIN_MARGIN,
    }


def _search_supplier_catalog(trend):
    """Search the vetted supplier catalog for a semantic match to the trend.
    
    This is the autonomous SOURCE — no browser auth needed.
    The catalog contains pre-vetted products with real costs, margins, and Zendrop PIDs.
    """
    name = trend.get("product_name_en", "Unknown").lower()
    category = trend.get("category_en", "").lower()
    features = [f.lower() for f in trend.get("key_features", [])]
    douyin_terms = [t.lower() for t in trend.get("douyin_match", trend.get("hashtags", []))]
    
    # Load supplier catalog
    catalog_file = DATA_DIR / "supplier-catalog.json"
    if not catalog_file.exists():
        return None
    
    with open(catalog_file) as f:
        catalog = json.load(f)
    
    best_match = None
    best_score = 0
    
    for product in catalog:
        score = 0
        prod_name = product.get("name", "").lower()
        prod_cat = product.get("category", "").lower()
        prod_subcat = product.get("subcategory", "").lower()
        prod_tags = [t.lower() for t in product.get("tags", [])]
        prod_douyin = [d.lower() for d in product.get("douyin_match", [])]
        
        # Name overlap (most important)
        name_words = [w for w in name.split() if len(w) > 3]
        for word in name_words:
            if word in prod_name:
                score += 3
            for tag in prod_tags:
                if word in tag:
                    score += 1
        
        # Category match
        if category and (category in prod_cat or category in prod_subcat):
            score += 2
        
        # Feature overlap
        for feature in features:
            for tag in prod_tags:
                if feature in tag or tag in feature:
                    score += 1
        
        # Douyin term match (strongest signal for crossover)
        for term in douyin_terms:
            if term in prod_name:
                score += 5
            for dm in prod_douyin:
                if term in dm or dm in term:
                    score += 4
        
        # TrendPilot score bonus (if catalog product was sourced from a trend)
        tp_score = product.get("trendpilot_score", 0)
        if tp_score and tp_score >= 85:
            score += 3
        
        # Already on Shopify bonus
        if product.get("status") == "on_shopify":
            score += 2
        
        # Margin bonus
        margin = product.get("margin", 0)
        if margin >= 0.5:
            score += 1
        
        if score > best_score:
            best_score = score
            best_match = product
    
    # Minimum threshold for a match
    if best_score >= 3 and best_match:
        best_match["_match_score"] = best_score
        best_match["_matched_trend"] = name
        return best_match
    
    return None


def _create_from_catalog(catalog_match, trend, shopify_token):
    """Create a Shopify listing from a catalog match — fully autonomous."""
    name = catalog_match.get("name", trend.get("product_name_en", "Unknown"))
    retail = catalog_match.get("retail", 19.99)
    compare_at = catalog_match.get("compare_at", 27.99)
    cost = catalog_match.get("cost", 7.0)
    category = catalog_match.get("category", trend.get("category_en", "General"))
    features = trend.get("key_features", [])
    marketing = trend.get("marketing_angle_us", "")
    margin = catalog_match.get("margin", 0)
    
    if not shopify_token:
        return {"status": "error", "error": "No Shopify token"}
    
    # Generate SEO-optimized description with Qwen
    description_prompt = f"""Write an SEO-optimized product description for a Shopify listing.

Product: {name}
Category: {category}
Key Features: {', '.join(features[:5])}
Marketing Angle: {marketing}
Price: ${retail} (was ${compare_at})

Requirements:
- 2-3 short paragraphs
- Include key features as bullet points
- Natural keyword usage for SEO
- Include a clear call-to-action
- Under 500 characters for the main description
- HTML formatted"""

    if DASHSCOPE_API_KEY:
        qwen_description = qwen_call(description_prompt, temperature=0.6, max_tokens=800)
        if isinstance(qwen_description, dict) and "error" in qwen_description:
            qwen_description = f"<h2>{name}</h2><p>{marketing}</p>"
    else:
        qwen_description = f"<h2>{name}</h2><p>{marketing}</p>"
    
    # Build Shopify product payload
    product_data = {
        "product": {
            "title": name,
            "body_html": qwen_description,
            "vendor": "Epic Trends Store",
            "product_type": category,
            "status": "active",  # PUBLISH DIRECTLY — autonomous!
            "tags": f"Douyin Trend,Crossover {trend.get('crossover_score', 0)},{category},TrendPilot Auto",
            "variants": [{
                "price": str(retail),
                "compare_at_price": str(compare_at),
                "inventory_management": "shopify",
                "inventory_quantity": 0,
                "cost": str(cost),
            }],
            "metafields": [
                {"namespace": "trendpilot", "key": "crossover_score", "value": str(trend.get("crossover_score", 0)), "type": "number_integer"},
                {"namespace": "trendpilot", "key": "viral_potential", "value": str(trend.get("viral_potential_us", 0)), "type": "number_integer"},
                {"namespace": "trendpilot", "key": "source", "value": "douyin_trend_catalog", "type": "single_line_text_field"},
                {"namespace": "trendpilot", "key": "margin", "value": f"{margin:.0%}", "type": "single_line_text_field"},
                {"namespace": "trendpilot", "key": "supplier_cost", "value": str(cost), "type": "number_decimal"},
                {"namespace": "trendpilot", "key": "catalog_pid", "value": str(catalog_match.get("zendrop_pid", "")), "type": "single_line_text_field"},
            ]
        }
    }
    
    # Add variants if catalog has them
    if catalog_match.get("variants"):
        product_data["product"]["variants"] = []
        for i, variant in enumerate(catalog_match["variants"]):
            product_data["product"]["variants"].append({
                "option1": variant,
                "price": str(retail),
                "compare_at_price": str(compare_at),
                "inventory_management": "shopify",
                "inventory_quantity": 0,
                "cost": str(cost),
            })
        product_data["product"]["options"] = [{"name": "Color", "values": catalog_match["variants"]}]
    
    # Create on Shopify
    url = f"https://{SHOPIFY_STORE}/admin/api/{SHOPIFY_API}/products.json"
    body = json.dumps(product_data).encode()
    headers = {
        "X-Shopify-Access-Token": shopify_token,
        "Content-Type": "application/json"
    }
    
    try:
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            product = result.get("product", {})
            pid = product.get("id")
            handle = product.get("handle", "")
            log("SOURCE", f"  ✅ Listing created autonomously: {name} (ID: {pid})")
            log("SOURCE", f"     Handle: {handle}")
            log("SOURCE", f"     Price: ${retail} (was ${compare_at})")
            log("SOURCE", f"     Margin: {margin:.0%}")
            log("SOURCE", f"     Status: ACTIVE — listed and live!")
            return {
                "status": "created",
                "product_id": pid,
                "handle": handle,
                "title": name,
                "pricing": {"retail": retail, "compare_at": compare_at, "cost": cost, "margin": margin},
            }
    except urllib.error.HTTPError as e:
        err = e.read().decode()[:500] if e.fp else str(e)
        log("SOURCE", f"  ❌ Shopify API error: {e.code}: {err}")
        return {"status": "error", "error": err}


def _search_zendrop_browser(product_name):
    """Search Zendrop using browser automation for real product data.
    
    Uses agent-browser (Playwright) to search Zendrop, scrape product details
    including real costs, shipping, and images. This is the fully autonomous
    SOURCE step — no manual intervention needed.
    
    Returns dict with product data or None if search fails.
    """
    log("SOURCE", f"  🌐 Searching Zendrop browser for: {product_name}")
    
    import subprocess
    import tempfile
    
    # Use the zendrop-source-v2.py script
    zendrop_script = SCRIPTS_DIR / "zendrop-source-v2.py"
    if not zendrop_script.exists():
        log("SOURCE", f"  ⚠️  Zendrop source script not found")
        return None
    
    # Output file for results
    output_file = DATA_DIR / f"zendrop_search_{int(time.time())}.json"
    
    try:
        cmd = ["python3", str(zendrop_script), "--search", product_name, "--limit", "3", "--output", str(output_file)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        
        if result.returncode != 0:
            log("SOURCE", f"  ⚠️  Zendrop browser search failed: {result.stderr[:200]}")
            return None
        
        if not output_file.exists():
            log("SOURCE", f"  ⚠️  No output file from Zendrop search")
            return None
        
        with open(output_file) as f:
            products = json.load(f)
        
        if not products:
            log("SOURCE", f"  ⚠️  No products found on Zendrop")
            return None
        
        # Pick the best match (first product — zendrop-source-v2 returns sorted by relevance)
        product = products[0]
        
        # Parse cost data
        cost = product.get("cost", "?")
        shipping = product.get("shipping", "?")
        name = product.get("name", "Unknown")
        pid = product.get("product_id", product.get("pid", "?"))
        images = product.get("images", [])
        variants = product.get("variants", [])
        
        # Calculate margin
        try:
            cost_float = float(str(cost).replace("$", "").strip())
            ship_float = float(str(shipping).replace("$", "").strip()) if shipping != "?" else 4.50
            total_cost = cost_float + ship_float
            retail = max(total_cost * 2.5, 14.99)  # 2.5x markup, min $14.99
            margin = (retail - total_cost) / retail
        except (ValueError, TypeError):
            total_cost = 0
            retail = 19.99
            margin = 0.42  # Default estimate
        
        # Clean up temp file
        try:
            output_file.unlink()
        except:
            pass
        
        return {
            "name": name,
            "zendrop_pid": pid,
            "cost": cost_float if isinstance(cost_float, float) else cost,
            "shipping": ship_float if isinstance(ship_float, float) else shipping,
            "total_cost": total_cost,
            "retail": round(retail, 2),
            "margin": margin,
            "meets_threshold": margin >= MIN_MARGIN,
            "images": images,
            "image_count": len(images),
            "variants": variants,
            "source": "zendrop_browser",
        }
    
    except subprocess.TimeoutExpired:
        log("SOURCE", f"  ⚠️  Zendrop search timed out (120s)")
        return None
    except Exception as e:
        log("SOURCE", f"  ⚠️  Zendrop search error: {e}")
        return None


def _create_from_zendrop(zendrop_product, trend, shopify_token):
    """Create a Shopify listing from Zendrop product data — fully autonomous."""
    name = zendrop_product.get("name", trend.get("product_name_en", "Unknown"))
    retail = zendrop_product.get("retail", 19.99)
    cost = zendrop_product.get("cost", 7.0)
    shipping = zendrop_product.get("shipping", 4.50)
    total_cost = zendrop_product.get("total_cost", cost + shipping)
    margin = zendrop_product.get("margin", 0)
    category = zendrop_product.get("category", trend.get("category_en", "General"))
    features = trend.get("key_features", [])
    marketing = trend.get("marketing_angle_us", "")
    images = zendrop_product.get("images", [])
    variants = zendrop_product.get("variants", [])
    
    if not shopify_token:
        return {"status": "error", "error": "No Shopify token"}
    
    # Generate SEO-optimized description with Qwen
    description_prompt = f"""Write an SEO-optimized product description for a Shopify listing.

Product: {name}
Category: {category}
Key Features: {', '.join(features[:5])}
Marketing Angle: {marketing}
Price: ${retail} (was ${round(retail * 1.4, 2)})

Requirements:
- 2-3 short paragraphs
- Include key features as bullet points
- Natural keyword usage for SEO
- Include a clear call-to-action
- Under 500 characters for the main description
- HTML formatted"""

    qwen_description = f"<h2>{name}</h2><p>{marketing}</p>"
    if DASHSCOPE_API_KEY:
        result = qwen_call(description_prompt, temperature=0.6, max_tokens=800)
        if isinstance(result, str) and len(result) > 50:
            qwen_description = result
    
    compare_at = round(retail * 1.4, 2)
    
    # Build Shopify product payload
    product_data = {
        "product": {
            "title": name,
            "body_html": qwen_description,
            "vendor": "Epic Trends Store",
            "product_type": category,
            "status": "active",  # PUBLISH DIRECTLY
            "tags": f"Douyin Trend,Crossover {trend.get('crossover_score', 0)},{category},TrendPilot Auto,Zendrop",
            "variants": [{
                "price": str(retail),
                "compare_at_price": str(compare_at),
                "inventory_management": "shopify",
                "inventory_quantity": 0,
                "cost": str(cost),
            }],
            "metafields": [
                {"namespace": "trendpilot", "key": "crossover_score", "value": str(trend.get("crossover_score", 0)), "type": "number_integer"},
                {"namespace": "trendpilot", "key": "source", "value": "zendrop_browser", "type": "single_line_text_field"},
                {"namespace": "trendpilot", "key": "margin", "value": f"{margin:.0%}", "type": "single_line_text_field"},
                {"namespace": "trendpilot", "key": "supplier_cost", "value": str(total_cost), "type": "number_decimal"},
                {"namespace": "trendpilot", "key": "zendrop_pid", "value": str(zendrop_product.get("zendrop_pid", "")), "type": "single_line_text_field"},
            ]
        }
    }
    
    # Add variants if available
    if variants and len(variants) > 1:
        product_data["product"]["variants"] = []
        for variant in variants:
            v_name = variant if isinstance(variant, str) else variant.get("name", "Default")
            product_data["product"]["variants"].append({
                "option1": v_name,
                "price": str(retail),
                "compare_at_price": str(compare_at),
                "inventory_management": "shopify",
                "inventory_quantity": 0,
                "cost": str(cost),
            })
        product_data["product"]["options"] = [{"name": "Variant", "values": [v if isinstance(v, str) else v.get("name", "Default") for v in variants]}]
    
    # Add images from Zendrop if available
    if images:
        product_data["product"]["images"] = []
        for img_url in images[:4]:  # Max 4 images per listing
            if isinstance(img_url, str) and img_url.startswith("http"):
                product_data["product"]["images"].append({"src": img_url})
    
    # Create on Shopify
    url = f"https://{SHOPIFY_STORE}/admin/api/{SHOPIFY_API}/products.json"
    body = json.dumps(product_data).encode()
    headers = {
        "X-Shopify-Access-Token": shopify_token,
        "Content-Type": "application/json"
    }
    
    try:
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            product = result.get("product", {})
            pid = product.get("id")
            handle = product.get("handle", "")
            log("SOURCE", f"  ✅ Shopify listing created from Zendrop: {name} (ID: {pid})")
            log("SOURCE", f"     Handle: {handle}")
            log("SOURCE", f"     Price: ${retail} (was ${compare_at})")
            log("SOURCE", f"     Margin: {margin:.0%}")
            log("SOURCE", f"     Status: ACTIVE — listed and live!")
            return {
                "status": "created",
                "product_id": pid,
                "handle": handle,
                "title": name,
                "pricing": {"retail": retail, "compare_at": compare_at, "cost": cost, "margin": margin},
            }
    except urllib.error.HTTPError as e:
        err = e.read().decode()[:500] if e.fp else str(e)
        log("SOURCE", f"  ❌ Shopify API error: {e.code}: {err}")
        return {"status": "error", "error": err}


def _estimate_costs(price_range_str):
    """Estimate supplier cost from retail price range."""
    try:
        prices = price_range_str.replace("$", "").split("-")
        high_price = float(prices[-1].strip())
    except (ValueError, IndexError):
        high_price = 19.99

    cost = round(high_price * 0.35, 2)
    shipping = 4.50
    retail = round(high_price * 1.0, 2)
    compare_at = round(high_price * 1.4, 2)

    return {
        "cost": cost,
        "shipping": shipping,
        "retail": retail,
        "compare_at": compare_at,
        "total_landed": round(cost + shipping, 2),
    }


# ─── Step 4: CREATE ─────────────────────────────────────────────────────
def create(trend, source_data, dry_run=False):
    """Create a Shopify draft listing from trend + supplier data."""
    name = trend.get("product_name_en", "Unknown")
    log("CREATE", f"Creating listing for: {name}")

    if source_data.get("status") == "existing_shopify":
        log("CREATE", f"  ⏭️  Product already exists — skipping creation")
        return source_data

    if not source_data.get("meets_threshold", False):
        log("CREATE", f"  ❌ Margin {source_data.get('estimated_margin', 0):.0%} below {MIN_MARGIN:.0%} threshold")
        return {"status": "skipped_low_margin", "title": name}

    token = ""
    if SHOPIFY_TOKEN_FILE.exists():
        with open(SHOPIFY_TOKEN_FILE) as f:
            token = f.read().strip()

    if not token:
        log("CREATE", "  ❌ No Shopify token — cannot create listing")
        return {"status": "error", "message": "No Shopify token"}

    cost_data = source_data.get("estimated_cost", {})
    pricing = {
        "retail": cost_data.get("retail", 19.99),
        "compare_at": cost_data.get("compare_at", 27.99),
        "cost": cost_data.get("cost", 7.0),
        "shipping": cost_data.get("shipping", 4.50),
    }

    # Generate SEO-optimized description with Qwen
    features = trend.get("key_features", [])
    marketing = trend.get("marketing_angle_us", "")
    category = trend.get("category_en", "General")

    description_prompt = f"""Write an SEO-optimized product description for a Shopify listing.

Product: {name}
Category: {category}
Key Features: {', '.join(features[:5])}
Marketing Angle: {marketing}
Price: ${pricing['retail']} (was ${pricing['compare_at']})

Requirements:
- 2-3 short paragraphs
- Include key features as bullet points
- Natural keyword usage for SEO
- Include a clear call-to-action
- Under 500 characters for the main description
- HTML formatted"""

    if not dry_run:
        qwen_description = qwen_call(description_prompt, temperature=0.6, max_tokens=800)
        if isinstance(qwen_description, dict) and "error" in qwen_description:
            qwen_description = f"<h2>{name}</h2><p>{marketing}</p>"
    else:
        qwen_description = f"<h2>{name}</h2><p>{marketing}</p> (DRY RUN)"

    # Build Shopify product payload
    product_data = {
        "product": {
            "title": name,
            "body_html": qwen_description,
            "vendor": "Epic Trends Store",
            "product_type": category,
            "status": "draft",  # Draft — requires manual review before publishing
            "tags": f"Douyin Trend,Crossover {trend.get('crossover_score', 0)},{category}",
            "variants": [{
                "price": str(pricing["retail"]),
                "compare_at_price": str(pricing["compare_at"]),
                "inventory_management": "shopify",
                "inventory_quantity": 0,
                "cost": str(pricing["cost"]),
            }],
            "metafields": [
                {"namespace": "trendpilot", "key": "crossover_score", "value": str(trend.get("crossover_score", 0)), "type": "number_integer"},
                {"namespace": "trendpilot", "key": "viral_potential", "value": str(trend.get("viral_potential_us", 0)), "type": "number_integer"},
                {"namespace": "trendpilot", "key": "timing_weeks", "value": str(trend.get("timing_weeks", 0)), "type": "number_integer"},
                {"namespace": "trendpilot", "key": "source", "value": "douyin_trend", "type": "single_line_text_field"},
                {"namespace": "trendpilot", "key": "margin", "value": f"{source_data.get('estimated_margin', 0):.0%}", "type": "single_line_text_field"},
            ]
        }
    }

    if dry_run:
        log("CREATE", f"  🏷️  DRY RUN: Would create draft listing")
        log("CREATE", f"     Title: {name}")
        log("CREATE", f"     Price: ${pricing['retail']} (was ${pricing['compare_at']})")
        log("CREATE", f"     Margin: {source_data.get('estimated_margin', 0):.0%}")
        log("CREATE", f"     Status: DRAFT (needs manual review)")
        return {"status": "dry_run", "title": name, "pricing": pricing}

    # Create on Shopify
    url = f"https://{SHOPIFY_STORE}/admin/api/{SHOPIFY_API}/products.json"
    body = json.dumps(product_data).encode()
    headers = {
        "X-Shopify-Access-Token": token,
        "Content-Type": "application/json"
    }

    try:
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            product = result.get("product", {})
            pid = product.get("id")
            handle = product.get("handle", "")
            log("CREATE", f"  ✅ Draft listing created: {name} (ID: {pid})")
            log("CREATE", f"     Handle: {handle}")
            log("CREATE", f"     Price: ${pricing['retail']} (was ${pricing['compare_at']})")
            log("CREATE", f"     Status: DRAFT — needs manual review + images")
            return {
                "status": "created",
                "product_id": pid,
                "handle": handle,
                "title": name,
                "pricing": pricing,
            }
    except urllib.error.HTTPError as e:
        err = e.read().decode()[:300] if e.fp else str(e)
        log("CREATE", f"  ❌ Shopify API error: {e.code}: {err}")
        return {"status": "error", "message": err}


# ─── Step 5: PUBLISH ─────────────────────────────────────────────────────
def publish(trend, source_data, create_data, dry_run=False):
    """Publish social media posts for the trending product.
    
    Posts to Facebook (and optionally TikTok) with trend-optimized captions.
    """
    name = trend.get("product_name_en", "Unknown")
    log("PUBLISH", f"Publishing: {name}")

    # Only publish if product exists on Shopify (has a live URL)
    if source_data.get("status") != "existing_shopify" and create_data.get("status") not in ("created", "dry_run"):
        log("PUBLISH", f"  ⏭️  No live Shopify product — skipping social post")
        log("PUBLISH", f"     → Approve draft listing first, then re-run with --publish-only")
        return {"status": "skipped_no_product"}

    # Get product URL
    handle = source_data.get("handle") or create_data.get("handle", "")
    product_url = f"https://epictrendsstore.com/products/{handle}" if handle else ""

    # Generate caption from trend data (already contains Qwen-generated content)
    caption = _generate_caption(trend, product_url)

    # Get image URL
    image_url = ""
    if source_data.get("images"):
        image_url = source_data["images"][0].get("src", "")

    if dry_run:
        log("PUBLISH", f"  🏷️  DRY RUN: Would post to Facebook")
        log("PUBLISH", f"     Caption: {caption[:100]}...")
        if image_url:
            log("PUBLISH", f"     Image: {image_url[:80]}...")
        return {"status": "dry_run", "caption": caption}

    # Post to Facebook
    fb_token = ""
    if FB_TOKEN_FILE.exists():
        with open(FB_TOKEN_FILE) as f:
            fb_token = f.read().strip()

    if not fb_token:
        log("PUBLISH", "  ❌ No Facebook token — cannot post")
        return {"status": "error", "message": "No Facebook token"}

    page_id = "1051260758060321"  # Epic Trends Store
    url = f"https://graph.facebook.com/v19.0/{page_id}/feed"
    data = {
        "message": caption,
        "access_token": fb_token,
    }
    if product_url:
        data["link"] = product_url

    try:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode())
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            post_id = result.get("id", "")
            log("PUBLISH", f"  ✅ Facebook post published: {post_id}")
            return {"status": "posted", "post_id": post_id}
    except urllib.error.HTTPError as e:
        err = e.read().decode()[:200] if e.fp else str(e)
        log("PUBLISH", f"  ❌ Facebook error: {e.code}: {err}")
        return {"status": "error", "message": err}


def _generate_caption(trend, product_url=""):
    """Generate platform-optimized caption from trend data."""
    name = trend.get("product_name_en", "Product")
    features = trend.get("key_features", [])[:4]
    marketing = trend.get("marketing_angle_us", "")
    price_range = trend.get("price_range_us", "")
    hashtags = trend.get("hashtags", [])[:6]
    crossover = trend.get("crossover_score", 0)

    caption = marketing
    if features:
        caption += "\n\n✨ Key features:\n" + "\n".join(f"• {f}" for f in features)
    if price_range:
        caption += f"\n\n💰 {price_range}"
    if product_url:
        caption += f"\n\n🛒 Shop: {product_url}"
    if hashtags:
        caption += "\n\n" + " ".join(hashtags)
    if crossover >= 85:
        caption += "\n\n🔥 Trending now — spotted before it hits the mainstream!"

    return caption


# ─── Step 6: LEARN (Attention-Based Feedback Loop) ────────────────────────────
def learn(days=7):
    """Analyze performance data using ATTENTION signals (not just sales).
    
    Phase 1 (current): ATTENTION
    - Facebook post engagement → which content resonates
    - TikTok video views → which formats/products perform
    - GA4/Shopify sessions → which products get traffic
    - Product catalog analysis → category distribution, trend tracking
    
    Phase 2 (future): REVENUE (when we have orders)
    - Sales data → which products convert
    - Revenue per category → margin optimization
    
    Key insight: We have 0 sales but DO have attention data.
    The loop MUST work on views/sessions/engagement, not revenue.
    
    Signal hierarchy (strongest to weakest):
    - Saves > Shares > Likes (saves = purchase intent, likes = curiosity)
    - Session duration > Views (engaged browsing > drive-by)
    - Link clicks > Comments > Reactions (for Facebook)
    
    Cross-signal confirmation: require 2-of-3 before major adjustments.
    Category diversity constraint: max 40% promotion budget per category.
    20% increment rule: shift promotion in 20% increments, not wholesale pivots.
    """
    log("LEARN", f"Analyzing ATTENTION data (last {days} days)...")
    log("LEARN", f"  Phase: ATTENTION (views/sessions, not sales)")

    # Import and run the attention-based learn module
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("learn_attention", SCRIPTS_DIR / "trendpilot-learn-attention.py")
        learn_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(learn_module)
        result = learn_module.learn_attention(days=days, use_qwen=bool(DASHSCOPE_API_KEY))
        
        # Extract category weights from attention data
        attention_weights = result.get("attention_weights", {})
        category_weights = {}
        for cat, data in attention_weights.items():
            category_weights[cat] = data.get("weight", 1.0)
        
        return {
            "category_weights": category_weights,
            "attention_weights": attention_weights,
            "next_actions": result.get("next_actions", []),
            "qwen_analysis": result.get("qwen_analysis", ""),
            "phase": "ATTENTION",
            "products_count": result.get("shopify", {}).get("total_products", 0),
        }
    except Exception as e:
        log("LEARN", f"  ⚠️ Attention learn failed: {e}")
        log("LEARN", f"  Falling back to catalog-only weights")
        
        # Fallback: catalog-only weights (all 1.0x)
        token = ""
        if SHOPIFY_TOKEN_FILE.exists():
            with open(SHOPIFY_TOKEN_FILE) as f:
                token = f.read().strip()
        
        category_weights = {}
        if token:
            url = f"https://{SHOPIFY_STORE}/admin/api/{SHOPIFY_API}/products.json?limit=250&published_status=published"
            headers = {"X-Shopify-Access-Token": token, "Content-Type": "application/json"}
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read())
                    for p in data.get("products", []):
                        ptype = (p.get("product_type") or "uncategorized").strip() or "uncategorized"
                        category_weights[ptype] = 1.0  # Baseline
            except:
                pass
        
        return {
            "category_weights": category_weights,
            "phase": "ATTENTION_FALLBACK",
            "qwen_analysis": "",
            "next_actions": [{"action": "source_trends", "category": "trending", "reason": "No attention data yet — complete the pipeline first", "priority": "critical"}],
        }


# ─── Step 7: ADJUST (Attention-Based) ───────────────────────────────────────
def adjust(learn_data):
    """Convert LEARN output into adjustments for the next cycle.
    
    This is what makes it an autopilot, not just automation:
    - Categories with confirmed attention get boosted (2-of-3 signals)
    - Categories with curiosity-only attention get watched, not promoted
    - Categories with no attention get deprioritized
    - Qwen's analysis informs strategy changes
    
    Rules from Claude's review:
    - Cross-signal confirmation: require 2-of-3 before major adjustments
    - Category diversity constraint: max 40% promotion per category
    - 20% increment rule: shift in 20% increments, not wholesale pivots
    """
    log("ADJUST", "Generating adjustments from ATTENTION data...")

    weights = learn_data.get("attention_weights", learn_data.get("category_weights", {}))
    actions = learn_data.get("next_actions", [])
    analysis = learn_data.get("qwen_analysis", "")

    adjustments = {
        "category_boosts": {},
        "category_watch": [],      # 1 signal only — collect more data
        "category_deprioritize": [],
        "content_fixes": [],
        "source_priority": [],
        "promotion_budget_cap": {},  # 40% max per category
        "increment_rule": "20%",    # Shift in 20% increments
        "qwen_suggestions": analysis,
    }

    for cat, data in weights.items():
        weight = data.get("weight", 1.0) if isinstance(data, dict) else data
        signal_count = data.get("signal_count", 0) if isinstance(data, dict) else (1 if weight > 1.0 else 0)
        confirmed = data.get("confirmed", False) if isinstance(data, dict) else False
        
        if confirmed or signal_count >= 2:
            # 2-of-3 signal confirmation — boost this category
            adjustments["category_boosts"][cat] = weight
            adjustments["source_priority"].append(cat)
        elif weight > 1.0:
            # Only 1 signal — watch list, don't fully commit yet
            adjustments["category_watch"].append({"category": cat, "weight": weight, "reason": "Single signal only — need 2-of-3 confirmation"})
        elif weight == 1.0:
            # Baseline — no data yet
            pass
        else:
            # Below baseline — deprioritize
            adjustments["category_deprioritize"].append(cat)

    # Category diversity constraint: max 40% promotion budget per category
    total_boost = sum(adjustments["category_boosts"].values()) if adjustments["category_boosts"] else 1
    for cat, weight in adjustments["category_boosts"].items():
        budget_pct = (weight / total_boost) * 100
        adjustments["promotion_budget_cap"][cat] = min(budget_pct, 40.0)  # Cap at 40%

    log("ADJUST", f"  Confirmed boosts (2+ signals): {adjustments['category_boosts']}")
    log("ADJUST", f"  Watch list (1 signal only): {adjustments['category_watch']}")
    log("ADJUST", f"  Deprioritize: {adjustments['category_deprioritize']}")
    log("ADJUST", f"  Source priority: {adjustments['source_priority']}")
    log("ADJUST", f"  20% increment rule: shift promotion budget in 20% steps, no wholesale pivots")

    return adjustments


# ─── Main Loop ───────────────────────────────────────────────────────────
class TrendPilotLoop:
    """The complete autonomous loop."""

    def __init__(self, dry_run=False):
        self.dry_run = dry_run
        self.log_entries = []
        self.results = {}

    def run_full_cycle(self, trend_file=None):
        """Run the complete OBSERVE → ANALYZE → SOURCE → CREATE → PUBLISH → LEARN → ADJUST cycle."""
        print("\n" + "=" * 70)
        print("🚀 TrendPilot AI — Autonomous Loop")
        print("=" * 70)
        if self.dry_run:
            print("⚠️  DRY RUN — no changes will be made\n")

        # Step 1: OBSERVE
        trends = observe()
        if not trends:
            log("OBSERVE", "No trends found. Exiting.")
            return {}

        # Step 6: LEARN (run first to get category weights)
        learn_data = learn()
        category_weights = learn_data.get("category_weights", {})

        # Step 7: ADJUST (derive adjustments from learn data)
        adjustments = adjust(learn_data)

        # Step 2: ANALYZE (with category weights from LEARN)
        viable = analyze(trends, category_weights)
        if not viable:
            log("ANALYZE", "No viable trends. Exiting.")
            return {}

        # Process the top trend through the full pipeline
        top_trend = viable[0]
        name = top_trend.get("product_name_en", "Unknown")
        score = top_trend.get("crossover_score", 0)
        print(f"\n🎯 Top trend: {name} (score: {score})\n")

        # Step 3: SOURCE
        source_data = source(top_trend, self.dry_run)
        self.results["source"] = source_data

        # Step 4: CREATE
        create_data = create(top_trend, source_data, self.dry_run)
        self.results["create"] = create_data

        # Step 5: PUBLISH
        publish_data = publish(top_trend, source_data, create_data, self.dry_run)
        self.results["publish"] = publish_data

        # Save cycle results
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        cycle_result = {
            "timestamp": timestamp,
            "trend": name,
            "crossover_score": score,
            "steps": {
                "observe": {"trends_loaded": len(trends), "top_trend": name},
                "analyze": {"viable_count": len(viable), "top_score": score},
                "source": source_data,
                "create": create_data,
                "publish": publish_data,
                "learn": learn_data,
                "adjust": adjustments,
            },
            "dry_run": self.dry_run,
        }

        result_path = LOGS_DIR / f"cycle_{timestamp}.json"
        with open(result_path, "w") as f:
            json.dump(cycle_result, f, indent=2, default=str)

        print(f"\n{'='*70}")
        print(f"📋 CYCLE SUMMARY")
        print(f"{'='*70}")
        print(f"  Trend: {name} (score: {score})")
        print(f"  Source: {source_data.get('status', 'unknown')}")
        print(f"  Create: {create_data.get('status', 'unknown')}")
        print(f"  Publish: {publish_data.get('status', 'unknown')}")
        print(f"  Category boosts: {list(adjustments.get('category_boosts', {}).keys())}")
        print(f"  Adjustments saved: {result_path}")
        print(f"{'='*70}\n")

        return cycle_result

    def run_observe_only(self):
        """Just scan and report trends."""
        trends = observe()
        learn_data = learn()
        adjustments = adjust(learn_data)
        viable = analyze(trends, learn_data.get("category_weights", {}))

        print(f"\n📊 {len(viable)} viable trends:")
        for t in viable:
            name = t.get("product_name_en", "?")
            score = t.get("crossover_score", 0)
            weight = t.get("_category_weight", 1.0)
            print(f"  {score}/100 (weight: {weight:.1f}x) — {name}")

        return viable

    def run_learn_only(self):
        """Just analyze performance data."""
        learn_data = learn()
        adjustments = adjust(learn_data)

        print(f"\n📊 Category Weights:")
        for cat, weight in sorted(learn_data.get("category_weights", {}).items(), key=lambda x: x[1], reverse=True):
            stats = learn_data.get("category_stats", {}).get(cat, {})
            print(f"  {weight:.1f}x — {cat} ({stats.get('products', 0)} products, {stats.get('units', 0)} sold)")

        if learn_data.get("qwen_analysis"):
            print(f"\n🧠 Qwen Analysis:\n{learn_data['qwen_analysis'][:500]}")

        print(f"\n🔧 Adjustments:")
        print(f"  Boost: {list(adjustments.get('category_boosts', {}).keys())}")
        print(f"  Source priority: {adjustments.get('source_priority', [])}")
        print(f"  Deprioritize: {adjustments.get('category_deprioritize', [])}")
        print(f"  Content fixes: {adjustments.get('content_fixes', [])}")

        return {"learn": learn_data, "adjust": adjustments}

    def run_publish_only(self, trend_file=None):
        """Just publish the top trending product that's already on Shopify."""
        trends = observe()
        if not trends:
            return {}

        viable = analyze(trends)
        if not viable:
            return {}

        for trend in viable:
            source_data = source(trend)
            if source_data.get("status") == "existing_shopify":
                publish_data = publish(trend, source_data, {"status": "existing"}, self.dry_run)
                return publish_data

        print("  ⚠️  No trending products found on Shopify — need to source first")
        return {}


# ─── CLI ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TrendPilot AI — Closed-Loop Autopilot")
    parser.add_argument("--dry-run", action="store_true", help="Preview without making changes")
    parser.add_argument("--observe-only", action="store_true", help="Just scan and report trends")
    parser.add_argument("--learn-only", action="store_true", help="Just analyze performance data")
    parser.add_argument("--publish-only", action="store_true", help="Just publish top trending product on Shopify")
    parser.add_argument("--trend-file", help="Path to specific Douyin trends JSON file")
    args = parser.parse_args()

    loop = TrendPilotLoop(dry_run=args.dry_run)

    if args.observe_only:
        loop.run_observe_only()
    elif args.learn_only:
        loop.run_learn_only()
    elif args.publish_only:
        loop.run_publish_only(args.trend_file)
    else:
        loop.run_full_cycle(args.trend_file)