def test_post_process_returns_200_with_processing_result(api_client):
    response = api_client.post("/process")
    assert response.status_code == 200
    body = response.json()
    assert "processed" in body
    assert "failed" in body

def test_post_process_returns_processed_note_details(api_client):
    body = api_client.post("/process").json()
    assert len(body["processed"]) == 1
    note = body["processed"][0]
    assert note["note_id"] == "n-001"
    assert note["note_title"] == "Note n-001"
    assert note["instruction"] == "summarize"
    assert body["failed"] == []

def test_post_process_with_no_pending_notes(api_client, stub_repo):
    stub_repo._notes.clear()
    body = api_client.post("/process").json()
    assert body["processed"] == []
    assert body["failed"] == []
