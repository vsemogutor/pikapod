from pydantic import BaseModel, Field, ConfigDict
from langchain_core.tools import StructuredTool
from . import llm_provider
from loguru import logger

class WebsearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(..., description="Web search query")

def _websearch_impl(query: str) -> str:
    logger.info(f"Websearch query: {query}")
    return llm_provider.websearch(prompt=query, use_deep_research=False)

websearch_tool = StructuredTool.from_function(
    func=_websearch_impl,
    name="websearch",
    description="Search the web and return sourced findings.",
    args_schema=WebsearchArgs,
)

