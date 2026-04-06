import os

import httpx
import streamlit as st

BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8000")


def fetch_pending_notes() -> list[dict]:
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        response = client.get("/notes/pending")
        response.raise_for_status()
        return response.json()


def fetch_processed_notes() -> list[dict]:
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        response = client.get("/notes/processed")
        response.raise_for_status()
        return response.json()


def trigger_processing() -> dict:
    with httpx.Client(base_url=BASE_URL, timeout=120.0) as client:
        response = client.post("/process")
        response.raise_for_status()
        return response.json()


st.title("Joplin Note Creator")

# Pending notes section
st.header("Pending Notes")
try:
    pending = fetch_pending_notes()
    st.metric("Pending count", len(pending))
    if pending:
        for note in pending:
            st.write(note["title"])
    else:
        st.write("No pending notes.")
except httpx.HTTPError as exc:
    st.error(f"Failed to fetch pending notes: {exc}")

st.divider()

# Run processing section
st.header("Processing")
if st.button("Run processing"):
    try:
        result = trigger_processing()
        processed_count = len(result.get("processed", []))
        failed_count = len(result.get("failed", []))
        st.success(f"Processing complete: {processed_count} processed, {failed_count} failed.")
        st.session_state["last_result"] = result
    except httpx.HTTPError as exc:
        st.error(f"Processing failed: {exc}")

if "last_result" in st.session_state:
    st.subheader("Last run result")
    last = st.session_state["last_result"]
    st.metric("Processed", len(last.get("processed", [])))
    failures = last.get("failed", [])
    st.metric("Failed", len(failures))
    if failures:
        st.write("Failures:")
        for failure in failures:
            st.write(f"- Note `{failure['note_id']}`: {failure['reason']}")

st.divider()

# Processed notes section
st.header("Processed Notes")
try:
    processed = fetch_processed_notes()
    if processed:
        for note in processed:
            st.write(note["title"])
    else:
        st.write("No processed notes yet.")
except httpx.HTTPError as exc:
    st.error(f"Failed to fetch processed notes: {exc}")
