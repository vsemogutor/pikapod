@echo off
echo Starting Pikapod...
cd 
echo Starting backend server...
start /B cmd /c "cd backend && python run.py"

timeout /t 3 /nobreak > nul

echo Starting frontend development server...
start /B cmd /c "cd frontend && npm install && npm run dev"

echo.
echo Pikapod is running!
echo Backend: http://localhost:8000
echo Frontend: http://localhost:3000
echo.
echo Press Ctrl+C in each window to stop the servers
pause
