# Mermaid Diagram Patterns

Templates for the 6 diagram files produced by the doc-diagrams agent. Each template is a working Mermaid code block with guidance on when to use it, what data feeds it, how to adapt it, and sizing limits.

---

## Behavioral Diagrams

These diagrams live under `diagrams/behavioral/` and describe how the system behaves at runtime -- request flows, data pipelines, and state transitions.

### Sequence Diagrams

**File**: `diagrams/behavioral/sequence-and-activity.md`

**When to use**: Model request/response flows, multi-step workflows, and interactions between components that happen in a defined order. Best for showing the "happy path" through a feature plus key error branches.

**Data sources**: GitNexus processes (`mcp__gitnexus__query`), `CONTEXT.signatures.md` for function signatures, `behavior/workflows.md` for narrative context.

```mermaid
sequenceDiagram
    participant User
    participant Handler
    participant Service
    participant Database

    User->>Handler: request
    activate Handler
    Handler->>Service: validate and process
    activate Service
    Service->>Database: query
    activate Database
    Database-->>Service: result set
    deactivate Database
    alt success
        Service-->>Handler: processed result
    else validation error
        Service-->>Handler: error response
    end
    deactivate Service
    Handler-->>User: formatted response
    deactivate Handler
```

**How to adapt**:
- Replace participant names with actual component/module names from the codebase (e.g., `CLI`, `ScannerRunner`, `SARIFMerger`)
- Add `activate`/`deactivate` blocks to show which component is doing work at each step
- Use `alt`/`else` blocks for branching logic (error handling, feature flags)
- Use `opt` blocks for optional steps
- Use `loop` blocks for retry/polling patterns
- Add `Note right of X: explanation` for non-obvious steps

**Sizing guidance**: Maximum 6 participants, 15 messages per diagram. For flows with more participants, split into multiple sequence diagrams and link them narratively. If a single flow exceeds 15 messages, break it at natural boundaries (e.g., "request processing" and "response assembly").

---

### Activity / Data Flow Diagrams

**File**: `diagrams/behavioral/data-flow.md`

**When to use**: Model data transformation pipelines, decision trees, and branching control flow where the focus is on what happens to data rather than who sends what to whom. Best for CLI pipelines, ETL flows, and multi-stage processing.

**Data sources**: GitNexus processes for execution flows, `heuristic_summary.json` for pipeline metadata, `behavior/decision-logic.md` for branching rules.

```mermaid
graph TD
    A[Raw Input] --> B{Validate Input}
    B -->|Valid| C[Parse & Normalize]
    B -->|Invalid| D[Return Error]
    C --> E{Detect Type}
    E -->|Type A| F[Process A]
    E -->|Type B| G[Process B]
    E -->|Unknown| H[Default Process]
    F --> I[Merge Results]
    G --> I
    H --> I
    I --> J[Format Output]
    J --> K[Write to Disk]

    style D fill:#f66,color:#fff
    style K fill:#6a6,color:#fff
```

**How to adapt**:
- Replace node labels with actual pipeline stages from the codebase
- Use `{...}` for decision/branching nodes (rhombus shape)
- Use `[...]` for process nodes (rectangle)
- Use `[(...)` for database/storage nodes (cylinder)
- Use `((...))` for start/end nodes (circle)
- Apply `style` directives to highlight error paths (red) and success paths (green)
- Use `subgraph` blocks to group stages that belong to the same module

**Sizing guidance**: Maximum 15 nodes per diagram. For complex pipelines with 20+ stages, use subgraphs to group related nodes, or split into separate diagrams for each major phase. Keep decision branches to 3-4 options maximum per node.

---

### State Diagrams (supplementary)

Use state diagrams when a document describes lifecycle management (e.g., task states, connection states, session management).

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Running : start()
    Running --> Success : complete()
    Running --> Failed : error()
    Failed --> Running : retry()
    Success --> [*]
    Failed --> [*] : abandon()
```

**When to use**: Only when the codebase has explicit state machines or lifecycle patterns. Do not force state diagrams onto request/response flows -- use sequence diagrams instead.

**Data sources**: `Grep` for enum definitions or state constants, `CONTEXT.signatures.md` for classes with state fields.

**Sizing guidance**: Maximum 8 states per diagram. If more states exist, group related states into composite states using `state "Group" as G { ... }`.

---

## Architecture Diagrams

These diagrams live under `diagrams/architecture/` and describe the system's static structure, boundaries, and external integrations.

### System Context Diagram (C4-style)

**File**: `diagrams/architecture/context-and-security.md`

**When to use**: Show the system as a whole and its relationships with external actors (users, APIs, databases, third-party services). This is always the first diagram in the architecture section -- it establishes the boundary between "our code" and "everything else."

**Data sources**: `heuristic_summary.json` for detected frameworks and infrastructure, `deps.json` for external dependencies, `specialized/infrastructure.md` for deployment context.

```mermaid
graph TD
    subgraph System Boundary
        A[Component A<br/><i>Python module</i>]
        B[Component B<br/><i>TypeScript service</i>]
        C[Component C<br/><i>Shared library</i>]
        A --> C
        B --> C
    end

    User([User / CLI]) --> A
    Admin([Admin]) --> B
    A --> ExtAPI[External API<br/><i>REST/HTTPS</i>]
    B --> DB[(Database<br/><i>PostgreSQL</i>)]
    A --> Cache[(Cache<br/><i>Redis</i>)]
    ExtAPI -.-> Webhook[Webhook Handler]
    Webhook --> A

    classDef external fill:#e8e8e8,stroke:#999,color:#333
    classDef internal fill:#4a90d9,stroke:#2c5aa0,color:#fff
    class ExtAPI,DB,Cache,User,Admin,Webhook external
    class A,B,C internal
```

**How to adapt**:
- The `subgraph System Boundary` block contains all components that are part of this codebase
- Everything outside the subgraph is an external actor or service
- Add `<br/><i>description</i>` beneath component names for technology annotations
- Use `-->` for synchronous calls, `-.->` for async/webhook/event-driven flows
- Use `classDef` to visually distinguish internal components from external dependencies
- For security context, add a second subgraph showing trust boundaries:
  ```
  subgraph Trust Boundary - Public
      PublicAPI[Public API]
  end
  subgraph Trust Boundary - Internal
      InternalService[Internal Service]
  end
  ```

**Sizing guidance**: Maximum 12 nodes total (internal + external). Group tightly coupled internal components into a single node if needed to stay within the limit. Use no more than 3 subgraphs.

---

### Integration Patterns

**File**: `diagrams/architecture/integration-patterns.md`

**When to use**: Detail how the system connects to external services, databases, message queues, and file systems. Focus on protocols, data formats, and connection patterns rather than business logic.

**Data sources**: `deps.json` for client libraries, `Grep` for connection strings and client instantiations, `specialized/infrastructure.md` for deployment topology.

```mermaid
graph LR
    subgraph Application
        CLI[CLI Entry Point]
        Core[Core Logic]
        Adapters[Adapter Layer]
    end

    CLI --> Core
    Core --> Adapters

    Adapters --> |HTTPS / JSON| API[External REST API]
    Adapters --> |WebSocket| WS[Real-time Service]
    Adapters --> |TCP / SQL| DB[(PostgreSQL)]
    Adapters --> |TCP / Binary| Cache[(Redis)]
    Adapters --> |HTTPS / S3 SDK| S3[S3 Bucket]
    Adapters --> |gRPC| MicroSvc[Microservice]

    classDef adapter fill:#f5a623,stroke:#d48806,color:#fff
    class Adapters adapter
```

**How to adapt**:
- Label edges with the actual protocol and data format: `|HTTPS / JSON|`, `|gRPC / Protobuf|`, `|AMQP|`
- Use `LR` (left-to-right) direction for integration diagrams to show the flow from application outward
- Group related integrations if the system has many (e.g., all AWS services in one subgraph)
- For systems with both inbound and outbound integrations, use bidirectional arrows: `<-->`
- Highlight the adapter/gateway layer with a distinct style -- this is where integration concerns live

**Sizing guidance**: Maximum 10 external services per diagram. If the system integrates with more, group by category (databases, APIs, message queues) and create one diagram per category.

---

## Structural Diagrams

These diagrams live under `diagrams/structural/` and describe the code organization -- class hierarchies, module dependencies, and package structure.

### Class Diagrams

**File**: `diagrams/structural/class-diagrams.md`

**When to use**: Show inheritance hierarchies, composition relationships, and key interfaces. Best for documenting the domain model, base class patterns, and plugin/strategy architectures. Use only for the most important class hierarchies -- do not diagram every class in the codebase.

**Data sources**: `CONTEXT.signatures.md` for class definitions and method signatures, GitNexus communities for identifying related classes, `reference/data-models.md` for domain model documentation.

```mermaid
classDiagram
    class BaseModel {
        <<abstract>>
        +id: int
        +created_at: datetime
        +validate() bool
    }

    class FrozenModel {
        <<immutable>>
        +to_dict() dict
    }

    class StrictModel {
        <<mutable>>
        +update(**kwargs) None
    }

    class UserModel {
        +name: str
        +email: str
        +role: Role
        +has_permission(action) bool
    }

    class Role {
        <<enumeration>>
        ADMIN
        USER
        VIEWER
    }

    BaseModel <|-- FrozenModel
    BaseModel <|-- StrictModel
    FrozenModel <|-- UserModel
    UserModel --> Role : has
```

**How to adapt**:
- Include only public methods and fields that define the class's API surface
- Use stereotypes: `<<abstract>>`, `<<immutable>>`, `<<enumeration>>`, `<<interface>>`, `<<dataclass>>`
- Show relationships:
  - `<|--` for inheritance (child extends parent)
  - `-->` for composition/association (uses/has)
  - `..>` for dependency (imports/calls)
  - `o--` for aggregation (contains collection of)
- Annotate relationships with role names: `UserModel --> Role : has`
- Group related classes using `namespace` blocks when showing multiple hierarchies

**Sizing guidance**: Maximum 10 classes per diagram. For codebases with large class hierarchies, create separate diagrams for each major hierarchy (e.g., "Model hierarchy", "Scanner hierarchy", "Handler hierarchy"). Show at most 5 methods per class -- prioritize public API methods over internal ones.

---

### Component and Deployment Diagrams

**File**: `diagrams/structural/component-and-deployment.md`

**When to use**: Show how packages/modules depend on each other and how the system is deployed. Component diagrams map the import graph; deployment diagrams show the runtime topology.

**Data sources**: `deps.json` for internal module dependencies, `CONTEXT.orientation.md` for package structure, GitNexus communities for functional clusters, `specialized/infrastructure.md` for deployment details.

#### Component Diagram (Package Dependencies)

```mermaid
graph TD
    subgraph CLI Layer
        CLI[cli.py]
    end

    subgraph Core
        Config[config.py]
        Detect[detect.py]
        Indexer[indexer.py]
    end

    subgraph Scanners
        Runner[runner.py]
        Catalog[catalog.py]
        Ruff[ruff.py]
        Semgrep[semgrep.py]
        OtherScanners[... 15 more]
    end

    subgraph Models
        SARIF[sarif.py]
        Output[output.py]
    end

    subgraph Tools
        Discovery[discovery.py]
        Git[git.py]
        Search[search/]
    end

    CLI --> Config
    CLI --> Indexer
    CLI --> Runner
    Indexer --> Discovery
    Indexer --> Git
    Runner --> Catalog
    Runner --> SARIF
    Catalog --> Ruff
    Catalog --> Semgrep
    Catalog --> OtherScanners

    classDef layer fill:#4a90d9,stroke:#2c5aa0,color:#fff
    classDef core fill:#7b68ee,stroke:#5a4fcf,color:#fff
    class CLI layer
    class Config,Detect,Indexer core
```

**How to adapt**:
- One `subgraph` per top-level package or functional layer
- Show only the key modules within each package (not every file)
- Use `...N more` nodes for packages with many similar modules (e.g., individual scanners)
- Arrow direction follows import direction: `A --> B` means "A imports B"
- Apply color coding by layer: CLI (blue), Core (purple), Scanners (orange), Models (green), Tools (gray)

#### Deployment Diagram

```mermaid
graph TD
    subgraph Developer Machine
        CLI[codeprobe CLI]
        LocalFS[(Local Filesystem)]
    end

    subgraph CI / CD Pipeline
        Runner[CI Runner]
        ArtifactStore[(Artifact Storage)]
    end

    subgraph External Services
        Registry[Package Registry]
        GitRemote[Git Remote]
    end

    CLI --> LocalFS
    CLI --> GitRemote
    Runner --> CLI
    Runner --> ArtifactStore
    Runner --> Registry

    classDef local fill:#4a90d9,stroke:#2c5aa0,color:#fff
    classDef ci fill:#f5a623,stroke:#d48806,color:#fff
    classDef external fill:#e8e8e8,stroke:#999,color:#333
    class CLI,LocalFS local
    class Runner,ArtifactStore ci
    class Registry,GitRemote external
```

**How to adapt**:
- One `subgraph` per deployment environment or host
- Use cylinder shapes `[(...)]` for storage/databases
- Use standard rectangles `[...]` for running processes
- Label edges with protocols where relevant
- For containerized deployments, nest subgraphs: `subgraph Pod > subgraph Container`
- For serverless, show functions as nodes within a cloud provider subgraph

**Sizing guidance**: Maximum 12 nodes per component diagram, 8 nodes per deployment diagram. If the codebase has more than 12 packages, group them by layer and show inter-layer dependencies rather than individual module-to-module edges.

---

## General Mermaid Guidelines

### Readability

- Use descriptive node IDs that match code names: `ScannerRunner` not `SR` or `node1`
- Add line breaks in labels with `<br/>` for multi-line node text
- Keep edge labels short (1-3 words): `|validates|`, `|HTTPS / JSON|`
- Use consistent direction per diagram type: `TD` (top-down) for hierarchies and flows, `LR` (left-right) for integrations and pipelines

### Styling

- Apply `classDef` and `class` for color coding -- do not use inline `style` on individual nodes unless highlighting a specific node (error path, entry point)
- Use at most 4 distinct colors per diagram to avoid visual noise
- Reserve red (`#f66`) for error/warning paths and green (`#6a6`) for success/happy paths
- Use dashed lines (`-.->`) only for async, optional, or event-driven connections

### Compatibility

- All diagrams must render in GitHub-flavored markdown (Mermaid v10+)
- Avoid Mermaid features that require specific renderer versions: `requirement`, `journey` (inconsistent support)
- Test complex diagrams by keeping syntax simple -- avoid nested `alt` blocks deeper than 2 levels in sequence diagrams
- Quote node labels that contain special characters: `A["Node with (parens)"]`

### One Diagram per Concept

Each Mermaid code block should convey exactly one concept. If a single file contains multiple diagrams (e.g., `sequence-and-activity.md` has both sequence and activity diagrams), separate them with H2 headings and explanatory prose:

```markdown
## Request Processing Flow

The CLI dispatches to the scanner runner, which orchestrates individual scanners...

[mermaid sequence diagram]

## Scanner Selection Logic

Based on project detection results, the runner selects which scanners to execute...

[mermaid activity diagram]
```

Never stack two Mermaid blocks without narrative text between them.
