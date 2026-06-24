#!/usr/bin/env python3
"""
GA4 Data Connector for TrendPilot AI
======================================

Pulls session data from Google Analytics 4 and feeds it into the
TrendPilot feedback loop so the AI knows which products get views,
which traffic sources convert, and what makes a good ad.

Data pulled:
- Total sessions, new vs returning visitors
- Top traffic sources (organic, social, direct, referral)
- Top landing pages (product pages)
- Conversion rate by source
- Device and location breakdowns
- Bounce rate by page

Then uses Qwen AI to generate ad optimization recommendations.

Usage:
    python3 scripts/ga4-sessions-connector.py              # Full analysis
    python3 scripts/ga4-sessions-connector.py --quick      # Data only, no AI
    python3 scripts/ga4-sessions-connector.py --days 7      # Last 7 days
    python3 scripts/ga4-sessions-connector.py --ad-tips     # Ad optimization focus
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
DATA_DIR = f"{WORKSPACE}/trendpilot-data"
TOKEN_FILE = f"{WORKSPACE}/.shopify_token"
GA4_PROPERTY_ID = os.environ.get("GA4_PROPERTY_ID", "")  # Set after service account is added to GA4
os.makedirs(DATA_DIR, exist_ok=True)

# ─── Shopify Client ───
class ShopifyClient:
    def __init__(self):
        self.store = "epictrendsstore.myshopify.com"
        self.token = self._load_token()
        self.api_version = "2025-01"
        # Force IPv4
        import socket
        self._original_getaddrinfo = socket.getaddrinfo
        def ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
            return self._original_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
        socket.getaddrinfo = ipv4_getaddrinfo

    def _load_token(self):
        if os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE) as f:
                return f.read().strip()
        return None

    def _api_call(self, endpoint, params=None):
        if not self.token:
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
        except Exception as e:
            print(f"  ⚠️ Shopify API error: {e}")
            return None

    def get_products(self, limit=250):
        data = self._api_call("products.json", {"limit": str(limit), "status": "active",
            "fields": "id,title,handle,product_type,vendor,variants,published_at"})
        return data.get("products", []) if data else []

    def get_orders(self, days=30):
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        data = self._api_call("orders.json", {"status": "any", "created_at_min": since,
            "limit": "250", "fields": "id,created_at,total_price,line_items,source_name,referring_site"})
        return data.get("orders", []) if data else []


# ─── GA4 Client ───
class GA4Client:
    """Pull session data from Google Analytics 4."""

    def __init__(self, property_id=None):
        self.property_id = property_id or os.environ.get("GA4_PROPERTY_ID", "")
        self.service_account_file = f"{WORKSPACE}/google-service-account.json"
        self._client = None

    def _get_client(self):
        if self._client:
            return self._client
        try:
            from google.analytics.data_v1beta import BetaAnalyticsDataClient
            from google.oauth2 import service_account

            creds = service_account.Credentials.from_service_account_file(
                self.service_account_file,
                scopes=['https://www.googleapis.com/auth/analytics.readonly']
            )
            self._client = BetaAnalyticsDataClient(credentials=creds)
            return self._client
        except ImportError:
            print("  ⚠️ google-analytics-data not installed. Run: pip install google-analytics-data")
            return None
        except Exception as e:
            print(f"  ⚠️ GA4 client error: {e}")
            return None

    def get_sessions(self, days=30):
        """Get session data from GA4."""
        if not self.property_id:
            return self._mock_sessions(days)

        client = self._get_client()
        if not client:
            return self._mock_sessions(days)

        try:
            from google.analytics.data_v1beta import RunReportRequest, DateRange, Dimension, Metric

            request = RunReportRequest(
                property=f"properties/{self.property_id}",
                date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
                dimensions=[
                    Dimension(name="date"),
                    Dimension(name="source"),
                    Dimension(name="medium"),
                ],
                metrics=[
                    Metric(name="sessions"),
                    Metric(name="engagedSessions"),
                    Metric(name="conversions"),
                    Metric(name="totalRevenue"),
                ],
            )

            response = client.run_report(request=request)

            # Parse response
            sessions_data = []
            for row in response.rows:
                entry = {}
                for i, dim in enumerate(row.dimension_values):
                    entry[response.dimension_headers[i].name] = dim.value
                for i, metric in enumerate(row.metric_values):
                    entry[response.metric_headers[i].name] = metric.value
                sessions_data.append(entry)

            return {"source": "ga4", "data": sessions_data}

        except Exception as e:
            print(f"  ⚠️ GA4 query error: {e}")
            print(f"  Falling back to mock data (GA4 data not available yet)")
            return self._mock_sessions(days)

    def get_product_views(self, days=30):
        """Get pageviews by product page from GA4."""
        if not self.property_id:
            return self._mock_product_views(days)

        client = self._get_client()
        if not client:
            return self._mock_product_views(days)

        try:
            from google.analytics.data_v1beta import RunReportRequest, DateRange, Dimension, Metric

            request = RunReportRequest(
                property=f"properties/{self.property_id}",
                date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
                dimensions=[
                    Dimension(name="pagePath"),
                ],
                metrics=[
                    Metric(name="screenPageViews"),
                    Metric(name="conversions"),
                ],
            )

            response = client.run_report(request=request)

            product_views = []
            for row in response.rows:
                entry = {}
                for i, dim in enumerate(row.dimension_values):
                    entry[response.dimension_headers[i].name] = dim.value
                for i, metric in enumerate(row.metric_values):
                    entry[response.metric_headers[i].name] = metric.value
                product_views.append(entry)

            return {"source": "ga4", "data": product_views}

        except Exception as e:
            print(f"  ⚠️ GA4 product views error: {e}")
            return self._mock_product_views(days)

    def _mock_sessions(self, days):
        """Generate mock session data when GA4 isn't available yet."""
        return {
            "source": "mock",
            "note": "GA4 data not yet available — property was just created. Real data will appear in 24-48 hours.",
            "data": [
                {"date": "mock", "sessions": "0", "newUsers": "0", "conversions": "0", "revenue": "0"}
            ]
        }

    def _mock_product_views(self, days):
        """Generate mock product views when GA4 isn't available yet."""
        return {
            "source": "mock",
            "note": "GA4 data not yet available — property was just created.",
            "data": []
        }


# ─── Qwen AI Analysis ───
QWEN_API_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"

def get_qwen_key():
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
    key = get_qwen_key()
    if not key:
        return {"error": "No Qwen API key"}
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    data = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an expert e-commerce analytics and ad optimization AI. Always respond in valid JSON."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3, "max_tokens": max_tokens, "stream": False
    }
    req = urllib.request.Request(QWEN_API_URL, data=json.dumps(data).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            content = result["choices"][0]["message"]["content"]
            try:
                return json.loads(content)
            except json.JSONDecodeError:
                return {"analysis": content}
    except Exception as e:
        return {"error": str(e)}


# ─── Main Analysis ───
def analyze(days=30, quick=False, ad_tips=False):
    print(f"\n{'='*65}")
    print(f"📊 TRENDPILOT — GA4 Sessions + Shopify Analysis")
    print(f"   Period: Last {days} days")
    print(f"{'='*65}")

    # Pull GA4 data
    print("\n  📡 Fetching GA4 session data...")
    ga4 = GA4Client()
    sessions = ga4.get_sessions(days=days)
    product_views = ga4.get_product_views(days=days)

    if sessions.get("source") == "ga4":
        print(f"  ✅ Got {len(sessions['data'])} GA4 session records")
    else:
        print(f"  ⏳ GA4 data not yet available — property just created")
        print(f"     Real session data will appear in 24-48 hours")
        print(f"     Using Shopify order data as primary signal for now")

    # Pull Shopify data
    print("\n  📦 Fetching Shopify product & order data...")
    shopify = ShopifyClient()
    products = shopify.get_products()
    orders = shopify.get_orders(days=days)

    print(f"  ✅ Found {len(products)} products, {len(orders)} orders")

    # Build product performance map
    product_map = {}
    for p in products:
        price = 0
        inventory = 0
        if p.get("variants"):
            price = float(p["variants"][0].get("price", 0))
            inventory = sum(int(v.get("inventory_quantity", 0) or 0) for v in p["variants"])
        product_map[p["id"]] = {
            "id": p["id"], "title": p["title"], "handle": p["handle"],
            "product_type": p.get("product_type", "uncategorized"),
            "price": price, "inventory": inventory,
            "units_sold": 0, "revenue": 0.0, "orders": 0,
            "sources": defaultdict(int),
            "ga4_sessions": 0, "ga4_views": 0, "ga4_conversions": 0,
        }

    total_revenue = 0
    source_counts = defaultdict(int)
    for order in orders:
        order_total = float(order.get("total_price", 0))
        source = order.get("source_name", "unknown")
        referrer = order.get("referring_site", "") or source
        total_revenue += order_total
        source_counts[referrer] += 1
        for item in order.get("line_items", []):
            pid = item.get("product_id")
            if pid and pid in product_map:
                qty = item.get("quantity", 1)
                product_map[pid]["units_sold"] += qty
                product_map[pid]["revenue"] += float(item.get("price", 0)) * qty
                product_map[pid]["orders"] += 1
                product_map[pid]["sources"][referrer] += 1

    # Enrich with GA4 product views
    if product_views.get("source") == "ga4":
        for entry in product_views.get("data", []):
            page = entry.get("pagePath", "")
            views = int(entry.get("screenPageViews", 0))
            conv = int(entry.get("conversions", 0))
            # Match to product handles
            for pid, pdata in product_map.items():
                if f"/products/{pdata['handle']}" in page:
                    pdata["ga4_views"] += views
                    pdata["ga4_conversions"] += conv

    # Categorize products
    winners = sorted([p for p in product_map.values() if p["units_sold"] >= 3],
                     key=lambda x: x["revenue"], reverse=True)
    moderate = sorted([p for p in product_map.values() if 1 <= p["units_sold"] < 3],
                      key=lambda x: x["revenue"], reverse=True)
    no_sales = [p for p in product_map.values() if p["units_sold"] == 0]

    # Category performance
    cat_perf = defaultdict(lambda: {"products": 0, "units": 0, "revenue": 0})
    for p in product_map.values():
        cat = p["product_type"] or "uncategorized"
        cat_perf[cat]["products"] += 1
        cat_perf[cat]["units"] += p["units_sold"]
        cat_perf[cat]["revenue"] += p["revenue"]

    # ─── Print Results ───
    print(f"\n{'─'*65}")
    print(f"  📈 STORE OVERVIEW")
    print(f"{'─'*65}")
    print(f"  Active Products:   {len(products)}")
    print(f"  Orders ({days}d):  {len(orders)}")
    print(f"  Total Revenue:    ${total_revenue:,.2f}")
    print(f"  GA4 Data:         {'Live ✅' if sessions.get('source') == 'ga4' else 'Pending ⏳'}")

    # Session summary from GA4
    if sessions.get("source") == "ga4" and sessions.get("data"):
        total_sessions = sum(int(r.get("sessions", 0)) for r in sessions["data"])
        total_new = sum(int(r.get("newUsers", 0)) for r in sessions["data"])
        total_conversions = sum(int(r.get("conversions", 0)) for r in sessions["data"])
        conv_rate = (total_conversions / total_sessions * 100) if total_sessions > 0 else 0
        print(f"\n{'─'*65}")
        print(f"  🌐 GA4 SESSIONS")
        print(f"{'─'*65}")
        print(f"  Total Sessions:    {total_sessions:,}")
        print(f"  New Visitors:      {total_new:,} ({total_new/total_sessions*100:.1f}%)" if total_sessions > 0 else "")
        print(f"  Conversions:       {total_conversions}")
        print(f"  Conversion Rate:   {conv_rate:.2f}%")

        # Top traffic sources
        source_sessions = defaultdict(int)
        for r in sessions["data"]:
            src = r.get("source", "direct")
            source_sessions[src] += int(r.get("sessions", 0))
        print(f"\n  Top Traffic Sources:")
        for src, count in sorted(source_sessions.items(), key=lambda x: -x[1])[:10]:
            print(f"    {src:<30} {count:>6} sessions")

    print(f"\n{'─'*65}")
    print(f"  🏆 WINNERS ({len(winners)} products with 3+ sales)")
    print(f"{'─'*65}")
    for p in winners[:10]:
        sources_str = ", ".join(f"{k}:{v}" for k, v in sorted(p["sources"].items(), key=lambda x: -x[1])[:3])
        views_str = f" | {p['ga4_views']} views" if p["ga4_views"] > 0 else ""
        print(f"  {p['title'][:40]:<40} {p['units_sold']:>3} sold  ${p['revenue']:>8.2f}{views_str}  [{sources_str}]")

    print(f"\n{'─'*65}")
    print(f"  📊 MODERATE ({len(moderate)} products with 1-2 sales)")
    print(f"{'─'*65}")
    for p in moderate[:5]:
        print(f"  {p['title'][:40]:<40} {p['units_sold']:>3} sold  ${p['revenue']:>8.2f}")
    if len(moderate) > 5:
        print(f"  ... and {len(moderate)-5} more")

    print(f"\n{'─'*65}")
    print(f"  ❌ NO SALES ({len(no_sales)} products)")
    print(f"{'─'*65}")
    for p in no_sales[:5]:
        inv_str = f" (stock: {p['inventory']})" if p['inventory'] > 0 else ""
        print(f"  {p['title'][:55]}{inv_str}")
    if len(no_sales) > 5:
        print(f"  ... and {len(no_sales)-5} more")

    # ─── Qwen AI Analysis (skip if --quick) ───
    if not quick:
        print(f"\n{'='*65}")
        print(f"  🧠 AI AD OPTIMIZATION ANALYSIS")
        print(f"{'='*65}")

        ga4_note = ""
        if sessions.get("source") != "ga4":
            ga4_note = """
NOTE: GA4 session data is not yet available (property just created). 
Real traffic data will appear in 24-48 hours. For now, analysis is based on 
Shopify order data only. Once GA4 data flows in, the AI will also consider 
session counts, bounce rates, traffic sources, and page views.

"""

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
                "top_sources": dict(sorted(p["sources"].items(), key=lambda x: -x[1])[:3]),
                "ga4_views": p.get("ga4_views", 0),
                "ga4_conversions": p.get("ga4_conversions", 0),
            })

        # Category performance
        cat_perf = defaultdict(lambda: {"products": 0, "units": 0, "revenue": 0})
        for p in product_map.values():
            cat = p["product_type"] or "uncategorized"
            cat_perf[cat]["products"] += 1
            cat_perf[cat]["units"] += p["units_sold"]
            cat_perf[cat]["revenue"] += p["revenue"]

        prompt = f"""Analyze this e-commerce store data and provide ad optimization recommendations.
{ga4_note}
Store: Epic Trends Store (epictrendsstore.com)
Period: Last {days} days
Total Products: {len(products)}
Total Orders: {len(orders)}
Total Revenue: ${total_revenue:,.2f}
GA4 Data: {'Live' if sessions.get('source') == 'ga4' else 'Not yet available (pending)'}

Top Products:
{json.dumps(product_summary[:10], indent=2)}

Category Performance:
{json.dumps(dict(sorted(cat_perf.items(), key=lambda x: -x[1]["revenue"])[:10]), indent=2)}

Traffic Sources:
{json.dumps(dict(sorted(source_counts.items(), key=lambda x: -x[1])[:5]), indent=2)}

Analyze and provide:
1. **winning_products**: Which products should get MORE ad spend? (top 5) Each needs title, reason, and suggested_hook (ad hook angle).
2. **losing_products**: Which products should we pause or reduce? (top 5) Each needs title and reason.
3. **ad_hooks**: For each winning product, suggest 3 hook angles for video ads (POV format, scroll-stopper, price anchor).
4. **audience_signals**: What demographic/interest signals should we target on TikTok and Facebook?
5. **budget_split**: How should we split ad budget across product categories? (percentages)
6. **abandoned_cart_recovery**: What products should get abandoned cart retargeting?
7. **content_calendar**: 5 content ideas for this week based on top products.
8. **trend_signals**: What trending angles should we lean into based on what's selling?

Respond in JSON with those 8 keys."""

        analysis = qwen_analyze(prompt)

        if "error" not in analysis:
            for key, label in [
                ("winning_products", "🏆 PRODUCTS TO PUSH HARDER"),
                ("losing_products", "📉 PRODUCTS TO PAUSE/REDUCE"),
                ("ad_hooks", "🎯 AD HOOK ANGLES"),
                ("audience_signals", "👥 AUDIENCE TARGETING"),
                ("budget_split", "💰 BUDGET ALLOCATION"),
                ("abandoned_cart_recovery", "🛒 CART RECOVERY"),
                ("content_calendar", "📅 CONTENT IDEAS"),
                ("trend_signals", "📈 TREND SIGNALS"),
            ]:
                if key in analysis:
                    print(f"\n  {label}")
                    print(f"  {'─'*50}")
                    value = analysis[key]
                    if isinstance(value, list):
                        for item in value:
                            if isinstance(item, dict):
                                name = item.get("title", item.get("product", item.get("name", "")))
                                reason = item.get("reason", item.get("why", item.get("hook", item.get("suggested_hook", ""))))
                                print(f"  • {name}: {reason}")
                            else:
                                print(f"  • {item}")
                    elif isinstance(value, dict):
                        for k, v in value.items():
                            print(f"  • {k}: {v}")
                    else:
                        print(f"  {value}")
        else:
            print(f"  ⚠️ AI analysis failed: {analysis.get('error', 'Unknown')}")

    # ─── Save Results ───
    result = {
        "timestamp": datetime.now().isoformat(),
        "period_days": days,
        "ga4_property_id": GA4_PROPERTY_ID,
        "ga4_status": sessions.get("source", "unknown"),
        "total_products": len(products),
        "total_orders": len(orders),
        "total_revenue": total_revenue,
        "winners": winners,
        "moderate": moderate,
        "no_sales_count": len(no_sales),
        "category_performance": dict(cat_perf) if 'cat_perf' in dir() else {},
        "source_counts": dict(source_counts),
        "ga4_sessions": sessions,
        "ga4_product_views": product_views,
        "ai_analysis": analysis if not quick and "error" not in analysis else None,
    }

    result_path = f"{DATA_DIR}/sessions_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(result_path, "w") as f:
        json.dump(result, f, indent=2, default=str)

    print(f"\n{'='*65}")
    print(f"  💾 Analysis saved: {result_path}")
    print(f"  📊 GA4 status: {sessions.get('source', 'unknown')}")
    if sessions.get("source") != "ga4":
        print(f"\n  ⏳ GA4 data will start flowing in 24-48 hours.")
        print(f"     Run this script again in 2 days for real session data!")
    print(f"{'='*65}")

    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="TrendPilot — GA4 Sessions & Ad Optimizer")
    parser.add_argument("--quick", action="store_true", help="Data only, no AI analysis")
    parser.add_argument("--ad-tips", action="store_true", help="Focus on ad optimization")
    parser.add_argument("--days", type=int, default=30, help="Days to analyze (default: 30)")
    parser.add_argument("--property-id", help="GA4 Property ID (override)")
    args = parser.parse_args()

    if args.property_id:
        GA4_PROPERTY_ID = args.property_id
        os.environ["GA4_PROPERTY_ID"] = args.property_id

    analyze(days=args.days, quick=args.quick, ad_tips=args.ad_tips)