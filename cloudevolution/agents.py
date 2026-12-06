"""Read-only ADK and MCP tools over the evidence graph."""
import os
from .graph import EvidenceGraph

def evidence_search(query: str) -> dict:
    """Find cloud optimization evidence and provenance by query."""
    return EvidenceGraph(os.environ.get("CE_GRAPH_DB","graph.db")).context(query)

def build_adk(model):
    from google.adk.agents import Agent
    from google.adk.tools import FunctionTool
    return Agent(name="cloud_evidence",model=model,
        instruction="Analyze retrieved evidence only. Cite source IDs. Never claim simulation is production data. You cannot change cloud resources.",
        tools=[FunctionTool(evidence_search)])

def build_mcp():
    from mcp.server.fastmcp import FastMCP
    server=FastMCP("CloudEvolution evidence")
    server.tool()(evidence_search)
    return server

def mcp_main():
    build_mcp().run(transport="stdio")
