# Contributing to Sam

First off, thank you for considering contributing to Sam! It's people like you that make Sam a better tool for everyone.

## Code of Conduct

By participating in this project, you agree to abide by our [Code of Conduct](CODE_OF_CONDUCT.md).

## How Can I Contribute?

### Reporting Bugs

* **Check the FAQ** to see if your issue is already known.
* **Search existing issues** to see if the bug has already been reported.
* If you find a new bug, please **open a new issue**. Include a clear title, a description of the problem, steps to reproduce, and any relevant logs or screenshots.

### Suggesting Enhancements

* **Open a new issue** with the tag "enhancement".
* Describe the feature you'd like to see and why it would be useful.

### Pull Requests

1. **Fork the repository** and create your branch from `main`.
2. **Install dependencies**:
   ```bash
   # Backend
   cd backend
   pip install -r requirements.txt
   
   # Frontend
   cd frontend
   npm install
   ```
3. **Make your changes**.
4. **Ensure tests pass**:
   ```bash
   cd backend
   pytest
   ```
5. **Issue a Pull Request** with a clear description of your changes.

## Development Setup

### Environment Variables

Copy `.env.example` to `.env` in both the `backend` and `frontend` directories and fill in your keys.

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn server:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Style Guide

* **Python**: Follow PEP 8. Use `black` and `isort` for formatting.
* **JavaScript/React**: Use functional components and hooks. Follow the existing ESLint/Prettier configuration.

## Questions?

Feel free to reach out via issues or contact the maintainer at [maintainer@example.com](mailto:maintainer@example.com).
