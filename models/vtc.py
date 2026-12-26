from dataclasses import dataclass

from .event import Event
from .tmp import ApiModel, Vtc, VtcMember, VtcRole


@dataclass(frozen=True)
class VtcCollection(ApiModel):
    recent: list[Vtc]
    featured: list[Vtc]
    featured_cover: list[Vtc]


@dataclass(frozen=True)
class VtcNews(ApiModel):
    id: int
    title: str | None = None
    content_summary: str | None = None
    content: str | None = None
    author_id: int | None = None
    author: str | None = None
    pinned: bool = False
    updated_at: str | None = None
    published_at: str | None = None


@dataclass(frozen=True)
class VtcPartnership(ApiModel):
    id: int
    sender: Vtc
    receiver: Vtc
    status: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


@dataclass(frozen=True)
class VtcDetails(Vtc):
    news: list[VtcNews] | None = None
    roles: list[VtcRole] | None = None
    members: list[VtcMember] | None = None
    events: list[Event] | None = None
    attending: list[Event] | None = None
    partners: list[VtcPartnership] | None = None
    pending_requests_count: int | None = None
    article: VtcNews | None = None
    role: VtcRole | None = None
    member: VtcMember | None = None
    event: Event | None = None
