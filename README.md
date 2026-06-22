<<<<<<< HEAD
# Aegis-Router: Enterprise AI Gateway & Semantic Cache

Aegis-Router is an advanced AI gateway and semantic caching layer built with FastAPI. It intercepts incoming AI prompts, checks for semantically similar previously cached responses, intelligently routes queries to either a local AI model (Ollama) or a cloud AI model (OpenAI), and returns the generated response. It also features a beautiful real-time dashboard to monitor metrics, cache hit rates, and system health.

## 🌟 The 5-Step Pipeline

Every request sent to Aegis-Router goes through a strict 5-step pipeline:

1. **Receive:** The user's prompt is received via the REST API (`POST /api/query`).
2. **Cache Check:** The system converts the prompt into a semantic vector embedding using `sentence-transformers` and checks Redis for highly similar past queries. If a match is found (>90% similarity), the cached response is returned immediately.
3. **Brain Routing:** If there's a cache miss, the Semantic Router evaluates the complexity of the query.
   - **Simple Intents** (e.g., greetings, basic facts) are routed to the **Local Lane**.
   - **Complex Intents** (e.g., coding, deep analysis) are routed to the **Cloud Lane**.
4. **Execution:** 
   - **Local Lane:** Sends the prompt to your locally running Ollama instance (default: `gemma2:2b`).
   - **Cloud Lane:** Sends the prompt to the OpenAI API (default: `gpt-4o-mini`).
5. **Remembering:** The final response, along with the query's vector embedding, is saved back to the Redis cache for future use.

## 📂 Project Structure

```text
aegis-router/
├── app/
│   ├── main.py              # The core FastAPI application and pipeline orchestration
│   ├── cache.py             # Redis semantic caching logic (vector similarity)
│   ├── router.py            # Sentence-transformer based intent classification
│   ├── config.py            # Environment configurations (Pydantic settings)
│   ├── models.py            # Pydantic data models for requests and responses
│   └── lanes/               
│       ├── local_lane.py    # Integration with Ollama API
│       └── cloud_lane.py    # Integration with OpenAI API
├── static/
│   ├── index.html           # The Dashboard UI layout
│   ├── style.css            # Dashboard styling
│   └── app.js               # Frontend logic and API integration
├── requirements.txt         # Python dependencies
├── .env.example             # Example environment variables
├── Dockerfile               # Docker configuration for the Python app
└── docker-compose.yml       # Orchestration for the App and Redis
```

## ⚙️ Configuration & `.env`

Create a `.env` file in the root directory based on `.env.example`:

```env
OPENAI_API_KEY=sk-your-real-key-here
REDIS_HOST=redis
REDIS_PORT=6379
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_MODEL=gemma2:2b
CLOUD_MODEL=gpt-4o-mini
CACHE_TTL=3600
SIMILARITY_THRESHOLD=0.85
```

## 🚀 How to Run (Using Docker)

To run the application alongside Redis in Docker, open your terminal (PowerShell) and use the newer Docker command (with a space instead of a hyphen):

```bash
docker compose up -d --build
```

*(Note: Newer versions of Docker Desktop have integrated `docker compose` as a subcommand rather than the older standalone `docker-compose` tool).*

### Prerequisites for the Local Lane
Because we configured Docker to look at your host machine for Ollama, you must ensure:
1. **Ollama** is running on your Windows machine.
2. You have pulled the required model. Open a terminal and run: `ollama run gemma2:2b`

## 📊 Accessing the Application

Once the Docker containers are running, access the dashboard at:
**http://localhost:8000**

From here, you can monitor system health, test queries, and watch the semantic cache in action!

## 🛑 Stopping the Application

To shut down the Docker containers, run:

```bash
docker compose down
```
=======
# Aegis-Router-Enterprise-AI-Gateway-Semantic-Cache
Enterprise AI Gateway that intelligently routes queries between local and cloud LLMs using semantic routing and caching. Built with FastAPI, Redis, OpenAI, Ollama, Docker, and Sentence Transformers to optimize latency, cost, and response quality.
>>>>>>> ef8e73f0b7fef9bf0c93db7fb97906d8de35587d
