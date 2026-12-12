# Roo Code Mode Rules — Debug

- Check `backend/logs/uvicorn.log` and `backend/logs/vite.log` first when debugging runtime errors.
- Always run backend Python using `C:\Users\BABUL\AppData\Local\Programs\Python\Python314\python.EXE`.
- On Windows console output, set UTF-8 encoding (`PYTHONIOENCODING=utf-8`) when running scripts with emoji output.
- Verify database connectivity against Neon PostgreSQL (`DATABASE_URL` in `backend/.env`) and check Groq active models (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`) before diagnosing agent 500s.
