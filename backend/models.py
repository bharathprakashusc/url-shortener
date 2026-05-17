from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from backend.database import Base


class URL(Base):
    __tablename__ = "urls"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    short_code = Column(String(10), unique=True, nullable=False, index=True)
    original_url = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=True)
    is_active = Column(Integer, default=1, nullable=False)

    clicks = relationship("Click", back_populates="url", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "short_code": self.short_code,
            "original_url": self.original_url,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "is_active": bool(self.is_active),
            "click_count": len(self.clicks),
        }


class Click(Base):
    __tablename__ = "clicks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    url_id = Column(String(36), ForeignKey("urls.id"), nullable=False, index=True)
    clicked_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    user_agent = Column(Text, nullable=True)
    referrer = Column(Text, nullable=True)
    ip_address = Column(String(45), nullable=True)

    url = relationship("URL", back_populates="clicks")

    def to_dict(self):
        return {
            "id": self.id,
            "url_id": self.url_id,
            "clicked_at": self.clicked_at.isoformat(),
            "user_agent": self.user_agent,
            "referrer": self.referrer,
            "ip_address": self.ip_address,
        }