#!/bin/bash

workspace_id=$1

python rag_mcp_server.py -p sse -w "$workspace_id"