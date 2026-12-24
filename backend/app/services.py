from datetime import datetime, timedelta, date
import math
import random
import time
import inspect
from functools import wraps
from sqlalchemy import func, or_, text
from sqlalchemy.exc import OperationalError, IntegrityError
from sqlalchemy.orm import Session
from fastapi import HTTPException
from . import models as m
from .auth import notify, add_audit

ACTIVE_CLAIM_STATUSES = ("PENDING_SHIPMENT", "SHIPPED", "RECEIVED")
PUBLIC_DEMAND_STATUSES = ("PUBLISHED", "PAUSED", "DELISTED", "COMPLETED")
VALID_DEMAND_FOR_STATS = PUBLIC_DEMAND_STATUSES

MAX_BUSINESS_QTY = 1_000_000_000

def to_finite_float(value, field="数量", max_value=MAX_BUSINESS_QTY):
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail=f"{field}格式不正确")
    if not math.isfinite(num):
        raise HTTPException(status_code=400, detail=f"{field}必须为有限数值")
    if max_value is not None and abs(num) > max_value:
        raise HTTPException(status_code=400, detail=f"{field}超出合理数值范围（上限 {max_value:g}）")
    return num

MIN_DB_INT = -(2 ** 63)
MAX_DB_INT = 2 ** 63 - 1

def to_int_strict(value, field: str = "数值") -> int:
    # 严格解析请求体中的整型 ID/数量：拒绝布尔、列表、字典、浮点非整数、Unicode 非十进制数字及超出 SQLite 64 位整数范围的数值，统一返回 400 而非 500。
    n = None
    if isinstance(value, bool):
        raise HTTPException(status_code=400, detail=f"{field}格式不正确")
    if isinstance(value, int):
        n = value
    elif isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            n = int(value)
        else:
            raise HTTPException(status_code=400, detail=f"{field}格式不正确")
    elif isinstance(value, str):
        s = value.strip()
        if s and (s.isdigit() or (s.startswith("-") and s[1:].isdigit())):
            try:
                n = int(s)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"{field}格式不正确")
    if n is None:
        raise HTTPException(status_code=400, detail=f"{field}格式不正确")
    if n < MIN_DB_INT or n > MAX_DB_INT:
        raise HTTPException(status_code=400, detail=f"{field}超出有效范围")
    return n

def check_str_fields(body: dict, fields):
    # 字符串入参纯类型校验：None 放行（交由原默认值逻辑处理），非字符串（如 list/dict/int）统一 400 防写库绑定 500。
    for k in fields:
        if isinstance(body, dict) and body.get(k) is not None and not isinstance(body.get(k), str):
            raise HTTPException(status_code=400, detail=f"{k} 格式不正确")

BADGE_CATALOG = [
    {"code": "FIRST_RELAY", "name": "初次驰援", "category": "捐赠荣誉", "icon": "flag", "description": "首笔捐赠完成到货签收"},
    {"code": "TRUSTED_SHIPPER", "name": "说到做到", "category": "信用履约", "icon": "shield", "description": "认领后按时填写运单且无超时记录"},
    {"code": "LIFE_LINE", "name": "生命线守护", "category": "紧急响应", "icon": "pulse", "description": "紧急医疗或饮水物资完成签收"},
    {"code": "HUNDRED_PACKS", "name": "百份心意", "category": "捐赠荣誉", "icon": "box", "description": "累计签收捐赠物资达到 100 件"},
    {"code": "WARMTH_KEEPER", "name": "暖意守护人", "category": "捐赠荣誉", "icon": "heart", "description": "完成 3 次以上有效捐赠签收"},
    {"code": "PRECISION_ASSIST", "name": "精准协办", "category": "志愿同行", "icon": "check", "description": "现场清点或资料协办零差错完成任务"},
    {"code": "LOCAL_SPROUT", "name": "乡土微光", "category": "志愿同行", "icon": "pin", "description": "本地志愿者完成首个官方授权协作岗位"},
    {"code": "HOURS_20", "name": "廿时同行", "category": "志愿同行", "icon": "clock", "description": "累计核验志愿服务时长达 20 小时"},
    {"code": "DATA_GUARD", "name": "清晰台账", "category": "透明共建", "icon": "doc", "description": "协助补全运单、批次或凭证信息"},
    {"code": "DEMAND_QUALITY", "name": "可信提报", "category": "需求方荣誉", "icon": "medal", "description": "提报需求一次通过初审与批复"},
]

ROLE_PACKAGES = [
    {"value": "DEMAND_DRAFT", "label": "需求填报协助员", "description": "代拟需求草稿、整理规格和上传公开材料；须需求方确认后才能提交"},
    {"value": "DATA_CHECK", "label": "资料与查重协助员", "description": "检查资料完整性、标注疑似重复需求、协助匹配标准目录"},
    {"value": "LOGISTICS_ASSIST", "label": "物流跟单协助员", "description": "补录运单号与轨迹节点、跟进司机信息；不改变签收结果"},
    {"value": "ARRIVAL_ASSIST", "label": "到货协助员", "description": "创建到货预报与现场清点草稿、拍摄照片；由责任人确认后入库"},
    {"value": "DISTRIBUTION_ASSIST", "label": "拣货与分发协助员", "description": "生成拣货建议与领用名单草稿；由仓库主管确认出库"},
    {"value": "PUBLICITY_DRAFT", "label": "公示与信息整理员", "description": "整理公开口径资讯与 FAQ 草稿；由平台或事件方审核发布"},
]

COST_BEARERS = [
    "捐赠人承担运费",
    "公益赞助承担",
    "仓库互助承担",
    "需求方自理",
    "志愿服务不计费",
    "多方协商约定",
]

def fmt_dt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None

def parse_dt(value, default=None):
    if value is None or (isinstance(value, str) and not value.strip()):
        return default or datetime.now()
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail="日期格式不正确，请使用 YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS")
    try:
        dt = datetime.fromisoformat(value.strip())
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式不正确，请使用 YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS")
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt

def validate_date_str_prefix(value, field="有效期"):
    # 校验 YYYY-MM-DD（兼容前端 datetime 选择器带时间的 YYYY-MM-DD HH:mm:ss），None/空白返回 None 由调用方取默认值。
    if value is None:
        return None
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail=f"{field}格式不正确")
    s = value.strip()
    if not s:
        return None
    d10 = s[:10]
    if (
        len(d10) != 10 or d10[4] != "-" or d10[7] != "-"
        or not (d10[:4].isdigit() and d10[5:7].isdigit() and d10[8:10].isdigit())
    ):
        raise HTTPException(status_code=400, detail=f"{field}日期格式不正确，请使用 YYYY-MM-DD")
    try:
        date.fromisoformat(d10)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"{field}不是有效日期")
    return d10

def mask_name(name: str):
    if not name:
        return "爱心匿名"
    if len(name) <= 1:
        return name + "*"
    return name[0] + "*" * max(1, len(name) - 1)

def mask_tracking(t: str):
    if not t or len(t) < 7:
        return t or ""
    return t[:4] + "****" + t[-4:]

def acquire_write_lock(db: Session):
    # 事务内首条 SQL 自赋值 UPDATE 立即获取 SQLite 写锁，避免先 SELECT 后写触发 WAL BUSY_SNAPSHOT；
    # 紧接着 expire_all() 确保后续所有 ORM 读取与校验都基于锁内最新已提交状态。
    db.execute(text("UPDATE users SET id = id WHERE id = (SELECT MIN(id) FROM users)"))
    db.expire_all()

def transactional_retry(attempts: int = 5, duplicate_detail=None):
    # 统一写接口事务重试：HTTPException 原样回滚返回；唯一约束/写锁冲突回滚退避重试，杜绝并发下 500。
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            db = None
            try:
                db = inspect.signature(fn).bind_partial(*args, **kwargs).arguments.get("db")
            except Exception:
                db = kwargs.get("db")
            for attempt in range(attempts):
                try:
                    if db is not None:
                        db.expire_all()
                    result = fn(*args, **kwargs)
                    if db is not None:
                        db.commit()
                    return result
                except HTTPException:
                    if db is not None:
                        db.rollback()
                    raise
                except IntegrityError:
                    if db is not None:
                        db.rollback()
                        db.expire_all()
                    if duplicate_detail:
                        raise HTTPException(status_code=400, detail=duplicate_detail if isinstance(duplicate_detail, str) else duplicate_detail())
                    if attempt == attempts - 1:
                        raise HTTPException(status_code=409, detail="并发请求冲突或记录已存在，请刷新确认后重试")
                    time.sleep(0.03 * (attempt + 1) + random.uniform(0, 0.02))
                except OperationalError as e:
                    if db is not None:
                        db.rollback()
                        db.expire_all()
                    msg = str(e).lower()
                    if "locked" not in msg and "busy" not in msg:
                        raise
                    if attempt == attempts - 1:
                        raise HTTPException(status_code=503, detail="系统并发写入繁忙，请稍后重试")
                    time.sleep(0.05 * (attempt + 1) + random.uniform(0, 0.02))
        return wrapper
    return deco

def expire_due_claims(db: Session):
    # 仅由 handler 开头或只读 overview_stats 调用（调用前无未提交业务写）；自赋值 UPDATE 持锁 + 逐行 CAS 防并发重复扣分/重复通知。
    for attempt in range(4):
        try:
            acquire_write_lock(db)
            now = datetime.now()
            due = db.query(m.Claim).filter(m.Claim.status == "PENDING_SHIPMENT", m.Claim.shipment_id.is_(None), m.Claim.expires_at < now).all()
            expired_rows = []
            for c in due:
                n = db.query(m.Claim).filter(m.Claim.id == c.id, m.Claim.status == "PENDING_SHIPMENT", m.Claim.shipment_id.is_(None)).update({"status": "EXPIRED"}, synchronize_session=False)
                if n:
                    expired_rows.append((c.donor_id, c.code))
            if not expired_rows:
                db.rollback()
                return 0
            for donor_id, code in expired_rows:
                if donor_id:
                    db.query(m.User).filter(m.User.id == donor_id).update({"credit_score": func.max(0, func.coalesce(m.User.credit_score, 100) - 2)}, synchronize_session=False)
            db.expire_all()
            for donor_id, code in expired_rows:
                if donor_id:
                    notify(db, donor_id, "认领已超时释放", f"认领单 {code} 未在约定时间内填写运单，已自动释放额度；信用分 -2。", "WARN")
                add_audit(db, None, "认领超时自动释放", code, "超过填单时限未发运，释放意向占用")
            db.commit()
            return len(expired_rows)
        except OperationalError:
            db.rollback()
            time.sleep(0.05 * (attempt + 1))
    return 0

def demand_stats_for(db: Session, d: m.Demand, items=None, claims=None, shipments=None):
    items = items if items is not None else db.query(m.DemandItem).filter_by(demand_id=d.id).all()
    claims = claims if claims is not None else db.query(m.Claim).filter_by(demand_id=d.id).all()
    shipments = shipments if shipments is not None else db.query(m.Shipment).filter_by(demand_id=d.id).all()

    item_stats = {}
    for it in items:
        item_stats[it.id] = {
            "claimed_qty": 0.0, "unshipped_qty": 0.0, "waybill_qty": 0.0, "shipped_qty": 0.0, "in_transit_qty": 0.0,
        }

    active_claims = [c for c in claims if c.status in ACTIVE_CLAIM_STATUSES]
    unshipped_claims = [c for c in claims if c.status == "PENDING_SHIPMENT"]
    non_cancelled_claims = [c for c in claims if c.status != "CANCELLED"]

    for c in active_claims:
        for row in c.items or []:
            it_id = row.get("demand_item_id")
            if it_id in item_stats:
                item_stats[it_id]["claimed_qty"] += float(row.get("qty", 0))
    for c in unshipped_claims:
        for row in c.items or []:
            it_id = row.get("demand_item_id")
            if it_id in item_stats:
                item_stats[it_id]["unshipped_qty"] += float(row.get("qty", 0))

    valid_shipments = [s for s in shipments if s.status not in ("RETURNING", "CANCELLED") and s.delivery_mode != "REDISTRIBUTE"]
    for s in valid_shipments:
        for row in s.items or []:
            target = None
            if row.get("demand_item_id") in item_stats:
                target = item_stats[row["demand_item_id"]]
            else:
                matched = [it for it in items if it.item_name == row.get("item_name")]
                if matched:
                    target = item_stats[matched[0].id]
            if target is not None:
                qty = float(row.get("qty", 0))
                target["waybill_qty"] += qty
                if s.status in ("IN_TRANSIT", "ARRIVED", "SIGNED", "EXCEPTION"):
                    target["shipped_qty"] += qty
                if s.status in ("IN_TRANSIT", "ARRIVED", "EXCEPTION"):
                    target["in_transit_qty"] += qty

    required_total = sum(float(it.approved_qty if it.approved_qty is not None else (it.requested_qty or 0)) for it in items)
    claimed_total = sum(v["claimed_qty"] for v in item_stats.values())
    waybill_total = sum(v["waybill_qty"] for v in item_stats.values())
    shipped_total = sum(v["shipped_qty"] for v in item_stats.values())
    in_transit_total = sum(v["in_transit_qty"] for v in item_stats.values())
    received_total = sum(float(it.received_qty or 0) for it in items)
    inbound_total = sum(float(it.inbound_qty or 0) for it in items)
    distributed_total = sum(float(it.distributed_qty or 0) for it in items)
    unshipped_total = sum(float(c.total_qty or 0) for c in unshipped_claims)

    waybill_donors = {c.donor_id for c in claims if c.waybill_no and c.status in ("SHIPPED", "RECEIVED")}
    waybill_donors |= {s.donor_id for s in valid_shipments if s.donor_id}
    received_donors = {c.donor_id for c in claims if c.status == "RECEIVED"}
    received_donors |= {s.donor_id for s in valid_shipments if s.status == "SIGNED" and s.donor_id}

    stats = {
        "required_qty": round(required_total, 2),
        "claimed_qty": round(claimed_total, 2),
        "waybill_qty": round(waybill_total, 2),
        "shipped_qty": round(shipped_total, 2),
        "in_transit_qty": round(in_transit_total, 2),
        "received_qty": round(received_total, 2),
        "inbound_qty": round(inbound_total, 2),
        "distributed_qty": round(distributed_total, 2),
        "stock_qty": round(max(inbound_total - distributed_total, 0), 2),
        "stock_qty_scope": "需求口径在库量（累计入库−累计分发，不含仓库期初储备）",
        "unshipped_claim_qty": round(unshipped_total, 2),
        "remaining_gap_qty": round(max(required_total - received_total, 0), 2),
        "fulfillment_rate": round(min(received_total / required_total * 100, 100), 1) if required_total else 0,
        "shipment_coverage_rate": round(waybill_total / required_total * 100, 1) if required_total else 0,
        "total_claim_people": len({c.donor_id for c in non_cancelled_claims}),
        "active_claim_people": len({c.donor_id for c in active_claims}),
        "unshipped_people": len({c.donor_id for c in unshipped_claims}),
        "waybill_people": len(waybill_donors),
        "received_people": len(received_donors),
        "expired_count": sum(1 for c in claims if c.status == "EXPIRED"),
        "active_claim_count": len(active_claims),
    }
    return stats, item_stats

def demand_to_dict(db: Session, d: m.Demand, detail: bool = False, viewer: m.User = None):
    items = db.query(m.DemandItem).filter_by(demand_id=d.id).all()
    claims = db.query(m.Claim).filter_by(demand_id=d.id).all()
    shipments = db.query(m.Shipment).filter_by(demand_id=d.id).all()
    stats, item_stats = demand_stats_for(db, d, items, claims, shipments)
    now = datetime.now()
    item_rows = []
    for it in items:
        st = item_stats[it.id]
        item_rows.append({
            "id": it.id,
            "item_name": it.item_name,
            "category": it.category,
            "spec": it.spec,
            "unit": it.unit,
            "approved_qty": it.approved_qty,
            "requested_qty": it.requested_qty,
            "claimed_qty": round(st["claimed_qty"], 1),
            "waybill_qty": round(st["waybill_qty"], 1),
            "in_transit_qty": round(st["in_transit_qty"], 1),
            "received_qty": round(it.received_qty or 0, 1),
            "inbound_qty": round(it.inbound_qty or 0, 1),
            "distributed_qty": round(it.distributed_qty or 0, 1),
            "remaining_gap_qty": round(max((it.approved_qty or 0) - (it.received_qty or 0), 0), 1),
            "remaining_unclaimed_qty": round(max((it.approved_qty or 0) - st["claimed_qty"], 0), 1),
            "packaging_spec": it.packaging_spec,
            "substitute_allowed": it.substitute_allowed,
        })
    ev = db.get(m.Event, d.event_id)
    recent = sorted(shipments, key=lambda s: s.created_at or now, reverse=True)[:6]
    base = {
        "id": d.id,
        "code": d.code,
        "title": d.title,
        "event_id": d.event_id,
        "event_title": ev.title if ev else "",
        "org_id": d.org_id,
        "org_name": d.org_name,
        "region": d.region,
        "address": d.address,
        "contact_name": d.contact_name,
        "contact_phone": (d.contact_phone[:3] + "****" + d.contact_phone[-4:]) if d.contact_phone and len(d.contact_phone) >= 7 else d.contact_phone,
        "status": d.status,
        "urgency": d.urgency,
        "deadline": fmt_dt(d.deadline),
        "delivery_mode": d.delivery_mode,
        "cost_bearer": d.cost_bearer,
        "description": d.description,
        "category_summary": " · ".join([i.item_name for i in items[:2]]) + (f" 等{len(items)}类" if len(items) > 2 else ""),
        "image": ev.image if ev else "/api/assets/event-relief.svg",
        "tags": d.tags or [],
        "claim_ttl_hours": d.claim_ttl_hours or 24,
        "saturation_policy": d.saturation_policy or "ALLOW",
        "is_proxy": bool(d.is_proxy),
        "proxy_by_name": d.proxy_by_name or "",
        "proxy_owner_confirmed": bool(d.proxy_owner_confirmed),
        "review_comment": d.review_comment or "",
        "delist_reason": d.delist_reason or "",
        "created_at": fmt_dt(d.created_at),
        "view_count": d.view_count or 0,
        "evidence": d.evidence or [],
        "items": item_rows,
        "stats": stats,
        "is_saturated": stats["shipment_coverage_rate"] >= 100,
        "saturation_message": "已填运单/发运与在途量已达到或超过批复需求，新增捐赠属于饱和增援，请确认后按需改配" if stats["shipment_coverage_rate"] >= 100 else "",
        "recent_shipments": [
            {
                "id": s.id,
                "tracking_no_masked": mask_tracking(s.tracking_no),
                "carrier": s.carrier,
                "donor_name": "匿名捐赠人" if any(c.anonymous and c.shipment_id == s.id for c in claims) else mask_name(s.donor_name),
                "status": s.status,
                "total_qty": s.total_qty,
                "signed_at": fmt_dt(s.signed_at),
                "created_at": fmt_dt(s.created_at),
            } for s in recent
        ],
    }
    if detail:
        logs = db.query(m.DemandLog).filter_by(demand_id=d.id).order_by(m.DemandLog.created_at.desc()).all()
        changes = []
        for log in logs:
            if log.action == "request_change":
                ex = log.extra or {}
                changes.append({
                    "id": log.id, "type": ex.get("type", "数量调整"), "reason": ex.get("reason", ""),
                    "changes": ex.get("payload", {}), "status": ex.get("status", "PENDING"),
                    "created_by": log.operator_name, "created_at": fmt_dt(log.created_at),
                })
        viewer_claims = []
        if viewer:
            for c in db.query(m.Claim).filter_by(demand_id=d.id, donor_id=viewer.id).order_by(m.Claim.created_at.desc()).all():
                viewer_claims.append(claim_to_dict(c))
        base.update({
            "funnel": {k: stats[k] for k in ("total_claim_people", "active_claim_people", "unshipped_people", "waybill_people", "received_people", "expired_count")},
            "logs": [
                {"action": l.action, "operator_name": l.operator_name, "from_status": l.from_status, "to_status": l.to_status, "comment": l.comment, "created_at": fmt_dt(l.created_at)}
                for l in logs if l.action not in ("request_change",)
            ],
            "change_requests": changes,
            "viewer_claims": viewer_claims,
        })
    return base

def claim_to_dict(c: m.Claim):
    rem = max(0.0, (c.expires_at - datetime.now()).total_seconds() / 3600) if c.expires_at else 0
    return {
        "id": c.id,
        "code": c.code,
        "demand_id": c.demand_id,
        "donor_id": c.donor_id,
        "donor_name": "匿名捐赠" if c.anonymous else c.donor_name,
        "status": c.status,
        "items": c.items or [],
        "total_qty": c.total_qty or 0,
        "waybill_no": c.waybill_no or "",
        "carrier": c.carrier or "",
        "shipment_id": c.shipment_id,
        "created_at": fmt_dt(c.created_at),
        "shipped_at": fmt_dt(c.shipped_at),
        "picked_at": fmt_dt(c.picked_at),
        "expires_at": fmt_dt(c.expires_at),
        "extended": bool(c.extended),
        "remaining_hours": round(rem, 1),
        "anonymous": bool(c.anonymous),
        "message": c.message or "",
    }

def shipment_to_dict(s: m.Shipment, demand_title: str = "", event_title: str = ""):
    return {
        "id": s.id, "tracking_no": s.tracking_no, "carrier": s.carrier,
        "donor_id": s.donor_id, "donor_name": s.donor_name, "demand_id": s.demand_id,
        "demand_title": demand_title, "event_title": event_title,
        "origin": s.origin, "destination": s.destination, "delivery_mode": s.delivery_mode,
        "status": s.status, "items": s.items or [], "total_qty": s.total_qty or 0,
        "received_qty": s.received_qty or 0, "inbound_qty": s.inbound_qty or 0,
        "current_location": s.current_location or "", "eta": fmt_dt(s.eta),
        "has_exception": bool(s.has_exception), "exception_type": s.exception_type or "",
        "nodes": s.nodes or [], "waybill_filled_at": fmt_dt(s.waybill_filled_at),
        "signed_at": fmt_dt(s.signed_at), "receiver_name": s.receiver_name or "",
        "created_at": fmt_dt(s.created_at),
    }

def check_badges_for_user(db: Session, u: m.User):
    if not u or not u.id:
        return []
    # 先把调用方已累加的积分/工时等未落库改动 flush 到当前事务（不丢脏数据），再自赋值 UPDATE 获取写锁，
    # 保证并发调用 check_badges_for_user（含 GET /achievements/me 并发刷新）不会重复插 UserBadge 或重复加分。
    db.flush()
    db.query(m.User).filter(m.User.id == u.id).update({"points": m.User.points}, synchronize_session=False)
    received_claims = db.query(m.Claim).filter_by(donor_id=u.id, status="RECEIVED").all()
    total_received = sum(float(c.total_qty or 0) for c in received_claims)
    earned_codes = {b.code for b in db.query(m.UserBadge).filter_by(user_id=u.id).all()}
    desired = set()
    if received_claims:
        desired.add("FIRST_RELAY")
    if len(received_claims) >= 1 and (u.credit_score or 100) >= 100:
        desired.add("TRUSTED_SHIPPER")
    if total_received >= 100:
        desired.add("HUNDRED_PACKS")
    if len(received_claims) >= 3:
        desired.add("WARMTH_KEEPER")
    prof = db.query(m.VolunteerProfile).filter_by(user_id=u.id, official_status="VERIFIED").first()
    if prof and prof.tasks_done >= 1:
        desired.add("LOCAL_SPROUT")
    if (u.volunteer_hours or 0) >= 20:
        desired.add("HOURS_20")
    added = []
    for b in BADGE_CATALOG:
        if b["code"] in desired and b["code"] not in earned_codes:
            db.add(m.UserBadge(user_id=u.id, **b))
            u.points = (u.points or 0) + 50
            added.append(b["name"])
    return added

def reward_received(db: Session, c: m.Claim, shipment_id=None):
    donor = db.get(m.User, c.donor_id)
    if not donor:
        return None
    conds = [m.Certificate.claim_id == c.id]
    if shipment_id:
        conds.append(m.Certificate.shipment_id == shipment_id)
    existing = db.query(m.Certificate).filter(or_(*conds)).first()
    if existing:
        check_badges_for_user(db, donor)
        return existing
    db.flush()
    db.query(m.User).filter(m.User.id == donor.id).update({m.User.points: func.coalesce(m.User.points, 0) + 80}, synchronize_session=False)
    db.expire_all()
    donor = db.get(m.User, donor.id)
    cert_no = "CERT" + datetime.now().strftime("%Y%m%d") + f"{random.randint(10000, 99999)}"
    while db.query(m.Certificate).filter_by(cert_no=cert_no).first():
        cert_no = "CERT" + datetime.now().strftime("%Y%m%d") + f"{random.randint(10000, 99999)}"
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    verify_code = "".join(random.choice(alphabet) for _ in range(10))
    while db.query(m.Certificate).filter_by(verify_code=verify_code).first():
        verify_code = "".join(random.choice(alphabet) for _ in range(10))
    d = db.get(m.Demand, c.demand_id)
    summary = "、".join(f"{i.get('item_name')}{i.get('qty')}{i.get('unit')}" for i in (c.items or [])[:3])
    cert = m.Certificate(
        user_id=donor.id, cert_no=cert_no, verify_code=verify_code,
        claim_id=c.id, shipment_id=shipment_id,
        demand_title=d.title if d else "应急救灾援助",
        summary=f"已核验签收：{summary}" + (f"，由 {d.org_name} 接收" if d else ""),
    )
    db.add(cert)
    check_badges_for_user(db, donor)
    notify(db, donor.id, "捐赠已签收，电子证书已生成", f"您的物资已完成签收（{summary}），可在“我的成就与证书”下载证书。", "SUCCESS")
    return cert

def _credit_demand_items(db: Session, demand_id, rows, field, cap_received=False):
    if not demand_id or not rows:
        return
    demand_items = db.query(m.DemandItem).filter_by(demand_id=demand_id).all()
    by_id = {di.id: di for di in demand_items}
    name_first = {}
    for di in demand_items:
        name_first.setdefault(di.item_name, di)
    totals = {}
    for r in rows:
        if not isinstance(r, dict) or r.get("__meta__"):
            continue
        q = to_finite_float(r.get("qty", 0), "数量")
        if q <= 0:
            continue
        target = by_id.get(r.get("demand_item_id")) or name_first.get(r.get("item_name"))
        if target:
            totals[target.id] = totals.get(target.id, 0.0) + q
    for di_id, add_q in totals.items():
        di = by_id[di_id]
        cur = float(getattr(di, field, 0) or 0)
        new_val = cur + add_q
        if cap_received:
            rec = float(di.received_qty or 0)
            new_val = min(new_val, max(rec, 0.0))
        setattr(di, field, round(new_val, 2))

def sign_shipment(db: Session, s: m.Shipment, receiver_name: str = "", note: str = ""):
    if s.status == "SIGNED":
        return s
    already_signed_at = bool(s.signed_at)
    now = datetime.now()
    s.signed_at = s.signed_at or now
    s.receiver_name = receiver_name or s.receiver_name or ("需求方接货负责人" if s.delivery_mode == "REDISTRIBUTE" else "接货负责人")
    if s.delivery_mode == "REDISTRIBUTE":
        s.status = "SIGNED"
        s.received_qty = s.total_qty
        s.current_location = s.destination or s.current_location
        s.nodes = (s.nodes or []) + [{
            "time": fmt_dt(now), "location": s.destination, "title": "终端送达签收",
            "description": note or "需求点完成终端签收", "node_type": "signed", "photo": "",
        }]
        if s.demand_id and not already_signed_at:
            _credit_demand_items(db, s.demand_id, s.items or [], "distributed_qty")
        for oo in db.query(m.OutboundOrder).filter_by(shipment_id=s.id).all():
            oo.status = "SIGNED"
            oo.signed_at = s.signed_at
        return s
    s.status = "SIGNED"
    s.received_qty = s.total_qty
    s.current_location = s.destination
    s.nodes = (s.nodes or []) + [{
        "time": fmt_dt(now), "location": s.destination, "title": "到货签收",
        "description": note or f"{s.receiver_name} 完成到货签收，待后续质检入库", "node_type": "signed", "photo": "",
    }]
    if s.claim_id:
        c = db.get(m.Claim, s.claim_id)
        if c and c.status not in ("CANCELLED", "EXPIRED"):
            c.picked_at = c.picked_at or s.signed_at or now
        if c and c.status not in ("CANCELLED", "EXPIRED", "RECEIVED"):
            c.status = "RECEIVED"
            c.received_at = s.signed_at
            reward_received(db, c, shipment_id=s.id)
        elif c and c.status == "RECEIVED":
            reward_received(db, c, shipment_id=s.id)
    if s.demand_id and not already_signed_at:
        _credit_demand_items(db, s.demand_id, s.items or [], "received_qty")
        if s.delivery_mode == "DIRECT":
            _credit_demand_items(db, s.demand_id, s.items or [], "distributed_qty")
    return s

def effective_assignment_status(a: m.VolunteerAssignment, p: m.VolunteerProfile):
    today = date.today().isoformat()
    valid_date = (a.valid_until or "9999-12-31")[:10]
    demand_ok = a.demand_status == "APPROVED" if a.demand_id else a.demand_status in ("NONE", "NOT_REQUIRED")
    if p and p.official_status == "VERIFIED" and a.event_status == "APPROVED" and demand_ok and valid_date >= today:
        return "ACTIVE"
    if a.event_status == "REJECTED" or a.demand_status == "REJECTED":
        return "REJECTED"
    if a.event_status == "REVOKED" or a.demand_status == "REVOKED":
        return "REVOKED"
    if valid_date < today:
        return "EXPIRED"
    return "PENDING"

def volunteer_has_assignment(db: Session, user: m.User, permission: str, demand_id=None, warehouse_id=None):
    # 当前用于明确记录非核心草稿权限；最终过账与审核接口另有严格角色校验
    now_str = date.today().isoformat()
    profiles = db.query(m.VolunteerProfile).filter_by(user_id=user.id, official_status="VERIFIED").all()
    pids = [p.id for p in profiles]
    if not pids:
        return False
    rows = db.query(m.VolunteerAssignment).filter(m.VolunteerAssignment.user_id == user.id, m.VolunteerAssignment.role_package == permission).all()
    for a in rows:
        if demand_id and a.demand_id and a.demand_id != demand_id:
            continue
        if effective_assignment_status(a, db.get(m.VolunteerProfile, a.volunteer_id)) == "ACTIVE":
            if (a.valid_until or "9999-12-31")[:10] >= now_str:
                return True
    return False

def stock_rows(db: Session, warehouse_id=None):
    q = db.query(m.Inventory)
    if warehouse_id:
        q = q.filter_by(warehouse_id=int(warehouse_id))
    rows = q.order_by(m.Inventory.warehouse_id, m.Inventory.expiry_date, m.Inventory.item_name).all()
    names = {w.id: w.name for w in db.query(m.Warehouse).all()}
    result = []
    for r in rows:
        result.append({
            "id": r.id, "warehouse_id": r.warehouse_id, "warehouse_name": names.get(r.warehouse_id, ""),
            "item_name": r.item_name, "sku": r.sku, "category": r.category, "batch_no": r.batch_no,
            "expiry_date": r.expiry_date, "quality_status": r.quality_status, "designation": r.designation,
            "quantity": r.quantity or 0, "reserved_qty": r.reserved_qty or 0,
            "available_qty": max((r.quantity or 0) - (r.reserved_qty or 0), 0) if r.quality_status == "QUALIFIED" else 0,
            "unit": r.unit, "location_code": r.location_code,
        })
    return result

def overview_stats(db: Session, event_id=None):
    expire_due_claims(db)
    dq = db.query(m.Demand).filter(m.Demand.status.in_(VALID_DEMAND_FOR_STATS))
    if event_id:
        dq = dq.filter(m.Demand.event_id == int(event_id))
    demands = dq.all()
    dids = {d.id for d in demands}
    items = db.query(m.DemandItem).filter(m.DemandItem.demand_id.in_(dids or {0})).all()
    required = sum(float(i.approved_qty or 0) for i in items)
    received = sum(float(i.received_qty or 0) for i in items)
    inbound = sum(float(i.inbound_qty or 0) for i in items)
    distributed = sum(float(i.distributed_qty or 0) for i in items)

    sq = db.query(m.Shipment).filter(m.Shipment.status.in_(("IN_TRANSIT", "ARRIVED", "SIGNED", "EXCEPTION")), m.Shipment.delivery_mode != "REDISTRIBUTE", m.Shipment.demand_id.in_(dids or {0}))
    if event_id:
        sq = sq.filter(m.Shipment.event_id == int(event_id))
    shipments_all = sq.all()
    shipped = sum(float(s.total_qty or 0) for s in shipments_all)
    in_transit = sum(float(s.total_qty or 0) for s in shipments_all if s.status in ("IN_TRANSIT", "ARRIVED", "EXCEPTION"))

    if event_id:
        current_stock = sum(max(float(i.inbound_qty or 0) - float(i.distributed_qty or 0), 0) for i in items)
    else:
        current_stock = sum(float(r.quantity or 0) for r in db.query(m.Inventory).all())

    cq = db.query(m.Claim).filter(m.Claim.status != "CANCELLED", m.Claim.demand_id.in_(dids or {0}))
    claims = cq.all()
    active_claims = [c for c in claims if c.status in ACTIVE_CLAIM_STATUSES]
    unshipped_claims = [c for c in claims if c.status == "PENDING_SHIPMENT"]

    aq = db.query(m.VolunteerAssignment)
    if event_id:
        aq = aq.filter(m.VolunteerAssignment.event_id == int(event_id))
    assignments = aq.all()
    active_vols = set()
    for a in assignments:
        p = db.get(m.VolunteerProfile, a.volunteer_id)
        if effective_assignment_status(a, p) == "ACTIVE":
            active_vols.add(a.user_id)
    vol_hours = db.query(func.sum(m.User.volunteer_hours)).scalar() or 0

    ev_cnt_q = db.query(m.Event).filter_by(status="ACTIVE")
    if event_id:
        ev_cnt_q = ev_cnt_q.filter(m.Event.id == int(event_id))
    cards = {
        "active_demands": sum(1 for d in demands if d.status in ("PUBLISHED", "PAUSED")),
        "published_events": ev_cnt_q.count(),
        "fulfillment_rate": round(min(received / required * 100, 100), 1) if required else 0,
        "required_qty": round(required, 0),
        "received_qty": round(received, 0),
        "inbound_qty": round(inbound, 0),
        "current_stock": round(current_stock, 0),
        "current_stock_label": "事件需求口径在库量（入库−分发）" if event_id else "全库账面结存（含期初储备）",
        "in_transit_qty": round(in_transit, 0),
        "distributed_qty": round(distributed, 0),
        "shipped_qty": round(shipped, 0),
        "waybill_people": len({c.donor_id for c in claims if c.waybill_no}),
        "active_claim_people": len({c.donor_id for c in active_claims}),
        "expired_claims": sum(1 for c in claims if c.status == "EXPIRED"),
        "volunteers_active": len(active_vols),
        "volunteer_hours": round(float(vol_hours), 1),
    }
    per_demand_stats = [demand_stats_for(db, d)[0] for d in demands]
    funnel = {
        "total_claim_people": sum(s["total_claim_people"] for s in per_demand_stats),
        "unshipped_people": sum(s["unshipped_people"] for s in per_demand_stats),
        "waybill_people": sum(s["waybill_people"] for s in per_demand_stats),
        "received_people": sum(s["received_people"] for s in per_demand_stats),
        "active_people": sum(s["active_claim_people"] for s in per_demand_stats),
        "expired_count": sum(s["expired_count"] for s in per_demand_stats),
        "basis": "人次（同一捐赠人在不同需求分别计数；每个需求内部按人去重）",
    }
    cards["active_claim_people"] = funnel["active_people"]
    cards["waybill_people"] = funnel["waybill_people"]

    today = date.today()
    trend = []
    day_start = datetime.combine(today - timedelta(days=13), datetime.min.time())
    claim_rows = db.query(m.Claim.created_at, m.Claim.total_qty).filter(m.Claim.status != "CANCELLED", m.Claim.created_at >= day_start)
    ship_rows = db.query(m.Shipment.created_at, m.Shipment.signed_at, m.Shipment.status, m.Shipment.total_qty).filter(m.Shipment.delivery_mode != "REDISTRIBUTE")
    dist_rows = db.query(m.OutboundOrder.shipped_at, m.OutboundOrder.signed_at, m.OutboundOrder.status, m.OutboundOrder.items).filter(m.OutboundOrder.shipped_at >= day_start, m.OutboundOrder.status.in_(("SHIPPED", "SIGNED")))
    if event_id:
        claim_rows = claim_rows.filter(m.Claim.demand_id.in_(dids or {0}))
        ship_rows = ship_rows.filter(m.Shipment.event_id == int(event_id))
        dist_rows = dist_rows.filter(m.OutboundOrder.demand_id.in_(dids or {0}))
    claims_14 = claim_rows.all()
    ships_14 = ship_rows.filter(m.Shipment.created_at >= day_start).all()
    signed_14 = db.query(m.Shipment.signed_at, m.Shipment.total_qty).filter(m.Shipment.signed_at >= day_start, m.Shipment.delivery_mode != "REDISTRIBUTE")
    if event_id:
        signed_14 = signed_14.filter(m.Shipment.event_id == int(event_id))
    signed_14 = signed_14.all()
    dist_14 = dist_rows.all()
    buckets = {(today - timedelta(days=i)).isoformat(): {"claimed": 0.0, "shipped": 0.0, "received": 0.0, "distributed": 0.0} for i in range(13, -1, -1)}
    for created_at, total in claims_14:
        if created_at and created_at.date().isoformat() in buckets:
            buckets[created_at.date().isoformat()]["claimed"] += float(total or 0)
    for created_at, signed_at, st, total in ships_14:
        if created_at and created_at.date().isoformat() in buckets:
            buckets[created_at.date().isoformat()]["shipped"] += float(total or 0)
    for signed_at, total in signed_14:
        if signed_at and signed_at.date().isoformat() in buckets:
            buckets[signed_at.date().isoformat()]["received"] += float(total or 0)
    for shipped_at, signed_at, st, o_items in dist_14:
        if shipped_at and shipped_at.date().isoformat() in buckets:
            qty = sum(float(r.get("qty", 0)) for r in (o_items or []) if not r.get("__meta__"))
            buckets[shipped_at.date().isoformat()]["distributed"] += qty
    for i in range(13, -1, -1):
        dt = today - timedelta(days=i)
        b = buckets[dt.isoformat()]
        trend.append({
            "date": dt.strftime("%m-%d"),
            "claimed": round(b["claimed"]),
            "shipped": round(b["shipped"]),
            "received": round(b["received"]),
            "distributed": round(b["distributed"]),
        })

    cat_map = {}
    for i in items:
        cat_map[i.category] = cat_map.get(i.category, 0) + float(i.approved_qty or 0)
    category_distribution = [{"name": k, "value": round(v, 0)} for k, v in sorted(cat_map.items(), key=lambda kv: -kv[1])]

    bearer_map = {}
    for d in demands:
        bearer_map[d.cost_bearer or "未标记"] = bearer_map.get(d.cost_bearer or "未标记", 0) + 1
    cost_bearers = [{"name": k, "value": v} for k, v in bearer_map.items()]

    pr_q = db.query(m.Demand).filter(m.Demand.status.in_(("PENDING_REVIEW", "PENDING_APPROVAL")))
    if event_id:
        pr_q = pr_q.filter_by(event_id=int(event_id))
    pending_review = pr_q.count()
    ex_open_q = db.query(m.LogisticsException).filter_by(status="OPEN")
    if event_id:
        ex_open_q = ex_open_q.filter(m.LogisticsException.shipment_id.in_(db.query(m.Shipment.id).filter(m.Shipment.event_id == int(event_id)).subquery()))
    exceptions_open = ex_open_q.count()
    expiring_claims = [c for c in unshipped_claims if (c.expires_at - datetime.now()).total_seconds() < 6 * 3600]
    alerts = [
        {"level": "warning", "title": f"{len(expiring_claims)} 笔认领将在 6 小时内超时", "detail": "尚未填写运单，系统到期将自动释放且不冲减实物缺口"},
        {"level": "info", "title": f"{pending_review} 条需求等待审核/批复", "detail": "初审与批复分离，紧急通道请优先处理带“特急”标签需求"},
        {"level": "danger", "title": f"{exceptions_open} 起物流异常待闭环", "detail": "含破损短少、外包装受潮或地址协调事项"},
        {"level": "info", "title": "待发货意向不冲减实物缺口", "detail": f"当前 {cards['active_claim_people']} 人参与认领，已填运单 {cards['waybill_people']} 人，请以发运与签收数据为准"},
    ]
    return {
        "cards": cards,
        "trend": trend,
        "category_distribution": category_distribution,
        "funnel": funnel,
        "cost_bearers": cost_bearers,
        "alerts": alerts,
    }
