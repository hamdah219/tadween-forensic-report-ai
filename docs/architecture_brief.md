1. Overview
In proposal assignment deliverable, you proposed an AI-enabled software engineering project. You explained the problem, identified users, justified AI, outlined the solution and described intended deployment, testing and lifecycle management. In this assignment (Architecture Deliverable) , transform that proposal into an implementation-ready technical architecture.

Identify the technologies and platforms you will use, explain how components interact, define their interfaces and data contracts, describe deployment infrastructure, and specify how the system will be tested, monitored, secured and maintained. Another engineer should be able to begin implementation without making major architectural decisions independently.

This assignment is not about attractive diagrams or listing popular technologies. It assesses the engineering decisions that make a complete AI-enabled system feasible.

2. Proposal Deliverable vs Architecture Deliverable
Dimension
Proposal
 Technical Architecture
Main question
What will you build, and why?
Exactly how will you build and operate it?
Architecture
High-level conceptual workflow
Components, responsibilities, contracts and topology
Technology
Possible tools and platforms
Selected technologies, versions, justification and alternatives
AI
Candidate model or method
Runtime, input/output schemas, execution pipeline and fallback
Communication
Components exchange information
Specified REST, gRPC, queues, events or function interfaces
Data
Dataset and storage concept
Schemas, flows, transactions, versioning and retention
Deployment
Local/cloud intention
Hosts, containers, GPUs, ports, resources and startup dependencies
Scalability
General load handling
Concurrency, workload assumptions and bottlenecks
MLOps
Planned lifecycle
Versioning, evaluation, release, monitoring and rollback
Security
Security intentions
Trust boundaries, authorization, secrets and data protection
Testing
Testing strategy
Integration contracts, failure tests and acceptance gates
Output
Convincing proposal
Implementable technical specifications
3. Learning outcomes
Translate requirements into concrete software components and responsibilities.
Select and justify frameworks, platforms, AI runtimes and infrastructure.
Specify component interfaces, protocols and data contracts.
Design AI inference, training or optimization workflows appropriate to the project.
Design deployment, security, scalability and failure recovery.
Integrate testing, observability, MLOps and DevOps.
Validate key architectural assumptions with focused technical experiments.
Defend engineering trade-offs.
4. Required architecture deliverables
A. Architecture requirements and design decisions
Summarize users, functional/non-functional requirements, deployment constraints, assumptions and scope boundaries. Set measurable targets (concurrent users, events/documents, latency, memory, availability, retention). Provide Architecture Decision Records (ADRs) documenting the selected option, alternatives, trade-offs and rationale. Example choices might include FastAPI versus Django, PostgreSQL versus SQLite, vLLM versus Ollama, or Docker Compose versus Kubernetes; none is mandatory.

B. System architecture and component design
Provide a detailed architecture diagram showing interfaces, frontend, services, modules, workers, AI/ML/optimization components, databases, caches, object storage, external APIs, trust boundaries and monitoring. For each component, list responsibility, exact technology, interfaces, inputs, outputs, dependencies, failure behavior and deployment location. Avoid vague “AI Engine” or “Cloud” boxes.

C. Interface and communication architecture
Specify synchronous versus asynchronous interaction, REST/gRPC/message queues/events/direct function calls and why. For each major interface, document caller, consumer, protocol, endpoint or topic, request/response schema, authentication, timeout, retry, idempotency, error handling and versioning. Provide a realistic request and response example and a sequence diagram including failures.

D. AI/ML technical architecture
Where applicable, identify the actual selected model, solver or algorithm, version, runtime, resource needs, preprocessing, execution steps, output format, validation and fallback. LLM/RAG projects should specify prompts/context, token limits, embeddings, chunking, vector store, retrieval/reranking and hallucination controls where relevant. Vision projects should specify image preprocessing, thresholds, postprocessing and human correction. Predictive ML projects should specify features, train/validation/inference boundaries and artifacts. Optimization projects should specify variables, objectives, constraints, solver, infeasibility and baselines. Do not add LLMs without justification.

E. Data and storage architecture
Provide data-flow and logical data-model diagrams. Document data sources, validation, transformations, storage, retention, retrieval and deletion. Include tables/entities, keys, relationships, indexes, transaction boundaries, object storage and versioning where applicable. Separate raw, processed, training, evaluation and output artifacts. Explain handling of sensitive data.

F. Deployment and infrastructure architecture
Show actual runtime environment: operating system, hosts/cloud services, containers, CPU/GPU, memory, storage, networking, exposed ports, persistent volumes, secrets, environment variables and health checks. Explain clean-checkout deployment, startup order and configuration. Show node placement and protocols for distributed projects. Single-laptop projects still require concrete architecture; Kubernetes is not required.

G. DevOps, MLOps and lifecycle architecture
Show source control, automated tests, build artifacts, environment management, versioned datasets/models/prompts/solver policies, experiment tracking, evaluation gates, release approval, monitoring and rollback. Name tools and their precise responsibilities. Distinguish DevOps software release processes from AI-specific lifecycle management. Even projects without model training must version and evaluate behavior-changing configurations.

H. Reliability, scalability, security and observability
Define workload assumptions, bottlenecks, concurrency, queues, timeouts, retries, consistency, backup/restore and recovery. Explain authentication, authorization, secrets, trust boundaries, input validation and protection from untrusted AI output. Define metrics, where they are collected and actions taken when thresholds are exceeded. Metrics must be relevant to the project.

I. Architecture validation and technical feasibility
Submit at least TWO small technical validation artifacts, such as API-to-database connection, model-serving smoke test, container health checks, measured GPU memory/latency, solver benchmark or end-to-end message passing. For each: question, setup, commands/code, observed results, limitations and design implication. Separate measured results from estimates. The complete project is not required at this stage.

5. Mandatory architecture diagrams
Diagram
Required content
System context
Users, external systems, boundary and interactions
Component/container
Technologies, responsibilities and labeled interfaces
Sequence
Primary end-to-end use case, including failures
Data
Flows, stores, schemas and artifacts
AI execution
Preprocessing, model/algorithm, validation and output
Deployment
Hosts, containers, resources, networks, ports and storage
DevOps/MLOps lifecycle
Development, evaluation, release, monitoring and rollback
Tools may include draw.io, Mermaid, PlantUML or Lucidchart. Diagrams may be combined if all seven perspectives are covered. Label connections with actual mechanisms (REST/HTTPS, gRPC, SQL, message queue, file or in-process call).

Include a Proposal-to-Architecture Traceability Table linking each proposal item to its finalized architecture decision, technical artifact and any change from the proposal. Explain changes rather than hiding them.

Proposal item
Architecture decision
Technical artifact
Change
AI document analysis
Selected model/runtime/schema
AI pipeline diagram
Model finalized
Web interface
React frontend + backend API
Component/sequence diagrams
Interfaces defined
Persistent storage
PostgreSQL schema
ER diagram
Tables defined
Deployment
Docker Compose on GPU host
Deployment diagram
Resources finalized
Grading rubric — 100 points
Criterion
Points
Assessment focus
Requirements and architecture decisions
10
Traceability, NFR targets, justified choices and alternatives
System architecture and component design
15
Modularity, component responsibilities, dependencies, consistency
Interfaces, protocols and integration
15
Contracts, schemas, protocols, sequence, errors and integration
AI/ML technical architecture
15
Model/algorithm, runtime, execution, validation, resources and fallback
Data architecture and persistence
10
Flows, schemas, storage, integrity, versioning and retention
Deployment, infrastructure and scalability
10
Topology, platforms, hardware, networking and capacity
DevOps/MLOps and lifecycle
10
Automation, reproducibility, tracking, release gates and rollback
Security, reliability and observability
5
Trust boundaries, failure handling, monitoring and recovery
Technical validation and feasibility evidence
5
Two reproducible experiments, measured results and design impact
Documentation, diagrams and consistency
5
Clarity, readability, coherence and traceability
TOTAL
100
 
 
Common mistakes and deductions
Reusing proposal-level diagrams without technologies, responsibilities and protocols.
Listing fashionable technologies without defining their roles or justification.
Unlabeled arrows and interfaces with no schemas, errors or authentication.
Infrastructure exceeding available time, hardware, cost or access.
Treating a design document as a completed implementation, or estimates as measurements.
Showing only successful flows while ignoring failures and invalid AI outputs.
Adding unjustified agents, services or distributed infrastructure.
Using inconsistent component names, versions or interfaces across diagrams and text.
Final instructions to students
At proposal stage, it was acceptable to state that your application would use AI, a backend, a database and a deployment platform. At architecture stage, you must identify exact technologies; component locations; communication protocols; input/output contracts; failure behavior; and how the system is deployed, tested, monitored, updated and recovered.

Your next assignment will build upon these decisions. Avoid speculative features and unnecessary complexity. The architecture will be assessed for clarity, correctness, consistency and implementability—not the number of technologies or diagrams.
