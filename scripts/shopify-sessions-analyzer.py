#!/usr/bin/env python3
"""
Shopify Sessions & Ad Optimizer — Product AI Pipeline Tool
============================================================

Pulls Shopify store data (orders, products, checkouts, abandoned checkouts)
and uses Qwen AI to analyze performance patterns and generate ad optimization
recommendations.

Since we're on a basic Shopify plan (no Analytics API access), this tool:
1. Pulls available order/product/checkout data from Shopify REST API
2. Calculates session-like metrics from order patterns
3. Uses Qwen AI to analyze what's working and what isn't
4. Generates ad optimization recommendations (which products to push, 
   which hooks work, which platforms convert)

Usage:
    python3 scripts/shopify-sessions-analyzer.py              # Full analysis
    python3 scripts/shopify-sessions-analyzer.py --quick      # Quick summary
    python3 scripts/shopify-sessions-analyzer.py --ad-tips    # Ad optimization focus
    python3 scripts/shopify-sessions-analyzer.py --days 7     # Last 7 days only
"""

import os
import sys
import json
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import defaultdict

WORKSPACE = "/home/ron/.openclaw/workspace"
TOKEN_FILE = f"{WORKSPACE}/.shopify_token"
DATA_DIR = f"{WORKSPACE}/trendpilot-data"
os.makedirs(DATA_DIR, exist_ok=True)

# ─── Qwen API ───
QWEN_API_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"


def get_qwen_key():
    """Get Qwen API key from env or .env file."""
    key = os.environ.get("DASHSCOPE_API_KEY", "")
    if key:
        return key
    env_file = Path(WORKSPACE) / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("DASHSCOPE_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def qwen_analyze(prompt, model="qwen-plus", max_tokens=2000):
    """Call Qwen API for analysis."""
    key = get_qwen_key()
    if not key:
        return {"error": "No Qwen API key found. Set DASHSCOPE_API_KEY or add to .env"}
    
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }
    data = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an expert e-commerce analytics and ad optimization AI. Analyze data and provide actionable insights. Always respond in valid JSON when asked for structured data."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": max_tokens,
        "stream": False
    }
    
    req = urllib.request.Request(
        QWEN_API_URL,
        data=json.dumps(data).encode("utf-8"),
        headers=headers,
        method="POST"
    )
    
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            content = result["choices"][0]["message"]["content"]
            # Try to parse as JSON
            try:
                return json.loads(content)
            except json.JSONDecodeError:
                return {"analysis": content}
    except Exception as e:
        return {"error": str(e)}


class ShopifyAnalytics:
    """Pull and analyze Shopify store data for ad optimization."""
    
    def __init__(self):
        self.store = "epictrendsstore.myshopify.com"
        self.token = self._load_token()
        self.api_version = "2025-01"
        
    def _load_token(self):
        if os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE) as f:
                return f.read().strip()
        return None
    
    def _api_call(self, endpoint, params=None):
        if not self.token:
            print("  ⚠️ No Shopify token found. Run token refresh first.")
            return None
        
        url = f"https://{self.store}/admin/api/{self.api_version}/{endpoint}"
        if params:
            query = "&".join(f"{k}={v}" for k, v in params.items())
            url += f"?{query}"
        
        req = urllib.request.Request(url, headers={
            "X-Shopify-Access-Token": self.token,
            "Content-Type": "application/json"
        })
        
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                print(f"  ❌ Shopify token expired! Need to refresh token.")
                print(f"  → Go to: https://{self.store}/admin/apps")
                print(f"  → Click the custom app → Install/Reinstall to get a new token")
            else:
                print(f"  ⚠️ Shopify API error: {e.code} {e.reason}")
            return None
        except Exception as e:
            print(f"  ⚠️ Request failed: {e}")
            return None
    
    def get_products(self, limit=250):
        """Fetch all products with status and inventory."""
        params = {
            "limit": str(limit),
            "status": "active",
            "fields": "id,title,handle,product_type,vendor,variants,published_at,updated_at,tags"
        }
        data = self._api_call("products.json", params)
        if data and "products" in data:
            return data["products"]
        return []
    
    def get_orders(self, days=30, limit=250):
        """Fetch orders from the last N days."""
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        params = {
            "status": "any",
            "created_at_min": since,
            "limit": str(limit),
            "fields": "id,created_at,total_price,subtotal_price,total_tax,total_shipping_price_set,line_items,referring_site,source_name,order_number"
        }
        data = self._api_call("orders.json", params)
        if data and "orders" in data:
            return data["orders"]
        return []
    
    def get_abandoned_checkouts(self, days=30, limit=250):
        """Fetch abandoned checkouts — people who started but didn't buy."""
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        params = {
            "created_at_min": since,
            "limit": str(limit),
            "fields": "id,created_at,total_price,subtotal_price,line_items,abandoned_checkout_url,source_name,referring_site"
        }
        data = self._api_call("checkouts.json", params)
        # The endpoint returns "checkouts" not "abandoned_checkouts"
        if data:
            return data.get("checkouts", data.get("abandoned_checkouts", []))
        return []
    
    def get_product_stats(self, days=30):
        """Get comprehensive product performance stats."""
        print(f"\n{'='*65}")
        print(f"📊 SHOPIFY STORE ANALYTICS — Last {days} Days")
        print(f"{'='*65}")
        
        # Fetch data
        print("  📦 Fetching products...")
        products = self.get_products()
        if products is None:
            return None
        print(f"  ✅ Found {len(products)} active products")
        
        print("  📋 Fetching orders...")
        orders = self.get_orders(days=days)
        if orders is None:
            return None
        print(f"  ✅ Found {len(orders)} orders")
        
        print("  🛒 Fetching abandoned checkouts...")
        abandoned = self.get_abandoned_checkouts(days=days)
        if abandoned is not None:
            print(f"  ✅ Found {len(abandoned)} abandoned checkouts")
        else:
            abandoned = []
            print(f"  ⚠️ Could not fetch abandoned checkouts")
        
        # ─── Build Product Performance Map ───
        product_map = {}
        for p in products:
            price = 0
            inventory = 0
            if p.get("variants"):
                price = float(p["variants"][0].get("price", 0))
                inventory = sum(int(v.get("inventory_quantity", 0) or 0) for v in p["variants"])
            product_map[p["id"]] = {
                "id": p["id"],
                "title": p["title"],
                "handle": p["handle"],
                "product_type": p.get("product_type", "uncategorized"),
                "vendor": p.get("vendor", ""),
                "tags": p.get("tags", []),
                "price": price,
                "inventory": inventory,
                "published_at": p.get("published_at", ""),
                "units_sold": 0,
                "revenue": 0.0,
                "orders": 0,
                "order_ids": [],
                "sources": defaultdict(int),  # referral sources
            }
        
        # Process orders
        total_revenue = 0
        total_units = 0
        source_counts = defaultdict(int)
        daily_revenue = defaultdict(float)
        daily_orders = defaultdict(int)
        
        for order in orders:
            order_total = float(order.get("total_price", 0))
            order_date = order.get("created_at", "")[:10]
            source = order.get("source_name", "unknown")
            referrer = order.get("referring_site", "") or source
            
            total_revenue += order_total
            source_counts[referrer] += 1
            daily_revenue[order_date] += order_total
            daily_orders[order_date] += 1
            
            for item in order.get("line_items", []):
                pid = item.get("product_id")
                if pid and pid in product_map:
                    qty = item.get("quantity", 1)
                    product_map[pid]["units_sold"] += qty
                    product_map[pid]["revenue"] += float(item.get("price", 0)) * qty
                    product_map[pid]["orders"] += 1
                    product_map[pid]["order_ids"].append(order.get("order_number"))
                    product_map[pid]["sources"][referrer] += 1
                    total_units += qty
        
        # Process abandoned checkouts
        abandoned_by_product = defaultdict(int)
        abandoned_revenue_lost = 0
        for checkout in abandoned:
            abandoned_revenue_lost += float(checkout.get("total_price", 0))
            for item in checkout.get("line_items", []):
                pid = item.get("product_id")
                if pid and pid in product_map:
                    abandoned_by_product[pid] += 1
        
        # ─── Calculate Session-Like Metrics ───
        # Since we can't get actual sessions, we approximate:
        # - "Store visits" ≈ orders * (1 / conversion_rate_estimate)
        # - Conversion rate estimate: e-commerce avg 1.5-2%
        # - Better: use abandoned checkouts as "interested visitors"
        
        total_interested = len(orders) + len(abandoned)  # buyers + abandoners
        conversion_rate = len(orders) / total_interested * 100 if total_interested > 0 else 0
        avg_order_value = total_revenue / len(orders) if orders else 0
        
        # ─── Categorize Products ───
        winners = sorted(
            [p for p in product_map.values() if p["units_sold"] >= 3],
            key=lambda x: x["revenue"], reverse=True
        )
        moderate = sorted(
            [p for p in product_map.values() if 1 <= p["units_sold"] < 3],
            key=lambda x: x["revenue"], reverse=True
        )
        no_sales = [p for p in product_map.values() if p["units_sold"] == 0]
        
        # ─── Print Summary ───
        print(f"\n{'─'*65}")
        print(f"  📈 STORE OVERVIEW")
        print(f"{'─'*65}")
        print(f"  Active Products:   {len(products)}")
        print(f"  Orders ({days}d):  {len(orders)}")
        print(f"  Total Revenue:     ${total_revenue:,.2f}")
        print(f"  Total Units Sold:  {total_units}")
        print(f"  Avg Order Value:   ${avg_order_value:.2f}")
        print(f"  Est. Conversion:   {conversion_rate:.1f}% (from checkout data)")
        print(f"  Abandoned Carts:   {len(abandoned)}")
        print(f"  Revenue Lost:      ${abandoned_revenue_lost:,.2f}")
        
        print(f"\n{'─'*65}")
        print(f"  🏆 WINNERS ({len(winners)} products with 3+ sales)")
        print(f"{'─'*65}")
        for p in winners[:10]:
            sources_str = ", ".join(f"{k}:{v}" for k, v in sorted(p["sources"].items(), key=lambda x: -x[1])[:3])
            print(f"  {p['title'][:45]:<45} {p['units_sold']:>3} sold  ${p['revenue']:>8.2f}  [{sources_str}]")
        
        print(f"\n{'─'*65}")
        print(f"  📊 MODERATE ({len(moderate)} products with 1-2 sales)")
        print(f"{'─'*65}")
        for p in moderate[:10]:
            print(f"  {p['title'][:45]:<45} {p['units_sold']:>3} sold  ${p['revenue']:>8.2f}")
        
        print(f"\n{'─'*65}")
        print(f"  ❌ NO SALES ({len(no_sales)} products)")
        print(f"{'─'*65}")
        for p in no_sales[:5]:
            print(f"  {p['title'][:55]}")
        if len(no_sales) > 5:
            print(f"  ... and {len(no_sales)-5} more")
        
        print(f"\n{'─'*65}")
        print(f"  🔗 TRAFFIC SOURCES")
        print(f"{'─'*65}")
        for source, count in sorted(source_counts.items(), key=lambda x: -x[1])[:10]:
            label = source if source else "(direct)"
            print(f"  {label:<40} {count:>3} orders")
        
        # ─── Category Performance ───
        category_perf = defaultdict(lambda: {"products": 0, "units": 0, "revenue": 0})
        for p in product_map.values():
            cat = p["product_type"] or "uncategorized"
            category_perf[cat]["products"] += 1
            category_perf[cat]["units"] += p["units_sold"]
            category_perf[cat]["revenue"] += p["revenue"]
        
        print(f"\n{'─'*65}")
        print(f"  📂 CATEGORY PERFORMANCE")
        print(f"{'─'*65}")
        print(f"  {'Category':<25} {'Products':>10} {'Units':>8} {'Revenue':>12}")
        print(f"  {'─'*25} {'─'*10} {'─'*8} {'─'*12}")
        for cat, perf in sorted(category_perf.items(), key=lambda x: -x[1]["revenue"])[:15]:
            print(f"  {cat:<25} {perf['products']:>10} {perf['units']:>8} ${perf['revenue']:>10.2f}")
        
        # ─── Daily Revenue Trend ───
        if daily_revenue:
            print(f"\n{'─'*65}")
            print(f"  📅 DAILY REVENUE TREND")
            print(f"{'─'*65}")
            dates = sorted(daily_revenue.keys())
            max_rev = max(daily_revenue.values()) if daily_revenue else 1
            for date in dates[-14:]:  # Last 14 days
                rev = daily_revenue[date]
                bar_len = int(rev / max_rev * 30) if max_rev > 0 else 0
                bar = "█" * bar_len
                print(f"  {date} ${rev:>8.2f} {bar}")
        
        # ─── Abandoned Cart Analysis ───
        if abandoned:
            print(f"\n{'─'*65}")
            print(f"  🛒 ABANDONED CART INSIGHTS")
            print(f"{'─'*65}")
            print(f"  Total abandoned: {len(abandoned)}")
            print(f"  Revenue at stake: ${abandoned_revenue_lost:,.2f}")
            
            # Top abandoned products
            if abandoned_by_product:
                print(f"\n  Most abandoned products:")
                for pid, count in sorted(abandoned_by_product.items(), key=lambda x: -x[1])[:5]:
                    if pid in product_map:
                        print(f"    {product_map[pid]['title'][:50]} — {count} abandoned")
        
        # ─── Qwen AI Analysis ───
        print(f"\n{'='*65}")
        print(f"  🧠 AI AD OPTIMIZATION ANALYSIS")
        print(f"{'='*65}")
        
        # Build summary for Qwen
        product_summary = []
        for p in sorted(product_map.values(), key=lambda x: -x["revenue"])[:20]:
            product_summary.append({
                "title": p["title"],
                "category": p["product_type"],
                "price": p["price"],
                "units_sold": p["units_sold"],
                "revenue": round(p["revenue"], 2),
                "inventory": p["inventory"],
                "tags": p["tags"][:5] if isinstance(p["tags"], list) else [],
                "top_sources": dict(sorted(p["sources"].items(), key=lambda x: -x[1])[:3])
            })
        
        analysis = qwen_analyze(f"""Analyze this Shopify store data and provide ad optimization recommendations.

Store: Epic Trends Store (epictrendsstore.com)
Period: Last {days} days
Total Products: {len(products)}
Total Orders: {len(orders)}
Total Revenue: ${total_revenue:,.2f}
Conversion Rate: {conversion_rate:.1f}%
Abandoned Carts: {len(abandoned)}

Top Products:
{json.dumps(product_summary[:10], indent=2)}

Category Performance:
{json.dumps(dict(sorted(category_perf.items(), key=lambda x: -x[1]["revenue"])[:10]), indent=2)}

Traffic Sources:
{json.dumps(dict(sorted(source_counts.items(), key=lambda x: -x[1])[:5]), indent=2)}

Analyze and provide:
1. **winning_products**: Which products should get MORE ad spend? (top 5)
2. **losing_products**: Which products should we pause or reduce ad spend? (top 5)
3. **ad_hooks**: For each winning product, suggest 3 hook angles for video ads
4. **audience_signals**: What demographic/interest signals should we target?
5. **budget_split**: How should we split ad budget across product categories?
6. **abandoned_cart_recovery**: What products should get abandoned cart emails/ads?
7. **content_calendar**: What type of content should we post this week? (5 ideas)

Respond in JSON with those 7 keys.""")

        if "error" not in analysis:
            # Pretty print the analysis
            for key, label in [
                ("winning_products", "🏆 PRODUCTS TO PUSH HARDER"),
                ("losing_products", "📉 PRODUCTS TO PAUSE/REDUCE"),
                ("ad_hooks", "🎯 AD HOOK ANGLES"),
                ("audience_signals", "👥 AUDIENCE TARGETING"),
                ("budget_split", "💰 BUDGET ALLOCATION"),
                ("abandoned_cart_recovery", "🛒 ABANDONED CART RECOVERY"),
                ("content_calendar", "📅 CONTENT IDEAS THIS WEEK"),
            ]:
                if key in analysis:
                    print(f"\n  {label}")
                    print(f"  {'─'*50}")
                    value = analysis[key]
                    if isinstance(value, list):
                        for item in value:
                            if isinstance(item, dict):
                                name = item.get("title", item.get("product", item.get("name", "")))
                                reason = item.get("reason", item.get("why", item.get("hook", "")))
                                if name:
                                    print(f"  • {name}: {reason}")
                                else:
                                    print(f"  • {item}")
                            else:
                                print(f"  • {item}")
                    elif isinstance(value, dict):
                        for k, v in value.items():
                            print(f"  • {k}: {v}")
                    else:
                        print(f"  {value}")
        else:
            print(f"  ⚠️ AI analysis failed: {analysis.get('error', 'Unknown')}")
            print(f"  Set DASHSCOPE_API_KEY or add it to .env")
        
        # ─── Save Results ───
        result = {
            "timestamp": datetime.now().isoformat(),
            "period_days": days,
            "total_products": len(products),
            "total_orders": len(orders),
            "total_revenue": total_revenue,
            "total_units": total_units,
            "avg_order_value": avg_order_value,
            "conversion_rate": conversion_rate,
            "abandoned_carts": len(abandoned),
            "abandoned_revenue_lost": abandoned_revenue_lost,
            "winners": winners,
            "moderate": moderate,
            "no_sales_count": len(no_sales),
            "category_performance": dict(category_perf),
            "source_counts": dict(source_counts),
            "daily_revenue": dict(daily_revenue),
            "ai_analysis": analysis if "error" not in analysis else None
        }
        
        result_path = f"{DATA_DIR}/sessions_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(result_path, "w") as f:
            json.dump(result, f, indent=2, default=str)
        
        print(f"\n{'='*65}")
        print(f"  💾 Analysis saved: {result_path}")
        print(f"{'='*65}")
        
        return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Shopify Sessions & Ad Optimizer")
    parser.add_argument("--quick", action="store_true", help="Quick summary (no AI analysis)")
    parser.add_argument("--ad-tips", action="store_true", help="Focus on ad optimization recommendations")
    parser.add_argument("--days", type=int, default=30, help="Days to analyze (default: 30)")
    parser.add_argument("--api-key", help="Qwen Cloud API key")
    args = parser.parse_args()
    
    if args.api_key:
        os.environ["DASHSCOPE_API_KEY"] = args.api_key
    
    analyzer = ShopifyAnalytics()
    result = analyzer.get_product_stats(days=args.days)
    
    if result and not args.quick:
        print(f"\n✅ Full analysis complete!")
    elif result and args.quick:
        print(f"\n✅ Quick analysis complete (run without --quick for AI recommendations)")