from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Float, DateTime,
    ForeignKey, Boolean, Text, BigInteger,
)
from sqlalchemy.orm import relationship

from backend.database import Base


class Video(Base):
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, index=True)
    file_path = Column(String, unique=True, nullable=False)
    file_name = Column(String, nullable=False, index=True)
    file_size = Column(BigInteger, default=0)
    duration = Column(Float, default=0)
    width = Column(Integer, default=0)
    height = Column(Integer, default=0)
    video_codec = Column(String, default="")
    audio_codec = Column(String, default="")
    format_name = Column(String, default="")
    thumbnail_path = Column(String, default="")
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    is_favorite = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    category = relationship("Category", back_populates="videos")
    tags = relationship("Tag", secondary="video_tags", back_populates="videos")
    play_history = relationship(
        "PlayHistory", back_populates="video", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def resolution(self):
        if self.width and self.height:
            return f"{self.width}x{self.height}"
        return "未知"

    @property
    def file_size_display(self):
        size = self.file_size or 0
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} PB"

    @property
    def duration_display(self):
        d = self.duration or 0
        h = int(d // 3600)
        m = int((d % 3600) // 60)
        s = int(d % 60)
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    children = relationship("Category", backref="parent", remote_side="Category.id")
    videos = relationship("Video", back_populates="category")


class Tag(Base):
    __tablename__ = "tags"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    color = Column(String, default="#409EFF")

    videos = relationship("Video", secondary="video_tags", back_populates="tags")


class VideoTag(Base):
    __tablename__ = "video_tags"

    video_id = Column(Integer, ForeignKey("videos.id"), primary_key=True)
    tag_id = Column(Integer, ForeignKey("tags.id"), primary_key=True)


class PlayHistory(Base):
    __tablename__ = "play_history"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"), unique=True)
    progress = Column(Float, default=0)
    last_played = Column(DateTime, default=datetime.utcnow)
    play_count = Column(Integer, default=0)

    video = relationship("Video", back_populates="play_history")
