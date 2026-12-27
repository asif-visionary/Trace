
---
trigger: always_on
description: Trace architecture, implementation and evidence-handling standards.
---

# Project standards

- Use small, maintainable components.
- Use TypeScript types for API responses.
- Keep API calls inside frontend/services.
- Keep business logic in backend/services.
- Do not put evidence parsing inside API route handlers.
- Use Pydantic models for API contracts.
- Use UTC internally for event time comparisons.
- Display event times in Asia/Kolkata.
- Keep original timestamps unchanged.
- Apply source-specific drift correction.
- Use pathlib for filesystem paths.
- Handle malformed evidence files gracefully.
- Use actual source file and line references.
- Add tests for every core investigation feature.
- Avoid unnecessary dependencies.
- Maintain a consistent light forensic dashboard design.
