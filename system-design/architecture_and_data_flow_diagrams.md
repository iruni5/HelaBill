# HelaBill — Architecture & Data-Flow Diagrams

This file contains Mermaid diagrams illustrating HelaBill's hybrid system architecture, assistant guard pipeline, and privacy boundaries.

---

## 1. Hybrid System Architecture

```mermaid
flowchart TB
    User([Domestic Consumer\nEN / සිංහල / தமிழ்])

    subgraph Frontend["Presentation Layer (React + Vite)"]
        UI_Calc[Bill Upload & Quick Calculator]
        UI_Know[Knowledge Centre]
        UI_Chat[Ask HelaBill Assistant]
    end

    subgraph Backend["Application & Guard Layer (FastAPI)"]
        Orchestrator[Assistant Orchestrator\nPrompt & Language Rules]
        Guards[Output Guards\nNumeric Guard + Citation Guard]
        Engine[Deterministic Tariff Engine\nDecimal Arithmetic + Versioned Rules]
        Retriever[Hybrid Retriever\nVector + Keyword Search]
    end

    subgraph Storage["Data & Model Layer"]
        DB[(PostgreSQL + pgvector\nHashed Accounts, Bills, Tariffs, Chunks)]
        Gemini[[Google Gemini API\nLLM Narration & Embeddings]]
    end

    User --> UI_Calc & UI_Know & UI_Chat
    UI_Calc --> Engine
    UI_Know --> Retriever
    UI_Chat --> Orchestrator

    Orchestrator -->|Read-only tool call| Engine
    Orchestrator -->|Top-k query| Retriever
    Engine <--> DB
    Retriever <--> DB

    Orchestrator -->|Sanitised context + chunks\nNo PII| Gemini
    Gemini -->|Draft explanation| Guards
    Engine -.->|Ground-truth figures| Guards
    Guards -->|Verified response + citations| UI_Chat
```

---

## 2. Assistant Request & Guardrail Sequence

```mermaid
sequenceDiagram
    actor U as Consumer
    participant FE as React Frontend
    participant API as FastAPI Backend
    participant TE as Tariff Engine
    participant RAG as Hybrid Retriever (pgvector)
    participant LLM as Google Gemini
    participant GRD as Numeric & Citation Guards

    U->>FE: Ask "What is the fixed charge?" (with active bill)
    FE->>API: POST /assistant/chat (question, bill_id, lang)
    API->>TE: Fetch deterministic breakdown (bill_id)
    TE-->>API: {fixed_charge: 1000.00, tariff: "LK-DOMESTIC-2026-05-11", flags: ["TARIFF_UNVERIFIED"]}
    API->>RAG: Retrieve top-k passages for query
    RAG-->>API: [c1: How HelaBill calculates a bill, c2: Reading your electricity bill]
    Note over API,LLM: PII stripped (no name, address, or account number sent)
    API->>LLM: System Prompt + Sanitised Bill Figures + Passages [c1, c2] + Question
    LLM-->>API: Draft answer with inline tags [c1], [c2]
    API->>GRD: Validate numbers against TE output & verify citations
    GRD-->>API: Verified response + Estimate warning
    API-->>FE: Structured answer + source pills
    FE-->>U: Display explanation, citations, and estimate disclaimer
```

---

## 3. Privacy & Data Minimisation Boundary

```mermaid
flowchart LR
    subgraph UserInput["User Bill Input"]
        PII[Name, Address,\nFull Account Number]
        Usage[Billing Period, Days,\nkWh Units, Printed Total]
    end

    subgraph InternalStore["HelaBill Private Storage"]
        Hash[Keyed Hash + Last 4 Digits]
        BillRec[Confirmed Bill Record]
        RawFile[Uploaded Image/PDF\nAuto-deleted after 90 days]
    end

    subgraph ExternalBoundary["External LLM Boundary (Gemini API)"]
        Payload[Sanitised Prompt Context:\nPeriod, kWh, Calculated Lines, Question]
    end

    PII -->|Discarded / Hashed| Hash
    PII -.->|Blocked| ExternalBoundary
    Usage --> BillRec
    Usage --> RawFile
    BillRec --> Payload
```