from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text, JSON, ForeignKey
)
from datetime import datetime
from .database import Base

def now():
    return datetime.now()

class TimestampMixin:
    created_at = Column(DateTime, default=now, nullable=False)

class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"
    id = Column(Integer, primary_key=True)
    name = Column(String(160), nullable=False, index=True)
    type = Column(String(50), default="公益组织")
    credit_code = Column(String(80), default="")
    region = Column(String(100), default="")
    verified = Column(Boolean, default=False)
    contact_name = Column(String(80), default="")
    contact_phone = Column(String(30), default="")
    initiator_user_id = Column(Integer, nullable=True)

class User(Base, TimestampMixin):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    account = Column(String(80), unique=True, index=True, nullable=False)
    phone = Column(String(30), unique=True, index=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    roles = Column(JSON, default=list)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=True)
    org_name = Column(String(160), default="")
    avatar = Column(String(20), default="援")
    verified = Column(Boolean, default=False)
    locality_region = Column(String(100), default="")
    credit_score = Column(Integer, default=100)
    points = Column(Integer, default=0)
    volunteer_hours = Column(Float, default=0)

class Event(Base, TimestampMixin):
    __tablename__ = "events"
    id = Column(Integer, primary_key=True)
    code = Column(String(40), unique=True)
    title = Column(String(200), nullable=False, index=True)
    type = Column(String(40), default="地震")
    level = Column(String(40), default="Ⅰ级响应")
    region = Column(String(120), default="")
    occurred_at = Column(DateTime, default=now)
    status = Column(String(30), default="ACTIVE")
    description = Column(Text, default="")
    image = Column(String(300), default="/api/assets/event-earthquake.svg")
    heat_score = Column(Float, default=0)
    official = Column(Boolean, default=True)
    initiator_org_id = Column(Integer, nullable=True)
    initiator_user_id = Column(Integer, nullable=True)
    tags = Column(JSON, default=list)

class Warehouse(Base, TimestampMixin):
    __tablename__ = "warehouses"
    id = Column(Integer, primary_key=True)
    name = Column(String(160), nullable=False)
    code = Column(String(40), unique=True)
    region = Column(String(120), default="")
    type = Column(String(40), default="区域中心仓")
    capacity = Column(Float, default=10000)
    used_capacity = Column(Float, default=0)
    address = Column(String(250), default="")
    manager_name = Column(String(80), default="")
    zones = Column(JSON, default=list)

class Demand(Base, TimestampMixin):
    __tablename__ = "demands"
    id = Column(Integer, primary_key=True)
    code = Column(String(40), unique=True, index=True)
    title = Column(String(240), nullable=False, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False, index=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    org_name = Column(String(160), default="")
    region = Column(String(120), default="")
    address = Column(String(250), default="")
    contact_name = Column(String(80), default="")
    contact_phone = Column(String(30), default="")
    status = Column(String(40), default="DRAFT", index=True)
    urgency = Column(String(20), default="紧急")
    deadline = Column(DateTime, default=now)
    delivery_mode = Column(String(20), default="WAREHOUSE")
    cost_bearer = Column(String(60), default="捐赠人承担运费")
    description = Column(Text, default="")
    evidence = Column(JSON, default=list)
    claim_ttl_hours = Column(Integer, default=24)
    saturation_policy = Column(String(30), default="ALLOW")
    is_proxy = Column(Boolean, default=False)
    proxy_by_id = Column(Integer, nullable=True)
    proxy_by_name = Column(String(80), default="")
    proxy_owner_confirmed = Column(Boolean, default=True)
    reviewed_by_id = Column(Integer, nullable=True)
    approved_by_id = Column(Integer, nullable=True)
    review_comment = Column(String(500), default="")
    delist_reason = Column(String(300), default="")
    tags = Column(JSON, default=list)
    view_count = Column(Integer, default=0)
    created_by_id = Column(Integer, nullable=True)
    updated_at = Column(DateTime, default=now, onupdate=now)

class DemandItem(Base):
    __tablename__ = "demand_items"
    id = Column(Integer, primary_key=True)
    demand_id = Column(Integer, ForeignKey("demands.id"), index=True, nullable=False)
    item_name = Column(String(160), nullable=False)
    category = Column(String(60), default="生活安置")
    spec = Column(String(160), default="")
    unit = Column(String(20), default="件")
    requested_qty = Column(Float, default=0)
    approved_qty = Column(Float, default=0)
    received_qty = Column(Float, default=0)
    inbound_qty = Column(Float, default=0)
    distributed_qty = Column(Float, default=0)
    packaging_spec = Column(String(120), default="")
    substitute_allowed = Column(Boolean, default=True)

class DemandLog(Base, TimestampMixin):
    __tablename__ = "demand_logs"
    id = Column(Integer, primary_key=True)
    demand_id = Column(Integer, ForeignKey("demands.id"), index=True)
    action = Column(String(60), nullable=False)
    operator_name = Column(String(80), default="")
    from_status = Column(String(40), default="")
    to_status = Column(String(40), default="")
    comment = Column(String(500), default="")
    extra = Column(JSON, default=dict)

class Claim(Base, TimestampMixin):
    __tablename__ = "claims"
    id = Column(Integer, primary_key=True)
    code = Column(String(40), unique=True)
    demand_id = Column(Integer, ForeignKey("demands.id"), index=True)
    donor_id = Column(Integer, ForeignKey("users.id"), index=True)
    donor_name = Column(String(80), default="")
    anonymous = Column(Boolean, default=False)
    status = Column(String(40), default="PENDING_SHIPMENT", index=True)
    message = Column(String(300), default="")
    items = Column(JSON, default=list)
    total_qty = Column(Float, default=0)
    waybill_no = Column(String(80), default="")
    carrier = Column(String(80), default="")
    shipment_id = Column(Integer, nullable=True)
    expires_at = Column(DateTime, nullable=False)
    extended = Column(Boolean, default=False)
    extension_reason = Column(String(200), default="")
    shipped_at = Column(DateTime, nullable=True)
    picked_at = Column(DateTime, nullable=True)
    received_at = Column(DateTime, nullable=True)

class Shipment(Base, TimestampMixin):
    __tablename__ = "shipments"
    id = Column(Integer, primary_key=True)
    tracking_no = Column(String(80), unique=True, index=True)
    carrier = Column(String(80), default="顺丰公益专线")
    donor_id = Column(Integer, nullable=True, index=True)
    donor_name = Column(String(80), default="")
    claim_id = Column(Integer, nullable=True)
    demand_id = Column(Integer, ForeignKey("demands.id"), index=True, nullable=True)
    event_id = Column(Integer, nullable=True, index=True)
    origin = Column(String(160), default="")
    destination = Column(String(200), default="")
    delivery_mode = Column(String(20), default="WAREHOUSE")
    status = Column(String(30), default="IN_TRANSIT", index=True)
    items = Column(JSON, default=list)
    total_qty = Column(Float, default=0)
    received_qty = Column(Float, default=0)
    inbound_qty = Column(Float, default=0)
    current_location = Column(String(160), default="")
    eta = Column(DateTime, nullable=True)
    has_exception = Column(Boolean, default=False)
    exception_type = Column(String(120), default="")
    nodes = Column(JSON, default=list)
    waybill_filled_at = Column(DateTime, default=now)
    signed_at = Column(DateTime, nullable=True)
    receiver_name = Column(String(80), default="")

class LogisticsException(Base, TimestampMixin):
    __tablename__ = "logistics_exceptions"
    id = Column(Integer, primary_key=True)
    shipment_id = Column(Integer, ForeignKey("shipments.id"), index=True)
    type = Column(String(60), default="外包装破损")
    qty = Column(Float, default=0)
    description = Column(Text, default="")
    status = Column(String(30), default="OPEN")
    handler = Column(String(80), default="")
    resolution = Column(String(300), default="")

class Inventory(Base):
    __tablename__ = "inventory"
    id = Column(Integer, primary_key=True)
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), index=True)
    item_name = Column(String(160), index=True)
    sku = Column(String(60), default="")
    category = Column(String(60), default="生活安置")
    batch_no = Column(String(80), default="")
    expiry_date = Column(String(30), default="")
    quality_status = Column(String(30), default="QUALIFIED")
    designation = Column(String(160), default="公共应急池")
    quantity = Column(Float, default=0)
    reserved_qty = Column(Float, default=0)
    unit = Column(String(20), default="件")
    location_code = Column(String(40), default="A-01-01")

class InboundOrder(Base, TimestampMixin):
    __tablename__ = "inbound_orders"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True)
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), index=True)
    shipment_id = Column(Integer, nullable=True)
    tracking_no = Column(String(80), default="")
    status = Column(String(30), default="PENDING_CONFIRM")
    items = Column(JSON, default=list)
    notes = Column(String(300), default="")
    created_by_id = Column(Integer, nullable=True)
    created_by_name = Column(String(80), default="")
    confirmed_by = Column(String(80), default="")
    confirmed_at = Column(DateTime, nullable=True)
    cost_bearer = Column(String(60), default="仓库互助承担")

class OutboundOrder(Base, TimestampMixin):
    __tablename__ = "outbound_orders"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True)
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), index=True)
    demand_id = Column(Integer, nullable=True)
    destination = Column(String(200), default="")
    status = Column(String(30), default="PENDING_CONFIRM")
    items = Column(JSON, default=list)
    notes = Column(String(300), default="")
    cost_bearer = Column(String(60), default="仓库互助承担")
    created_by_id = Column(Integer, nullable=True)
    created_by_name = Column(String(80), default="")
    confirmed_by = Column(String(80), default="")
    shipped_at = Column(DateTime, nullable=True)
    signed_at = Column(DateTime, nullable=True)
    shipment_id = Column(Integer, nullable=True)

class StockLedger(Base, TimestampMixin):
    __tablename__ = "stock_ledger"
    id = Column(Integer, primary_key=True)
    warehouse_id = Column(Integer, index=True)
    type = Column(String(40), default="INBOUND")
    ref_code = Column(String(60), default="")
    item_name = Column(String(160), default="")
    batch_no = Column(String(80), default="")
    change_qty = Column(Float, default=0)
    before_qty = Column(Float, default=0)
    after_qty = Column(Float, default=0)
    operator_name = Column(String(80), default="")
    note = Column(String(200), default="")

class VolunteerProfile(Base, TimestampMixin):
    __tablename__ = "volunteer_profiles"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True)
    real_name = Column(String(80), default="")
    home_region = Column(String(120), default="")
    service_regions = Column(String(200), default="")
    local_proof = Column(String(300), default="")
    local_status = Column(String(30), default="PENDING")
    official_org = Column(String(160), default="")
    auth_no = Column(String(100), default="")
    auth_scope = Column(String(200), default="")
    auth_doc = Column(String(300), default="")
    auth_valid_until = Column(String(40), default="")
    official_status = Column(String(30), default="PENDING_OFFICIAL")
    verifier = Column(String(80), default="")
    hours = Column(Float, default=0)
    tasks_done = Column(Integer, default=0)

class VolunteerAssignment(Base, TimestampMixin):
    __tablename__ = "volunteer_assignments"
    id = Column(Integer, primary_key=True)
    volunteer_id = Column(Integer, ForeignKey("volunteer_profiles.id"), index=True)
    user_id = Column(Integer, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), index=True)
    demand_id = Column(Integer, ForeignKey("demands.id"), nullable=True)
    role_package = Column(String(60), default="LOGISTICS_ASSIST")
    scope_description = Column(String(300), default="")
    valid_until = Column(String(40), default="")
    reason = Column(String(300), default="")
    event_status = Column(String(30), default="PENDING")
    demand_status = Column(String(30), default="NONE")
    review_comment = Column(String(300), default="")
    cost_bearer = Column(String(60), default="志愿服务不计费")
    hours_logged = Column(Float, default=0)
    updated_at = Column(DateTime, default=now, onupdate=now)

class UserBadge(Base):
    __tablename__ = "user_badges"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index=True)
    code = Column(String(60))
    name = Column(String(100))
    category = Column(String(40), default="捐赠荣誉")
    icon = Column(String(40), default="medal")
    description = Column(String(200), default="")
    earned_at = Column(DateTime, default=now)

class Certificate(Base):
    __tablename__ = "certificates"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index=True)
    cert_no = Column(String(60), unique=True, index=True)
    title = Column(String(160), default="救灾物资捐赠荣誉证书")
    verify_code = Column(String(30), unique=True)
    claim_id = Column(Integer, nullable=True, index=True)
    shipment_id = Column(Integer, nullable=True, index=True)
    demand_title = Column(String(200), default="")
    summary = Column(String(300), default="")
    issued_at = Column(DateTime, default=now)

class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=True, index=True)
    title = Column(String(160), default="")
    content = Column(String(400), default="")
    type = Column(String(30), default="INFO")
    is_read = Column(Boolean, default=False)

class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    user_name = Column(String(80), default="")
    action = Column(String(100), default="")
    resource = Column(String(160), default="")
    detail = Column(String(500), default="")
    ip = Column(String(60), default="127.0.0.1")
