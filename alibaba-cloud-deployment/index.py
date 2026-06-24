#!/usr/bin/env python3
"""
TrendPilot AI — Alibaba Cloud Function Compute Handler
=======================================================

Proof-of-concept deployment on Alibaba Cloud Function Compute 3.0.
Demonstrates calling Qwen2.5-VL and Qwen-Plus via DashScope API
for trend analysis and product scoring.

This handler serves as the "proof of Alibaba Cloud deployment" for
the Qwen Cloud Global AI Hackathon.

Usage:
    - HTTP trigger: POST with {"action": "analyze_trends"} or {"action": "score_product"}
    - Timer trigger: Runs full pipeline 3x/day automatically
    - Manual invocation: s invoke -e '{"action": "analyze_trends"}'
"""

import json
import os
import urllib.request
import urllib.error
import base64
from datetime import datetime, timezone


# ─── Configuration ───────────────────────────────────────────────────────────

DASHSCOPE_API_KEY = os.environ.get("DASHSCOPE_API_KEY", "")
DASHSCOPE_BASE_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"

SHOPIFY_STORE = os.environ.get("SHOPIFY_STORE", "")
SHOPIFY_TOKEN = os.environ.get("SHOPIFY_TOKEN", "")

# Trend categories to monitor on Douyin
DEFAULT_CATEGORIES = [
    "beauty_skincare",
    "home_gadgets",
    "fashion_accessories",
    "kitchen_innovations",
    "fitness_wellness",
]


# ─── Qwen API Client ────────────────────────────────────────────────────────

def call_qwen(messages, model="qwen-plus", temperature=0.7, max_tokens=2000):
    """Call Qwen models via DashScope API (OpenAI-compatible format)."""
    if not DASHSCOPE_API_KEY:
        return {"error": "DASHSCOPE_API_KEY not configured"}

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    headers = {
        "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
        "Content-Type": "application/json",
    }

    req = urllib.request.Request(
        DASHSCOPE_BASE_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace")
        return {"error": f"HTTP {e.code}: {error_body}"}
    except Exception as e:
        return {"error": str(e)}


def call_qwen_vl(image_url=None, image_base64=None, prompt="", model="qwen-vl-max"):
    """Call Qwen2.5-VL for visual product intelligence."""
    if not DASHSCOPE_API_KEY:
        return {"error": "DASHSCOPE_API_KEY not configured"}

    # Build image content
    image_content = {}
    if image_url:
        image_content = {"type": "image_url", "image_url": {"url": image_url}}
    elif image_base64:
        image_content = {
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"},
        }

    messages = [
        {
            "role": "system",
            "content": (
                "You are TrendPilot AI, an expert e-commerce trend analyst. "
                "You identify products from images, assess their market potential, "
                "and predict whether Chinese social media trends will cross over to "
                "Western markets. Respond in structured JSON format."
            ),
        },
        {
            "role": "user",
            "content": [
                image_content,
                {"type": "text", "text": prompt},
            ] if image_content else prompt,
        },
    ]

    return call_qwen(messages, model=model, temperature=0.4, max_tokens=1500)


# ─── Pipeline Steps ─────────────────────────────────────────────────────────

def observe_trends(category=None):
    """
    OBSERVE step: Identify trending products from Douyin/social signals.
    In production, this pulls real data. Here we demonstrate the Qwen call.
    """
    cat = category or "beauty_skincare"

    messages = [
        {
            "role": "system",
            "content": (
                "You are a Chinese social media trend analyst. Identify emerging product "
                "trends in the given category that are gaining traction on Douyin (抖音). "
                "For each trend, provide: Chinese name, English translation, description, "
                "engagement velocity (1-10), crossover probability (0-100), and reasoning. "
                "Respond in JSON format."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Identify the top 3 emerging product trends on Douyin in the "
                f"'{cat}' category. For each, estimate crossover probability to "
                f"US TikTok markets based on: visual novelty, ease of adoption, "
                f"cultural universality, and barrier to entry. "
                f"Respond as a JSON array."
            ),
        },
    ]

    result = call_qwen(messages, model="qwen-plus", temperature=0.5)
    return result


def analyze_trend(trend_data):
    """
    ANALYZE step: Score a trend for viability and crossover probability.
    Uses Qwen-Plus for deep cultural NLP analysis.
    """
    messages = [
        {
            "role": "system",
            "content": (
                "You are TrendPilot AI's trend scoring engine. Evaluate product trends "
                "for US market viability based on: crossover probability (Chinese→US), "
                "margin potential, supplier availability, and competition. "
                "Score each dimension 0-10 and provide an overall viability score 0-10. "
                "Respond in structured JSON."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Score this trend for US e-commerce viability:\n\n"
                f"{json.dumps(trend_data, indent=2)}\n\n"
                f"Provide: crossover_score, margin_potential, supplier_match_confidence, "
                f"competition_level, overall_viability, and recommendation (list/skip/flag)."
            ),
        },
    ]

    result = call_qwen(messages, model="qwen-plus", temperature=0.3)
    return result


def analyze_product_image(image_url=None, image_base64=None):
    """
    ANALYZE step (visual): Use Qwen2.5-VL to extract product intelligence
    from a Douyin video frame or product image.
    """
    prompt = (
        "Analyze this product image. Identify:\n"
        "1. Product type and form factor\n"
        "2. Color palette and visual style\n"
        "3. Target demographic signals\n"
        "4. Key selling features visible\n"
        "5. Suggested English product title for US market\n"
        "6. Estimated price range for US market\n"
        "Respond in JSON format."
    )

    result = call_qwen_vl(
        image_url=image_url,
        image_base64=image_base64,
        prompt=prompt,
    )
    return result


def score_crossover(chinese_trend_name, trend_description):
    """
    Score the crossover probability of a Chinese trend to US markets.
    This is where Qwen's Chinese NLP capability is essential —
    it understands cultural context that translation strips away.
    """
    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert in Chinese-to-US trend crossover analysis. "
                "Evaluate whether a trending product in China will successfully "
                "cross over to US markets. Consider:\n"
                "- Visual novelty for US consumers\n"
                "- Cultural universality (does it transcend Chinese culture?)\n"
                "- Ease of adoption (low barrier to try)\n"
                "- Existing US alternatives\n"
                "- Supply chain readiness\n"
                "Score crossover_probability 0-100 and predict timeline in weeks."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Chinese trend: {chinese_trend_name}\n"
                f"Description: {trend_description}\n\n"
                f"Provide crossover analysis with probability score and reasoning."
            ),
        },
    ]

    result = call_qwen(messages, model="qwen-plus", temperature=0.3)
    return result


def health_check():
    """Verify API connectivity and configuration."""
    checks = {
        "dashscope_key": bool(DASHSCOPE_API_KEY),
        "shopify_config": bool(SHOPIFY_STORE and SHOPIFY_TOKEN),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "ready" if DASHSCOPE_API_KEY else "missing_api_key",
    }

    # Quick Qwen connectivity test
    if DASHSCOPE_API_KEY:
        test = call_qwen(
            [{"role": "user", "content": "Reply with: Qwen connected."}],
            model="qwen-turbo",
            temperature=0,
            max_tokens=20,
        )
        if "error" in test:
            checks["qwen_connectivity"] = f"error: {test['error']}"
        else:
            checks["qwen_connectivity"] = "ok"

    return checks


# ─── Function Compute Handler ────────────────────────────────────────────────

def handler(event, context):
    """
    Alibaba Cloud Function Compute entry point.

    Event format (HTTP trigger):
    {
        "action": "analyze_trends" | "score_product" | "analyze_image" |
                  "crossover_score" | "health_check",
        "category": "beauty_skincare",  // optional, for analyze_trends
        "trend_data": {...},             // for score_product
        "image_url": "...",              // for analyze_image
        "image_base64": "...",           // for analyze_image (alternative)
        "chinese_name": "...",           // for crossover_score
        "description": "..."             // for crossover_score
    }

    Timer trigger: Runs full pipeline with default categories.
    """
    # Parse event
    if isinstance(event, bytes):
        event = json.loads(event.decode("utf-8"))
    elif isinstance(event, str):
        event = json.loads(event)

    # Handle timer trigger (no action specified)
    if not event or "action" not in event:
        event = {"action": "analyze_trends"}

    action = event.get("action", "analyze_trends")

    # Route to pipeline step
    if action == "health_check":
        result = health_check()

    elif action == "analyze_trends":
        category = event.get("category", "beauty_skincare")
        result = observe_trends(category)

    elif action == "score_product":
        trend_data = event.get("trend_data", {})
        if not trend_data:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "trend_data required for score_product"}),
            }
        result = analyze_trend(trend_data)

    elif action == "analyze_image":
        image_url = event.get("image_url")
        image_base64 = event.get("image_base64")
        if not image_url and not image_base64:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "image_url or image_base64 required"}),
            }
        result = analyze_product_image(image_url=image_url, image_base64=image_base64)

    elif action == "crossover_score":
        chinese_name = event.get("chinese_name", "")
        description = event.get("description", "")
        if not chinese_name:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "chinese_name required for crossover_score"}),
            }
        result = score_crossover(chinese_name, description)

    else:
        return {
            "statusCode": 400,
            "body": json.dumps({
                "error": f"Unknown action: {action}",
                "valid_actions": [
                    "health_check",
                    "analyze_trends",
                    "score_product",
                    "analyze_image",
                    "crossover_score",
                ],
            }),
        }

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(result, ensure_ascii=False, default=str),
    }


# ─── Local Testing ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    """Local testing outside Function Compute."""
    import sys

    # Set DASHSCOPE_API_KEY from .env if available
    env_file = os.path.join(os.path.dirname(__file__), "..", ".env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())

    DASHSCOPE_API_KEY = os.environ.get("DASHSCOPE_API_KEY", "")
    if not DASHSCOPE_API_KEY:
        print("⚠️  DASHSCOPE_API_KEY not set. Set it in .env or environment.")
        print("   Create one at: https://dashscope.console.aliyun.com/")
        sys.exit(1)

    # Quick health check
    print("=== TrendPilot AI — Alibaba Cloud Function Compute ===\n")
    print("Health check:")
    health = health_check()
    for k, v in health.items():
        print(f"  {k}: {v}")

    # Demo: Analyze a trend
    print("\n--- Trend Analysis Demo ---")
    demo_event = {"action": "analyze_trends", "category": "beauty_skincare"}
    result = handler(demo_event, None)
    if isinstance(result, dict) and "body" in result:
        body = json.loads(result["body"])
        print(json.dumps(body, indent=2, ensure_ascii=False)[:500])

    # Demo: Crossover scoring
    print("\n--- Crossover Score Demo ---")
    demo_event = {
        "action": "crossover_score",
        "chinese_name": "软糯麻薯包",
        "description": "Chewy mochi bread trending on Douyin with 50M+ views. Visual aesthetic: soft, pastel, texture-focused.",
    }
    result = handler(demo_event, None)
    if isinstance(result, dict) and "body" in result:
        body = json.loads(result["body"])
        print(json.dumps(body, indent=2, ensure_ascii=False)[:500])