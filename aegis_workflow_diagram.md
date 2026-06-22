# Aegis-Router Clear Workflow Diagram

```mermaid
graph LR
    classDef client fill:#f9f9f9,stroke:#333,stroke-width:2px;
    classDef gateway fill:#e1f5fe,stroke:#0288d1,stroke-width:2px;
    classDef cache fill:#fff3e0,stroke:#f57c00,stroke-width:2px;
    classDef router fill:#f3e5f5,stroke:#8e24aa,stroke-width:2px;
    classDef execute fill:#e8f5e9,stroke:#388e3c,stroke-width:2px;
    classDef storage fill:#ffebee,stroke:#d32f2f,stroke-width:2px;

    %% Client & Gateway
    A["👤 Client User<br/>Sends POST /api/query"]:::client --> B["⚡ FastAPI Gateway<br/>Validates & Manages Request"]:::gateway
    
    %% Semantic Caching Layer
    B --> C["🧠 Semantic Cache<br/>Generates Vector Embedding"]:::cache
    C --> D{"🔍 Check Redis<br/>Similarity > 85%?"}:::cache

    %% Cache Hit Path
    D -- "✅ Yes (Hit)" --> E["⚡ Fast Retrieval<br/>Gets Cached Response"]:::cache
    E --> F["✅ Return Response<br/>Answers User Instantly"]:::client
    
    %% Cache Miss Path
    D -- "❌ No (Miss)" --> G["🚦 Semantic Router<br/>Analyzes Intent Complexity"]:::router
    G --> H{"🤔 Intent Type?"}:::router

    %% Execution Lanes
    H -- "Simple Intent" --> I["🦙 Local Lane (Ollama)<br/>Cost-free local processing"]:::execute
    H -- "Complex Intent" --> J["☁️ Cloud Lane (OpenAI)<br/>High reasoning via API"]:::execute

    I --> K["📝 Generate Response"]:::execute
    J --> K

    %% Storage & Final Return
    K --> L[("🗄️ Save to Redis<br/>Stores Prompt + Response")]:::storage
    L --> F
```
