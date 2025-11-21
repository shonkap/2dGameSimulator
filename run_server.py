#!/usr/bin/env python3
"""
Main entry point for the game server
"""
import sys
import os

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

from game_server import main

if __name__ == "__main__":
    main()

