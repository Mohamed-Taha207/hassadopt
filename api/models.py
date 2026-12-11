"""Tables (contract section 6, simplified). Positions are stored as lon/lat, served as GeoJSON."""
from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(30), index=True)
    wilaya_code: Mapped[int] = mapped_column(Integer, default=19)
    lang: Mapped[str] = mapped_column(String(5), default="ar")


class Field(Base):
    __tablename__ = "fields"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(20), index=True)
    name: Mapped[str] = mapped_column(String(120))
    wilaya_code: Mapped[int] = mapped_column(Integer, default=19)
    commune: Mapped[str] = mapped_column(String(80))
    lon: Mapped[float] = mapped_column(Float)
    lat: Mapped[float] = mapped_column(Float)
    geometry: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    area_ha: Mapped[float] = mapped_column(Float)
    crop: Mapped[str] = mapped_column(String(30))
    variety: Mapped[str | None] = mapped_column(String(60), nullable=True)
    sowing_date: Mapped[str] = mapped_column(String(10))
    irrigated: Mapped[bool] = mapped_column(Boolean, default=False)
    registered_at: Mapped[str] = mapped_column(String(10))
    extra: Mapped[dict] = mapped_column(JSON, default=dict)        # demo-only values (e.g. true yield)


class HarvestRequest(Base):
    __tablename__ = "harvest_requests"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    field_id: Mapped[str] = mapped_column(String(20), index=True)
    farmer_id: Mapped[str] = mapped_column(String(20), index=True)
    submitted_at: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(20), default="submitted", index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    timeline: Mapped[list] = mapped_column(JSON, default=list)


class Combine(Base):
    __tablename__ = "combines"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    label: Mapped[str] = mapped_column(String(80))
    owner_type: Mapped[str] = mapped_column(String(20))
    owner_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    home_wilaya_code: Mapped[int] = mapped_column(Integer, default=19)
    home_commune: Mapped[str] = mapped_column(String(80))
    lon: Mapped[float] = mapped_column(Float)
    lat: Mapped[float] = mapped_column(Float)
    capacity_ha_per_day: Mapped[float] = mapped_column(Float)
    grain_tank_t: Mapped[float] = mapped_column(Float, default=5.0)
    status: Mapped[str] = mapped_column(String(30), default="available")
    operator_user_id: Mapped[str | None] = mapped_column(String(20), nullable=True)


class Truck(Base):
    __tablename__ = "trucks"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    plate: Mapped[str] = mapped_column(String(30))
    owner_type: Mapped[str] = mapped_column(String(20))
    capacity_t: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    lat: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), default="idle")
    driver_user_id: Mapped[str | None] = mapped_column(String(20), nullable=True)


class Centre(Base):
    __tablename__ = "centres"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    wilaya_code: Mapped[int] = mapped_column(Integer, default=19)
    commune: Mapped[str | None] = mapped_column(String(80), nullable=True)
    lon: Mapped[float] = mapped_column(Float)
    lat: Mapped[float] = mapped_column(Float)
    bays: Mapped[int] = mapped_column(Integer, default=2)
    unload_minutes: Mapped[int] = mapped_column(Integer, default=10)
    open_time: Mapped[str] = mapped_column(String(5), default="07:00")
    close_time: Mapped[str] = mapped_column(String(5), default="20:00")
    storage_capacity_t: Mapped[float] = mapped_column(Float, default=20000)


class Technician(Base):
    __tablename__ = "technicians"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    lon: Mapped[float] = mapped_column(Float)
    lat: Mapped[float] = mapped_column(Float)
    work_start: Mapped[str] = mapped_column(String(5), default="07:00")
    work_end: Mapped[str] = mapped_column(String(5), default="18:00")


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    created_at: Mapped[str] = mapped_column(String(32))
    created_by: Mapped[str | None] = mapped_column(String(20), nullable=True)
    mode: Mapped[str] = mapped_column(String(20))
    horizon_from: Mapped[str | None] = mapped_column(String(10), nullable=True)
    horizon_to: Mapped[str | None] = mapped_column(String(10), nullable=True)
    scope: Mapped[dict] = mapped_column(JSON, default=dict)
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    solver: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    kpis: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    body: Mapped[dict | None] = mapped_column(JSON, nullable=True)      # schedule, assignments, locations
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    parent_plan_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    type: Mapped[str] = mapped_column(String(30))
    at: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[str | None] = mapped_column(String(20), nullable=True)
    replan_id: Mapped[str | None] = mapped_column(String(20), nullable=True)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(20), index=True)
    at: Mapped[str] = mapped_column(String(32))
    type: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    read: Mapped[bool] = mapped_column(Boolean, default=False)


class JobStatus(Base):
    __tablename__ = "job_statuses"
    stop_id: Mapped[str] = mapped_column(String(60), primary_key=True)
    status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    tonnes: Mapped[float | None] = mapped_column(Float, nullable=True)
    at: Mapped[str] = mapped_column(String(32))


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict | list | float | int | str | None] = mapped_column(JSON)


class Dataset(Base):
    """Reference data the engine needs as a whole: communes, weather series, season."""
    __tablename__ = "datasets"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[dict | list] = mapped_column(JSON)
