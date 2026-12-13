from collections.abc import Callable
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from cohort_platform._settings import Settings


class State(TypedDict):
    text: str
    output: str


def _model(settings: Settings) -> Callable[[str], str]:
    if not (settings.openai_api_key and settings.openai_api_key.get_secret_value()):
        return lambda text: f"echo: {text}"  # no provider configured
    from langchain_openai import ChatOpenAI  # type: ignore[import-not-found]  # cohort-platform[openai]

    llm = ChatOpenAI(model=settings.model, api_key=settings.openai_api_key, max_retries=2)
    return lambda text: str(llm.invoke(text).content)


def build_workflow(settings: Settings, respond: Callable[[str], str] | None = None):
    model = respond or _model(settings)
    graph = StateGraph(State)
    graph.add_node("respond", lambda state: {"output": model(state["text"])})
    graph.add_edge(START, "respond")
    graph.add_edge("respond", END)
    return graph.compile()
