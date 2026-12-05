# Repository Guidelines

## Project Structure & Module Organization
- backend/app/: Core FastAPI application logic, including agentic tools and flight services.
- frontend/src/: React/Vite web application with components, pages, and API hooks.
- tests/: Python unit and integration tests.
- docs/, datasets/, notebooks/: Documentation, sample data, and research notebooks.

## Build, Test, and Development Commands
- Run Backend: cd backend; python -m uvicorn app.main:app --reload --port 8000
- Run Frontend: cd frontend; npm install; npm run dev
- Run Tests: pytest tests/

## Coding Style & Naming Conventions
- Python: Standard PEP 8, 4-space indentation, snake_case functions/variables.
- TypeScript/React: Functional components, 2-space indentation, camelCase variables, PascalCase components.

## Testing Guidelines
- Unit tests are placed in tests/.
- Ensure tests pass with pytest before submitting pull requests.

## Commit & Pull Request Guidelines
- Write short, clear commit messages in the imperative mood.
- Include details on tested features and screen captures for UI updates in PR descriptions.
