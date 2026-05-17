from sqlalchemy import Column, String, Integer, DateTime, Text, Index, BigInteger, func, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

Base = declarative_base()

class URL(Base):
    __tablename__ = "urls"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    short_code = Column(String(6), unique=True, nullable=False, index=True)
    long_url = Column(Text, nullable=False)
    long_url_hash = Column(String(64), nullable=False, index=True)  # SHA-256 hash for deduplication
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_by_ip = Column(String(45), nullable=True)  # IPv4 or IPv6
    stats_secret = Column(String(32), nullable=False, unique=True)  # Secret token for stats access
    
    clicks = relationship("Click", back_populates="url", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_long_url_hash", "long_url_hash"),
        Index("idx_short_code", "short_code"),
    )

class Click(Base):
    __tablename__ = "clicks"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    url_id = Column(String(36), ForeignKey("urls.id"), nullable=False, index=True)
    clicked_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    referrer = Column(Text, nullable=True)
    country = Column(String(2), nullable=True)  # ISO 3166-1 alpha-2 code
    
    url = relationship("URL", back_populates="clicks")
    
    __table_args__ = (
        Index("idx_url_id_clicked_at", "url_id", "clicked_at"),  # For time-series queries
        Index("idx_clicked_at", "clicked_at"),  # For time-series partitioning
    )