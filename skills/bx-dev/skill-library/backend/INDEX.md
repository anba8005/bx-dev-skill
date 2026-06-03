# Backend Skills

Skills for API development, databases, server infrastructure, debugging,
security, DevOps, containers, monitoring, operations, and MCP.

## Disambiguation

- **Docker without orchestration?** -> `docker-development`
- **Kubernetes or container orchestration?** -> `kubernetes-specialist`
- **Building an MCP server?** -> `mcp-builder`
- **Monitoring, tracing, SLOs, dashboards, or alerting?** -> `observability-design`
- **Incident, release, rollback, or operations procedure?** -> `runbook-generator`
- **LLM/AI system security?** -> `ai-security`
- **Cloud infrastructure security?** -> `cloud-security`
- **Dependency vulnerabilities, licenses, or supply chain?** -> `dependency-auditor`
- **Payment-card / PCI compliance?** -> `pci-compliance`
- **Backend CPU/RAM/I/O/query performance?** -> `performance-profiler`
- **Secrets infrastructure or rotation?** -> `secrets-vault-manager`
- **Threat hunting, IOCs, or anomaly detection?** -> `threat-detection`

## Infrastructure & DevOps

- **docker-development** [329 lines] [Docker, Dockerfile, docker-compose, container, hardening, multi-stage, production] — Production Dockerfile and docker-compose guidance. Use when containerizing apps, writing or optimizing Dockerfiles, setting up local development with Docker, reducing image size, improving build caching, or hardening containers. Not for Kubernetes orchestration; use `kubernetes-specialist`.
- **kubernetes-specialist** [295 lines] [k8s, kubectl, container, orchestration, cluster, deployment, pod, helm, production] — Production Kubernetes guidance. Use when deploying, scaling, hardening, or debugging containerized apps on Kubernetes, including workloads, networking, storage, Helm, GitOps, and cluster operations. Not for Docker-only local setup; use `docker-development`.
- **mcp-builder** [236 lines] [MCP, Model-Context-Protocol, FastMCP, tools, server, integration, API-bridge] — MCP server implementation guidance. Use when creating MCP servers that bridge external APIs or services through well-designed tools in Python FastMCP or Node/TypeScript SDKs. Not for ordinary backend API development.
- **observability-design** [258 lines] [monitoring, tracing, SLI, SLO, alerting, distributed, Prometheus, Grafana, OpenTelemetry] — Monitoring and observability design. Use when setting up observability infrastructure, defining SLIs/SLOs, implementing distributed tracing, building dashboards, or creating alert rules. Not for root-cause debugging of a live failure; use `systematic-debugging` from `engineering/`.
- **runbook-generator** [73 lines] [runbook, incident, rollback, release, operations, SRE, playbook] — Operational runbook generation. Use when creating standardized procedures for incidents, releases, rollbacks, emergency response, or SRE handoffs.

## Security

- **ai-security** [304 lines] [LLM, prompt-injection, jailbreak, MITRE-ATLAS, model-security, AI-safety, guardrails] — AI/LLM security assessment. Use when building or auditing AI-powered systems for prompt injection, jailbreaks, model inversion, data poisoning, unsafe tool use, or adversarial robustness. Not for general app security.
- **cloud-security** [319 lines] [CSPM, IAM, S3, security-groups, IaC, AWS, Azure, GCP, cloud-audit] — Cloud security posture review. Use when auditing AWS, Azure, or GCP IAM, public storage, network exposure, privilege escalation paths, or IaC security gaps. Not for application-level security review.
- **dependency-auditor** [344 lines] [CVE, vulnerabilities, licenses, npm-audit, pip-audit, supply-chain, dependencies] — Dependency and supply-chain audit. Use when checking CVEs, license compatibility, dependency trees, package risk, SBOM concerns, or safe upgrade plans. Not for secret scanning; use secrets tooling or `secrets-vault-manager`.
- **pci-compliance** [455 lines] [PCI, DSS, payment, cardholder, compliance, tokenization, encryption] — PCI DSS and payment security guidance. Use when building, auditing, or documenting payment-card systems, cardholder-data handling, tokenization, encryption, access control, or PCI readiness. Not for general security work.
- **secrets-vault-manager** [476 lines] [vault, credentials, secrets, rotation, CI/CD, AWS, Azure, GCP, dynamic-secrets, Terraform] — Secrets management architecture. Use when setting up Vault, cloud secret stores, dynamic secrets, rotation, CI/CD secret access, emergency access, or audit logging. Not for general application security patterns.
- **threat-detection** [267 lines] [threat-hunting, IOC, anomaly, MITRE-ATT&CK, SIEM, detection-rules, forensics] — Threat hunting and detection guidance. Use when investigating suspicious activity, analyzing IOCs, writing detection rules, mapping to MITRE ATT&CK, or building hunt playbooks. Not for general app hardening.

## Performance

- **performance-profiler** [174 lines] [CPU, RAM, I/O, profiling, flamegraph, bottleneck, load-testing, backend-perf, k6, EXPLAIN-ANALYZE, memory-leak] — Backend performance profiling. Use when diagnosing CPU, memory, I/O, database query, N+1, load-test, or memory-leak bottlenecks. Not for browser/Core Web Vitals performance; use `performance-audit` in `review-qa/`.
