#!/bin/bash

claude mcp add --transport sse opendart-agent-mcp-server --scope local http://localhost:8000/sse
claude mcp add --transport sse rag-mcp-server --scope local http://localhost:8001/sse