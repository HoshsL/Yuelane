# Repository instructions

## Working principles
- Inspect relevant code, tests and Git status; preserve unrelated work and follow the user's current instructions.
- Read the [documentation index](docs/README.md) and references relevant to the task. Code and tests describe current behavior; distinguish plans from implemented features.
- Keep changes focused, typed and testable. Avoid speculative abstractions and dependencies without a concrete need.
- Keep repository content useful to future contributors; do not store conversation logs or agent memory in the repository.

## Architecture and safety
- Maintain a modular monolith: HTTP validation and authentication in API routes, business rules in services or algorithms, persistence in models/repositories, external integrations behind providers. Document cross-module contracts.
- Protect user data and secrets. Hosted identity and authorization must be enforced server-side. Never commit credentials, local databases, model files or private data.
- AI features use configured OpenAI-compatible providers, including local models. Treat source material and model output as untrusted, validate output and report failures; do not invent fallback output. Preserve existing deterministic local functionality.
- Preserve source evidence, numeric checks and clear AI attribution. Do not imply generated content or indicators are verified facts.

## Frontend
- Follow [design language](docs/design-language.md) and reuse shared controls in frontend/src/components when appropriate. Keep feature-specific behavior with its feature.
- User action feedback uses the shared lower-right toast. Check light and dark modes, narrow layouts, keyboard access and reduced motion when relevant.

## Verification
- Before each commit, run the CI checks documented in the README; report failures and skipped checks accurately. Test module boundaries, user isolation and error paths when affected.
- Update relevant documentation when behavior, configuration, API contracts or architecture changes. Do not claim unverified results or invent licensing terms.

## DOCX deliverables
After the final save of every created, modified or regenerated DOCX, remove and verify metadata: author and last modifier, creation/modification times, title/subject/keywords and other properties, application and company information, custom properties, thumbnails and editing identifiers. Preserve titles, bylines and citations in the body. Do not deliver an intermediate file containing metadata.
