from __future__ import annotations

from dataclasses import dataclass, field

from .tmp import ApiModel


@dataclass(frozen=True)
class EventType(ApiModel):
    key: str | None = None
    name: str | None = None


@dataclass(frozen=True)
class EventServer(ApiModel):
    id: int | None = None
    name: str | None = None


@dataclass(frozen=True)
class EventLocation(ApiModel):
    location: str | None = None
    city: str | None = None


@dataclass(frozen=True)
class EventVTC(ApiModel):
    id: int | None = None
    name: str | None = None


@dataclass(frozen=True)
class EventCreator(ApiModel):
    id: int | None = None
    username: str | None = None


@dataclass(frozen=True)
class EventAttendanceUser(ApiModel):
    id: int | None = None
    username: str | None = None
    following: bool | None = None
    created_at: str | None = None
    updated_at: str | None = None


@dataclass(frozen=True)
class EventAttendanceVTC(ApiModel):
    id: int | None = None
    name: str | None = None
    following: bool | None = None
    created_at: str | None = None
    updated_at: str | None = None


@dataclass(frozen=True)
class EventAttendances(ApiModel):
    confirmed: int | None = None
    unsure: int | None = None
    vtcs: int | None = None
    confirmed_users: list[EventAttendanceUser] = field(default_factory=list)
    confirmed_vtcs: list[EventAttendanceVTC] = field(default_factory=list)
    unsure_users: list[EventAttendanceUser] = field(default_factory=list)


@dataclass(frozen=True)
class Event(ApiModel):
    id: int
    event_type: EventType = field(default_factory=EventType)
    name: str | None = None
    slug: str | None = None
    game: str | None = None
    server: EventServer = field(default_factory=EventServer)
    language: str | None = None
    departure: EventLocation = field(default_factory=EventLocation)
    arrive: EventLocation = field(default_factory=EventLocation)
    meetup_at: str | None = None
    start_at: str | None = None
    banner: str | None = None
    map: str | None = None
    description: str | None = None
    rule: str | None = None
    voice_link: str | None = None
    external_link: str | None = None
    featured: str | None = None
    vtc: EventVTC = field(default_factory=EventVTC)
    user: EventCreator = field(default_factory=EventCreator)
    attendances: EventAttendances = field(default_factory=EventAttendances)
    dlcs: dict[str, str] | None = field(default_factory=dict)
    url: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
