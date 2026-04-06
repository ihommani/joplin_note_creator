def test_post_process_returns_200_with_processing_result(api_client):
    response = api_client.post("/process")
    assert response.status_code == 200
    body = response.json()
    assert "processed" in body
    assert "failed" in body

def test_post_process_returns_processed_note_ids(api_client):
    body = api_client.post("/process").json()
    assert "n-001" in body["processed"]
    assert body["failed"] == []

def test_post_process_with_no_pending_notes(api_client, stub_repo):
    stub_repo._notes.clear()
    body = api_client.post("/process").json()
    assert body["processed"] == []
    assert body["failed"] == []
