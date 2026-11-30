# EduPredict Migration Plan

1. Preserve the existing Streamlit application.
2. Audit all existing modules and dependencies.
3. Map existing modules into the new architecture.
4. Implement SQLite repositories and migrations.
5. Expose Python functionality through FastAPI.
6. Build React UI components.
7. Connect React to FastAPI.
8. Integrate Tauri and Python sidecar.
9. Test offline operation.
10. Package and verify the Windows installer.

No existing application files should be deleted during migration.
