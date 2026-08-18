"""Application entry point for running the interactive web UI server."""

import uvicorn
from src.server import app

if __name__ == "__main__":
    print("=" * 60)
    print("Resume Screening AI Agent -- Web Server")
    print("Server running at: http://127.0.0.1:8000")
    print("Press Ctrl+C to stop.")
    print("=" * 60)
    uvicorn.run(app, host="127.0.0.1", port=8000)
