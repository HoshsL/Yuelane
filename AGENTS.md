# Yuelane — Codex Instructions

## Source of truth
Before work, read `docs/PRODUCT_BRIEF.md`, `docs/FEATURES.md`, `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, `docs/ROADMAP.md`, and `docs/DECISIONS.md`. Use `docs/README.md` to locate task-specific reference and verification material. For design work, use `docs/design-language.md` as the UI source of truth. If sources conflict, report the conflict; do not silently invent a decision.

## Phase scope
- Phase 0 is the repository foundation: a frontend shell, backend health endpoint, basic configuration, and smoke tests.
- Reading, vocabulary, AI, SRS, recommendations, authentication, and analytics belong to later phases. Implement them only when requested as part of a subsequent task.
- Do not overwrite existing user work. Inspect the repository and Git status first.
- Do not add microservices, Kubernetes, Kafka, vector databases, large NLP models, or local LLMs.

## Architecture principles
- Modular monolith first.
- Local-first: core reading and learning features must not depend on an online LLM.
- One shared codebase should support Local Edition and future Cloud Edition; add cloud authentication, administration, and storage as modular extensions of the shared core.
- The frontend must derive login and administration availability from backend capabilities and verified authentication state; the backend must enforce authorization independently.
- Local Edition: SQLite and local file storage.
- Cloud Edition (future): PostgreSQL, Redis/background workers and object storage only when justified.
- Keep AI, dictionary, and storage integrations behind provider/adapter interfaces.
- Public article/dictionary data may be shared; user learning data must be private.
- In cloud mode, derive user identity from verified authentication, never trust client-supplied user IDs.

## Preferred stack
- Frontend: React, TypeScript, Vite, Tailwind CSS.
- Backend: Python, FastAPI, SQLAlchemy 2.x, Pydantic Settings, Alembic.
- Local DB: SQLite; keep configuration compatible with PostgreSQL later.
- Tests: Pytest; Vitest where useful.
- Local deployment: Docker Compose.
- Add spaCy, ECDICT, FSRS, Redis, Celery/RQ, object storage and AI providers only in the phase where needed.

## Engineering rules
- Prefer simple, explicit, typed, testable code.
- Keep secrets in environment variables; provide `.env.example`; never commit `.env` or API keys.
- UI language is primarily Simplified Chinese.
- Document setup and architecture changes.
- Run available checks and report exact results; never fabricate test outcomes.
- Explain why a new production dependency is needed.
- Do not claim planned features are already implemented.

## Repository content and conversation
- Repository files carry only what belongs to the artifact itself: source code, configuration, specifications, documentation written for users and contributors, and decision records.
- Everything addressed to the person you are working with — progress reports, reasoning, caveats, open questions, offers, and summaries of what changed — belongs in the conversation and nowhere else.
- Do not leave conversational residue in the repository: no notes addressed to the user, no first- or second-person commentary about the task, no delivery notes tied to a single session, no running log of actions taken.
- Code comments and commit messages describe the code and the change for future readers; they are not a channel for talking to the requester.
- Documentation may record design rationale, but in a neutral voice addressed to the project's readers — never to a named individual or to a single conversation.
- Scratch notes needed while working stay outside tracked files and are removed before delivery.
- A practical test: would this sentence still make sense to a contributor who joins a year from now and never saw this conversation? If not, it belongs in the conversation.

## Local agent memory
- Do not create, update, or store an agent's personal memory, conversation history, or persistent local state anywhere inside this repository. Keep such files in the agent's own storage outside the repository.
- Repository instructions and project documentation explicitly intended to be shared are not agent memory. Do not delete or move existing files without the owner's instruction.

## README documentation standards
- `README.md` must follow the documentation conventions of a professional open-source GitHub project. Write for users and contributors, and accurately describe the project, its current status, installation and operation, configuration, testing, and applicable contribution and license information.
- Base the content on the project's actual state; do not invent undecided details. Apply the rules under *Repository content and conversation*.

## Project design standards
- Before undertaking design work, read the relevant sections in `docs/design-language.md` and `docs/design-review-checklist.md`. Use `design-system/tokens.css` to inspect the currently deployed values and `design-system/` for approved project assets. Apply new design targets when the task authorizes implementation.
- Reuse the styled building blocks in `frontend/src/components` before implementing product UI. Ordinary actions, links styled as actions, text inputs, selects, checkboxes, radio options, dialogs and popovers must use the shared controls. Add any missing reusable component or explicit style variant there first, using the semantic tokens, then use it in the feature. Keep feature CSS for layout, content and purpose-specific controls such as calendar cells and flashcards. Native control markup and shared interaction states belong in the component layer.
- Use the shared lower-right Toast for the result of a user action, including errors, saved changes and unsupported operations. Keep field labels, persistent instructions, loading and empty states in the relevant content. Details associated with a specific control use the shared anchored popover. Verify new variants in light and dark appearance, with keyboard focus and on narrow screens.
- Do not substitute summaries or excerpts in `AGENTS.md` or other files for consulting the design specifications. If specifications conflict or are unclear, explain the specific issue; do not silently deviate from the specifications or invent confirmed design decisions.

## Scaffold definition of done
- Documented project tree and setup instructions.
- Frontend installs, builds and starts.
- Backend starts and exposes a health endpoint with a smoke test.
- Docker Compose local path is provided or its limitation documented.
- `.env.example` and `.gitignore` exist.
- Final report lists files, commands, test results, assumptions and remaining decisions.

## User preference for DOCX deliverables

For every newly created, modified, or regenerated DOCX document delivered to the user, clear its metadata after the final save, then verify the result. Remove author and last-modifier properties; creation and modification timestamps; document properties such as title, subject, and keywords; application and company information; custom properties; thumbnails; and editing identifiers. Preserve titles, bylines, and citations normally displayed in the document body. Do not clear only the author field, and do not deliver an intermediate version containing metadata as the final document.
