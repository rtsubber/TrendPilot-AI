#!/usr/bin/env python3
"""
TrendPilot AI — Feedback Loop Module
======================================
Connects Shopify sales data back to Qwen trend scoring.
When products under/overperform, Qwen analyzes why and adjusts future selection.

This is the LEARNING component — what separates an autopilot agent from simple automation.
"""

import os
import sys
import json
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path

WORKSPACE = "/home/ron/.openclaw/workspace"
DATA_DIR = f"{WORKSPACE}/trendpilot-data"
LOGS_DIR = f"{WORKSPACE}/logs"

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)


class ShopifyClient:
    """Fetch sales data from Shopify."""
    
    def __init__(self):
        self.store = "epictrendsstore.myshopify.com"
        self.token_file = f"{WORKSPACE}/.shopify_token"
    
    def _get_token(self):
        if os.path.exists(self.token_file):
            with open(self.token_file) as f:
                return f.read().strip()
        return None
    
    def _api_call(self, endpoint, params=None):
        token = self._get_token()
        if not token:
            print("  ⚠ No Shopify token found")
            return None
        url = f"https://{self.store}/admin/api/2024-01/{endpoint}"
        if params:
            query = "&".join(f"{k}={v}" for k, v in params.items())
            url += f"?{query}"
        req = urllib.request.Request(url, headers={
            "X-Shopify-Access-Token": token,
            "Content-Type": "application/json"
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            print(f"  ⚠ Shopify API error: {e.code} {e.reason}")
            return None
        except Exception as e:
            print(f"  ⚠ Shopify request failed: {e}")
            return None
    
    def get_orders(self, days=30, status="any"):
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%dT00:00:00")
        params = {"status": status, "created_at_min": since, "limit": "250",
                  "fields": "id,created_at,total_price,line_items"}
        return self._api_call("orders.json", params)
    
    def get_products(self, limit=250):
        params = {"limit": str(limit),
                  "fields": "id,title,handle,product_type,vendor,status,variants,published_at"}
        return self._api_call("products.json", params)


class FeedbackLoop:
    """Analyze product performance and feed insights back to trend scoring."""
    
    def __init__(self, qwen_api_key=None):
        self.qwen_key = qwen_api_key or os.environ.get("DASHSCOPE_API_KEY", "")
        self.shopify = ShopifyClient()
        self.results_dir = DATA_DIR
        self.base_url = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    
    def _qwen_call(self, prompt, model="qwen-plus"):
        if not self.qwen_key:
            return {"error": "No Qwen API key"}
        headers = {"Authorization": f"Bearer {self.qwen_key}", "Content-Type": "application/json"}
        data = {
            "model": model,
            "messages": [
                {"role": "system", "content": "You are an expert e-commerce analytics AI. Always respond in valid JSON format."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3, "max_tokens": 2000, "stream": False
        }
        req = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(data).encode("utf-8"), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                content = result["choices"][0]["message"]["content"]
                try:
                    return json.loads(content)
                except json.JSONDecodeError:
                    return {"raw_analysis": content}
        except Exception as e:
            return {"error": str(e)}
    
    def analyze_product_performance(self, days=30):
        """Fetch Shopify sales data and analyze performance patterns."""
        print(f"\n{'='*60}")
        print(f"📊 TrendPilot — Performance Analysis (last {days} days)")
        print(f"{'='*60}")
        
        products_data = self.shopify.get_products()
        if not products_data or "products" not in products_data:
            print("  ⚠ Could not fetch products from Shopify")
            return None
        products = products_data["products"]
        print(f"  Found {len(products)} products")
        
        orders_data = self.shopify.get_orders(days=days)
        if not orders_data or "orders" not in orders_data:
            print("  ⚠ Could not fetch orders from Shopify")
            return None
        orders = orders_data["orders"]
        print(f"  Found {len(orders)} orders in last {days} days")
        
        # Build product sales map
        product_sales = {}
        for product in products:
            product_sales[product["id"]] = {
                "id": product["id"], "title": product["title"],
                "handle": product["handle"],
                "product_type": product.get("product_type", ""),
                "vendor": product.get("vendor", ""),
                "status": product.get("status", ""),
                "units_sold": 0, "revenue": 0.0, "orders": 0
            }
        
        for order in orders:
            for item in order.get("line_items", []):
                pid = item.get("product_id")
                if pid and pid in product_sales:
                    product_sales[pid]["units_sold"] += item.get("quantity", 1)
                    product_sales[pid]["revenue"] += float(item.get("price", 0)) * item.get("quantity", 1)
                    product_sales[pid]["orders"] += 1
        
        top_performers = sorted([p for p in product_sales.values() if p["units_sold"] >= 5],
                                key=lambda x: x["revenue"], reverse=True)
        underperformers = sorted([p for p in product_sales.values() if 1 <= p["units_sold"] < 5],
                                  key=lambda x: x["revenue"], reverse=True)
        no_sales = [p for p in product_sales.values() if p["units_sold"] == 0]
        
        print(f"\n  🏆 Top Performers ({len(top_performers)}):")
        for p in top_performers[:5]:
            print(f"    {p['title']}: {p['units_sold']} units, ${p['revenue']:.2f}")
        print(f"\n  📉 Underperformers ({len(underperformers)}):")
        for p in underperformers[:5]:
            print(f"    {p['title']}: {p['units_sold']} units, ${p['revenue']:.2f}")
        print(f"\n  ❌ No Sales ({len(no_sales)} products)")
        
        # Qwen analysis
        if top_performers:
            print(f"\n{'='*60}")
            print(f"🧠 Qwen Analysis: Why do top performers win?")
            print(f"{'='*60}")
            analysis = self._qwen_call(
                f"""Analyze these top-performing e-commerce products and identify patterns.

Top Performers:
{json.dumps(top_performers[:10], indent=2)}

Identify:
1. What product categories perform best?
2. What price ranges get the most sales?
3. What common traits do top sellers share?
4. What should we look for in future trend selection?
5. What types of content/videos drove sales?

Respond in JSON with: categories, price_ranges, common_traits, selection_criteria, content_patterns"""
            )
            if "error" not in analysis:
                print(f"  Categories: {analysis.get('categories', 'N/A')}")
                print(f"  Price ranges: {analysis.get('price_ranges', 'N/A')}")
                print(f"  Common traits: {analysis.get('common_traits', 'N/A')}")
                print(f"  Selection criteria: {analysis.get('selection_criteria', 'N/A')}")
            else:
                print(f"  ⚠ Analysis failed: {analysis.get('error', 'Unknown')}")
        
        result = {
            "timestamp": datetime.now().isoformat(), "period_days": days,
            "total_products": len(products), "total_orders": len(orders),
            "top_performers": top_performers, "underperformers": underperformers,
            "no_sales_count": len(no_sales),
            "total_revenue": sum(p["revenue"] for p in product_sales.values()),
            "total_units": sum(p["units_sold"] for p in product_sales.values())
        }
        
        result_path = f"{self.results_dir}/feedback_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(result_path, "w") as f:
            json.dump(result, f, indent=2)
        
        print(f"\n✅ Analysis saved to {result_path}")
        print(f"   Revenue: ${result['total_revenue']:.2f} | Units: {result['total_units']}")
        return result
    
    def adjust_trend_scoring(self, performance_data):
        """Use Qwen to adjust scoring weights based on performance."""
        print(f"\n{'='*60}")
        print(f"🔄 TrendPilot — Adjusting Scoring Weights")
        print(f"{'='*60}")
        
        weights_path = f"{self.results_dir}/scoring_weights.json"
        if os.path.exists(weights_path):
            with open(weights_path) as f:
                current_weights = json.load(f)
        else:
            current_weights = {
                "market_demand": 0.30, "competition_level": 0.20,
                "margin_potential": 0.20, "supply_reliability": 0.15,
                "virality_potential": 0.15, "category_bonus": {},
                "price_range_bonus": {}
            }
        
        adjustment = self._qwen_call(
            f"""Based on this e-commerce performance data, suggest adjustments to trend scoring weights.

Current weights:
{json.dumps(current_weights, indent=2)}

Performance data:
{json.dumps(performance_data, indent=2)}

Suggest adjusted weights. Weights must sum to 1.0.
Respond in JSON matching the current_weights structure."""
        )
        
        if "error" not in adjustment:
            with open(weights_path, "w") as f:
                json.dump(adjustment, f, indent=2)
            print(f"  ✅ Updated weights: {adjustment}")
            return adjustment
        print(f"  ⚠ Adjustment failed: {adjustment.get('error', 'Unknown')}")
        return current_weights


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="TrendPilot AI — Feedback Loop")
    parser.add_argument("--days", type=int, default=30, help="Days to analyze")
    parser.add_argument("--api-key", help="Qwen Cloud API key")
    args = parser.parse_args()
    
    if args.api_key:
        os.environ["DASHSCOPE_API_KEY"] = args.api_key
    
    loop = FeedbackLoop(qwen_api_key=args.api_key)
    result = loop.analyze_product_performance(days=args.days)
    
    if result:
        loop.adjust_trend_scoring(result)