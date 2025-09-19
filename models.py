from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import uuid

class Hardware(Base):
    __tablename__ = 'hardware'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    status = Column(String(50), default='Available', index=True)
    owner = Column(String(255), index=True)
    used_by = Column(String(255), index=True)
    comments = Column(Text)  # Permanent comments
    user_comments = Column(Text)  # Temporary comments (cleared on release)
    resources = Column(JSON, default={})  # Use JSON for SQLite compatibility
    acquired_date = Column(DateTime)
    release_date = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    sheet_name = Column(String(255))
    
    # Relationship to config files
    config_files = relationship("ConfigFile", back_populates="hardware", cascade="all, delete-orphan")
    
    def to_dict(self):
        """Convert to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'name': self.name,
            'status': self.status,
            'owner': self.owner or '',
            'used_by': self.used_by or '',
            'comments': self.comments or '',
            'user_comments': self.user_comments or '',
            'resources': self.resources or {},
            'acquired_date': self.acquired_date.isoformat() if self.acquired_date else '',
            'release_date': self.release_date.isoformat() if self.release_date else '',
            'created_at': self.created_at.isoformat() if self.created_at else '',
            'updated_at': self.updated_at.isoformat() if self.updated_at else '',
            'sheet_name': self.sheet_name or '',
            'config_files': [cf.to_dict() for cf in self.config_files] if self.config_files else []
        }

class ConfigFile(Base):
    __tablename__ = 'config_files'
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    hardware_id = Column(Integer, ForeignKey('hardware.id', ondelete='CASCADE'), nullable=False)
    original_name = Column(String(255), nullable=False)
    filename = Column(String(255), nullable=False)
    upload_date = Column(DateTime, server_default=func.now())
    
    # Relationship to hardware
    hardware = relationship("Hardware", back_populates="config_files")
    
    def to_dict(self):
        """Convert to dictionary for JSON serialization"""
        return {
            'id': str(self.id),
            'hardware_id': self.hardware_id,
            'original_name': self.original_name,
            'filename': self.filename,
            'upload_date': self.upload_date.isoformat() if self.upload_date else ''
        }