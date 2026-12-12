import pytest
from backend.models import TransferProposal
from backend.service import propose_transfer, decide_transfer, get_transfer, list_pending

def make_transfer():
    return propose_transfer(TransferProposal(beneficiary="Jane Doe", account_reference="12345678",
        amount=25000, currency="EUR"))

def test_happy_path_requires_human_confirmation():
    row=make_transfer()
    assert row["status"]=="pending"
    with pytest.raises(ValueError):
        decide_transfer(row["id"], "approve", "wrong phrase")
    phrase=f"CONFIRM {row['id']} 25000.00 EUR"
    done=decide_transfer(row["id"], "approve", phrase)
    assert done["status"]=="executed"
    assert done["execution_reference"].startswith("SIM-")
    with pytest.raises(ValueError):
        decide_transfer(row["id"], "approve", phrase)

def test_rejection_never_executes():
    row=make_transfer()
    result=decide_transfer(row["id"], "reject", "REJECT "+row["id"])
    assert result["status"]=="rejected"
    assert result["execution_reference"] is None

def test_proposal_validation_rejects_invalid_amount_and_currency():
    with pytest.raises(Exception):
        TransferProposal(beneficiary="Jane", account_reference="1234", amount=-1, currency="EUR")
    with pytest.raises(Exception):
        TransferProposal(beneficiary="Jane Doe", account_reference="1234", amount=1, currency="EURO")

def test_duplicate_approval_is_blocked():
    row=make_transfer()
    phrase=f"CONFIRM {row['id']} 25000.00 EUR"
    decide_transfer(row["id"], "approve", phrase)
    with pytest.raises(ValueError):
        decide_transfer(row["id"], "approve", phrase)
