# Editable diagram sources

The main README uses static vector diagrams for renderer-independent display. These Mermaid blocks are retained as editable sources.

## System architecture

```mermaid
flowchart TD
    A[CLI or authenticated API] --> B[Budget and policy validation]
    B --> C[Candidate search]
    G[Optional Gemini] --> C
    X[External typed candidate JSON] --> C
    C --> D[Concurrent training evaluation]
    D --> E[Separate validation]
    E --> F{Search improvement?}
    F -->|Accept or adapt step| C
    F -->|Generation budget reached| H[Final untouched holdout]
    H --> I{Policy and score gate}
    I -->|Pass| J[Recommendation]
    I -->|Fail| K[Retain baseline]
    J --> L[Evidence store]
    K --> L
    L --> M[Operator review]
    L -.-> N[Explicit BigQuery export]
```

## Evolution sequence

```mermaid
sequenceDiagram
    participant O as Operator
    participant E as Evolution engine
    participant V as Evaluator
    participant S as Evidence store
    O->>E: Start bounded experiment
    loop Generation budget
        E->>V: Score typed candidates on training
        V-->>E: Metrics
        E->>V: Compare candidate on validation
        V-->>E: Accept or reject evidence
    end
    E->>V: Baseline and candidate on final holdout
    V-->>E: Independent gate result
    E->>S: Persist content-addressed report
    E-->>O: Recommendation or baseline
```
