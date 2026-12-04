"""Corrective RAG workflow built with LangGraph.

    START -> retrieve -> grade --(relevant docs)--------> generate -> END
                           |--(none, retries left)--> rewrite -> retrieve
                           |--(none, no retries)----> fallback -> END

The grading step filters out chunks that do not help answer the question,
and the rewrite step reformulates the query once before giving up. The
assistant refuses to answer instead of hallucinating when nothing relevant
is found.
"""

import re
from typing import TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from app.vectorstore import SearchHit, VectorStore

NO_ANSWER = "I could not find this information in the indexed documents."

GRADE_PROMPT = """You select the document excerpts needed to answer a question.
An excerpt is useful ONLY if it contains information that directly answers the question
(a fact, a value, a step). An excerpt that is only about a related topic is NOT useful.
The text in [brackets] at the start of each excerpt is its document and section title.

Question: {question}

Excerpts:
{excerpts}

Reply ONLY with the numbers of the useful excerpts separated by commas, for example "2" or "1,3".
Reply "none" if no excerpt answers the question. No other text."""

REWRITE_PROMPT = """Rewrite this question so it works better for a semantic search
in a security knowledge base (SOC playbooks, procedures). Keep the same language.
Reply with the rewritten question only.

Question: {question}"""

NOT_FOUND_TOKEN = "NOT_FOUND"

SYSTEM_PROMPT = f"""You are a SOC assistant. Follow these rules strictly:
1. Answer ONLY with facts written in the provided context. Never use outside knowledge.
2. Never guess, deduce or combine numbers (delays, thresholds, scores): copy them exactly.
3. Cite every fact with the number of its excerpt, like [1] or [2].
4. If the context does not contain the answer, reply exactly: {NOT_FOUND_TOKEN}
5. Answer in the language of the question. Be concise and practical."""


class RAGState(TypedDict, total=False):
    question: str
    search_query: str
    documents: list[SearchHit]
    relevant: list[SearchHit]
    rewrites: int
    answer: str
    steps: list[str]


def _format(docs: list[SearchHit]) -> str:
    return "\n\n".join(f"[{i}] (source: {d.source})\n{d.text}" for i, d in enumerate(docs, 1))


def build_graph(llm: BaseChatModel, store: VectorStore, top_k: int = 4, max_rewrites: int = 1):
    def retrieve(state: RAGState) -> RAGState:
        query = state.get("search_query") or state["question"]
        return {
            "documents": store.search(query, k=top_k),
            "steps": state.get("steps", []) + [f"retrieve: {query}"],
        }

    def grade(state: RAGState) -> RAGState:
        docs = state["documents"]
        if not docs:
            return {"relevant": [], "steps": state["steps"] + ["grade: 0 docs"]}
        reply = llm.invoke(
            [HumanMessage(GRADE_PROMPT.format(question=state["question"], excerpts=_format(docs)))]
        ).content
        keep = {int(n) for n in re.findall(r"\d+", str(reply))}
        relevant = [d for i, d in enumerate(docs, 1) if i in keep]
        return {
            "relevant": relevant,
            "steps": state["steps"] + [f"grade: {len(relevant)}/{len(docs)} relevant"],
        }

    def rewrite(state: RAGState) -> RAGState:
        new_query = str(
            llm.invoke([HumanMessage(REWRITE_PROMPT.format(question=state["question"]))]).content
        ).strip()
        return {
            "search_query": new_query,
            "rewrites": state.get("rewrites", 0) + 1,
            "steps": state["steps"] + ["rewrite"],
        }

    def generate(state: RAGState) -> RAGState:
        messages = [
            SystemMessage(SYSTEM_PROMPT),
            HumanMessage(f"Context:\n{_format(state['relevant'])}\n\nQuestion: {state['question']}"),
        ]
        answer = str(llm.invoke(messages).content).strip()
        if NOT_FOUND_TOKEN in answer:  # the LLM admits the context is not enough
            return {"answer": NO_ANSWER, "relevant": [], "steps": state["steps"] + ["generate: not found"]}
        return {"answer": answer, "steps": state["steps"] + ["generate"]}

    def fallback(state: RAGState) -> RAGState:
        return {"answer": NO_ANSWER, "relevant": [], "steps": state["steps"] + ["fallback"]}

    def route_after_grade(state: RAGState) -> str:
        if state["relevant"]:
            return "generate"
        if state.get("rewrites", 0) < max_rewrites:
            return "rewrite"
        return "fallback"

    graph = StateGraph(RAGState)
    graph.add_node("retrieve", retrieve)
    graph.add_node("grade", grade)
    graph.add_node("rewrite", rewrite)
    graph.add_node("generate", generate)
    graph.add_node("fallback", fallback)

    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "grade")
    graph.add_conditional_edges("grade", route_after_grade, ["generate", "rewrite", "fallback"])
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("generate", END)
    graph.add_edge("fallback", END)
    return graph.compile()
