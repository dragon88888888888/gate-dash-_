"""
FastAPI Backend Startup Script
Run this to start the API server
"""

import uvicorn
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Add parent directory to path for imports
backend_dir = Path(__file__).parent
project_root = backend_dir.parent
sys.path.insert(0, str(project_root))

# Load .env file from backend directory
env_path = backend_dir / ".env"
if env_path.exists():
    load_dotenv(env_path)
    print(f"✓ Loaded .env from {env_path}")
else:
    print(f"⚠ No .env file found at {env_path}")

# Check environment variables
if not os.getenv("GEMINI_API_KEY"):
    print("WARNING: GEMINI_API_KEY not set!")
    print("Set it with: set GEMINI_API_KEY=your_key_here")
    print("Or create a .env file in backend/ directory")
    print()
else:
    print(f"✓ GEMINI_API_KEY configured")
    print()

if __name__ == "__main__":
    print("\n" + "="*80)
    print("GATE GROUP SMART INTELLIGENCE API")
    print("="*80)
    print("\nStarting FastAPI server...")
    print("API Documentation: http://localhost:8000/docs")
    print("Health Check: http://localhost:8000/health")
    print("\nPress CTRL+C to stop the server")
    print("="*80 + "\n")

    uvicorn.run(
        "backend.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # Auto-reload on code changes
        log_level="info"
    )
