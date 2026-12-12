@echo off
rem Sanabil: database + backend + web app in Docker. Needs Docker Desktop running.
cd /d "%~dp0"
echo Starting Sanabil... the first time takes a few minutes (downloading and building).
echo When you see "Sanabil is starting", open http://localhost:8000
echo Press Ctrl+C in this window to stop.
docker compose up --build
pause
