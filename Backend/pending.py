from Backend.database import SessionLocal
from Backend.models import PendingPreview


def load(key):
    with SessionLocal() as db:
        row = db.get(PendingPreview, key)
        return row and {"id": row.confirmation_id, "total": row.total, "first_yes": row.first_yes}


def save(key, value):
    """Store the pending preview, or delete it when value is None."""
    with SessionLocal() as db:
        if value:
            db.merge(PendingPreview(user_key=key, confirmation_id=value["id"],
                                    total=value["total"], first_yes=value["first_yes"]))
        else:
            db.query(PendingPreview).filter_by(user_key=key).delete()
        db.commit()
