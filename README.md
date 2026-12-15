# Liri — AI-assisted Project Management Platform
![CI](https://github.com/allllpina/liri/actions/workflows/ci.yml/badge.svg)

Liri is a project management platform built around a service-oriented backend architecture. It provides project and task management, collaboration, role-based access control, and project cost tracking.

The platform is being developed towards AI-assisted project management, where users will be able to turn project requirements into structured, reviewable project updates.

> Development status: The core project management platform is implemented. The AI component is under redevelopment and is not presented as a completed feature.

## Core Features

- **Project management**  — create and manage projects, pages, boards, and tasks.
- **Task management** — configure task status, priority, collaborators, and custom fields.
- **Collaboration** — project-scoped real-time communication through WebSockets.
- **Access control** — Owner, Editor, and Viewer roles with backend-enforced permissions.
- **Authentication** — email/password authentication, Google OAuth, JWT access tokens, and refresh-token rotation.
- **Cost tracking** — hourly rates, task cost calculations, and project financial reports.

## Architecture

Liri uses separate backend services for authentication and project-domain operations. An Nginx gateway provides a single entry point for the frontend, HTTP API, and WebSocket connections.

```mermaid
flowchart TB
    Browser["Browser"]
    Gateway["Nginx Gateway"]
    Frontend["React + TypeScript"]
    Auth["Auth Service*<br/>FastAPI"]
    Projects["Projects Service*<br/>FastAPI"]
    PostgreSQL[("PostgreSQL")]
    MongoDB[("MongoDB")]

    Browser --> Gateway
    Gateway -->|"/"| Frontend
    Gateway -->|"/auth/"| Auth
    Gateway -->|"/api/v1/"| Projects
    Gateway -->|WebSocket| Projects

    Auth --> PostgreSQL
    Projects --> MongoDB
```
> *- Both backend services use shared JWT configuration for token signing and verification.

## Technology stack

| Area | Technologies |
| :--- | :--- |
| **Backend** | Python 3.12, FastAPI |
| **Frontend** | React 19, TypeScript, Vite |
| **Relational database** | PostgreSQL 16 |
| **Document database** | MongoDB 7 |
| **API gateway** | Nginx |
| **Database migrations** | Alembic, custom MongoDB migrations |
| **Infrastructure** | Docker, Docker Compose |
| **Testing and quality** | Pytest, Ruff, ESLint |
| **CI** | GitHub Actions |


## Development Roadmap

The next stage focuses on rebuilding the AI component as a separate part of the platform.

Planned capabilities include:
- Processing uploaded project requirement documents.
- Using project context to generate structured project-change proposals.
- Reviewing and editing AI-generated proposals before applying them.
- Assigning tasks based on the existing project structure and team members.
- Background processing and agent orchestration.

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
