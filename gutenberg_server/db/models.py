"""SQLAlchemy models for all database tables."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(Text, unique=True, nullable=False)
    name = Column(Text)
    credits_balance = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    api_keys = relationship("ApiKey", back_populates="customer", cascade="all, delete-orphan")
    datasets = relationship("Dataset", back_populates="customer", cascade="all, delete-orphan")


class ApiKey(Base):
    __tablename__ = "api_keys"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    key_hash = Column(Text, unique=True, nullable=False)
    key_prefix = Column(Text, nullable=False)
    name = Column(Text, default="default")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_used_at = Column(DateTime(timezone=True))

    customer = relationship("Customer", back_populates="api_keys")

    __table_args__ = (
        Index("idx_api_keys_hash", "key_hash", postgresql_where=(is_active == True)),
    )


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    name = Column(Text)
    s3_key = Column(Text, nullable=False)
    sample_count = Column(Integer)
    size_bytes = Column(BigInteger)
    share_token = Column(Text, unique=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    customer = relationship("Customer", back_populates="datasets")
    jobs = relationship("Job", back_populates="dataset")
    acl_entries = relationship("AccessControlEntry", back_populates="dataset", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_datasets_share_token", "share_token", postgresql_where=(share_token.isnot(None))),
    )


class Job(Base):
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("datasets.id"))
    model_id = Column(Text, nullable=False)
    sae_id = Column(Text, nullable=False)
    top_k = Column(Integer, nullable=False, default=100)
    status = Column(Text, nullable=False, default="pending")
    error = Column(Text)
    activations_path = Column(Text)
    rows_total = Column(Integer)
    rows_processed = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))

    dataset = relationship("Dataset", back_populates="jobs")
    experiments = relationship("Experiment", back_populates="job")


class Experiment(Base):
    __tablename__ = "experiments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id"))
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("datasets.id"))
    name = Column(Text)
    description = Column(Text)
    target_column = Column(Text, nullable=False)
    target_column_type = Column(Text, default="binary")
    positive_value = Column(Text)
    activation_aggregation = Column(Text, default="max")
    scoring_method = Column(Text, default="auroc")
    status = Column(Text, nullable=False, default="pending")
    error = Column(Text)
    summary = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    job = relationship("Job", back_populates="experiments")
    features = relationship("ExperimentFeature", back_populates="experiment", cascade="all, delete-orphan")
    feature_examples = relationship("ExperimentFeatureExample", back_populates="experiment", cascade="all, delete-orphan")


class ExperimentFeature(Base):
    __tablename__ = "experiment_features"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experiment_id = Column(UUID(as_uuid=True), ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False)
    feature_id = Column(Integer, nullable=False)
    score = Column(Float)
    p_value = Column(Float)
    rank = Column(Integer)
    n_samples = Column(Integer)
    explanation = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    experiment = relationship("Experiment", back_populates="features")


class ExperimentFeatureExample(Base):
    __tablename__ = "experiment_feature_examples"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experiment_id = Column(UUID(as_uuid=True), ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False)
    feature_id = Column(Integer, nullable=False)
    sample_id = Column(Text)
    tokens = Column(ARRAY(Text))
    values = Column("values", ARRAY(Float))

    experiment = relationship("Experiment", back_populates="feature_examples")


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    amount = Column(Integer, nullable=False)
    balance_after = Column(Integer, nullable=False)
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class AccessControlEntry(Base):
    __tablename__ = "access_control_entries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"))
    is_public = Column(Boolean, default=False)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"))
    permission = Column(Text, nullable=False, default="read")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    dataset = relationship("Dataset", back_populates="acl_entries")

    __table_args__ = (
        Index("idx_ace_dataset", "dataset_id"),
        Index("idx_ace_public", "is_public", postgresql_where=(is_public == True)),
    )


# NextAuth tables
class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text)
    email = Column(Text, unique=True, nullable=False)
    emailVerified = Column("emailVerified", DateTime(timezone=True))
    image = Column(Text)


class Account(Base):
    __tablename__ = "accounts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    userId = Column("userId", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type = Column(Text, nullable=False)
    provider = Column(Text, nullable=False)
    providerAccountId = Column("providerAccountId", Text, nullable=False)
    refresh_token = Column(Text)
    access_token = Column(Text)
    expires_at = Column(BigInteger)
    token_type = Column(Text)
    scope = Column(Text)
    id_token = Column(Text)
    session_state = Column(Text)


class Session(Base):
    __tablename__ = "sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sessionToken = Column("sessionToken", Text, unique=True, nullable=False)
    userId = Column("userId", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    expires = Column(DateTime(timezone=True), nullable=False)


class VerificationToken(Base):
    __tablename__ = "verification_tokens"

    identifier = Column(Text, nullable=False, primary_key=True)
    token = Column(Text, unique=True, nullable=False, primary_key=True)
    expires = Column(DateTime(timezone=True), nullable=False)
