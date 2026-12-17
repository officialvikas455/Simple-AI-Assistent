
from fastmcp import FastMCP
import logging

try:
    from mcp_servers.knowledgeBase.rag import search
except ModuleNotFoundError:
    from rag import search

# Logger configuration
logger = logging.getLogger(__name__)

# Initialize MCP server
mcp = FastMCP("Knowledge Base Server")


@mcp.tool()
def search_knowledge_base(query: str) -> str:
    """
    Searches Zorvex Technologies company knowledge base
    for leave, medical, HR, hiring, tech, incidents,
    and other company-related information.
    """

    if not query.strip():
        return "Please provide a valid search query."

    try:
        # Search relevant documents
        results = search(query, top_k=2)

        logger.info(f"Knowledge base search: {query}")

        if not results:
            return "No relevant information found in the knowledge base."

        blocks = []

        for r in results:

            logger.info(
                f"{r['score']:.2f} - {r['source']} #{r['chunk_id']}"
            )

            source_file_name = r["source"]
            chunk_id = r["chunk_id"]
            chunk_text = r["text"]

            header = f"[{source_file_name} #{chunk_id}]"

            block = f"{header}\n{chunk_text}"

            blocks.append(block)

        return "\n\n".join(blocks)

    except Exception:
        logger.exception("Knowledge base search failed")
        return "An error occurred while searching the knowledge base."


if __name__ == "__main__":
    mcp.run(show_banner=False)
