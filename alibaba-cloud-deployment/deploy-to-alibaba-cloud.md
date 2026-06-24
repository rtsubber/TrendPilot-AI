# Deploying TrendPilot AI on Alibaba Cloud

This guide explains how to deploy TrendPilot AI on Alibaba Cloud Function Compute 3.0 with Qwen Cloud API integration via DashScope.

---

## Architecture on Alibaba Cloud

```
┌─────────────────────────────────────────────────────────┐
│                    Alibaba Cloud                         │
│                                                          │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────┐ │
│  │  Function     │───▶│  DashScope   │───▶│  Qwen     │ │
│  │  Compute 3.0  │    │  API Gateway  │    │  Models   │ │
│  │  (index.py)   │    │              │    │           │ │
│  └──────┬───────┘    └──────────────┘    │  • VL     │ │
│         │                                │  • Plus   │ │
│         │                                │  • Turbo  │ │
│  ┌──────▼───────┐                        └───────────┘ │
│  │  OSS          │                                      │
│  │  (prediction   │    ┌──────────────┐                 │
│  │   tracking)   │    │  Timer       │                 │
│  └──────────────┘    │  Trigger      │                 │
│                      │  (cron 3x/day)│                 │
│  ┌──────────────┐    └──────┬───────┘                 │
│  │  Table Store  │           │                          │
│  │  (feedback    │◀──────────┘                          │
│  │   results)    │                                      │
│  └──────────────┘                                        │
│                                                          │
│  ┌──────────────┐    ┌──────────────┐                  │
│  │  API Gateway  │    │  Webhook     │                  │
│  │  (external    │    │  (Shopify    │                  │
│  │   access)     │    │   orders)    │                  │
│  └──────────────┘    └──────────────┘                  │
└─────────────────────────────────────────────────────────┘
```

## Prerequisites

1. **Alibaba Cloud Account** — [Sign up](https://www.alibabacloud.com/)
2. **DashScope API Key** — Get from [DashScope Console](https://dashscope.console.aliyun.com/)
3. **Function Compute** — Enable in [FC Console](https://fcnext.console.aliyun.com/)
4. **OSS Bucket** — For storing prediction tracking data
5. **Serverless Devs (s)** — CLI tool for deployment

```bash
# Install Serverless Devs
npm install -g @serverless-devs/s

# Configure Alibaba Cloud credentials
s config add
```

## Step 1: Create DashScope API Key

1. Go to [DashScope Console](https://dashscope.console.aliyun.com/)
2. Navigate to API-KEY Management
3. Click "Create API Key"
4. Copy the key (starts with `sk-`)
5. Enable the following models:
   - `qwen-vl-max` (Qwen2.5-VL for visual intelligence)
   - `qwen-plus` (Qwen-Plus for trend scoring)
   - `qwen-turbo` (Qwen-Turbo for fast routing)

## Step 2: Set Up Function Compute

```bash
# Initialize the project
s init trendpilot-ai

# Or clone from our repo
git clone https://github.com/ronsublett/TrendPilot-AI.git
cd TrendPilot-AI/alibaba-cloud-deployment
```

### s.yaml Configuration

Create `s.yaml` in the project root:

```yaml
edition: 3.0.0
name: trendpilot-ai
access: default

vars:
  region: cn-hangzhou

resources:
  trendpilot-func:
    component: fc3
    props:
      region: ${vars.region}
      functionName: trendpilot-ai
      runtime: python3.10
      handler: index.handler
      codeUri: ./
      memorySize: 512
      timeout: 300
      environmentVariables:
        DASHSCOPE_API_KEY: ${env.DASHSCOPE_API_KEY}
        SHOPIFY_STORE: ${env.SHOPIFY_STORE}
        SHOPIFY_TOKEN: ${env.SHOPIFY_TOKEN}
      triggers:
        - triggerName: timer
          triggerType: timer
          triggerConfig:
            cronExpression: "0 6,14,22 * * *"  # 3x/day at 6am, 2pm, 10pm CST
            enable: true
        - triggerName: http
          triggerType: http
          triggerConfig:
            authType: anonymous
            methods:
              - GET
              - POST
```

## Step 3: Configure Environment Variables

Create a `.env` file (or set via Function Compute console):

```env
DASHSCOPE_API_KEY=<your-dashscope-api-key>
SHOPIFY_STORE=your-store.myshopify.com
SHOPIFY_TOKEN=<your-shopify-access-token>
GA4_PROPERTY_ID=your_property_id
```

## Step 4: Deploy

```bash
# Deploy to Alibaba Cloud
s deploy

# Check function status
s invoke -e '{"action": "health_check"}'
```

## Step 5: Run a Trend Analysis

```bash
# Trigger a manual analysis
s invoke -e '{"action": "analyze_trends"}'

# Or via HTTP
curl -X POST https://your-function-url.cn-hangzhou.fc.aliyuncs.com/ \
  -H "Content-Type: application/json" \
  -d '{"action": "analyze_trends", "category": "beauty"}'
```

## Step 6: Set Up Shopify Webhook (Sales Loop)

```bash
# Register webhook for order events
curl -X POST "https://your-function-url.cn-hangzhou.fc.aliyuncs.com/" \
  -H "Content-Type: application/json" \
  -d '{"action": "register_shopify_webhook"}'
```

Or configure in Shopify Admin → Settings → Notifications → Webhooks:
- URL: `https://your-function-url.cn-hangzhou.fc.aliyuncs.com/`
- Topics: `orders/create`, `orders/updated`

## Cost Estimation

| Resource | Usage | Monthly Cost (Est.) |
|----------|------|---------------------|
| Function Compute | ~900 invocations/month (3/day × 300s) | ~$0.50 |
| DashScope API | Qwen-VL × Qwen-Plus calls | ~$15-30 |
| OSS Storage | Prediction tracking JSON | ~$0.10 |
| **Total** | | **~$16-31/month** |

## Monitoring

```bash
# View function logs
s logs

# View DashScope usage
# Dashboard → DashScope Console → Usage Statistics
```

## Production Considerations

- **Cold starts:** Function Compute 3.0 has ~200ms cold start for Python. Use provisioned concurrency for production.
- **Timeout:** Set FC timeout to 300s (5 min) for full pipeline runs.
- **Memory:** 512MB recommended for Qwen VL image processing.
- **Rate limits:** DashScope has per-model rate limits. The pipeline respects 3-second cooldowns between calls.
- **Error handling:** All API calls include retries with exponential backoff.

## Alternative: Container Deployment

For heavier workloads or long-running processes, deploy as a container:

```bash
# Build and push to Alibaba Cloud Container Registry
docker build -t trendpilot-ai .
docker tag trendpilot-ai registry.cn-hangzhou.aliyuncs.com/your-namespace/trendpilot-ai
docker push registry.cn-hangzhou.aliyuncs.com/your-namespace/trendpilot-ai

# Deploy as container on Function Compute
s deploy --use-remote
```

---

## Qwen Models Used

| Model | Purpose | DashScope Endpoint |
|-------|---------|-------------------|
| qwen-vl-max (Qwen2.5-VL) | Visual product intelligence, video frame analysis | `/compatible-mode/v1/chat/completions` |
| qwen-plus | Trend scoring, crossover probability, cultural NLP | `/compatible-mode/v1/chat/completions` |
| qwen-turbo | Fast routing, format validation | `/compatible-mode/v1/chat/completions` |

All models accessed via DashScope API using OpenAI-compatible format, enabling easy switching between on-premise and cloud deployments.