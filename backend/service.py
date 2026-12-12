import json, secrets
from datetime import timedelta
from backend.db import db
from backend.models import TransferProposal, TransferStatus, utcnow
from backend.config import settings

def _iso(dt):
    return dt.isoformat()

def _record_event(conn, transfer_id, event_type, actor, details):
    conn.execute(
        "INSERT INTO audit_events(transfer_id,event_type,actor,details,created_at) VALUES(?,?,?,?,?)",
        (transfer_id, event_type, actor, json.dumps(details, sort_keys=True), _iso(utcnow())),
    )

def _expire_if_needed(conn, row):
    if row and row["status"] == TransferStatus.PENDING.value:
        from datetime import datetime
        expires = datetime.fromisoformat(row["expires_at"])
        if utcnow() >= expires:
            conn.execute("UPDATE transfers SET status=? WHERE id=? AND status=?",
                         (TransferStatus.EXPIRED.value, row["id"], TransferStatus.PENDING.value))
            _record_event(conn, row["id"], "expired", "system", {"reason": "confirmation_window_elapsed"})
            return dict(conn.execute("SELECT * FROM transfers WHERE id=?", (row["id"],)).fetchone())
    return dict(row) if row else None

def propose_transfer(payload: TransferProposal):
    if payload.amount > settings.max_transfer_amount:
        raise ValueError("Amount exceeds configured transfer limit")
    now = utcnow()
    transfer_id = "trf_" + secrets.token_urlsafe(12)
    expires = now + timedelta(minutes=settings.proposal_ttl_minutes)
    with db() as conn:
        conn.execute("""INSERT INTO transfers
            (id,beneficiary,account_reference,amount,currency,reference,status,created_at,expires_at)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            (transfer_id, payload.beneficiary, payload.account_reference, payload.amount,
             payload.currency, payload.reference, "pending", _iso(now), _iso(expires)))
        _record_event(conn, transfer_id, "proposed", "agent",
                      {"beneficiary": payload.beneficiary, "account_reference": payload.account_reference,
                       "amount": payload.amount, "currency": payload.currency, "reference": payload.reference})
        row = dict(conn.execute("SELECT * FROM transfers WHERE id=?", (transfer_id,)).fetchone())
    return row

def get_transfer(transfer_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM transfers WHERE id=?", (transfer_id,)).fetchone()
        return _expire_if_needed(conn, row)

def list_pending():
    with db() as conn:
        rows = conn.execute("SELECT * FROM transfers WHERE status='pending' ORDER BY created_at DESC").fetchall()
        return [_expire_if_needed(conn, row) for row in rows]

def decide_transfer(transfer_id, decision, confirmation_phrase):
    with db() as conn:
        row = conn.execute("SELECT * FROM transfers WHERE id=?", (transfer_id,)).fetchone()
        row = _expire_if_needed(conn, row)
        if not row:
            raise LookupError("Transfer not found")
        if row["status"] != "pending":
            raise ValueError(f"Transfer is {row['status']}; only pending transfers can be decided")
        # Confirmation phrase is bound to the exact immutable proposal shown in the UI.
        expected = f"CONFIRM {row['id']} {row['amount']:.2f} {row['currency']}"
        if decision == "approve" and not secrets.compare_digest(confirmation_phrase, expected):
            raise ValueError("Confirmation phrase does not match this exact transfer")
        now = _iso(utcnow())
        if decision == "reject":
            conn.execute("UPDATE transfers SET status='rejected',rejected_at=? WHERE id=? AND status='pending'",
                         (now, transfer_id))
            _record_event(conn, transfer_id, "rejected", "human", {"decision": "reject"})
        else:
            # Atomic compare-and-set prevents concurrent/double approval.
            changed = conn.execute(
                "UPDATE transfers SET status='approved',approved_at=? WHERE id=? AND status='pending'",
                (now, transfer_id)).rowcount
            if changed != 1:
                raise ValueError("Transfer has already been decided")
            _record_event(conn, transfer_id, "approved", "human", {"decision": "approve"})
            execution_ref = "SIM-" + secrets.token_hex(8).upper()
            changed = conn.execute(
                "UPDATE transfers SET status='executed',executed_at=?,execution_reference=? WHERE id=? AND status='approved'",
                (now, execution_ref, transfer_id)).rowcount
            if changed != 1:
                raise RuntimeError("Could not complete simulated execution")
            _record_event(conn, transfer_id, "simulated_execution", "system",
                          {"execution_reference": execution_ref, "real_effect": False})
        return dict(conn.execute("SELECT * FROM transfers WHERE id=?", (transfer_id,)).fetchone())

def audit_events(transfer_id):
    with db() as conn:
        rows = conn.execute("SELECT * FROM audit_events WHERE transfer_id=? ORDER BY id", (transfer_id,)).fetchall()
        return [dict(r) for r in rows]
