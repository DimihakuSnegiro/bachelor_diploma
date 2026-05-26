from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database.database import Base

class Distribution(Base):
    __tablename__ = "distributions"

    distribution_id: Mapped[int] = mapped_column(primary_key=True)
    distribution_name: Mapped[str] = mapped_column(String(255))

    group_objects: Mapped[list["GroupObject"]] = relationship(
        back_populates="distribution_info"
    )

    sensors: Mapped[list["Sensor"]] = relationship(
        back_populates="distribution"
    )

    processing_points: Mapped[list["ProcessingPoint"]] = relationship(
        back_populates="distribution"
    )

class ActionCode(Base):
    __tablename__ = "action_codes"

    action_id: Mapped[int] = mapped_column(primary_key=True)
    action_name: Mapped[str] = mapped_column(String(255))


class Node(Base):
    __tablename__ = "nodes"

    node_id: Mapped[int] = mapped_column(primary_key=True)
    node_type: Mapped[str] = mapped_column(String(50))

    outgoing_paths: Mapped[list["Path"]] = relationship(
        "Path",
        foreign_keys="[Path.source_id]",
        back_populates="source_node"
    )

    incoming_paths: Mapped[list["Path"]] = relationship(
        "Path",
        foreign_keys="[Path.target_id]",
        back_populates="target_node"
    )

    __mapper_args__ = {
        "polymorphic_on": "node_type",
        "polymorphic_identity": "node",
    }

class Path(Base):
    __tablename__ = "paths"

    path_id: Mapped[int] = mapped_column(primary_key=True)

    source_id: Mapped[int] = mapped_column(
        ForeignKey("nodes.node_id"),
        nullable=False
    )

    target_id: Mapped[int] = mapped_column(
        ForeignKey("nodes.node_id"),
        nullable=False
    )

    source_node: Mapped["Node"] = relationship(
        "Node",
        foreign_keys=[source_id],
        back_populates="outgoing_paths"
    )

    target_node: Mapped["Node"] = relationship(
        "Node",
        foreign_keys=[target_id],
        back_populates="incoming_paths"
    )


class GroupObject(Base):
    __tablename__ = "group_objects"

    group_id: Mapped[int] = mapped_column(primary_key=True)
    group_name: Mapped[str] = mapped_column(String(255))

    start_object_id: Mapped[int] = mapped_column(
        ForeignKey("nodes.node_id")
    )

    end_object_id: Mapped[int] = mapped_column(
        ForeignKey("nodes.node_id")
    )

    lifetime_info_distribution: Mapped[int] = mapped_column(
        ForeignKey("distributions.distribution_id")
    )

    lifetime_info_mean: Mapped[float] = mapped_column(Float)
    lifetime_info_variance: Mapped[float] = mapped_column(Float)

    distribution_info: Mapped["Distribution"] = relationship(
        back_populates="group_objects"
    )

class Sensor(Node):
    __tablename__ = "sensors"

    sensor_id: Mapped[int] = mapped_column(
        ForeignKey("nodes.node_id"),
        primary_key=True
    )

    sensor_name: Mapped[str] = mapped_column(String(255))

    distribution_id: Mapped[int] = mapped_column(
        ForeignKey("distributions.distribution_id")
    )

    intensity: Mapped[float] = mapped_column(Float)
    variance: Mapped[float] = mapped_column(Float)

    distribution: Mapped["Distribution"] = relationship(
        back_populates="sensors"
    )

    __mapper_args__ = {
        "polymorphic_identity": "sensor",
    }


class ProcessingPoint(Node):
    __tablename__ = "processing_points"

    point_id: Mapped[int] = mapped_column(
        ForeignKey("nodes.node_id"),
        primary_key=True
    )

    point_name: Mapped[str] = mapped_column(String(255))

    distribution_id: Mapped[int] = mapped_column(
        ForeignKey("distributions.distribution_id")
    )

    expected_value: Mapped[float] = mapped_column(Float)
    variance: Mapped[float] = mapped_column(Float)
    channels: Mapped[int] = mapped_column(Integer)

    distribution: Mapped["Distribution"] = relationship(
        back_populates="processing_points"
    )

    __mapper_args__ = {
        "polymorphic_identity": "processing_point",
    }