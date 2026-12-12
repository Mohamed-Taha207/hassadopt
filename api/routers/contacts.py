"""Contacts: who farmers can call. Public read (also shown before login); the dispatcher edits the office."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import require_admin
from ..db import get_db
from ..models import Centre, Dataset

router = APIRouter(tags=["contacts"])


class OfficeIn(BaseModel):
    name: str | None = None
    phone: str | None = None
    whatsapp: str | None = None
    email: str | None = None
    address: str | None = None
    hours: str | None = None
    note: str | None = None


def office(db: Session) -> dict:
    row = db.get(Dataset, "contacts")
    return dict(row.value) if row else {}


@router.get("/api/contacts")
def contacts(db: Session = Depends(get_db)):
    """The harvest office and every collection centre (phone, email, address, opening hours)."""
    centres = [{"id": c.id, "name": c.name, "commune": c.commune, "phone": c.phone, "email": c.email,
                "address": c.address, "open_time": c.open_time, "close_time": c.close_time}
               for c in db.scalars(select(Centre).order_by(Centre.id))]
    return {"office": office(db), "centres": centres}


@router.put("/api/admin/contacts", dependencies=[Depends(require_admin)])
def put_contacts(body: OfficeIn, db: Session = Depends(get_db)):
    value = {**office(db), **body.model_dump(exclude_unset=True)}
    db.merge(Dataset(key="contacts", value=value))
    db.commit()
    return contacts(db)
