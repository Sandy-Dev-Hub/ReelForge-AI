# Contributing to ReelForge AI

Thank you for your interest in contributing to **ReelForge AI**!

## Principles

- **Local-first & low-resource:** Keep features runnable on 8 GB RAM machines without requiring a GPU, Docker, or heavy background services.
- **Creator-first & ethical:** Never bypass platform restrictions, copy other creators' content, or enable automatic public publishing without explicit user approval.
- **Clean & modular:** Keep backend, engine modules, provider interfaces, and frontend components decoupled.

## Development Setup

1. Clone the repository and enter `ReelForge-AI/`.
2. Create a Python virtual environment and install `backend/requirements.txt`.
3. Install frontend dependencies in `frontend/` with `npm install`.
4. Run backend tests (`pytest`) and frontend tests (`npm test`).

## Submitting Changes

1. Fork the repository and create a feature branch from `main`.
2. Write clear, concise commit messages.
3. Add or update tests for any new or modified behavior.
4. Ensure all tests pass and no secrets, API keys, or local `.db` files are staged.
5. Open a Pull Request describing the change and how it was tested.
