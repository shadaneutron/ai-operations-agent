from ml.dataset import load_tickets


def test_external_ticket_importer_maps_categories_and_drops_personal_fields(tmp_path):
    csv_path = tmp_path / "tickets.csv"
    csv_path.write_text(
        "subject,body,queue,type,priority,language,email,name\n"
        "Invoice wrong,Please refund payment,Billing and Payments,Request,high,en,a@example.com,Secret Name\n"
        "Login broken,Password error,Technical Support,Incident,high,en,b@example.com,Other Name\n",
        encoding="utf-8",
    )
    frame = load_tickets(csv_path)
    assert list(frame["category"]) == ["billing", "technical_support"]
    assert "email" not in frame.columns
    assert "Secret Name" not in " ".join(frame["text"])
