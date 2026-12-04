from app.embeddings import HashEmbedder
from app.graph import NO_ANSWER, build_graph
from app.ingest import Chunk, load_and_split, split_text
from app.vectorstore import VectorStore
from tests.conftest import ScriptedLLM


def make_store():
    store = VectorStore(":memory:", "test", HashEmbedder())
    store.add_chunks(
        [
            Chunk("Block the SSH brute force IP with ufw deny.", "ssh.md", 0),
            Chunk("Phishing: reset the password and revoke sessions.", "phishing.md", 0),
        ]
    )
    return store


def test_relevant_docs_go_to_generate():
    llm = ScriptedLLM(relevant="1")
    result = build_graph(llm, make_store(), top_k=2).invoke({"question": "SSH brute force IP", "steps": []})
    assert llm.calls == ["grade", "generate"]
    assert result["relevant"][0].source == "ssh.md"


def test_no_relevant_docs_rewrites_then_falls_back():
    llm = ScriptedLLM(relevant="none")
    result = build_graph(llm, make_store(), max_rewrites=1).invoke({"question": "Kubernetes?", "steps": []})
    assert llm.calls == ["grade", "rewrite", "grade"]
    assert result["answer"] == NO_ANSWER
    assert result["steps"][-1] == "fallback"


def test_reingest_replaces_chunks():
    store = make_store()
    store.add_chunks([Chunk("new version", "ssh.md", 0)])
    assert store.list_sources() == {"ssh.md": 1, "phishing.md": 1}


def test_split_text_respects_size_and_overlap():
    text = "\n\n".join(f"Paragraph {i} " + "word " * 40 for i in range(10))
    chunks = split_text(text, chunk_size=300, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 300 for c in chunks)


def test_markdown_split_by_section_with_header():
    md = "# Guide\n\n## Delays\nHIGH: 15 minutes.\n\n## Escalation\nEscalate after 30 minutes.\n"
    chunks = load_and_split("guide.md", md.encode(), 800, 150)
    assert [c.section for c in chunks] == ["Delays", "Escalation"]
    assert chunks[0].text.startswith("[Guide > Delays]")
    assert "30 minutes" not in chunks[0].text  # sections are never mixed


def test_llm_not_found_returns_standard_answer():
    llm = ScriptedLLM(relevant="1", answer="NOT_FOUND")
    result = build_graph(llm, make_store()).invoke({"question": "SSH brute force IP", "steps": []})
    assert result["answer"] == NO_ANSWER
    assert result["relevant"] == []
