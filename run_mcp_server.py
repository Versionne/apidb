#!/usr/bin/env python3
"""
Run MCP Server

Script para executar o MCP Server.
"""
import sys
import os

# Adicionar app ao path
sys.path.insert(0, os.path.dirname(__file__))

from app.mcp.server import main

if __name__ == "__main__":
    main()

