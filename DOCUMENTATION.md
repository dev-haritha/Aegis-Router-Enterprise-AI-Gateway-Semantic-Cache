# Aegis-Router Detailed Documentation

This document provides a comprehensive overview of the Aegis-Router project, detailing the architecture, the end-to-end pipeline, the step-by-step data flow, and an in-depth breakdown of the tools and technologies used.

---

## 1. System Architecture Flowchart

The following flowchart illustrates the lifecycle of a single request passing through the Aegis-Router system.

```mermaid
graph TD
    A[Client User] -->|POST /api/query\nPrompt Request| B(FastAPI Gateway)
    
    subgraph Semantic Caching Layer
        B --> C{Semantic Cache Check}
        C -->|1. Generate Vector Embedding\n2. Query Redis| D{Match Found > Threshold?}
    end

    D -- Yes (Cache Hit) --> E[Retrieve Cached Response]
    E --> F[Return Response to Client]
    
    D -- No (Cache Miss) --> G(Semantic Router)

    subgraph Intelligence Routing
        G -->|Evaluate Intent Complexity| H{Intent Type?}
    end

    H -- Simple Intent\ne.g., Greetings, Basic Facts --> I[Local Lane]
    H -- Complex Intent\ne.g., Coding, Deep Analysis --> J[Cloud Lane]

    subgraph Execution Engines
        I --> K[Ollama Local Model\nDefault: gemma2:2b]
        J --> L[OpenAI API\nDefault: gpt-4o-mini]
    end

    K --> M[Generate Local Response]
    L --> N[Generate Cloud Response]

    M --> O(Cache Response)
    N --> O(Cache Response)

    subgraph Remembering
        O -->|Store Prompt Embedding + Response\nin Redis| P[(Redis Cache)]
    end

    O --> F
```

### Flowchart Explanation
1. **Client Request**: The flow begins when a client sends a JSON payload containing their text prompt to the main `/api/query` endpoint exposed by FastAPI.
2. **Semantic Cache Check**: Instead of checking for exact string matches, the system converts the user's prompt into a mathematical vector (embedding). It checks the Redis cache to see if any past queries have a highly similar vector (e.g., "Hi" vs "Hello" would map closely).
3. **Cache Hit/Miss**: If a semantic match is found (above a predefined similarity threshold), the cached response is immediately returned, skipping expensive LLM processing. If not, it's a cache miss, and the prompt moves to the router.
4. **Semantic Router**: The router evaluates the nature of the prompt. It acts as an orchestrator that decides which AI engine is best suited for the task.
5. **Lanes (Execution)**: 
   - Simple, straightforward tasks are sent down the **Local Lane** to query a lightweight model running on the host machine via Ollama.
   - Complex, reasoning-heavy tasks are sent down the **Cloud Lane** to query a powerful frontier model via OpenAI.
6. **Remembering**: Once the selected LLM returns a generated response, the system stores the original prompt's embedding and the generated answer in Redis. This ensures future similar questions result in a cache hit.
7. **Response**: The final answer is returned to the user.

### 1.2 Sequence Diagram (Timeline View)

For a clearer understanding of how the system interacts over time, here is the exact sequence of events from when a user hits "Send" to when they receive their answer:

```mermaid
sequenceDiagram
    actor Client
    participant API as FastAPI App
    participant Cache as Redis Semantic Cache
    participant Router as Intent Router
    participant Ollama as Local AI (Ollama)
    participant Cloud as Cloud AI (OpenAI)

    Client->>API: POST /api/query (Prompt)
    
    rect rgb(30, 41, 59)
    note right of API: Step 1: Semantic Caching
    API->>Cache: Query: Check vector similarity > 85%
    alt Cache Hit
        Cache-->>API: Return cached response
        API-->>Client: ⚡ Immediate Response (Cache Hit)
    else Cache Miss
        Cache-->>API: No match found
        
        rect rgb(15, 23, 42)
        note right of API: Step 2: Intent Classification
        API->>Router: Analyze prompt complexity
        Router-->>API: Intent = Simple OR Complex
        end

        rect rgb(23, 37, 84)
        note right of API: Step 3: Execution
        alt If Intent is Simple
            API->>Ollama: Send prompt to Local Lane
            Ollama-->>API: Generated Local Response
        else If Intent is Complex
            API->>Cloud: Send prompt to Cloud Lane
            Cloud-->>API: Generated Cloud Response
        end
        end

        rect rgb(20, 83, 45)
        note right of API: Step 4: Remembering
        API->>Cache: Save new Prompt Vector + Response
        end

        API-->>Client: 🤖 Return Final Response
    end
    end
```

---

## 2. Tools and Technologies Used

Here is a breakdown of the core tools utilized to build this project and the specific reasons they were chosen.

### ⚡ FastAPI & Uvicorn
- **What it is**: A modern, high-performance web framework for building APIs with Python, along with its ASGI server, Uvicorn.
- **Why it's used**: 
  - **Speed**: It is one of the fastest Python frameworks available.
  - **Async Support**: Native asynchronous capabilities make it perfect for handling I/O bound operations like making external API calls to OpenAI or waiting on Ollama.
  - **Type Safety**: It leverages Pydantic for automatic data validation.

### 🧠 Sentence-Transformers (HuggingFace)
- **What it is**: A Python framework for state-of-the-art sentence, text, and image embeddings.
- **Why it's used**: 
  - It allows us to convert raw text prompts into high-dimensional vectors. 
  - This is the crucial mechanism that enables the **Semantic Cache**. By calculating the cosine similarity between the incoming prompt's vector and cached vectors, we can detect if a question has been asked before, even if phrased slightly differently.

### 🗄️ Redis
- **What it is**: An open-source, in-memory data structure store, used as a database, cache, and message broker.
- **Why it's used**: 
  - **Ultra-fast Retrieval**: In-memory speeds ensure that cache lookups take milliseconds.
  - **Persistent Memory**: Acts as the "memory" of the gateway, storing previous questions and answers to drastically reduce API costs and latency.

### 🦙 Ollama
- **What it is**: A tool that allows you to run large language models locally.
- **Why it's used**: 
  - **Cost Efficiency & Privacy**: For simple tasks (like basic chitchat or simple factual lookups), we don't need a massive, expensive frontier model. Ollama handles these requests locally, ensuring zero API costs and complete data privacy for those interactions.

### ☁️ OpenAI API
- **What it is**: Cloud-based endpoint accessing OpenAI's advanced reasoning models.
- **Why it's used**: 
  - **High Intelligence**: For complex intents (writing code, deep analysis, complex logical reasoning), local lightweight models might struggle. The Cloud Lane seamlessly routes these tough problems to a highly capable model to ensure the user gets a high-quality answer.

### 🐳 Docker & Docker Compose
- **What it is**: Containerization platforms.
- **Why it's used**: 
  - **Environment Consistency**: It packages the FastAPI application, its dependencies, and the Redis server into isolated containers.
  - **Ease of Deployment**: A single `docker compose up` command spins up the entire infrastructure flawlessly, regardless of whether the developer is on Windows, Mac, or Linux.

### 🛠️ Pydantic
- **What it is**: Data validation library for Python.
- **Why it's used**: 
  - Ensures that all incoming requests (API payloads) and configuration variables (from the `.env` file) are strictly typed and validated before the application runs.

---

## 3. Step-by-Step Execution Guide

This section breaks down exactly what happens under the hood step-by-step when the system is running.

### Step 1: System Initialization
When `docker compose up` is executed:
1. The application reads environment variables (API keys, thresholds, URLs) using Pydantic's `BaseSettings` defined in `config.py`.
2. A connection pool to the Redis server is established.
3. The sentence-transformer model (e.g., `all-MiniLM-L6-v2`) is loaded into memory to prepare for embedding generation.
4. FastAPI mounts the static files (the dashboard) and starts listening for incoming HTTP requests.

### Step 2: Receiving the Prompt
A user types a prompt into the dashboard frontend and clicks "Send".
- The frontend javascript (`app.js`) sends an asynchronous `POST` request to `/api/query` containing the prompt.
- The `models.py` schema validates the request.

### Step 3: Semantic Caching
Before generating a new response, `cache.py` intervenes:
- **Vectorization**: The text prompt is fed into the sentence-transformer model to generate a floating-point vector.
- **Similarity Search**: The system compares this vector against all previously saved vectors in Redis.
- **Decision**: If a match's similarity score is greater than the configured threshold (e.g., 0.85), the caching layer intercepts the request, retrieves the paired response, and skips the rest of the pipeline entirely.

### Step 4: Intent Classification & Routing
If no cache match is found, `router.py` takes over.
- The router acts as a "traffic cop." It analyzes the prompt to determine its intent category.
- If the intent maps to simple commands (e.g., "Hello", "What is the capital of France?"), it is tagged for the **Local Lane**.
- If the intent requires complex reasoning (e.g., "Write a Python script for a neural network"), it is tagged for the **Cloud Lane**.

### Step 5: Execution
The request is routed to the corresponding lane module:
- **`lanes/local_lane.py`**: Makes an HTTP request to the local Ollama instance (running on the host machine). It waits for the model to stream or generate the response.
- **`lanes/cloud_lane.py`**: Utilizes the OpenAI Python client to send the prompt to OpenAI's servers.

### Step 6: Caching the Result & Response
Once the chosen lane returns a generated text response:
- The system takes the vector embedding (generated in Step 3) and pairs it with the newly generated text response.
- This pair is stored in Redis with an expiration time (TTL).
- Finally, FastAPI packages the response, lane information, and cache status into a JSON payload and sends it back to the client dashboard, where it is displayed to the user.
