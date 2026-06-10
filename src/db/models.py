from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from db.database import Base


class Distribution(Base):
    __tablename__ = "distributions"

    distribution_id: Mapped[int] = mapped_column(primary_key=True)
    distribution_name: Mapped[str] = mapped_column(String(255))


class ActionCode(Base):
    __tablename__ = "action_codes"

    action_id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    action_name: Mapped[str] = mapped_column(String(100))


class NodeType(Base):
    __tablename__ = "node_types"

    node_type_id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    node_type_name: Mapped[str] = mapped_column(String(50))


class Node(Base):
    __tablename__ = "nodes"

    node_id: Mapped[int] = mapped_column(primary_key=True)
    node_name: Mapped[str] = mapped_column(String(255))
    node_type_id: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("node_types.node_type_id")
    )
    next_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("nodes.node_id"), nullable=True
    )


class Sensor(Base):
    __tablename__ = "sensors"

    sensor_id: Mapped[int] = mapped_column(ForeignKey("nodes.node_id"), primary_key=True)
    distribution_id: Mapped[int | None] = mapped_column(
        ForeignKey("distributions.distribution_id"), nullable=True
    )
    intensity: Mapped[float] = mapped_column(Float)
    variance: Mapped[float] = mapped_column(Float)
    selection_distribution_id: Mapped[int] = mapped_column(
        ForeignKey("distributions.distribution_id"),
        nullable=False,
        default=1,
        server_default="1",
    )
    selection_mean: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=1.0,
        server_default="1.0",
    )
    selection_variance: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
        server_default="0.0",
    )


class ProcessingPoint(Base):
    __tablename__ = "processing_points"

    point_id: Mapped[int] = mapped_column(ForeignKey("nodes.node_id"), primary_key=True)
    distribution_id: Mapped[int | None] = mapped_column(
        ForeignKey("distributions.distribution_id"), nullable=True
    )
    expected_value: Mapped[float] = mapped_column(Float)
    variance: Mapped[float] = mapped_column(Float)
    channels: Mapped[int] = mapped_column(Integer)


class GroupObject(Base):
    __tablename__ = "group_objects"

    group_id: Mapped[int] = mapped_column(primary_key=True)
    group_name: Mapped[str] = mapped_column(String(255))
    start_object_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_object_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lifetime_info_distribution: Mapped[int | None] = mapped_column(
        ForeignKey("distributions.distribution_id"), nullable=True
    )
    lifetime_info_mean: Mapped[float] = mapped_column(Float)
    lifetime_info_variance: Mapped[float] = mapped_column(Float)


class SensorGroupChoice(Base):
    __tablename__ = "sensor_group_choices"
    __table_args__ = (
        UniqueConstraint(
            "sensor_id",
            "group_id",
            name="uq_sensor_group_choices_sensor_group",
        ),
        CheckConstraint(
            "group_position > 0",
            name="ck_sensor_group_choices_position_positive",
        ),
    )

    sensor_id: Mapped[int] = mapped_column(
        ForeignKey("sensors.sensor_id", ondelete="CASCADE"),
        primary_key=True,
    )
    group_position: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(
        ForeignKey("group_objects.group_id", ondelete="CASCADE")
    )


class Message(Base):
    __tablename__ = "messages"

    message_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("group_objects.group_id"))
    object_id: Mapped[int] = mapped_column(Integer)
    sensor_id: Mapped[int] = mapped_column(ForeignKey("sensors.sensor_id"))
    trigger_number: Mapped[int] = mapped_column(Integer)
    detection_time: Mapped[datetime] = mapped_column(DateTime)
    relevance_time: Mapped[datetime] = mapped_column(DateTime)


class MessageEvent(Base):
    __tablename__ = "message_events"

    event_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    message_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("messages.message_id"))
    node_id: Mapped[int] = mapped_column(ForeignKey("nodes.node_id"))
    action_id: Mapped[int] = mapped_column(SmallInteger, ForeignKey("action_codes.action_id"))
    action_time: Mapped[datetime] = mapped_column(DateTime)
