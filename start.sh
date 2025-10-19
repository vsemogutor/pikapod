#!/bin/bash

echo "Starting Pikapod..."

# Start backend
echo "Starting backend server..."
cd backend
python run.py &
BACKEND_PID=$!

# Wait for backend to start
sleep 3

# Start frontend
echo "Starting frontend development server..."
cd ../frontend
npm install
npm run dev &
FRONTEND_PID=$!

echo "Pikapod is running!"
echo "Backend: http://localhost:8000"
echo "Frontend: http://localhost:3000"
echo ""
echo "Press Ctrl+C to stop both servers"

# Wait for Ctrl+C
trap "kill $BACKEND_PID $FRONTEND_PID; exit" INT
wait
