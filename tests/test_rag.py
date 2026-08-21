from app import rag_service


def test_search_knowledge_base_returns_relevant_source(tmp_path, monkeypatch):
    knowledge_base = tmp_path / "knowledge_base"
    knowledge_base.mkdir()
    (knowledge_base / "vpn.md").write_text(
        "VPN 无法连接时，请检查网络和多因素认证。",
        encoding="utf-8"
    )
    (knowledge_base / "printer.txt").write_text(
        "打印机缺纸时请补充纸张。",
        encoding="utf-8"
    )
    monkeypatch.setattr(rag_service, "KNOWLEDGE_BASE_DIR", knowledge_base)

    results = rag_service.search_knowledge_base("VPN 无法连接", top_k=1)

    assert len(results) == 1
    assert results[0]["source"] == "vpn.md"
    assert "多因素认证" in results[0]["content"]
