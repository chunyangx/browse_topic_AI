from typing import Literal, Optional
from urllib.parse import urlsplit, urlunsplit
from uuid import NAMESPACE_URL, uuid5

from pydantic import AwareDatetime, BaseModel, ConfigDict, field_validator, model_validator


def article_identity(url: str) -> str:
    parts = urlsplit(url)
    host = parts.hostname
    if parts.scheme not in {"http", "https"} or not host or parts.username is not None:
        raise ValueError("Expected an HTTP(S) publisher URL without credentials.")
    if ":" in host:
        host = f"[{host}]"
    port = parts.port
    default_port = 443 if parts.scheme == "https" else 80
    if port is not None and port != default_port:
        host = f"{host}:{port}"
    canonical = urlunsplit((parts.scheme, host, parts.path or "/", parts.query, ""))
    return str(uuid5(NAMESPACE_URL, canonical))


class Article(BaseModel):
    """Server-controlled article snapshot, not a client request body."""

    title: str
    source: str
    published_at: AwareDatetime
    excerpt: str
    url: str

    @field_validator("url")
    @classmethod
    def valid_url(cls, value: str) -> str:
        article_identity(value)
        return value

    @property
    def id(self) -> str:
        return article_identity(self.url)


Sentiment = Literal["positive", "neutral", "negative"]


class AnalysisFields(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_min_length=1, revalidate_instances="always"
    )


class Assessment(AnalysisFields):
    label: Sentiment
    rationale: str


class BusinessImpact(AnalysisFields):
    label: Optional[Sentiment]
    target: Optional[str]
    rationale: str

    @model_validator(mode="after")
    def label_and_target_agree(self):
        if (self.label is None) != (self.target is None):
            raise ValueError("Business impact requires both a label and a target, or neither.")
        return self


class Perspectives(AnalysisFields):
    public_perception: Assessment
    article_tone: Assessment
    business_impact: BusinessImpact


class AnalysisOutput(AnalysisFields):
    summary: str
    perspectives: Perspectives
