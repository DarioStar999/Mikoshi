from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import datetime

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    hp = Column(Integer, default=20)
    mana = Column(Integer, default=10)
    max_mana_bonus = Column(Integer, default=0) # New: from passive cards
    last_mana_regen = Column(DateTime, default=datetime.datetime.utcnow)
    has_shield = Column(Boolean, default=False)
    last_shield_use = Column(DateTime, nullable=True)
    is_stunned = Column(Boolean, default=False) # New: CC effect
    registration_ip = Column(String)
    attacks_this_turn = Column(Integer, default=0)
    meditates_this_turn = Column(Integer, default=0)
    last_attack_time = Column(DateTime, nullable=True)
    last_active = Column(DateTime, default=datetime.datetime.utcnow)
    is_admin = Column(Boolean, default=False)
    
    cards = relationship("Card", back_populates="owner")

class Card(Base):
    __tablename__ = "cards"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    type = Column(String) # 'normal', 'special', 'passive'
    effect = Column(String) # 'attack', 'defense', 'mana', 'stun', 'expand'
    value = Column(Integer)
    mana_cost = Column(Integer)
    owner_id = Column(Integer, ForeignKey("users.id"))
    creator_name = Column(String, nullable=True)
    is_approved = Column(Boolean, default=True)
    approvals = Column(JSON, default=[])
    is_selected = Column(Boolean, default=False)
    max_uses_per_turn = Column(Integer, default=0) # 0 = infinite
    uses_this_turn = Column(Integer, default=0)
    
    owner = relationship("User", back_populates="cards")

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String)
    message = Column(String)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

class ActionLog(Base):
    __tablename__ = "action_logs"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    message = Column(String)
