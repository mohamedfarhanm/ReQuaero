"""Happy path across author, paper, filter, report, and PDF workflows."""
import responses

AUTHOR = {
    "name": "Ada Lovelace",
    "department": "Computer Science",
    "position": "Professor",
    "email": "ada@example.edu",
    "research_areas": "Algorithms",
}


@responses.activate
def test_full_user_journey(client):
    # Create an author from the paper form and return to the saved paper draft.
    response = client.post(
        "/papers/new",
        data={
            "title": "Engines", "doi": "", "publication_date": "2024-01-02",
            "venue": "Royal Society", "publication_type": "Journal Article",
            "action": "new_author",
        },
    )
    assert response.headers["Location"].startswith("/authors/new?next=")

    response = client.post("/authors/new", data={**AUTHOR, "next": "/papers/new"})
    back_url = response.headers["Location"]
    assert back_url.startswith("/papers/new?author_id=")
    author_id = back_url.split("author_id=")[1]
    form_page = client.get(back_url)
    assert b"Engines" in form_page.data and b"Ada Lovelace" in form_page.data

    # Save the paper with the newly created author.
    response = client.post(
        "/papers/new",
        data={
            "title": "Engines", "doi": "https://doi.org/10.1000/oa",
            "publication_date": "2024-01-02", "venue": "Royal Society",
            "publication_type": "Journal Article", "author_ids": [author_id],
            "action": "save",
        },
    )
    assert response.status_code == 302

    # The saved paper appears in filtered results and CSV output.
    assert b"Engines" in client.get("/filter?department=Computer+Science&type=Journal+Article").data
    assert b"Engines" in client.get("/reports/export?department=Computer+Science").data
    assert b"Engines" not in client.get("/filter?department=Electrical").data

    # The report workflow only returns an open access PDF supplied by Unpaywall.
    responses.add(
        responses.GET,
        "https://api.unpaywall.org/v2/10.1000/oa",
        json={"is_oa": True, "best_oa_location": {"url_for_pdf": "https://repo.example.org/x.pdf"}},
    )
    responses.add(responses.GET, "https://repo.example.org/x.pdf", body=b"%PDF-1.4 ok")
    assert client.get("/papers/1/download").data.startswith(b"%PDF")
