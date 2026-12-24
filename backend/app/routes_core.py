from datetime import datetime, timedelta, date
import random
import math
import time
import uuid
from fastapi import APIRouter, Depends, HTTPException, Body, Query
from sqlalchemy import or_, func
from sqlalchemy.exc import OperationalError, IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from .database import get_db
from . import models as m
from .auth import (
    hash_password, verify_password, make_token, user_to_dict, get_current_user,
    get_optional_user, require_roles, has_role, is_volunteer_only, add_audit, notify,
)
from .services import (
    COST_BEARERS, ROLE_PACKAGES, expire_due_claims, demand_to_dict, claim_to_dict,
    shipment_to_dict, sign_shipment, overview_stats, parse_dt, fmt_dt, demand_stats_for,
    volunteer_has_assignment, to_finite_float, to_int_strict, check_str_fields, mask_name, mask_tracking, PUBLIC_DEMAND_STATUSES,
    transactional_retry, acquire_write_lock,
)
from .exports import export_response
from .action_board import action_board

router = APIRouter(prefix="/api")

ROLE_DEMO_MAP = {
    "donor": "donor",
    "demand": "demand",
    "reviewer": "reviewer",
    "warehouse": "warehouse",
    "volunteer": "volunteer",
    "admin": "admin",
}

@router.post("/auth/demo")
@transactional_retry(attempts=4)
def demo_login(body: dict = Body(default_factory=dict), db: Session = Depends(get_db)):
    role = body.get("role", "donor")
    if not isinstance(role, str):
        raise HTTPException(status_code=400, detail="未知演示角色")
    account = ROLE_DEMO_MAP.get(role)
    if not account:
        raise HTTPException(status_code=400, detail="未知演示角色")
    u = db.query(m.User).filter_by(account=account).first()
    if not u:
        raise HTTPException(status_code=404, detail="演示账号不存在，请初始化种子数据")
    return {"token": make_token(u), "user": user_to_dict(u)}

@router.post("/auth/login")
@transactional_retry(attempts=4)
def login(body: dict = Body(default_factory=dict), db: Session = Depends(get_db)):
    if not isinstance(body.get("account"), str) or not isinstance(body.get("password"), str):
        raise HTTPException(status_code=400, detail="账号或密码不正确")
    account = body["account"].strip()
    password = body["password"]
    u = db.query(m.User).filter(or_(m.User.account == account, m.User.phone == account)).first()
    if not u or not verify_password(password, u.password_hash):
        raise HTTPException(status_code=400, detail="账号或密码不正确")
    add_audit(db, u, "用户登录", "认证", "账号密码登录")
    db.commit()
    return {"token": make_token(u), "user": user_to_dict(u)}

@router.post("/auth/register")
@transactional_retry(attempts=5, duplicate_detail="该手机号已注册，请直接登录")
def register(body: dict = Body(default_factory=dict), db: Session = Depends(get_db)):
    for k in ("name", "phone", "password"):
        if not isinstance(body.get(k), str):
            raise HTTPException(status_code=400, detail="姓名、手机号或密码格式不正确")
    check_str_fields(body, ["role", "org_name", "region"])
    name = body["name"].strip()
    phone = body["phone"].strip()
    password = body["password"]
    role = body.get("role") or "donor"
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="请填写真实姓名或机构联系人姓名")
    if len(phone) < 7:
        raise HTTPException(status_code=400, detail="请填写有效手机号")
    if len(password) < 6:
        raise HTTPException(status_code=400, detail="密码至少 6 位")
    check_str_fields(body, ["region"])
    acquire_write_lock(db)
    if db.query(m.User).filter(or_(m.User.phone == phone, m.User.account == phone)).first():
        raise HTTPException(status_code=400, detail="该手机号已注册，请直接登录")
    role = role if role in ("donor", "demand", "volunteer") else "donor"
    org_name = (body.get("org_name") or "").strip()
    org_id = None
    if role == "demand" and org_name:
        org = db.query(m.Organization).filter_by(name=org_name).first()
        if not org:
            org = m.Organization(name=org_name, type="需求方机构", contact_name=name, contact_phone=phone, region=body.get("region") or "")
            db.add(org)
            db.flush()
        org_id = org.id
    u = m.User(name=name, account=phone, phone=phone, password_hash=hash_password(password), roles=[role], org_id=org_id, org_name=org_name, avatar=name[:1], verified=False)
    db.add(u)
    db.flush()
    add_audit(db, u, "注册账号", "用户", f"注册角色 {role}")
    db.commit()
    return {"token": make_token(u), "user": user_to_dict(u)}

@router.post("/auth/sms-code")
def sms_code(body: dict = Body(default_factory=dict)):
    if not isinstance(body.get("phone"), str):
        raise HTTPException(status_code=400, detail="请填写手机号")
    phone = body["phone"].strip()
    if len(phone) < 7:
        raise HTTPException(status_code=400, detail="请填写手机号")
    return {"dev_code": "246810", "message": "本地演示环境验证码已回显（固定 246810），未发送真实短信"}

@router.get("/auth/me")
def me(user: m.User = Depends(get_current_user)):
    return user_to_dict(user)

@router.get("/meta")
def meta():
    return {
        "categories": ["饮水食品", "生活安置", "医疗防护", "救援装备", "母婴关怀", "照明供电", "其他物资"],
        "units": ["件", "箱", "个", "套", "包", "瓶", "双", "床", "张", "顶", "台", "部", "罐", "条", "片", "组", "份"],
        "urgencies": ["特急", "紧急", "高优先级", "常规"],
        "roles": [
            {"value": "donor", "label": "捐赠方"}, {"value": "demand", "label": "需求方"},
            {"value": "reviewer", "label": "审核/批复员"}, {"value": "warehouse", "label": "仓储人员"},
            {"value": "volunteer", "label": "本地志愿者"}, {"value": "admin", "label": "平台管理员"},
        ],
        "cost_bearers": COST_BEARERS,
        "role_packages": ROLE_PACKAGES,
        "export_types": [
            {"value": "report", "label": "全链路公示报告", "desc": "核心口径汇总、重点需求执行进度与核验二维码"},
            {"value": "action_board", "label": "当前行动视角公示报告", "desc": "按所选行动范围、物资分类与侧重指标生成排行、KPI 与口径说明"},
            {"value": "demands", "label": "需求执行明细", "desc": "批复量、认领人数、填单人数、签收与在途进度"},
            {"value": "logistics", "label": "物流运单明细", "desc": "承运方、运单状态、发收数量与当前位置"},
            {"value": "inventory", "label": "当前库存台账", "desc": "仓库、库位、批次、有效期、质量状态与可用量"},
            {"value": "inbound", "label": "入库流水", "desc": "到货来源、清点人、最终确认责任人与过账时间"},
            {"value": "outbound", "label": "出库分发流水", "desc": "出库批次、终端目的地、确认人与送达状态"},
            {"value": "volunteers", "label": "志愿者授权台账", "desc": "本地身份、线下授权函编号、双级审批与工时"},
        ],
    }

# ---------------- 事件与榜单 ----------------

def event_card(db: Session, e: m.Event):
    ds = db.query(m.Demand).filter(m.Demand.event_id == e.id, m.Demand.status.in_(("PUBLISHED", "PAUSED", "DELISTED", "COMPLETED"))).all()
    req = recv = transit = 0
    for d in ds:
        st, _ = demand_stats_for(db, d)
        req += st["required_qty"]
        recv += st["received_qty"]
        transit += st["in_transit_qty"]
    return {
        "id": e.id, "code": e.code, "title": e.title, "type": e.type, "level": e.level, "region": e.region,
        "occurred_at": fmt_dt(e.occurred_at), "status": e.status, "description": e.description, "image": e.image,
        "heat_score": round(e.heat_score or 0), "demand_count": len(ds), "demand_org_count": len({d.org_id for d in ds}),
        "required_qty": round(req), "received_qty": round(recv), "in_transit_qty": round(transit),
        "received_rate": round(min(recv / req * 100, 100), 1) if req else 0,
        "tags": e.tags or [], "official": bool(e.official),
    }

@router.get("/events")
def list_events(keyword: str = "", status: str = "", db: Session = Depends(get_db)):
    q = db.query(m.Event)
    if status:
        q = q.filter_by(status=status)
    events = q.all()
    rows = [event_card(db, e) for e in events if not keyword or keyword.lower() in (e.title + e.region + e.type).lower()]
    rows.sort(key=lambda r: r["heat_score"], reverse=True)
    for i, r in enumerate(rows):
        r["hot_rank"] = i + 1
    return rows

@router.post("/events")
@transactional_retry(attempts=5)
def create_event(body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "admin")
    if not body.get("title"):
        raise HTTPException(status_code=400, detail="请填写事件名称")
    if not isinstance(body.get("title"), str):
        raise HTTPException(status_code=400, detail="事件名称格式不正确")
    for k in ("level", "region", "description"):
        if body.get(k) is not None and not isinstance(body.get(k), str):
            raise HTTPException(status_code=400, detail=f"{k} 格式不正确")
    if body.get("tags") is not None:
        if not isinstance(body.get("tags"), list) or any(not isinstance(tag, str) for tag in body.get("tags")):
            raise HTTPException(status_code=400, detail="tags 须为字符串数组")
    clean_tags = []
    for tag in (body.get("tags") or []):
        ts = tag.strip()[:30]
        if ts and ts not in clean_tags:
            clean_tags.append(ts)
    clean_tags = clean_tags[:12]
    imgs = {"地震": "/api/assets/event-earthquake.svg", "洪涝": "/api/assets/event-flood.svg", "台风": "/api/assets/event-typhoon.svg", "雪灾": "/api/assets/event-snow.svg"}
    t = body.get("type", "地震")
    if not isinstance(t, str):
        raise HTTPException(status_code=400, detail="事件类型格式不正确")
    e = m.Event(
        code=f"EV{datetime.now().strftime('%y%m%d%H%M%S')}{uuid.uuid4().hex[:4].upper()}", title=body["title"], type=t, level=body.get("level", "Ⅲ级响应"),
        region=body.get("region", ""), occurred_at=parse_dt(body.get("occurred_at")), status="ACTIVE",
        description=body.get("description", ""), image=imgs.get(t, "/api/assets/event-relief.svg"), heat_score=1200,
        official=True, initiator_org_id=user.org_id, initiator_user_id=user.id, tags=clean_tags or ["新建事件"],
    )
    db.add(e)
    db.flush()
    add_audit(db, user, "创建事件", e.code, e.title)
    db.commit()
    return event_card(db, e)

@router.get("/events/{event_id}")
def get_event(event_id: int, db: Session = Depends(get_db)):
    e = db.get(m.Event, event_id)
    if not e:
        raise HTTPException(status_code=404, detail="事件不存在")
    base = event_card(db, e)
    ds = db.query(m.Demand).filter_by(event_id=e.id).all()
    base["demands"] = [demand_to_dict(db, d) for d in ds if d.status in ("PUBLISHED", "PAUSED", "DELISTED", "COMPLETED")]
    whs = []
    for w in db.query(m.Warehouse).all():
        stock = db.query(func.sum(m.Inventory.quantity)).filter_by(warehouse_id=w.id).scalar() or 0
        whs.append({"id": w.id, "name": w.name, "code": w.code, "region": w.region, "type": w.type, "capacity": w.capacity, "used_capacity": w.used_capacity, "address": w.address, "manager_name": w.manager_name, "zones": w.zones, "stock_total": stock})
    base["warehouses"] = whs
    base["stats"] = overview_stats(db, e.id)["cards"]
    return base

@router.get("/rankings")
def rankings(type: str = "hot", date_from: str = "", date_to: str = "", metric: str = "comprehensive", db: Session = Depends(get_db)):
    expire_due_claims(db)
    events = db.query(m.Event).all()
    if type == "date":
        df = dt_to = None
        try:
            if date_from:
                df = date.fromisoformat(date_from[:10])
            if date_to:
                dt_to = date.fromisoformat(date_to[:10])
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式不正确，请使用 YYYY-MM-DD")
        if df and dt_to and df > dt_to:
            raise HTTPException(status_code=400, detail="开始日期不能晚于结束日期")
        if df:
            events = [e for e in events if e.occurred_at and e.occurred_at.date() >= df]
        if dt_to:
            events = [e for e in events if e.occurred_at and e.occurred_at.date() <= dt_to]
    now = datetime.now()
    recent_start = now - timedelta(days=7)
    prior_start = now - timedelta(days=14)
    signed_rows = db.query(m.Shipment.event_id, m.Shipment.signed_at, m.Shipment.total_qty).filter(
        m.Shipment.status == "SIGNED", m.Shipment.signed_at.isnot(None), m.Shipment.delivery_mode != "REDISTRIBUTE",
    ).all()
    recent_map, prior_map = {}, {}
    for eid, sat, qty in signed_rows:
        if sat >= recent_start:
            recent_map[eid] = recent_map.get(eid, 0.0) + float(qty or 0)
        elif sat >= prior_start:
            prior_map[eid] = prior_map.get(eid, 0.0) + float(qty or 0)
    cards = []
    for e in events:
        c = event_card(db, e)
        r_qty, p_qty = recent_map.get(e.id, 0.0), prior_map.get(e.id, 0.0)
        if p_qty > 0:
            pct = round((r_qty - p_qty) / p_qty * 100, 1)
        else:
            pct = 100.0 if r_qty > 0 else 0.0
        c["recent_7d_qty"] = r_qty
        c["growth_pct"] = pct
        c["delta"] = (f"+{pct}%" if (pct > 0 and p_qty > 0) else (f"{pct}%" if pct < 0 else ("新增到货" if r_qty > 0 else "0%")))
        c["trend_text"] = f"近7日签收 {round(r_qty)} 件"
        cards.append(c)
    if metric == "growth":
        cards.sort(key=lambda c: (c["growth_pct"], c["recent_7d_qty"]), reverse=True)
    elif metric == "urgent":
        cards.sort(key=lambda c: (c["required_qty"] - c["received_qty"]), reverse=True)
    elif metric == "fulfillment":
        cards.sort(key=lambda c: c["received_rate"], reverse=True)
    else:
        cards.sort(key=lambda c: (c["heat_score"], c["recent_7d_qty"]), reverse=True)
    items = []
    for i, c in enumerate(cards[:15]):
        if metric == "fulfillment":
            value, unit, subtitle = c["received_rate"], "%", f"{c['demand_org_count']} 家需求方 · 到货 {c['received_qty']} 件"
        elif metric == "urgent":
            value, unit, subtitle = max(0, round(c["required_qty"] - c["received_qty"])), "基准件", f"{c['region']} · 当前实物缺口"
        elif metric == "growth":
            value, unit, subtitle = round(c["recent_7d_qty"]), "件/近7日", f"{c['region']} · 近7日签收量与环比增速"
        else:
            value, unit, subtitle = round(c["heat_score"]), "热度值", f"{c['type']} · {c['region']} · {c['demand_org_count']} 家需求方"
        comp_delta = f"近7日+{round(c['recent_7d_qty'])}件" if c["recent_7d_qty"] > 0 else "近7日0件"
        items.append({
            "rank": i + 1, "id": c["id"], "title": c["title"], "subtitle": subtitle, "value": value, "unit": unit,
            "delta": (c["delta"] if metric == "growth" else (comp_delta if metric == "comprehensive" else c["delta"])),
            "trend": c["trend_text"],
        })
    return {"items": items}

# ---------------- 需求、审核与变更 ----------------

@router.get("/demands")
def list_demands(
    event_id: int = None, status: str = "", keyword: str = "", category: str = "",
    urgency: str = "", sort: str = "default", mine: str = "", manage: str = "",
    user: m.User = Depends(get_optional_user), db: Session = Depends(get_db),
):
    expire_due_claims(db)
    q = db.query(m.Demand)
    if event_id:
        q = q.filter(m.Demand.event_id == event_id)
    manage_flag = str(manage).lower() in ("1", "true", "yes")
    mine_flag = str(mine).lower() in ("1", "true", "yes")
    statuses = [s.strip() for s in status.split(",") if s.strip()] if status else []
    if manage_flag:
        if not user:
            raise HTTPException(status_code=401, detail="请先登录后再查看管理列表")
        if has_role(user, "admin", "reviewer"):
            pass
        elif "demand" in (user.roles or []):
            q = q.filter(or_(m.Demand.org_id == user.org_id, m.Demand.created_by_id == user.id))
        else:
            raise HTTPException(status_code=403, detail="当前角色无权查看非公开需求管理列表")
        if statuses:
            q = q.filter(m.Demand.status.in_(statuses))
    elif mine_flag:
        if not user:
            raise HTTPException(status_code=401, detail="请先登录后再查看我的需求")
        if is_volunteer_only(user):
            q = q.filter(m.Demand.created_by_id == user.id)
        elif "demand" in (user.roles or []) and user.org_id:
            q = q.filter(or_(m.Demand.org_id == user.org_id, m.Demand.created_by_id == user.id))
        elif has_role(user, "admin", "reviewer"):
            pass
        else:
            q = q.filter(m.Demand.created_by_id == user.id)
        if statuses:
            q = q.filter(m.Demand.status.in_(statuses))
    else:
        public_filter = PUBLIC_DEMAND_STATUSES
        if statuses:
            allowed = [s for s in statuses if s in public_filter]
            q = q.filter(m.Demand.status.in_(allowed or ["__NONE__"]))
        else:
            q = q.filter(m.Demand.status.in_(public_filter))
    if urgency:
        q = q.filter_by(urgency=urgency)
    rows = [d for d in q.all() if not keyword or keyword.lower() in (d.title + d.org_name + d.region + (d.code or "")).lower()]
    if category:
        keep = set()
        for it in db.query(m.DemandItem).filter_by(category=category).all():
            keep.add(it.demand_id)
        rows = [d for d in rows if d.id in keep]

    urg_rank = {"特急": 0, "紧急": 1, "高优先级": 2, "常规": 3}
    if sort in ("urgent", "priority"):
        rows.sort(key=lambda d: (urg_rank.get(d.urgency, 9), d.deadline or datetime.max))
    elif sort == "deadline":
        rows.sort(key=lambda d: d.deadline or datetime.max)
    elif sort == "newest":
        rows.sort(key=lambda d: d.created_at or datetime.min, reverse=True)
    result = [demand_to_dict(db, d, viewer=user) for d in rows]
    if sort == "gap":
        result.sort(key=lambda x: -x["stats"]["remaining_gap_qty"])
    elif sort == "hot":
        result.sort(key=lambda x: -x["stats"]["total_claim_people"])
    elif sort == "default":
        result.sort(key=lambda x: (urg_rank.get(x["urgency"], 9) if x["status"] == "PUBLISHED" else 20, -x["stats"]["remaining_gap_qty"]))
    return result

@router.post("/demands")
@transactional_retry(attempts=5)
def create_demand(body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not isinstance(body.get("title"), str):
        raise HTTPException(status_code=400, detail="需求标题格式不正确")
    if not body["title"].strip():
        raise HTTPException(status_code=400, detail="请填写需求标题")
    raw_items = body.get("items") or []
    if not isinstance(raw_items, list):
        raise HTTPException(status_code=400, detail="物资明细格式不正确")
    clean_items = []
    for i in raw_items:
        if not isinstance(i, dict):
            raise HTTPException(status_code=400, detail="物资明细格式不正确")
        check_str_fields(i, ["item_name", "category", "unit", "spec", "packaging_spec"])
        if "item_name" in i and (i["item_name"] is None or not i["item_name"].strip()):
            raise HTTPException(status_code=400, detail="请填写物资名称")
        qty = to_finite_float(i.get("qty", i.get("requested_qty", 0)) or 0, "物资数量")
        if qty > 0:
            clean_items.append((i, qty))
    if not clean_items:
        raise HTTPException(status_code=400, detail="请至少添加一项数量大于 0 的需求物资")
    acquire_write_lock(db)
    event_id = to_int_strict(body.get("event_id") or 1, "事件ID")
    if not db.get(m.Event, event_id):
        raise HTTPException(status_code=404, detail="所属事件不存在")

    is_proxy = bool(body.get("is_proxy")) or is_volunteer_only(user)
    if is_volunteer_only(user):
        # 志愿者只能为有有效 DEMAND_DRAFT 授权的事件提交代报草稿
        active_rows = [a for a in db.query(m.VolunteerAssignment).filter_by(user_id=user.id, role_package="DEMAND_DRAFT").all() if a.event_id == event_id]
        from .services import effective_assignment_status
        ok = any(effective_assignment_status(a, db.get(m.VolunteerProfile, a.volunteer_id)) == "ACTIVE" for a in active_rows)
        if not ok:
            raise HTTPException(status_code=403, detail="代报需求需先具备该事件的官方线下授权与发起方“需求填报协助”审批")
    elif not is_proxy and not has_role(user, "demand"):
        # 普通捐赠人等非需求方角色不能以其他机构名义直接提报正式需求
        req_org_id = body.get("org_id")
        req_org_name = str(body.get("org_name", "")).strip()
        if (req_org_id and to_int_strict(req_org_id, "机构ID") != user.org_id) or (req_org_name and req_org_name != (user.org_name or "")):
            raise HTTPException(status_code=403, detail="非需求方角色提报其他机构需求须勾选“代报协助”（is_proxy=true），并由归属机构确认")
        if req_org_name and not req_org_id and req_org_name != (user.org_name or ""):
            raise HTTPException(status_code=403, detail="非需求方角色提报其他机构需求须勾选“代报协助”（is_proxy=true）")

    org_id = body.get("org_id") or user.org_id
    org_name = body.get("org_name") or user.org_name
    if org_name is not None and not isinstance(org_name, str):
        raise HTTPException(status_code=400, detail="机构名称格式不正确")
    if is_proxy and org_name:
        org = db.query(m.Organization).filter_by(name=org_name).first()
        if not org:
            org = m.Organization(name=org_name, type="需求方机构", contact_name=body.get("contact_name", ""), contact_phone=body.get("contact_phone", ""), region=body.get("region", ""))
            db.add(org)
            db.flush()
        org_id = org.id
    elif not is_proxy and "demand" in (user.roles or []) and not has_role(user, "admin"):
        # 需求方本机构提报强制归属本机构，防止冒名填报
        if user.org_id:
            org_id = user.org_id
            org = db.get(m.Organization, org_id)
            org_name = org.name if org else (user.org_name or org_name)
    if not org_id:
        if org_name:
            org = db.query(m.Organization).filter_by(name=org_name).first()
            org_id = org.id if org else None
        if not org_id:
            org_id = 3
    org_id = to_int_strict(org_id, "机构ID")
    org = db.get(m.Organization, org_id)
    if not org_name:
        org_name = org.name if org else user.name

    submit = bool(body.get("submit"))
    owner_confirmed = (not is_proxy) or has_role(user, "admin") or ("demand" in (user.roles or []) and user.org_id == org_id)
    status = "PENDING_REVIEW" if (submit and owner_confirmed) else "DRAFT"
    code = f"XQ{datetime.now().strftime('%Y%m%d')}{random.randint(100,999)}"
    while db.query(m.Demand).filter_by(code=code).first():
        code = f"XQ{datetime.now().strftime('%Y%m%d')}{random.randint(100,999)}"
    if not code:
        code = f"XQ{uuid.uuid4().hex[:8].upper()}"
    check_str_fields(body, ["region", "address", "contact_name", "contact_phone", "urgency", "delivery_mode", "cost_bearer", "description", "saturation_policy"])
    ttl_hours = to_int_strict(body.get("claim_ttl_hours") or 24, "认领有效期")
    if ttl_hours < 1 or ttl_hours > 720:
        raise HTTPException(status_code=400, detail="认领有效期须在 1–720 小时之间")
    d = m.Demand(
        code=code,
        title=body["title"], event_id=event_id, org_id=org_id, org_name=org_name,
        region=body.get("region", ""), address=body.get("address", body.get("region", "")),
        contact_name=body.get("contact_name", user.name), contact_phone=body.get("contact_phone", user.phone),
        status=status, urgency=body.get("urgency", "紧急"), deadline=parse_dt(body.get("deadline"), datetime.now() + timedelta(days=3)),
        delivery_mode=body.get("delivery_mode", "WAREHOUSE"), cost_bearer=body.get("cost_bearer", COST_BEARERS[0]),
        description=body.get("description", ""), evidence=body.get("evidence") or [{"name": "线上填报承诺说明", "url": "#online-commit"}],
        claim_ttl_hours=ttl_hours, saturation_policy=body.get("saturation_policy", "ALLOW"),
        is_proxy=is_proxy, proxy_by_id=user.id if is_proxy else None, proxy_by_name=user.name if is_proxy else "",
        proxy_owner_confirmed=owner_confirmed, created_by_id=user.id, tags=[body.get("urgency") or "紧急"] + (["志愿代报"] if is_proxy else []),
    )
    db.add(d)
    db.flush()
    for i, qty in clean_items:
        db.add(m.DemandItem(
            demand_id=d.id, item_name=(i.get("item_name") or "应急物资").strip(), category=i.get("category") or "生活安置",
            spec=i.get("spec") or "", unit=i.get("unit") or "件", requested_qty=qty, approved_qty=qty,
            packaging_spec=i.get("packaging_spec") or "", substitute_allowed=bool(i.get("substitute_allowed", True)),
        ))
    db.add(m.DemandLog(demand_id=d.id, action="create", operator_name=user.name, from_status="", to_status=status, comment="代报草稿，待需求方确认" if is_proxy and not owner_confirmed else ("提交需求初审" if submit else "保存需求草稿")))
    add_audit(db, user, "创建需求", d.code, d.title)
    db.commit()
    return demand_to_dict(db, d, detail=True, viewer=user)

def can_manage_demand(user: m.User, d: m.Demand):
    if not user:
        return False
    if has_role(user, "admin"):
        return True
    if is_volunteer_only(user):
        return False
    return ("demand" in (user.roles or []) and user.org_id is not None and user.org_id == d.org_id) or (d.created_by_id == user.id and not d.is_proxy)

@router.get("/demands/{demand_id}")
def get_demand(demand_id: int, user: m.User = Depends(get_optional_user), db: Session = Depends(get_db)):
    expire_due_claims(db)
    d = db.get(m.Demand, demand_id)
    if not d:
        raise HTTPException(status_code=404, detail="需求不存在")
    public_statuses = ("PUBLISHED", "PAUSED", "DELISTED", "COMPLETED")
    if d.status not in public_statuses and not can_manage_demand(user, d) and not (user and (has_role(user, "reviewer") or d.created_by_id == user.id)):
        raise HTTPException(status_code=404, detail="该需求尚未公开或不在您的可查看范围内")
    for _vc_try in range(4):
        try:
            db.query(m.Demand).filter(m.Demand.id == demand_id).update({"view_count": func.coalesce(m.Demand.view_count, 0) + 1}, synchronize_session=False)
            db.commit()
            break
        except OperationalError:
            db.rollback()
            time.sleep(0.05 * (_vc_try + 1))
    db.expire_all()
    d = db.get(m.Demand, demand_id)
    out = demand_to_dict(db, d, detail=True, viewer=user)
    if not can_manage_demand(user, d) if user else True:
        out["contact_phone"] = (d.contact_phone[:3] + "****" + d.contact_phone[-4:]) if d.contact_phone and len(d.contact_phone) >= 7 else ""
    return out

@router.post("/demands/{demand_id}/action")
@transactional_retry(attempts=5)
def demand_action(demand_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    acquire_write_lock(db)
    d = db.get(m.Demand, demand_id)
    if not d:
        raise HTTPException(status_code=404, detail="需求不存在")
    action = body.get("action", "")
    if body.get("comment") is not None and not isinstance(body.get("comment"), str):
        raise HTTPException(status_code=400, detail="comment 格式不正确")
    comment = (body.get("comment") or "").strip()
    payload = body.get("payload") or {}
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="payload 参数格式不正确")
    old_status = d.status

    if action == "owner_confirm":
        if not (has_role(user, "admin") or (user.org_id is not None and user.org_id == d.org_id and "demand" in (user.roles or []))):
            raise HTTPException(status_code=403, detail="仅需求方本机构成员可确认代报草稿")
        if not d.is_proxy:
            raise HTTPException(status_code=400, detail="非代报需求无需归属方确认")
        if d.status not in ("DRAFT", "RETURNED"):
            raise HTTPException(status_code=400, detail="仅草稿或退回补正状态的代报需求可执行归属确认")
        d.proxy_owner_confirmed = True
        if payload.get("submit"):
            d.status = "PENDING_REVIEW"
    elif action == "submit":
        if not (can_manage_demand(user, d) or d.created_by_id == user.id):
            raise HTTPException(status_code=403, detail="无权提交该需求")
        if d.status not in ("DRAFT", "RETURNED"):
            raise HTTPException(status_code=400, detail="仅草稿或退回补正状态的需求可提交初审")
        if d.is_proxy and not d.proxy_owner_confirmed:
            raise HTTPException(status_code=400, detail="代报草稿需先由需求方确认后才能正式提交初审")
        d.status = "PENDING_REVIEW"
    elif action in ("review_pass", "review_return", "review_reject"):
        require_roles(user, "reviewer")
        if d.status != "PENDING_REVIEW":
            raise HTTPException(status_code=400, detail=f"仅待初审状态可执行该审核操作（当前状态 {old_status}）")
        if action == "review_pass":
            if d.is_proxy and not d.proxy_owner_confirmed:
                raise HTTPException(status_code=400, detail="代报需求尚未经需求方本人确认，不能通过初审")
            d.status = "PENDING_APPROVAL"
        elif action == "review_return":
            d.status = "RETURNED"
        else:
            d.status = "REJECTED"
        d.reviewed_by_id = user.id
        d.review_comment = comment or ("初审通过，资料齐全，提交批复" if action == "review_pass" else "请按审核意见补正材料")
    elif action == "approve":
        require_roles(user, "reviewer")
        if d.status != "PENDING_APPROVAL":
            raise HTTPException(status_code=400, detail="仅“待批复”（初审通过后）状态可批复上架")
        approved_qty_override = payload.get("approved_qty")
        if approved_qty_override is not None and to_finite_float(approved_qty_override, "批复数量") <= 0:
            raise HTTPException(status_code=400, detail="批复数量必须大于 0")
        item_changes = payload.get("item_changes") or payload.get("items") or []
        if not isinstance(item_changes, list):
            raise HTTPException(status_code=400, detail="批复明细格式不正确")
        for ch in item_changes:
            if not isinstance(ch, dict):
                raise HTTPException(status_code=400, detail="批复明细项格式不正确")
            if ch.get("id"):
                to_int_strict(ch["id"], "物资明细ID")
            if to_finite_float(ch.get("approved_qty", 0), "批复数量") <= 0:
                raise HTTPException(status_code=400, detail="批复数量必须大于 0")
        d.status = "PUBLISHED"
        d.approved_by_id = user.id
        d_items = db.query(m.DemandItem).filter_by(demand_id=d.id).all()
        for it in d_items:
            if approved_qty_override is not None and len(d_items) == 1:
                it.approved_qty = to_finite_float(approved_qty_override, "批复数量")
            else:
                it.approved_qty = float(it.requested_qty or it.approved_qty or 0)
        for ch in item_changes:
            target = db.get(m.DemandItem, to_int_strict(ch["id"], "物资明细ID")) if ch.get("id") else None
            if target and target.demand_id == d.id:
                target.approved_qty = to_finite_float(ch["approved_qty"], "批复数量")
        d.review_comment = comment or d.review_comment or "批复同意上架募集"
    elif action == "pause":
        if not can_manage_demand(user, d):
            raise HTTPException(status_code=403, detail="无权暂停该需求")
        if d.status != "PUBLISHED":
            raise HTTPException(status_code=400, detail="仅募集中的需求可暂停")
        d.status = "PAUSED"
    elif action == "resume":
        if not can_manage_demand(user, d):
            raise HTTPException(status_code=403, detail="无权恢复该需求")
        if d.status != "PAUSED":
            raise HTTPException(status_code=400, detail="仅“已暂停”状态的需求可恢复上架")
        d.status = "PUBLISHED"
    elif action == "delist":
        if not can_manage_demand(user, d):
            raise HTTPException(status_code=403, detail="无权下架该需求")
        if is_volunteer_only(user):
            raise HTTPException(status_code=403, detail="志愿者不可下架需求")
        if d.status not in ("PUBLISHED", "PAUSED"):
            raise HTTPException(status_code=400, detail="仅募集/履约中或已暂停的需求可下架")
        reason_in = payload.get("reason")
        if reason_in is not None and not isinstance(reason_in, str):
            raise HTTPException(status_code=400, detail="下架原因格式不正确")
        d.status = "DELISTED"
        d.delist_reason = comment or (reason_in or "").strip() or "需求方主动下架，已发运/在途物资继续跟踪接收"
    elif action in ("close",):
        if not can_manage_demand(user, d):
            raise HTTPException(status_code=403, detail="无权关闭该需求")
        if d.status not in ("PUBLISHED", "PAUSED"):
            raise HTTPException(status_code=400, detail="仅募集/履约中或已暂停的需求可关闭归档")
        d.status = "COMPLETED"
    elif action == "request_change":
        if not (can_manage_demand(user, d) or volunteer_has_assignment(db, user, "DEMAND_DRAFT", demand_id=d.id)):
            raise HTTPException(status_code=403, detail="无权为该需求提交变更申请")
        dlog = m.DemandLog(demand_id=d.id, action="request_change", operator_name=user.name, from_status=d.status, to_status=d.status, comment=comment, extra={"status": "PENDING", "type": payload.get("type", "内容调整"), "reason": comment, "payload": payload})
        db.add(dlog)
        add_audit(db, user, "提交需求变更申请", d.code, comment)
        db.commit()
        return demand_to_dict(db, d, detail=True, viewer=user)
    elif action == "approve_change":
        if not can_manage_demand(user, d):
            raise HTTPException(status_code=403, detail="仅需求方负责人或管理员可确认变更")
        pending = [l for l in db.query(m.DemandLog).filter_by(demand_id=d.id, action="request_change").order_by(m.DemandLog.id.asc()).all() if (l.extra or {}).get("status") == "PENDING"]
        if not pending:
            raise HTTPException(status_code=400, detail="没有待确认的变更申请")
        log = pending[-1]
        ex = dict(log.extra or {})
        p = ex.get("payload") or {}
        if not isinstance(p, dict):
            raise HTTPException(status_code=400, detail="变更内容格式不正确")
        if p.get("title") is not None:
            if not isinstance(p["title"], str) or not p["title"].strip():
                raise HTTPException(status_code=400, detail="变更标题格式不正确或为空")
            d.title = p["title"].strip()
        raw_changes = p.get("items") or p.get("item_changes") or []
        if not isinstance(raw_changes, list):
            raise HTTPException(status_code=400, detail="变更明细格式不正确")
        parsed_changes = []
        for ch in raw_changes:
            if not isinstance(ch, dict):
                raise HTTPException(status_code=400, detail="变更明细项格式不正确")
            ch_id = to_int_strict(ch["id"], "物资明细ID") if ch.get("id") else None
            new_qty = None
            if ch.get("approved_qty") is not None:
                new_qty = to_finite_float(ch["approved_qty"], "变更批复数量")
                if new_qty <= 0:
                    raise HTTPException(status_code=400, detail="变更批复数量必须大于 0")
            target = db.get(m.DemandItem, ch_id) if ch_id else None
            if target and target.demand_id == d.id and new_qty is not None:
                if new_qty < max(float(target.received_qty or 0), 0):
                    raise HTTPException(status_code=400, detail=f"物资「{target.item_name}」变更批复数量不能低于累计签收量 {target.received_qty}")
                parsed_changes.append((target, new_qty))
        for target, new_qty in parsed_changes:
            target.approved_qty = new_qty
        ex["status"] = "APPROVED"
        log.extra = ex
        flag_modified(log, "extra")
        # 最新申请批准生效后，同需求更早的待审申请一并标记为已被取代（SUPERSEDED），
        # 防止残留的 PENDING 旧单在后续点击「确认变更」时把刚批准的新标题/批复量回滚覆盖。
        # 仅在全部校验通过并成功应用后执行；校验失败抛 400 回滚，原有 PENDING 状态完全不变。
        for older in pending[:-1]:
            oex = dict(older.extra or {})
            oex["status"] = "SUPERSEDED"
            oex["superseded_by"] = log.id
            older.extra = oex
            flag_modified(older, "extra")
    else:
        raise HTTPException(status_code=400, detail="不支持的流程操作")

    db.add(m.DemandLog(demand_id=d.id, action=action, operator_name=user.name, from_status=old_status, to_status=d.status, comment=comment))
    add_audit(db, user, f"需求操作:{action}", d.code, f"{old_status}->{d.status} {comment}")
    if d.org_id and d.created_by_id and d.created_by_id != user.id:
        notify(db, d.created_by_id, f"需求进度更新：{d.title[:18]}", f"需求 {d.code} 状态由 {old_status} 变为 {d.status}。{comment}", "INFO")
    db.commit()
    return demand_to_dict(db, d, detail=True, viewer=user)

# ---------------- 认领与防超募 ----------------

@router.post("/demands/{demand_id}/claim")
@transactional_retry(attempts=5)
def create_claim(demand_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    expire_due_claims(db)
    acquire_write_lock(db)
    d = db.get(m.Demand, demand_id)
    if not d:
        raise HTTPException(status_code=404, detail="需求不存在")
    if d.status != "PUBLISHED":
        raise HTTPException(status_code=400, detail="该需求当前未处于公开募集状态，暂不能新增认领")
    raw_items = body.get("items") or []
    if not isinstance(raw_items, list):
        raise HTTPException(status_code=400, detail="认领明细格式不正确")
    check_str_fields(body, ["message"])
    d_items = {i.id: i for i in db.query(m.DemandItem).filter_by(demand_id=d.id).all()}
    payload_items = []
    total_qty = 0.0
    for r in raw_items:
        if not isinstance(r, dict):
            raise HTTPException(status_code=400, detail="认领明细格式不正确")
        it = d_items.get(to_int_strict(r.get("item_id", 0), "物资ID"))
        qty = to_finite_float(r.get("qty", 0) or 0, "认领数量")
        if it and qty > 0:
            payload_items.append({"demand_item_id": it.id, "item_name": it.item_name, "qty": qty, "unit": it.unit})
            total_qty += qty
    if not payload_items:
        raise HTTPException(status_code=400, detail="请至少选择一项物资并填写有效数量")

    st_before, _ = demand_stats_for(db, d)
    saturation = st_before["shipment_coverage_rate"] >= 100
    ttl = int(d.claim_ttl_hours or 24)
    code = f"RL{datetime.now().strftime('%m%d%H%M')}{random.randint(100,999)}"
    while db.query(m.Claim).filter_by(code=code).first():
        code = f"RL{datetime.now().strftime('%m%d%H%M')}{random.randint(100,999)}"
    c = m.Claim(
        code=code,
        demand_id=d.id, donor_id=user.id, donor_name=user.name, anonymous=bool(body.get("anonymous")),
        status="PENDING_SHIPMENT", message=body.get("message") or "", items=payload_items, total_qty=total_qty,
        expires_at=datetime.now() + timedelta(hours=ttl),
    )
    db.add(c)
    db.flush()
    user.points = (user.points or 0) + 5
    add_audit(db, user, "提交认领意向", c.code, f"认领 {total_qty}，承诺 {ttl} 小时内填单")
    db.commit()
    out = claim_to_dict(c)
    out.update({
        "demand_title": d.title, "event_title": d.event_id and db.get(m.Event, d.event_id).title or "",
        "demand_delivery_mode": d.delivery_mode, "ttl_hours": ttl, "saturation": saturation,
        "notice": "认领仅代表捐赠意向，不计入已筹到。请在倒计时内填写有效运单号；超时将自动释放并影响信用分。" + ("当前在途与已发运已覆盖需求，您的捐赠属于饱和增援，需求方可能与您协商改配。" if saturation else ""),
    })
    return out

@router.get("/claims")
def list_claims(status: str = "", mine: str = "", demand_id: int = None, user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    expire_due_claims(db)
    q = db.query(m.Claim)
    mine_flag = str(mine).lower() in ("1", "true", "yes")
    if mine_flag or (not has_role(user, "admin", "reviewer", "warehouse", "demand")):
        q = q.filter(m.Claim.donor_id == user.id)
    elif has_role(user, "demand") and not has_role(user, "admin", "reviewer", "warehouse"):
        # has_role 对 admin 恒为 True，不能用其判断「纯需求方机构范围」，否则 admin 会被误按自身 org_id 过滤成空表
        if user.org_id:
            org_dids = [d.id for d in db.query(m.Demand).filter_by(org_id=user.org_id).all()]
            q = q.filter(m.Claim.demand_id.in_(org_dids or [0]))
        else:
            # 未绑定机构（org_id 为空）的需求角色账号不得落入无过滤分支拉取全平台认领与运单号，仅可见本人认领
            q = q.filter(m.Claim.donor_id == user.id)
    if status:
        statuses = [s.strip() for s in status.split(",") if s.strip()]
        q = q.filter(m.Claim.status.in_(statuses))
    if demand_id:
        q = q.filter(m.Claim.demand_id == demand_id)
    rows = q.order_by(m.Claim.created_at.desc()).all()
    demand_titles = {d.id: (d.title, d.delivery_mode) for d in db.query(m.Demand).all()}
    event_titles = {e.id: e.title for e in db.query(m.Event).all()}
    result = []
    for c in rows:
        x = claim_to_dict(c)
        dt = demand_titles.get(c.demand_id, ("", "WAREHOUSE"))
        x["demand_title"] = dt[0]
        x["demand_delivery_mode"] = dt[1]
        ev = db.get(m.Event, db.get(m.Demand, c.demand_id).event_id) if db.get(m.Demand, c.demand_id) else None
        x["event_title"] = ev.title if ev else ""
        sh = db.get(m.Shipment, c.shipment_id) if c.shipment_id else None
        x["shipment_status"] = sh.status if sh else ""
        x["tracking_no"] = c.waybill_no
        result.append(x)
    return result

@router.post("/claims/{claim_id}/ship")
@transactional_retry(attempts=4)
def ship_claim(claim_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    expire_due_claims(db)
    c = db.get(m.Claim, claim_id)
    if not c:
        raise HTTPException(status_code=404, detail="认领记录不存在")
    if c.donor_id != user.id and not has_role(user, "admin"):
        raise HTTPException(status_code=403, detail="仅认领本人可为自己的认领填写运单")
    if c.status == "EXPIRED":
        raise HTTPException(status_code=400, detail="该认领已超时自动释放，无法补填运单；请重新认领新的缺口需求")
    if c.status != "PENDING_SHIPMENT":
        raise HTTPException(status_code=400, detail="该认领已填写运单或已结束，请勿重复提交")
    waybill = str(body.get("waybill_no", "")).strip().replace(" ", "").upper()
    if len(waybill) < 6 or not waybill.isalnum():
        raise HTTPException(status_code=400, detail="请填写至少 6 位、由字母和数字组成的有效运单号")
    check_str_fields(body, ["carrier", "origin"])
    dup = db.query(m.Shipment).filter_by(tracking_no=waybill).filter(m.Shipment.status != "RETURNING").first()
    if dup:
        raise HTTPException(status_code=400, detail=f"运单号 {waybill} 已关联其他发运单（当前状态 {dup.status}），请勿重复使用")
    d = db.get(m.Demand, c.demand_id)
    ev = db.get(m.Event, d.event_id)
    carrier = body.get("carrier") or "顺丰公益专线"
    dest = d.address if d.delivery_mode == "DIRECT" else (db.query(m.Warehouse).first().name if d.event_id == 1 else d.region + "应急接收仓")
    origin = body.get("origin") or (user.locality_region or "捐赠人所在地")
    for attempt in range(4):
        try:
            # 原子 CAS 抢占 PENDING_SHIPMENT -> SHIPPED，立即获取 SQLite 写锁并持有至 commit/rollback，
            # 杜绝并发为同一认领重复创建多张运单、重复加分或重复虚增 waybill_qty。
            claimed = db.query(m.Claim).filter(
                m.Claim.id == claim_id, m.Claim.status == "PENDING_SHIPMENT"
            ).update({"status": "SHIPPED"}, synchronize_session=False)
            if not claimed:
                db.rollback()
                raise HTTPException(status_code=400, detail="该认领已填写运单或已结束，请勿重复提交")
            db.expire_all()
            c = db.get(m.Claim, claim_id)
            d = db.get(m.Demand, c.demand_id)
            ev = db.get(m.Event, d.event_id)
            dup_locked = db.query(m.Shipment).filter_by(tracking_no=waybill).filter(m.Shipment.status != "RETURNING").first()
            if dup_locked:
                raise HTTPException(status_code=400, detail=f"运单号 {waybill} 已关联其他发运单（当前状态 {dup_locked.status}），请勿重复使用")
            now = datetime.now()
            sh = m.Shipment(
                tracking_no=waybill, carrier=carrier, donor_id=c.donor_id, donor_name=c.donor_name,
                claim_id=c.id, demand_id=d.id, event_id=d.event_id, origin=origin, destination=dest,
                delivery_mode=d.delivery_mode, status="WAYBILL_FILLED", items=c.items or [], total_qty=c.total_qty,
                current_location=f"{origin}（运单已填写，待承运方揽收）", eta=now + timedelta(hours=36),
                nodes=[
                    {"time": fmt_dt(c.created_at), "location": origin, "title": "认领意向已提交", "description": "认领意向不计入实物到位，等待填写运单", "node_type": "claim", "photo": ""},
                    {"time": fmt_dt(now), "location": origin, "title": "运单号已填写，等待揽收", "description": f"{carrier} 运单 {waybill} 已录入；揽收扫描后正式进入在途", "node_type": "waybill", "photo": ""},
                ],
                waybill_filled_at=now,
            )
            db.add(sh)
            db.flush()
            c.status = "SHIPPED"
            c.waybill_no = waybill
            c.carrier = carrier
            c.shipment_id = sh.id
            c.shipped_at = now
            user.points = (user.points or 0) + 20
            add_audit(db, user, "填写发运运单", waybill, f"关联认领 {c.code}，待物流揽收")
            notify(db, d.created_by_id, "认领人补充了运单号", f"{c.donor_name} 为需求「{d.title[:16]}」填写运单 {waybill}，当前等待物流揽收。", "INFO")
            db.commit()
            out = shipment_to_dict(sh, d.title, ev.title if ev else "")
            return out
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            db.expire_all()
            time.sleep(0.05 * (attempt + 1))
    raise HTTPException(status_code=400, detail="运单正在并发提交处理中，请刷新后确认状态")

@router.post("/claims/{claim_id}/extend")
@transactional_retry(attempts=5)
def extend_claim(claim_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    expire_due_claims(db)
    acquire_write_lock(db)
    c = db.get(m.Claim, claim_id)
    if not c or (c.donor_id != user.id and not has_role(user, "admin")):
        raise HTTPException(status_code=404, detail="认领记录不存在或无权操作")
    if c.status != "PENDING_SHIPMENT":
        raise HTTPException(status_code=400, detail="仅待发货认领可申请延期")
    if c.extended:
        raise HTTPException(status_code=400, detail="每笔认领仅可申请一次延期，避免长期占用")
    check_str_fields(body, ["reason"])
    reason = (body.get("reason") or "").strip() or "已备货，物流揽收排期延长"
    c.expires_at = c.expires_at + timedelta(hours=24)
    c.extended = True
    c.extension_reason = reason
    d = db.get(m.Demand, c.demand_id)
    notify(db, d.created_by_id, "捐赠人申请认领延期", f"{c.donor_name} 对认领 {c.code} 申请延期 24 小时，原因：{reason}。已留痕，延期后仍未填单将自动释放。", "WARN")
    add_audit(db, user, "认领延期24小时", c.code, reason)
    db.commit()
    out = claim_to_dict(c)
    out["demand_title"] = d.title
    return out

@router.post("/claims/{claim_id}/remind")
@transactional_retry(attempts=4)
def remind_claim(claim_id: int, user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    acquire_write_lock(db)
    c = db.get(m.Claim, claim_id)
    if not c:
        raise HTTPException(status_code=404, detail="认领记录不存在")
    d = db.get(m.Demand, c.demand_id)
    if not (has_role(user, "admin") or (d and user.org_id == d.org_id and "demand" in (user.roles or []))):
        raise HTTPException(status_code=403, detail="仅对应需求方或管理员可发送催填提醒")
    if c.status != "PENDING_SHIPMENT":
        raise HTTPException(status_code=400, detail="该认领已发运或结束，无需催填运单")
    notify(db, c.donor_id, "需求方催填运单提醒", f"您认领的「{d.title[:22]}」距离填单截止较近，请尽快填写运单或申请延期。", "WARN")
    add_audit(db, user, "催填运单提醒", c.code, f"提醒捐赠人 {c.donor_name}")
    db.commit()
    return {"ok": True, "message": "催填提醒已发送至捐赠人站内信"}

@router.post("/claims/{claim_id}/cancel")
@transactional_retry(attempts=4)
def cancel_claim(claim_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(m.Claim, claim_id)
    dm = db.get(m.Demand, c.demand_id) if c else None
    if not c or (c.donor_id != user.id and not has_role(user, "admin") and not (dm and user.org_id and user.org_id == dm.org_id and "demand" in (user.roles or []))):
        raise HTTPException(status_code=404, detail="认领记录不存在或无权取消")
    if c.status != "PENDING_SHIPMENT":
        raise HTTPException(status_code=400, detail="已发运认领不可直接取消，请走物流异常或改配流程")
    check_str_fields(body, ["reason"])
    reason = body.get("reason", "主动取消未发货认领")
    for attempt in range(4):
        try:
            # 原子 CAS 抢占 PENDING_SHIPMENT -> CANCELLED，与 ship_claim 的 CAS 互斥，
            # 防止并发取消覆盖已填好运单的认领状态、留下孤儿在途运单。
            changed = db.query(m.Claim).filter(
                m.Claim.id == claim_id, m.Claim.status == "PENDING_SHIPMENT"
            ).update({"status": "CANCELLED"}, synchronize_session=False)
            if not changed:
                db.rollback()
                raise HTTPException(status_code=400, detail="已发运认领不可直接取消，请走物流异常或改配流程")
            db.expire_all()
            c = db.get(m.Claim, claim_id)
            add_audit(db, user, "取消未发货认领", c.code, reason)
            db.commit()
            db.expire_all()
            c_after = db.get(m.Claim, claim_id)
            out = claim_to_dict(c_after)
            out["demand_title"] = db.get(m.Demand, c_after.demand_id).title
            return out
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            db.expire_all()
            time.sleep(0.05 * (attempt + 1))
    raise HTTPException(status_code=400, detail="认领状态正在并发变更中，请刷新后重试")

# ---------------- 物流追踪与异常 ----------------

def _can_view_shipment_full(db: Session, s: m.Shipment, d, user=None):
    if not user:
        return False
    if has_role(user, "warehouse", "reviewer") or s.donor_id == user.id:
        return True
    if "demand" in (user.roles or []) and d and d.org_id == user.org_id:
        return True
    if is_volunteer_only(user) and s.demand_id and volunteer_has_assignment(db, user, "LOGISTICS_ASSIST", demand_id=s.demand_id):
        return True
    return False

def _scrub_text(text_val, replacements):
    if not text_val:
        return text_val or ""
    out = str(text_val)
    for raw, masked in replacements:
        if raw and masked is not None and str(raw) != str(masked):
            out = out.replace(str(raw), str(masked))
    return out

def shipment_public_dict(db: Session, s: m.Shipment, user=None, reveal_tracking=False):
    d = db.get(m.Demand, s.demand_id) if s.demand_id else None
    ev = db.get(m.Event, s.event_id) if s.event_id else None
    x = shipment_to_dict(s, d.title if d else "", ev.title if ev else "")
    is_anon_donor = bool(s.claim_id and db.query(m.Claim).filter_by(id=s.claim_id, anonymous=True).first())
    can_full = _can_view_shipment_full(db, s, d, user)

    if can_full:
        donor_disp = "匿名捐赠人" if (is_anon_donor and s.donor_id != user.id and not has_role(user, "admin")) else (s.donor_name or "")
    elif not s.donor_id and s.donor_name:
        donor_disp = s.donor_name
    else:
        donor_disp = "匿名捐赠人" if is_anon_donor else mask_name(s.donor_name)
    receiver_disp = (s.receiver_name if can_full else (s.receiver_name[:1] + "**") if s.receiver_name else "") if s.receiver_name else ""

    if not can_full and not reveal_tracking:
        x["tracking_no"] = mask_tracking(s.tracking_no)
    x["donor_name"] = donor_disp
    x["receiver_name"] = receiver_disp
    tracking_for_nodes = s.tracking_no if (can_full or reveal_tracking) else mask_tracking(s.tracking_no)
    repls = [(s.donor_name, donor_disp), (s.receiver_name, receiver_disp), (s.tracking_no, tracking_for_nodes)]
    x["nodes"] = [
        {**n, "title": _scrub_text(n.get("title"), repls), "description": _scrub_text(n.get("description"), repls), "location": _scrub_text(n.get("location"), repls)}
        for n in (s.nodes or []) if isinstance(n, dict)
    ]
    return x

@router.get("/shipments")
def list_shipments(status: str = "", keyword: str = "", demand_id: int = None, user: m.User = Depends(get_optional_user), db: Session = Depends(get_db)):
    q = db.query(m.Shipment)
    if status:
        statuses = [s.strip() for s in status.split(",") if s.strip()]
        q = q.filter(m.Shipment.status.in_(statuses))
    if demand_id:
        q = q.filter(m.Shipment.demand_id == demand_id)
    rows = q.order_by(m.Shipment.created_at.desc()).all()
    kw = (keyword or "").strip().lower()
    if not kw:
        return [shipment_public_dict(db, s, user) for s in rows]
    dmap = {row.id: row for row in db.query(m.Demand).filter(m.Demand.id.in_({s.demand_id for s in rows if s.demand_id} or {0})).all()}
    global_search = has_role(user, "warehouse", "reviewer")
    result = []
    for s in rows:
        d = dmap.get(s.demand_id)
        can_search_no = global_search or (user and s.donor_id == user.id) or bool(user and "demand" in (user.roles or []) and d and d.org_id == user.org_id)
        hay = ((s.tracking_no or "") if can_search_no else "") + (s.carrier or "") + (s.current_location or "") + (d.title if d else "")
        if kw in hay.lower():
            result.append(shipment_public_dict(db, s, user))
    return result

@router.get("/track/samples")
def track_samples(db: Session = Depends(get_db)):
    anon_claim_ids = {row[0] for row in db.query(m.Claim.id).filter_by(anonymous=True).all()}
    pub_dids = {row[0] for row in db.query(m.Demand.id).filter(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES)).all()}
    base_q = db.query(m.Shipment).filter(
        m.Shipment.delivery_mode != "REDISTRIBUTE",
        m.Shipment.demand_id.in_(pub_dids or {0}),
    )
    nos = []
    for group in (("IN_TRANSIT", "ARRIVED"), ("WAYBILL_FILLED", "SIGNED")):
        for s in base_q.filter(m.Shipment.status.in_(group)).order_by(m.Shipment.created_at.desc()).limit(20).all():
            if s.claim_id in anon_claim_ids:
                continue
            if s.tracking_no and s.tracking_no not in nos:
                nos.append(s.tracking_no)
            if len(nos) >= 4:
                break
        if len(nos) >= 4:
            break
    return {"tracking_nos": nos}

@router.get("/track")
def public_track(tracking_no: str = "", db: Session = Depends(get_db)):
    if not tracking_no.strip():
        raise HTTPException(status_code=400, detail="请输入运单号")
    key = tracking_no.strip().upper()
    if len(key) < 6:
        raise HTTPException(status_code=400, detail="请输入至少 6 位完整运单号进行查询")
    rows = db.query(m.Shipment).filter(func.upper(m.Shipment.tracking_no) == key).order_by(m.Shipment.created_at.desc()).all()
    return [shipment_public_dict(db, s, None, reveal_tracking=True) for s in rows]

@router.get("/shipments/{shipment_id}")
def get_shipment(shipment_id: int, user: m.User = Depends(get_optional_user), db: Session = Depends(get_db)):
    s = db.get(m.Shipment, shipment_id)
    if not s:
        raise HTTPException(status_code=404, detail="运单不存在")
    return shipment_public_dict(db, s, user)

@router.post("/shipments/{shipment_id}/nodes")
@transactional_retry(attempts=4)
def add_shipment_node(shipment_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(m.Shipment, shipment_id)
    if not s:
        raise HTTPException(status_code=404, detail="运单不存在")
    # 跟单志愿者或仓库/管理/物流相关角色可更新轨迹，但最终签收仍需仓库/需求方/管理员确认
    ntype = body.get("node_type", "transit")
    if ntype not in ("transit", "arrived", "delivering", "exception", "signed"):
        raise HTTPException(status_code=400, detail="不支持的物流节点类型")
    check_str_fields(body, ["location", "title", "description", "photo", "receiver_name"])
    if ntype == "signed":
        require_roles(user, "warehouse", "demand")
        sd = db.get(m.Demand, s.demand_id) if s.demand_id else None
        if "warehouse" not in (user.roles or []) and not has_role(user, "admin") and (not sd or sd.org_id != user.org_id):
            raise HTTPException(status_code=403, detail="仅该需求所属接收方或接收仓库责任人可确认签收")
    elif is_volunteer_only(user):
        if not volunteer_has_assignment(db, user, "LOGISTICS_ASSIST", demand_id=s.demand_id):
            raise HTTPException(status_code=403, detail="仅已获该需求单“物流跟单协助”授权的志愿者可补录非签收节点")
        if ntype in ("exception",):
            raise HTTPException(status_code=403, detail="异常定性请由物流责任人或平台提交")
    elif not has_role(user, "warehouse"):
        sd = db.get(m.Demand, s.demand_id) if s.demand_id else None
        same_org_demand = bool(sd and sd.org_id == user.org_id and "demand" in (user.roles or []))
        own_shipment_donor = (s.donor_id == user.id and ntype not in ("exception",))
        if not (same_org_demand or own_shipment_donor):
            raise HTTPException(status_code=403, detail="仅关联需求方、仓储责任人或运单所属捐赠人可更新物流轨迹")
    if s.status == "SIGNED" and ntype != "signed":
        raise HTTPException(status_code=400, detail="该运单已签收归档，不能再追加在途节点")
    for attempt in range(6):
        try:
            # 自赋值 UPDATE 立即获取该运单写事务锁（SQLite 持有至 commit/rollback），串行化并发轨迹追加与签收：
            # 既避免 s.nodes JSON 列表读改写互相覆盖丢节点，也确保签收后的 SIGNED 不被并发在途节点覆盖。
            db.query(m.Shipment).filter(m.Shipment.id == shipment_id).update(
                {"status": m.Shipment.status}, synchronize_session=False
            )
            db.expire_all()
            s = db.get(m.Shipment, shipment_id)
            if not s:
                raise HTTPException(status_code=404, detail="运单不存在")
            if s.status == "SIGNED" and ntype != "signed":
                raise HTTPException(status_code=400, detail="该运单已签收归档，不能再追加在途节点")
            now = datetime.now()
            if ntype == "signed":
                sign_shipment(db, s, receiver_name=body.get("receiver_name", "") or user.name, note=body.get("description", ""))
            else:
                node = {
                    "time": fmt_dt(now), "location": body.get("location") or s.current_location or "运输途中",
                    "title": body.get("title") or {"transit": "运输轨迹更新", "arrived": "到达节点", "delivering": "末端派送中"}.get(ntype, "物流动态"),
                    "description": body.get("description", ""), "node_type": ntype, "photo": body.get("photo", ""),
                }
                s.nodes = (s.nodes or []) + [node]
                s.current_location = node["location"]
                has_open_order = db.query(m.LogisticsException).filter_by(shipment_id=s.id, status="OPEN").count() > 0
                if s.claim_id and ntype in ("transit", "delivering", "arrived"):
                    c = db.get(m.Claim, s.claim_id)
                    if c and c.status not in ("CANCELLED", "EXPIRED"):
                        c.picked_at = c.picked_at or now
                if not has_open_order:
                    if s.status == "WAYBILL_FILLED" and ntype in ("transit", "arrived", "delivering"):
                        s.status = "IN_TRANSIT"
                        if s.claim_id:
                            c = db.get(m.Claim, s.claim_id)
                            if c:
                                c.shipped_at = c.shipped_at or now
                    if ntype == "arrived":
                        s.status = "ARRIVED"
                    elif ntype == "delivering":
                        s.status = "IN_TRANSIT"
                if ntype == "exception":
                    ex_qty = 0.0
                    if body.get("qty") is not None and body.get("qty") != "":
                        ex_qty = to_finite_float(body.get("qty"), "异常涉及数量")
                        if ex_qty < 0:
                            raise HTTPException(status_code=400, detail="异常涉及数量不能为负数")
                        if s.total_qty and ex_qty > float(s.total_qty) + 1e-6:
                            raise HTTPException(status_code=400, detail=f"异常涉及数量须不超过发运量 {s.total_qty}")
                    s.status = "EXCEPTION"
                    s.has_exception = True
                    s.exception_type = body.get("title") or s.exception_type or "物流轨迹异常"
                    if not has_open_order:
                        db.add(m.LogisticsException(shipment_id=s.id, type=s.exception_type, qty=ex_qty, description=body.get("description", "") or "轨迹节点上报异常", handler=user.name))
            add_audit(db, user, "更新物流节点", s.tracking_no, f"{ntype} {body.get('title','')}")
            db.commit()
            db.refresh(s)
            return shipment_public_dict(db, s, user)
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            db.expire_all()
            time.sleep(0.05 * (attempt + 1))
    s_after = db.get(m.Shipment, shipment_id)
    if s_after and ntype == "signed" and s_after.status == "SIGNED":
        return shipment_public_dict(db, s_after, user)
    raise HTTPException(status_code=400, detail="物流轨迹正在并发更新，请刷新后重试")

@router.get("/exceptions")
def list_exceptions(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not has_role(user, "warehouse", "demand", "reviewer"):
        raise HTTPException(status_code=403, detail="仅仓储、需求方、审核及管理人员可查看物流异常工单")
    rows = []
    for e in db.query(m.LogisticsException).order_by(m.LogisticsException.created_at.desc()).all():
        sh = db.get(m.Shipment, e.shipment_id)
        rows.append({"id": e.id, "shipment_id": e.shipment_id, "tracking_no": sh.tracking_no if sh else "", "type": e.type, "qty": e.qty, "description": e.description, "status": e.status, "handler": e.handler, "resolution": e.resolution, "created_at": fmt_dt(e.created_at)})
    return rows

@router.post("/shipments/{shipment_id}/exceptions")
@transactional_retry(attempts=5)
def create_exception(shipment_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "warehouse", "demand")
    acquire_write_lock(db)
    s = db.get(m.Shipment, shipment_id)
    if not s:
        raise HTTPException(status_code=404, detail="运单不存在")
    if s.status == "SIGNED":
        raise HTTPException(status_code=400, detail="该运单已完成签收，不可再上报在途物流异常，以免覆盖签收状态导致重复统计或重复发放证书")
    if not has_role(user, "warehouse"):
        sd = db.get(m.Demand, s.demand_id) if s.demand_id else None
        if not sd or sd.org_id != user.org_id:
            raise HTTPException(status_code=403, detail="仅该需求所属接收方或仓储责任人可上报此运单异常")
    qty = to_finite_float(body.get("qty", 0) if body.get("qty") is not None else 0, "异常涉及数量")
    if qty <= 0 or (s.total_qty and qty > float(s.total_qty) + 1e-6):
        raise HTTPException(status_code=400, detail=f"异常涉及数量须大于 0 且不超过发运量 {s.total_qty or 0}")
    check_str_fields(body, ["type", "description"])
    ex_type = body.get("type") or "外包装破损"
    ex_desc = body.get("description") or ""
    ex = m.LogisticsException(shipment_id=s.id, type=ex_type, qty=qty, description=ex_desc, handler=user.name)
    db.add(ex)
    s.has_exception = True
    s.exception_type = ex.type
    s.status = "EXCEPTION"
    s.nodes = (s.nodes or []) + [{"time": fmt_dt(datetime.now()), "location": s.current_location, "title": f"异常上报：{ex_type}", "description": ex_desc, "node_type": "exception", "photo": ""}]
    add_audit(db, user, "上报物流异常", s.tracking_no, ex.description)
    db.commit()
    return shipment_public_dict(db, s, user)

def _restored_shipment_status(s: m.Shipment) -> str:
    if s.signed_at:
        return "SIGNED"
    for n in reversed(s.nodes or []):
        if not isinstance(n, dict):
            continue
        nt = n.get("node_type")
        if nt == "arrived":
            return "ARRIVED"
        if nt in ("transit", "delivering"):
            return "IN_TRANSIT"
    return "WAYBILL_FILLED" if s.tracking_no else "IN_TRANSIT"

@router.post("/exceptions/{exception_id}/resolve")
@transactional_retry(attempts=5)
def resolve_exception(exception_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "warehouse", "demand")
    acquire_write_lock(db)
    ex = db.get(m.LogisticsException, exception_id)
    if not ex:
        raise HTTPException(status_code=404, detail="异常单不存在")
    s = db.get(m.Shipment, ex.shipment_id)
    if not has_role(user, "warehouse"):
        sd = db.get(m.Demand, s.demand_id) if s and s.demand_id else None
        if not sd or sd.org_id != user.org_id:
            raise HTTPException(status_code=403, detail="仅该需求所属接收方或仓储责任人可处理此异常工单")
    if ex.status == "RESOLVED":
        return {"id": ex.id, "status": ex.status, "resolution": ex.resolution}
    check_str_fields(body, ["resolution"])
    ex.status = "RESOLVED"
    ex.resolution = body.get("resolution", "已核实处理并归档")
    ex.handler = user.name
    if s:
        others = db.query(m.LogisticsException).filter(m.LogisticsException.shipment_id == s.id, m.LogisticsException.status == "OPEN", m.LogisticsException.id != ex.id).count()
        if others == 0:
            s.has_exception = False
            if s.status == "EXCEPTION":
                s.status = _restored_shipment_status(s)
    add_audit(db, user, "闭环物流异常", str(exception_id), ex.resolution)
    db.commit()
    return {"id": ex.id, "status": ex.status, "resolution": ex.resolution}

@router.get("/stats/overview")
def stats_overview(event_id: int = None, db: Session = Depends(get_db)):
    return overview_stats(db, event_id)

@router.get("/stats/action-board")
def stats_action_board(scope: str = "platform", event_id: int = None, category: str = "", focus: str = "", db: Session = Depends(get_db)):
    return action_board(db, scope=scope, event_id=event_id, category=category, focus=focus)

@router.get("/exports")
def export_file(
    type: str = "report", format: str = "xlsx", event_id: int = None, cert_no: str = "",
    scope: str = "platform", category: str = "", focus: str = "",
    user: m.User = Depends(get_optional_user), db: Session = Depends(get_db),
):
    public_types = ("report", "demands", "action_board")
    if type not in public_types and not user:
        raise HTTPException(status_code=401, detail="请先登录后再导出内部业务报表")
    if type == "logistics":
        if not has_role(user, "warehouse", "demand", "reviewer"):
            raise HTTPException(status_code=403, detail="当前角色无权单独导出物流运单明细，可导出综合报告查看脱敏汇总")
    elif type not in public_types and type != "certificate":
        if is_volunteer_only(user) or not has_role(user, "warehouse", "demand", "reviewer"):
            raise HTTPException(status_code=403, detail="当前角色无权导出内部仓储流水或志愿者授权台账")
    for _au_try in range(4):
        try:
            add_audit(db, user, "导出公示报表" if type in public_types else "导出报表", type, f"格式 {format}，事件 {event_id or '全部'}，视角 {scope}")
            db.commit()
            break
        except OperationalError:
            db.rollback()
            time.sleep(0.05 * (_au_try + 1))
    return export_response(db, type, format, event_id, cert_no=cert_no or None, user=user, board_params={"scope": scope, "category": category, "focus": focus})
