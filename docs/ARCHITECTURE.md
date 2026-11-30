# EduPredict Architecture

## Approved stack

- Tauri 2
- React
- TypeScript
- Vite
- Tailwind CSS
- FastAPI
- Python
- SQLite
- Scikit-learn
- PyInstaller
- NSIS

## Architecture

Tauri desktop shell
    -> React frontend
    -> Local FastAPI backend
    -> Python services
    -> Existing ML modules
    -> SQLite database

## Migration rules

1. Preserve the existing Streamlit application.
2. Reuse the existing ML model and preprocessing.
3. Do not fabricate dashboard statistics.
4. Persist application records in SQLite.
5. Keep core functionality available offline.
6. Keep student data local.
7. Bind backend only to localhost.
8. Use a dynamically allocated port in production.
9. Provide secure local request authentication.
10. Shut down the backend cleanly.

## Important

The API and database files created by the setup script are scaffolding.
They require integration, testing and security review before production use.
