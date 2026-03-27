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
    snapshots_path = Column(String, default="")  # 存储8张快照路径，逗号分隔
    created_at = Column(DateTime, default=datetime.utcnow)

    tags = relationship("Tag", secondary="video_tags", back_populates="videos")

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


class Tag(Base):
    __tablename__ = "tags"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    color = Column(String, default="#409EFF")

    videos = relationship("Video", secondary="video_tags", back_populates="tags")
    images = relationship("Image", secondary="image_tags", back_populates="tags")


class VideoTag(Base):
    __tablename__ = "video_tags"

    video_id = Column(Integer, ForeignKey("videos.id"), primary_key=True)
    tag_id = Column(Integer, ForeignKey("tags.id"), primary_key=True)


class Image(Base):
    __tablename__ = "images"

    id = Column(Integer, primary_key=True, index=True)
    file_path = Column(String, unique=True, nullable=False)
    file_name = Column(String, nullable=False, index=True)
    file_size = Column(BigInteger, default=0)
    width = Column(Integer, default=0)
    height = Column(Integer, default=0)
    format_name = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    tags = relationship("Tag", secondary="image_tags", back_populates="images")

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


class ImageTag(Base):
    __tablename__ = "image_tags"

    image_id = Column(Integer, ForeignKey("images.id"), primary_key=True)
    tag_id = Column(Integer, ForeignKey("tags.id"), primary_key=True)
