from sqlalchemy import (
    BigInteger, Column, Double, ForeignKey,
    Integer, SmallInteger, String,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Distribution(Base):
    __tablename__ = "distributions"

    distribution_id = Column(Integer, primary_key=True)
    distribution_name = Column(String(255), nullable=False, unique=True)


class ActionCode(Base):
    __tablename__ = "action_codes"

    action_id = Column(SmallInteger, primary_key=True)
    action_name = Column(String(100), nullable=False, unique=True)


class Node(Base):
    __tablename__ = "nodes"

    node_id = Column(Integer, primary_key=True)
    node_type = Column(String(50), nullable=False)


class Path(Base):
    __tablename__ = "paths"

    path_id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey("nodes.node_id", ondelete="CASCADE"), nullable=False)
    target_id = Column(Integer, ForeignKey("nodes.node_id", ondelete="CASCADE"), nullable=False)

    source = relationship("Node", foreign_keys=[source_id])
    target = relationship("Node", foreign_keys=[target_id])


class GroupObject(Base):
    __tablename__ = "group_objects"

    group_id = Column(Integer, primary_key=True)
    group_name = Column(String(255), nullable=False)

    start_object_id = Column(Integer, ForeignKey("nodes.node_id"), nullable=True)
    end_object_id = Column(Integer, ForeignKey("nodes.node_id"), nullable=True)

    lifetime_info_distribution = Column(Integer, ForeignKey("distributions.distribution_id"), nullable=True)
    lifetime_info_mean = Column(Double, nullable=False)
    lifetime_info_variance = Column(Double, nullable=False)

    distribution = relationship("Distribution")


class Sensor(Base):
    __tablename__ = "sensors"

    sensor_id = Column(Integer, ForeignKey("nodes.node_id", ondelete="CASCADE"), primary_key=True)
    sensor_name = Column(String(255), nullable=False)

    distribution_id = Column(Integer, ForeignKey("distributions.distribution_id"), nullable=True)
    intensity = Column(Double, nullable=False)
    variance = Column(Double, nullable=False)

    node = relationship("Node")
    distribution = relationship("Distribution")


class ProcessingPoint(Base):
    __tablename__ = "processing_points"

    point_id = Column(Integer, ForeignKey("nodes.node_id", ondelete="CASCADE"), primary_key=True)
    point_name = Column(String(255), nullable=False)

    distribution_id = Column(Integer, ForeignKey("distributions.distribution_id"), nullable=True)
    expected_value = Column(Double, nullable=False)
    variance = Column(Double, nullable=False)
    channels = Column(Integer, nullable=False)

    node = relationship("Node")
    distribution = relationship("Distribution")
