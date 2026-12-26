# ADR 0001: Modular Monolith, Not Microservices

## Status

Accepted.

## Context

MIRAGE is a research prototype (spec section 0), not a production
SaaS platform. The prime directive explicitly excludes enterprise
multi-tenancy, Kubernetes, Kafka, and multi-service deployment topologies.
The invention being demonstrated is about *semantic continuity across model
handoff*, not about distributed-systems deployment.

## Decision

Build MIRAGE as a single Python backend package (`src/mirage`) with a
one-way dependency direction (domain → application → infrastructure →
API/CLI/UI), exposed through one FastAPI process and one Next.js frontend.
No message broker; background work uses FastAPI lifespan tasks and an
in-process async task runner (spec section 44). No Redis; caching is
in-process only (spec section 43).

## Consequences

- Simpler to reason about, run, and demo end-to-end (`make demo` starts
  everything needed).
- The domain-purity constraint (domain package cannot import infra/SDKs)
  is what actually protects the invention nucleus's model-independence
  claim — it must be enforced by tests and `scripts/verify_repository.py`,
  not just by convention.
- If this were to become a production system, the module boundaries
  established here (`ports/`, `application/`, `execution/`,
  `reconciliation/`) are exactly the seams a future service split would
  use — but that split is explicitly out of scope for this prototype.

## Alternatives considered

- Microservice split (interpreter service, execution service, reconciliation
  service): rejected — adds deployment/orchestration complexity with no
  benefit to proving the core mechanism, and directly contradicts the prime
  directive's exclusion list.
