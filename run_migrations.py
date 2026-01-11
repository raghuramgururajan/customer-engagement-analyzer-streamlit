#!/usr/bin/env python3
"""
Run database migrations manually.
"""

import os
import sys

# Add the backend directory to the path
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from backend.core.database import run_migrations

if __name__ == "__main__":
    print("🔄 Running database migrations...")
    run_migrations()
    print("✅ Migrations completed")






