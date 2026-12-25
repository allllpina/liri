# Liri — AI-assisted Project Management Platform
![CI](https://github.com/allllpina/liri/actions/workflows/ci.yml/badge.svg)

Liri is a project management platform built around a service-oriented backend architecture. It provides project and task management, collaboration, role-based access control, project cost tracking, and AI-assisted task prioritization.

The AI workflow analyzes project context and produces reviewable task-priority recommendations. AI operations run asynchronously as background jobs, and users can review the proposed changes before applying them.

> Development status: The core project management platform and the Phase 2 AI-assisted prioritization workflow are implemented.

## Core Features

- **Project management**  — create and manage projects, pages, boards, and tasks.
- **Task management** — configure task status, priority, collaborators, and custom fields.
- **Collaboration** — project-scoped real-time communication through WebSockets.
- **Access control** — Owner, Editor, and Viewer roles with backend-enforced permissions.
- **Authentication** — email/password authentication, Google OAuth, JWT access tokens, and refresh-token rotation.
- **Cost tracking** — hourly rates, task cost calculations, and project financial reports.
- **AI-assisted task prioritization** — analyze project context and generate task-priority recommendations through asynchronous AI jobs. Users can review the proposal and selectively apply the suggested changes.

## Architecture

Liri uses separate backend services for authentication and project-domain operations. An Nginx gateway provides a single entry point for the frontend, HTTP API, and WebSocket connections.

```mermaid
flowchart TD
    Browser(["Browser"]) --> Gateway["Nginx Gateway"]

    Gateway -->|"/"| Frontend["React + TypeScript"]
    Gateway -->|"/auth/"| Auth["Auth Service (FastAPI)"]
    Gateway -->|"/api/v1/ & WS"| Projects["Projects Service (FastAPI)"]

    Auth --> PostgreSQL[("PostgreSQL")]
    Projects --> MongoDB[("MongoDB")]
    Projects --> Garage[("Garage S3")]

    Projects <-->|"Jobs & Pub/Sub"| Redis[("Redis")]
    Redis <-->|"Celery queue & Events"| Worker["AI Worker (Celery)"]

    Worker --> MongoDB
    Worker --> LLM(["LLM Provider"])
```
> *- Both backend services use shared JWT configuration for token signing
and verification. The AI Worker runs as a separate process using the
Projects Service application code.

## Technology stack

| Area | Technologies |
| :--- | :--- |
| **Backend** | Python 3.12, FastAPI |
| **Frontend** | React 19, TypeScript, Vite |
| **AI orchestration** | LangGraph, LangChain |
| **Background jobs** | Celery 5.5, Redis 7.4 |
| **Relational database** | PostgreSQL 16 |
| **Document database** | MongoDB 7 |
| **Object storage** | Garage (S3-compatible) |
| **LLM integration** | Groq, Gemini |
| **API gateway** | Nginx |
| **Database migrations** | Alembic, custom MongoDB migrations |
| **Infrastructure** | Docker, Docker Compose |
| **Testing and quality** | Pytest, Ruff, ESLint |
| **CI** | GitHub Actions |


## Development Roadmap

- **Document Upload:** Add project document uploads with content validation, size limits, access control, and Garage storage.
- **Document Parsing:** Extract and chunk content from PDF, DOCX, Markdown, and TXT files, with support for invalid or encrypted documents.
- **New Project Generation:** Build a LangGraph workflow to extract requirements, generate project structure (pages, boards, and tasks), validate the result, and report progress.
- **Existing Project Enrichment:** Analyze documents against existing project data and propose validated operations such as adding pages, boards, and tasks or updating tasks.
- **Validation and Testing:** Enforce schema and reference integrity, limit generation retries, protect against prompt injection, and cover parsing and graph workflows with automated tests.

These capabilities are planned work and should not be considered available in the current implementation.

## Development guide
See separate [GitHub Wiki](https://github.com/allllpina/liri/wiki/Development-Guide) page for more information

Copy command:
```bash
git clone https://github.com/allllpina/liri.git
```

## Documentation

The [GitHub Wiki](https://github.com/allllpina/liri/wiki) contains the detailed technical documentation, including:
- System architecture and service responsibilities.
- Authentication and authorization.
- Database structure and migrations.
- API and WebSocket communication.
- Docker Compose and deployment configuration.
- Testing and development workflows.
---
**Liri** is an evolving project. Its documentation distinguishes between implemented functionality and planned development.
