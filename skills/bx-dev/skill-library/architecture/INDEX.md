# Architecture Skills

Skills for architectural decisions: domain modelling, bounded-context work,
legacy preservation, layering, and cross-cutting design reference.

## Disambiguation

- **Implementing new business-logic code / domain aggregates?** -> `ddd`
- **Touching legacy code while adding new behavior?** -> `ddd`
- **Deciding whether to wrap a legacy call in an Anti-Corruption Layer?** -> `ddd`
- **Classifying a task as DDD-new / legacy-preserve / non-domain?** -> `ddd`
- **Pure infra / migrations / configs / CRUD scaffolding?** -> skip architecture skills

## Domain-Driven Design

- **ddd** [847 lines] [DDD, bounded-context, aggregate, value-object, repository, domain-event, strangler-fig, anti-corruption-layer, ubiquitous-language, legacy-preserve] — Domain-Driven Design reference for AI coding agents. Use when implementing new business logic, refactoring a domain layer, designing bounded contexts, preserving legacy behavior with Strangler Fig patterns, or integrating across boundaries with Anti-Corruption Layers. Not for infrastructure, migrations, configs, simple CRUD scaffolding, or throwaway code.
