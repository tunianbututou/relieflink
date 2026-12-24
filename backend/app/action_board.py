from datetime import datetime, timedelta, date
from sqlalchemy import func
from sqlalchemy.orm import Session
from fastapi import HTTPException

from . import models as m
from .services import (
    demand_stats_for, overview_stats, expire_due_claims, stock_rows,
    effective_assignment_status, fmt_dt, PUBLIC_DEMAND_STATUSES, ACTIVE_CLAIM_STATUSES,
)

CATEGORIES = ["饮水食品", "生活安置", "医疗防护", "救援装备", "母婴关怀", "照明供电", "其他物资"]
URGENCY_WEIGHT = {"特急": 4, "紧急": 3, "高优先级": 2, "常规": 1}
URGENCY_STATUS_LABELS = {
    "PUBLISHED": "募集中", "PAUSED": "已暂停", "DELISTED": "已下架", "COMPLETED": "已完成",
}

SCOPE_META = [
    {"value": "platform", "label": "全平台统筹行动", "short": "全平台", "desc": "跨事件、跨品类的整体应急保障大盘"},
    {"value": "event", "label": "事件救援行动", "short": "按事件", "desc": "聚焦单次灾害行动的到位、转化与多方协同"},
    {"value": "category", "label": "专项物资行动", "short": "按品类", "desc": "按饮水、医疗等物资品类追踪专项筹集与缺口"},
    {"value": "focus", "label": "保障侧重专题", "short": "按专题", "desc": "围绕紧急缺口、信用超时、仓储周转、物流风险专项攻坚"},
]

FOCUS_OPTIONS = {
    "platform": [
        {"value": "overall", "label": "综合履约总览", "desc": "均衡呈现批复、签收、在途、库存与终端分发全链路，拒绝用意向认领冲抵实物。"},
        {"value": "urgent", "label": "紧急需求优先", "desc": "优先暴露特急与紧急需求的剩余实物缺口，缺口与紧急度越高的行动排在越前。"},
        {"value": "conversion", "label": "认领转履约提效", "desc": "重点观察“认领意向→填写运单→实际发运”的转化卡点，按待发货意向占用量排序。"},
        {"value": "stock", "label": "仓储与末端分发", "desc": "聚焦已入库但尚未送达终端的需求口径在库量，推动仓库结存尽快转化为末端分发。"},
    ],
    "event": [
        {"value": "response", "label": "应急到位与缺口", "desc": "以实物签收缺口为核心，按剩余缺口大小排序需求，在途中数量单独列示不计入到位。"},
        {"value": "fulfillment", "label": "认领转单跟催", "desc": "聚焦认领了但还没填运单的需求，按待发货意向占用人数排序，定位履约转化堵点。"},
        {"value": "delivery", "label": "末端送达与分发", "desc": "以累计分发/送达量为核心指标，推动入库物资尽快出库送达需求点位。"},
        {"value": "multi_org", "label": "多需求方协同", "desc": "横向对比同一事件下各需求机构的需求规模、到位率与剩余缺口，观察资源分配是否均衡。"},
    ],
    "category": [
        {"value": "gap", "label": "品类缺口攻坚", "desc": "仅统计该品类物资行的批复、签收与缺口（不混入同需求单其他品类），按品类剩余缺口排序。"},
        {"value": "speed", "label": "低到位率先行", "desc": "按品类到位率从低到高排序，优先关注筹集推进最慢的相关需求与在途补充。"},
        {"value": "stock", "label": "库存匹配与周转", "desc": "对照该品类仓库可用库存与需求剩余缺口，按需求口径在库待分发量识别仓内积压。"},
    ],
    "focus": [
        {"value": "urgent_gap", "label": "紧急缺口攻坚", "desc": "跨事件聚合所有“特急/紧急”公开需求，用剩余实物缺口衡量最真实的紧急救助压力。"},
        {"value": "credit_claim", "label": "认领信用与超时", "desc": "把待发货意向占用与超时释放单独摆上桌面，防止“高认领低履约”掩盖真实物资缺口。"},
        {"value": "stock_turn", "label": "仓储周转分发", "desc": "对照各仓账面结存、可用库存、预占量与待确认出入库单，找出库内积压和确认堵点。"},
        {"value": "logistics_risk", "label": "在途与异常风险", "desc": "聚焦尚未签收的在途物资、逾期未达运单与未闭环物流异常，按在途规模定位高风险需求。"},
    ],
}


def _num(v):
    return round(float(v or 0), 2)


def _kpi(key, label, value, unit="", hint="", tone="dark", emphasis=False):
    return {"key": key, "label": label, "value": value, "unit": unit, "hint": hint, "tone": tone, "emphasis": emphasis}


def _demand_item_stats(d: m.Demand, items, claims, shipments, category=None):
    """按可选品类过滤后的物资行计算需求指标，避免多品类需求单把其他品类数量混入专项统计。"""
    scoped_items = [it for it in items if (not category or it.category == category)]
    item_ids = {it.id for it in scoped_items}
    names = {it.item_name for it in scoped_items}

    def match_row(row):
        iid = row.get("demand_item_id")
        if iid in item_ids:
            return True
        return not iid and row.get("item_name") in names

    required = sum(float(it.approved_qty if it.approved_qty is not None else (it.requested_qty or 0)) for it in scoped_items)
    received = sum(float(it.received_qty or 0) for it in scoped_items)
    inbound = sum(float(it.inbound_qty or 0) for it in scoped_items)
    distributed = sum(float(it.distributed_qty or 0) for it in scoped_items)

    claimed = waybill = shipped = in_transit = 0.0
    for c in claims:
        if c.status in ACTIVE_CLAIM_STATUSES:
            for r in (c.items or []):
                if match_row(r):
                    claimed += float(r.get("qty") or 0)
    valid_ships = [s for s in shipments if s.status not in ("RETURNING", "CANCELLED") and s.delivery_mode != "REDISTRIBUTE"]
    for s in valid_ships:
        for r in (s.items or []):
            if not match_row(r):
                continue
            qty = float(r.get("qty") or 0)
            waybill += qty
            if s.status in ("IN_TRANSIT", "ARRIVED", "SIGNED", "EXCEPTION"):
                shipped += qty
            if s.status in ("IN_TRANSIT", "ARRIVED", "EXCEPTION"):
                in_transit += qty

    relevant_claims = []
    for c in claims:
        if not category:
            relevant_claims.append(c)
        else:
            rows = [r for r in (c.items or []) if match_row(r)]
            if rows or (c.status == "EXPIRED" and any((r.get("demand_item_id") in item_ids or r.get("item_name") in names) for r in (c.items or []))):
                relevant_claims.append(c)
    non_cancelled = [c for c in relevant_claims if c.status != "CANCELLED"]
    unshipped_claims = [c for c in relevant_claims if c.status == "PENDING_SHIPMENT"]
    unshipped_claim_qty = sum(
        float(r.get("qty") or 0) for c in unshipped_claims for r in (c.items or []) if match_row(r)
    ) if category else sum(float(c.total_qty or 0) for c in unshipped_claims)

    waybill_donors = {c.donor_id for c in relevant_claims if c.waybill_no and c.status in ("SHIPPED", "RECEIVED")}
    waybill_donors |= {s.donor_id for s in valid_ships if s.donor_id}
    received_donors = {c.donor_id for c in relevant_claims if c.status == "RECEIVED"}
    received_donors |= {s.donor_id for s in valid_ships if s.status == "SIGNED" and s.donor_id}

    return {
        "required_qty": _num(required),
        "received_qty": _num(received),
        "inbound_qty": _num(inbound),
        "distributed_qty": _num(distributed),
        "stock_qty": _num(max(inbound - distributed, 0)),
        "claimed_qty": _num(claimed),
        "waybill_qty": _num(waybill),
        "shipped_qty": _num(shipped),
        "in_transit_qty": _num(in_transit),
        "unshipped_claim_qty": _num(unshipped_claim_qty),
        "remaining_gap_qty": _num(max(required - received, 0)),
        "fulfillment_rate": round(min(received / required * 100, 100), 1) if required else 0.0,
        "waybill_coverage_rate": round(min(waybill / required * 100, 100), 1) if required else 0.0,
        "total_claim_people": len({c.donor_id for c in non_cancelled}),
        "active_claim_people": len({c.donor_id for c in relevant_claims if c.status in ACTIVE_CLAIM_STATUSES}),
        "unshipped_people": len({c.donor_id for c in unshipped_claims}),
        "waybill_people": len(waybill_donors),
        "received_people": len(received_donors),
        "expired_count": sum(1 for c in relevant_claims if c.status == "EXPIRED"),
        "item_count": len(scoped_items),
        "items": scoped_items,
    }


def _precompute_demand_stats(db: Session, demands, category=None):
    dids = {d.id for d in demands}
    all_items = db.query(m.DemandItem).filter(m.DemandItem.demand_id.in_(dids or {0})).all()
    items_by_d = {}
    for it in all_items:
        items_by_d.setdefault(it.demand_id, []).append(it)
    all_claims = db.query(m.Claim).filter(m.Claim.demand_id.in_(dids or {0})).all()
    claims_by_d = {}
    for c in all_claims:
        claims_by_d.setdefault(c.demand_id, []).append(c)
    all_ships = db.query(m.Shipment).filter(m.Shipment.demand_id.in_(dids or {0})).all()
    ships_by_d = {}
    for s in all_ships:
        ships_by_d.setdefault(s.demand_id, []).append(s)

    result = {}
    for d in demands:
        result[d.id] = _demand_item_stats(
            d, items_by_d.get(d.id, []), claims_by_d.get(d.id, []), ships_by_d.get(d.id, []), category=category
        )
    return result


def _funnel_from_stats(stats_list):
    return {
        "total_claim_people": sum(s["total_claim_people"] for s in stats_list),
        "unshipped_people": sum(s["unshipped_people"] for s in stats_list),
        "waybill_people": sum(s["waybill_people"] for s in stats_list),
        "received_people": sum(s["received_people"] for s in stats_list),
        "active_people": sum(s["active_claim_people"] for s in stats_list),
        "expired_count": sum(s["expired_count"] for s in stats_list),
        "basis": "人次（同一捐赠人在不同需求分别计数；每个需求内部按人去重）",
    }


def _category_table(items, stats_map_by_d, demands):
    item_by_d = {}
    for it in items:
        item_by_d.setdefault(it.demand_id, []).append(it)
    cats = []
    seen = set([i.category or "其他物资" for i in items]) | set(CATEGORIES)
    for cat in [c for c in CATEGORIES if c in seen] + sorted(seen - set(CATEGORIES)):
        cat_items = [i for i in items if (i.category or "其他物资") == cat]
        req = sum(float(i.approved_qty or 0) for i in cat_items)
        rec = sum(float(i.received_qty or 0) for i in cat_items)
        inb = sum(float(i.inbound_qty or 0) for i in cat_items)
        dist = sum(float(i.distributed_qty or 0) for i in cat_items)
        d_ids = {i.demand_id for i in cat_items}
        rows_d = [d for d in demands if d.id in d_ids]
        urgent_d = sum(1 for d in rows_d if d.urgency in ("特急", "紧急"))
        cats.append({
            "category": cat,
            "required_qty": _num(req),
            "received_qty": _num(rec),
            "inbound_qty": _num(inb),
            "distributed_qty": _num(dist),
            "stock_qty": _num(max(inb - dist, 0)),
            "in_transit_qty": None,  # 下方由运单明细精确补齐
            "remaining_gap_qty": _num(max(req - rec, 0)),
            "fulfillment_rate": round(min(rec / req * 100, 100), 1) if req else 0,
            "demand_count": len(d_ids),
            "urgent_demand_count": urgent_d,
        })
    return cats


def _fill_category_transit(db, cats, demands, category_filter=None):
    dids = {d.id for d in demands}
    items = db.query(m.DemandItem).filter(m.DemandItem.demand_id.in_(dids or {0})).all()
    by_cat = {}
    for it in items:
        by_cat.setdefault(it.category or "其他物资", {}).setdefault(it.demand_id, set()).add(it.id)
    names_by_cat = {}
    for it in items:
        names_by_cat.setdefault(it.category or "其他物资", {}).setdefault(it.demand_id, set()).add(it.item_name)
    transit = {c["category"]: 0.0 for c in cats}
    ships = db.query(m.Shipment).filter(
        m.Shipment.demand_id.in_(dids or {0}),
        m.Shipment.status.in_(("IN_TRANSIT", "ARRIVED", "EXCEPTION")),
        m.Shipment.delivery_mode != "REDISTRIBUTE",
    ).all()
    for s in ships:
        for r in (s.items or []):
            iid = r.get("demand_item_id")
            matched_cats = []
            for cat, dmap in by_cat.items():
                if (iid and iid in dmap.get(s.demand_id, set())) or (not iid and r.get("item_name") in names_by_cat[cat].get(s.demand_id, set())):
                    matched_cats.append(cat)
            for cat in set(matched_cats):
                if cat in transit:
                    transit[cat] += float(r.get("qty") or 0)
    for c in cats:
        c["in_transit_qty"] = _num(transit.get(c["category"], 0))
    return cats


def _demand_row(d: m.Demand, st: dict, focus_label: str, focus_value, event_titles: dict, max_focus_val: float):
    return {
        "id": d.id,
        "code": d.code,
        "title": d.title,
        "event_id": d.event_id,
        "event_title": event_titles.get(d.event_id, ""),
        "org_id": d.org_id,
        "org_name": d.org_name,
        "region": d.region,
        "status": d.status,
        "status_label": URGENCY_STATUS_LABELS.get(d.status, d.status),
        "urgency": d.urgency,
        "deadline": fmt_dt(d.deadline),
        "cost_bearer": d.cost_bearer,
        "required_qty": st["required_qty"],
        "received_qty": st["received_qty"],
        "in_transit_qty": st["in_transit_qty"],
        "inbound_qty": st["inbound_qty"],
        "distributed_qty": st["distributed_qty"],
        "stock_qty": st["stock_qty"],
        "unshipped_claim_qty": st["unshipped_claim_qty"],
        "unshipped_people": st["unshipped_people"],
        "waybill_people": st["waybill_people"],
        "total_claim_people": st["total_claim_people"],
        "expired_count": st["expired_count"],
        "remaining_gap_qty": st["remaining_gap_qty"],
        "fulfillment_rate": st["fulfillment_rate"],
        "waybill_coverage_rate": st["waybill_coverage_rate"],
        "focus_label": focus_label,
        "focus_value": _num(focus_value) if isinstance(focus_value, (int, float)) else focus_value,
        "focus_bar": round(min(max(float(focus_value or 0), 0) / max_focus_val * 100, 100), 1) if max_focus_val else 0,
    }


def _sort_and_build_rows(demands, stats_map, sort_key, label_fn, value_fn, event_titles, _title=None, _sort_label=None):
    ordered = sorted(demands, key=lambda d: sort_key(d, stats_map[d.id]), reverse=True)
    raw_vals = [float(value_fn(d, stats_map[d.id]) or 0) for d in ordered]
    max_v = max(raw_vals) if raw_vals else 0
    rows = []
    for d in ordered:
        st = stats_map[d.id]
        rows.append(_demand_row(d, st, label_fn(d, st), value_fn(d, st), event_titles, max_v))
    return ordered, rows


def _org_rankings(demands, stats_map, sort_by_gap=True):
    orgs = {}
    for d in demands:
        st = stats_map[d.id]
        key = d.org_id or d.org_name
        o = orgs.setdefault(key, {
            "org_id": d.org_id, "org_name": d.org_name or "未署名需求方", "region": d.region,
            "demand_count": 0, "urgent_count": 0, "required_qty": 0.0, "received_qty": 0.0,
            "in_transit_qty": 0.0, "distributed_qty": 0.0, "remaining_gap_qty": 0.0,
        })
        o["demand_count"] += 1
        if d.urgency in ("特急", "紧急"):
            o["urgent_count"] += 1
        for k in ("required_qty", "received_qty", "in_transit_qty", "distributed_qty", "remaining_gap_qty"):
            o[k] += st[k]
    rows = []
    for o in orgs.values():
        for k in ("required_qty", "received_qty", "in_transit_qty", "distributed_qty", "remaining_gap_qty"):
            o[k] = _num(o[k])
        o["fulfillment_rate"] = round(min(o["received_qty"] / o["required_qty"] * 100, 100), 1) if o["required_qty"] else 0
        rows.append(o)
    rows.sort(key=(lambda x: (-x["remaining_gap_qty"], x["fulfillment_rate"])) if sort_by_gap else (lambda x: (-x["fulfillment_rate"], -x["required_qty"])))
    return rows


def _sum_stats(stats_map):
    vals = list(stats_map.values()) if hasattr(stats_map, "values") else list(stats_map)
    keys = ["required_qty", "received_qty", "inbound_qty", "distributed_qty", "stock_qty", "claimed_qty", "waybill_qty", "shipped_qty", "in_transit_qty", "unshipped_claim_qty", "remaining_gap_qty", "expired_count"]
    out = {k: _num(sum(s[k] for s in vals)) for k in keys}
    out["fulfillment_rate"] = round(min(out["received_qty"] / out["required_qty"] * 100, 100), 1) if out["required_qty"] else 0.0
    return out


def action_board(db: Session, scope: str = "platform", event_id=None, category: str = "", focus: str = "") -> dict:
    expire_due_claims(db)
    if scope not in ("platform", "event", "category", "focus"):
        raise HTTPException(status_code=400, detail="不支持的行动视角 scope，可选 platform、event、category、focus")

    all_events = db.query(m.Event).all()
    event_map = {e.id: e for e in all_events}
    event_titles = {e.id: e.title for e in all_events}
    active_events_sorted = sorted([e for e in all_events if e.status == "ACTIVE"], key=lambda e: -(e.heat_score or 0))
    focus_valid = {o["value"] for o in FOCUS_OPTIONS[scope]}

    # 事件视角若未指定事件，默认定位热度最高的在救援事件；分类视角的 event_id 可选
    if scope == "event":
        if event_id and int(event_id) in event_map:
            event_id = int(event_id)
        elif active_events_sorted:
            event_id = active_events_sorted[0].id
        elif all_events:
            event_id = all_events[0].id
        else:
            raise HTTPException(status_code=404, detail="暂无救援事件可查看")
    elif event_id:
        event_id = int(event_id)

    ov = overview_stats(db, event_id if scope in ("platform", "event") else None)

    # 分类视角先算各分类概览卡片（基于当前事件过滤范围，保证切换分类时卡片可横向比较）
    base_dq = db.query(m.Demand).filter(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES))
    if event_id and scope in ("category",):
        base_dq = base_dq.filter(m.Demand.event_id == int(event_id))
    elif event_id and scope == "focus":
        base_dq = base_dq.filter(m.Demand.event_id == int(event_id))

    board_title = scope_subtitle = emphasis_title = emphasis_desc = ""
    scope_label = next(s["label"] for s in SCOPE_META if s["value"] == scope)
    action_tags = [scope_label]
    caliber_notes = [
        "累计收到/已签收仅统计完成到货签收的实物数量；待发货认领意向不计入到位率。",
        "在途中指已有发运记录但尚未完成签收的物资数量，不能当作已到手物资。",
    ]
    kpis = []
    ranking_title = ranking_sort_label = ""
    rankings = []
    org_rankings = []
    org_rank_title = ""
    warehouse_rows = []
    warehouse_mode = ""
    warehouse_title = ""
    extra_chart = None
    category_cards = []
    category_table = []
    trend = ov["trend"]
    category_distribution = ov["category_distribution"]
    funnel = ov["funnel"]
    cost_bearers = ov["cost_bearers"]
    cards = dict(ov["cards"])
    event_info = None
    demands = []
    alerts = ov["alerts"]

    if scope in ("platform", "event"):
        dq = db.query(m.Demand).filter(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES))
        if scope == "event":
            dq = dq.filter(m.Demand.event_id == int(event_id))
            e = event_map[event_id]
            cards_base = {
                "event_id": e.id, "code": e.code, "title": e.title, "type": e.type, "level": e.level,
                "region": e.region, "occurred_at": fmt_dt(e.occurred_at), "status": e.status,
                "description": e.description, "image": e.image, "heat_score": round(e.heat_score or 0),
                "tags": e.tags or [], "official": bool(e.official),
            }
        demands = dq.all()
        stats_map = _precompute_demand_stats(db, demands)
        # 事件视角库存用该事件需求口径结存（入库-分发），避免把全库期初储备混入单一事件
        if scope == "event":
            cards["current_stock"] = _num(sum(s["stock_qty"] for s in stats_map.values()))
            cards["current_stock_label"] = "事件需求口径在库量（入库−分发）"
        sums = _sum_stats(stats_map)
        funnel = _funnel_from_stats(list(stats_map.values()))
        totals = {
            **sums,
            "active_demands": sum(1 for d in demands if d.status in ("PUBLISHED", "PAUSED")),
            "org_count": len({d.org_id for d in demands if d.org_id}),
            "urgent_demands": sum(1 for d in demands if d.urgency in ("特急", "紧急")),
            "urgent_gap": _num(sum(s["remaining_gap_qty"] for d, s in zip(demands, [stats_map[d.id] for d in demands]) if d.urgency in ("特急", "紧急"))),
        }
        cards.update({
            "required_qty": sums["required_qty"], "received_qty": sums["received_qty"],
            "distributed_qty": sums["distributed_qty"], "inbound_qty": sums["inbound_qty"],
            "fulfillment_rate": sums["fulfillment_rate"],
            "waybill_people": funnel["waybill_people"], "active_claim_people": funnel["active_people"],
            "expired_claims": sums["expired_count"],
        })

        items = db.query(m.DemandItem).filter(m.DemandItem.demand_id.in_({d.id for d in demands} or {0})).all()
        cat_rows = _category_table(items, stats_map, demands)
        cat_rows = _fill_category_transit(db, cat_rows, demands)
        category_table = cat_rows

        if scope == "platform":
            active_focus = focus if focus in focus_valid else "overall"
            board_title = "全平台救灾物资统筹行动"
            board_subtitle = "跨灾害事件、跨物资品类的统一履约大盘；通过侧重切换观察缺口、转化或仓储周转。"
            action_tags.append("全部公开事件")
            kpis = [
                _kpi("fulfillment_rate", "实物到位率", totals["fulfillment_rate"], "%", f"已签收 {totals['received_qty']:,.0f} / 批复 {totals['required_qty']:,.0f}", "green", active_focus in ("overall",)),
                _kpi("received_qty", "累计收到（已签收）", totals["received_qty"], "单位", "唯一计入实物到位率的口径", "green", active_focus == "overall"),
                _kpi("remaining_gap", "剩余实物缺口", totals["remaining_gap_qty"], "单位", "批复量 − 已签收实物", "orange", active_focus in ("overall", "urgent")),
                _kpi("urgent_gap", "紧急/特急剩余缺口", totals["urgent_gap"], "单位", f"覆盖 {totals['urgent_demands']} 个特急/紧急需求", "orange", active_focus == "urgent"),
                _kpi("in_transit", "当前在途中", totals["in_transit_qty"], "单位", "已发运未签收，不计入到位", "blue", active_focus in ("conversion", "overall")),
                _kpi("unshipped_claim", "待发货意向占用", totals["unshipped_claim_qty"], "单位", f"{funnel['unshipped_people']} 人尚未填运单", "orange", active_focus == "conversion"),
                _kpi("stock_qty", "需求口径在库待分发", totals["stock_qty"], "单位", "累计入库 − 累计分发", "blue", active_focus == "stock"),
                _kpi("distributed", "累计送达/分发", totals["distributed_qty"], "单位", "已出库调拨或送达点位", "purple", active_focus == "stock"),
            ]
            # 每个视角固定展示 6 张 KPI，把当前侧重相关指标排到前面并高亮
            focus_order = {
                "overall": ["fulfillment_rate", "received_qty", "in_transit", "distributed", "urgent_gap", "unshipped_claim"],
                "urgent": ["urgent_gap", "remaining_gap", "fulfillment_rate", "in_transit", "received_qty", "unshipped_claim"],
                "conversion": ["unshipped_claim", "fulfillment_rate", "in_transit", "received_qty", "remaining_gap", "urgent_gap"],
                "stock": ["stock_qty", "distributed", "received_qty", "in_transit", "fulfillment_rate", "remaining_gap"],
            }[active_focus]
            kmap = {k["key"]: k for k in kpis}
            kpis = [kmap[k] for k in focus_order]
            for k in kpis:
                k["emphasis"] = k["key"] in {
                    "overall": ("fulfillment_rate", "received_qty"),
                    "urgent": ("urgent_gap", "remaining_gap"),
                    "conversion": ("unshipped_claim",),
                    "stock": ("stock_qty", "distributed"),
                }[active_focus]

            sort_cfg = {
                "overall": (lambda d, s: s["remaining_gap_qty"], lambda d, s: "剩余缺口", lambda d, s: s["remaining_gap_qty"], "需求履约与剩余缺口榜", "按剩余实物缺口从高到低"),
                "urgent": (lambda d, s: (URGENCY_WEIGHT.get(d.urgency, 1), s["remaining_gap_qty"]), lambda d, s: f"{d.urgency}·剩余缺口", lambda d, s: s["remaining_gap_qty"], "紧急行动优先攻坚榜", "按紧急等级（特急优先）+ 剩余缺口排序"),
                "conversion": (lambda d, s: s["unshipped_claim_qty"], lambda d, s: "待发货意向占用", lambda d, s: s["unshipped_claim_qty"], "认领转化卡点跟催榜", "按未填运单的意向占用量从高到低（认领多≠到货多）"),
                "stock": (lambda d, s: s["stock_qty"], lambda d, s: "在库待分发量", lambda d, s: s["stock_qty"], "仓内结存待分发榜", "按需求口径在库量（累计入库−累计分发）排序"),
            }[active_focus]
            _, rankings = _sort_and_build_rows(demands, stats_map, *sort_cfg[:3], event_titles, sort_cfg[3])
            ranking_title, ranking_sort_label = sort_cfg[3], sort_cfg[4]
            _lbl, emphasis_desc = next((o["label"], o["desc"]) for o in FOCUS_OPTIONS["platform"] if o["value"] == active_focus)
            emphasis_title = "当前侧重：" + _lbl
            extra_chart = {
                "title": "各品类批复 vs 已签收 vs 剩余缺口",
                "subtitle": "单位：物资数量（各品类计量单位不同，按数量汇总对比结构）",
                "type": "bar", "x": [c["category"] for c in category_table],
                "series": [
                    {"name": "批复量", "data": [c["required_qty"] for c in category_table], "color": "#9fbcc2"},
                    {"name": "已签收", "data": [c["received_qty"] for c in category_table], "color": "#176b63"},
                    {"name": "剩余缺口", "data": [c["remaining_gap_qty"] for c in category_table], "color": "#e9783d"},
                ],
            }

        else:  # event
            active_focus = focus if focus in focus_valid else "response"
            e = event_map[event_id]
            cards_base["demand_count"] = len(demands)
            cards_base["demand_org_count"] = len({d.org_id for d in demands if d.org_id})
            cards_base["required_qty"] = sums["required_qty"]
            cards_base["received_qty"] = sums["received_qty"]
            cards_base["in_transit_qty"] = sums["in_transit_qty"]
            cards_base["received_rate"] = sums["fulfillment_rate"]
            event_info = cards_base
            board_title = e.title
            board_subtitle = f"{e.region} · {e.type} · {e.level} · {cards_base['occurred_at'][:10]} 发生 · 共 {len({d.org_id for d in demands if d.org_id})} 家需求机构协同"
            action_tags += [e.region or "救灾现场", f"{len(demands)} 条公开需求", f"{cards_base['demand_org_count']} 家需求方"]
            kpis = [
                _kpi("fulfillment_rate", "本事件实物到位率", sums["fulfillment_rate"], "%", f"已签收 {sums['received_qty']:,.0f} / 批复 {sums['required_qty']:,.0f}", "green", True),
                _kpi("remaining_gap", "本事件剩余实物缺口", sums["remaining_gap_qty"], "单位", "批复 − 已签收，未填单意向不抵扣", "orange", active_focus in ("response", "multi_org")),
                _kpi("in_transit", "在途实物数量", sums["in_transit_qty"], "单位", "已发运未签收", "blue", active_focus == "response"),
                _kpi("unshipped_people", "待发货认领人数", funnel["unshipped_people"], "人", f"对应意向占用约 {sums['unshipped_claim_qty']:,.0f} 单位", "orange", active_focus == "fulfillment"),
                _kpi("waybill_people", "已填运单人数", funnel["waybill_people"], "人", f"累计认领意向 {funnel['total_claim_people']} 人次", "dark", active_focus == "fulfillment"),
                _kpi("distributed", "累计送达/分发", sums["distributed_qty"], "单位", f"需求口径在库 {sums['stock_qty']:,.0f}", "purple", active_focus == "delivery"),
                _kpi("stock", "需求口径在库", sums["stock_qty"], "单位", "已验收入库但尚未分发", "blue", active_focus == "delivery"),
                _kpi("orgs", "协同需求机构", cards_base["demand_org_count"], "家", f"覆盖 {len(demands)} 条公开需求", "dark", active_focus == "multi_org"),
            ]
            focus_order = {
                "response": ["fulfillment_rate", "remaining_gap", "in_transit", "unshipped_people", "distributed", "orgs"],
                "fulfillment": ["unshipped_people", "waybill_people", "fulfillment_rate", "remaining_gap", "in_transit", "orgs"],
                "delivery": ["distributed", "stock", "in_transit", "fulfillment_rate", "remaining_gap", "orgs"],
                "multi_org": ["orgs", "fulfillment_rate", "remaining_gap", "in_transit", "distributed", "unshipped_people"],
            }[active_focus]
            kmap = {k["key"]: k for k in kpis}
            kpis = [kmap[k] for k in focus_order]
            emphasis_title, emphasis_desc = next((o["label"], o["desc"]) for o in FOCUS_OPTIONS["event"] if o["value"] == active_focus)
            emphasis_title = "当前侧重：" + emphasis_title

            sort_cfg = {
                "response": (lambda d, s: s["remaining_gap_qty"], lambda d, s: "剩余缺口", lambda d, s: s["remaining_gap_qty"], f"{e.title} · 需求缺口排行", "按剩余实物缺口排序"),
                "fulfillment": (lambda d, s: s["unshipped_people"], lambda d, s: "待发货认领", lambda d, s: s["unshipped_people"], f"{e.title} · 填单跟催排行", "按待发货认领人数（认领未填单）排序，优先跟催"),
                "delivery": (lambda d, s: s["distributed_qty"], lambda d, s: "已送达分发", lambda d, s: s["distributed_qty"], f"{e.title} · 末端分发贡献榜", "按累计送达/分发数量排序"),
                "multi_org": (lambda d, s: (s["fulfillment_rate"], s["remaining_gap_qty"]), lambda d, s: "实物到位率", lambda d, s: s["fulfillment_rate"], f"{e.title} · 需求执行均衡榜", "按实物到位率从高到低对比各机构需求"),
            }[active_focus]
            _, rankings = _sort_and_build_rows(demands, stats_map, *sort_cfg[:3], event_titles, sort_cfg[3])
            # 修正 multi_org 进度条按到位率（满分100）显示
            if active_focus == "multi_org":
                for r in rankings:
                    r["focus_bar"] = r["fulfillment_rate"]
            ranking_title, ranking_sort_label = sort_cfg[3], sort_cfg[4]
            org_rankings = _org_rankings(demands, stats_map, sort_by_gap=(active_focus != "multi_org"))
            org_rank_title = "多需求方机构协同对比"
            extra_chart = {
                "title": "各需求机构：批复量 vs 已签收 vs 剩余缺口",
                "subtitle": "横向观察同一事件内不同需求方的物资到位差异",
                "type": "bar",
                "x": [o["org_name"][:8] for o in org_rankings],
                "series": [
                    {"name": "批复量", "data": [o["required_qty"] for o in org_rankings], "color": "#9fbcc2"},
                    {"name": "已签收", "data": [o["received_qty"] for o in org_rankings], "color": "#176b63"},
                    {"name": "剩余缺口", "data": [o["remaining_gap_qty"] for o in org_rankings], "color": "#e9783d"},
                ],
            }
            if active_focus == "multi_org":
                extra_chart["series"] = [
                    {"name": "实物到位率(%)", "data": [o["fulfillment_rate"] for o in org_rankings], "color": "#176b63"},
                    {"name": "发运覆盖率(%)", "data": [round(min(o["received_qty"] + o["in_transit_qty"], o["required_qty"]) / o["required_qty"] * 100, 1) if o["required_qty"] else 0 for o in org_rankings], "color": "#e9783d"},
                ]
                extra_chart["title"] = "需求机构到位率与发运在途覆盖率对比"
            caliber_notes.insert(1, "本事件库存采用“事件需求口径结存（累计入库−累计分发）”，不混入仓库期初公共储备。")

    elif scope == "category":
        event_dq = db.query(m.Demand).filter(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES))
        if event_id:
            event_dq = event_dq.filter(m.Demand.event_id == int(event_id))
        event_demands = event_dq.all()
        event_items = db.query(m.DemandItem).filter(m.DemandItem.demand_id.in_({d.id for d in event_demands} or {0})).all()

        # 预计算全分类行（不带品类过滤的需求数与指标）
        base_stats_map = _precompute_demand_stats(db, event_demands)
        all_cats = _fill_category_transit(db, _category_table(event_items, base_stats_map, event_demands), event_demands)
        cats_with_data = [c for c in all_cats if c["required_qty"] > 0 or c["category"] in CATEGORIES]
        resolved_cat = category if category in [c["category"] for c in all_cats] else ""
        if not resolved_cat:
            non_empty = [c for c in all_cats if c["required_qty"] > 0]
            resolved_cat = max(non_empty, key=lambda c: c["remaining_gap_qty"])["category"] if non_empty else (CATEGORIES[0] if not category else CATEGORIES[0])
        category_cards = all_cats
        category = resolved_cat
        active_focus = focus if focus in focus_valid else "gap"
        cat_item_ids = {it.id for it in event_items if (it.category or "其他物资") == category}
        demands = [d for d in event_demands if any(i.demand_id == d.id for i in event_items if (i.category or "其他物资") == category)]
        stats_map = _precompute_demand_stats(db, demands, category=category)
        sums = _sum_stats(stats_map)
        funnel = _funnel_from_stats(list(stats_map.values()))

        sr = stock_rows(db)
        cat_stock = [r for r in sr if r["category"] == category]
        available_stock = _num(sum(r["available_qty"] for r in cat_stock))
        reserved_stock = _num(sum(r["reserved_qty"] for r in cat_stock))
        total_stock = _num(sum(r["quantity"] for r in cat_stock))
        warehouse_rows = sorted(cat_stock, key=lambda r: -r["available_qty"])[:24]
        warehouse_mode = "category_stock"
        warehouse_title = f"“{category}”品类在库批次与可调库存（共 {len(cat_stock)} 个批次，展示可用量前 24 条）"

        cat_dist = [{"name": category, "value": sums["required_qty"]}] if sums["required_qty"] else []
        category_distribution = cat_dist
        category_table = [c for c in all_cats if c["category"] == category]
        trend = _category_trend(db, demands, cat_item_ids, [it.item_name for it in event_items if (it.category or "其他物资") == category])

        board_title = f"{category} · 专项物资保障行动" + (f"（{event_map[event_id].title}）" if event_id and event_id in event_map else "")
        board_subtitle = f"聚焦「{category}」品类的专项筹集、签收、在途与仓库可调配批次，不混入同需求单内其他品类数量。"
        action_tags += [f"专项分类：{category}", "仅统计该品类物资行"] + ([f"限定事件：{event_map[event_id].title[:12]}"] if event_id else ["跨全部公开事件"])

        kpis = [
            _kpi("cat_gap", "该品类剩余实物缺口", sums["remaining_gap_qty"], "单位", f"品类批复 {sums['required_qty']:,.0f} − 签收 {sums['received_qty']:,.0f}", "orange", active_focus == "gap"),
            _kpi("cat_received", "该品类累计签收", sums["received_qty"], "单位", f"品类实物到位率 {sums['fulfillment_rate']}%", "green", active_focus in ("gap", "speed")),
            _kpi("cat_rate", "品类实物到位率", sums["fulfillment_rate"], "%", f"覆盖 {len(demands)} 条含该品类的公开需求", "green", active_focus == "speed"),
            _kpi("cat_transit", "该品类在途数量", sums["in_transit_qty"], "单位", "已发运未签收", "blue", active_focus == "speed"),
            _kpi("cat_avail_stock", "该品类仓库可用库存", available_stock, "单位", f"账面结存 {total_stock:,.0f}，已预占 {reserved_stock:,.0f}（合格未预占）", "dark", active_focus == "stock"),
            _kpi("cat_stock", "需求口径在库待分发", sums["stock_qty"], "单位", "已入需求账但尚未分发", "purple", active_focus == "stock"),
            _kpi("cat_inbound", "该品类累计入库", sums["inbound_qty"], "单位", f"累计出库分发 {sums['distributed_qty']:,.0f}", "dark", False),
            _kpi("cat_unshipped", "待发货意向占用", sums["unshipped_claim_qty"], "单位", f"{funnel['unshipped_people']} 人认领该品类未填运单", "orange", False),
        ]
        focus_order = {
            "gap": ["cat_gap", "cat_received", "cat_rate", "cat_transit", "cat_avail_stock", "cat_unshipped"],
            "speed": ["cat_rate", "cat_transit", "cat_gap", "cat_received", "cat_avail_stock", "cat_unshipped"],
            "stock": ["cat_avail_stock", "cat_stock", "cat_gap", "cat_received", "cat_transit", "cat_unshipped"],
        }[active_focus]
        kmap = {k["key"]: k for k in kpis}
        kpis = [kmap[k] for k in focus_order]
        for k in kpis:
            k["emphasis"] = k["key"] in {
                "gap": ("cat_gap",), "speed": ("cat_rate", "cat_transit"), "stock": ("cat_avail_stock", "cat_stock"),
            }[active_focus]

        sort_cfg = {
            "gap": (lambda d, s: s["remaining_gap_qty"], lambda d, s: "品类剩余缺口", lambda d, s: s["remaining_gap_qty"]),
            "speed": (lambda d, s: (s["fulfillment_rate"], -s["in_transit_qty"]), lambda d, s: "品类到位率", lambda d, s: s["fulfillment_rate"]),
            "stock": (lambda d, s: s["stock_qty"], lambda d, s: "在库待分发", lambda d, s: s["stock_qty"]),
        }[active_focus]
        _, rankings = _sort_and_build_rows(demands, stats_map, *sort_cfg[:3], event_titles, sort_cfg[2])
        if active_focus == "speed":
            for r in rankings:
                r["focus_bar"] = r["fulfillment_rate"]
        ranking_title = f"{category}专项 · 需求执行排行"
        ranking_sort_label = {"gap": "按该品类剩余缺口从高到低", "speed": "按该品类实物到位率从低到高（低到位率优先）", "stock": "按该品类需求口径在库待分发量排序"}[active_focus]
        emphasis_title, emphasis_desc = next((o["label"], o["desc"]) for o in FOCUS_OPTIONS["category"] if o["value"] == active_focus)
        emphasis_title = "当前侧重：" + emphasis_title
        org_rankings = _org_rankings(demands, stats_map)
        org_rank_title = f"需求「{category}」的机构缺口分布"
        caliber_notes = [
            f"本页仅汇总「{category}」品类的物资明细行（DemandItem.category）；同一需求单里的其他品类物资不计入上方 KPI。",
            "涉及人数按认领单中是否包含该品类物品归集，存在同一捐赠人认领多品类的重复人次，属于正常口径。",
            "仓库可用库存 = 质量合格且未预占的库存；公共应急池与定向库存均按批次如实展示，未自动冲抵需求缺口。",
        ]

        # 单品名维度：该品类下各物资名称的批复、已签收与剩余缺口 Top
        item_names = sorted({it.item_name for it in event_items if (it.category or "其他物资") == category})
        agg = {}
        for it in event_items:
            if (it.category or "其他物资") != category:
                continue
            a = agg.setdefault(it.item_name, {"req": 0.0, "rec": 0.0})
            a["req"] += float(it.approved_qty or 0)
            a["rec"] += float(it.received_qty or 0)
        top_items = sorted(agg.items(), key=lambda kv: -(kv[1]["req"] - kv[1]["rec"]))[:8]
        extra_chart = {
            "title": f"{category} · 重点单品缺口 TOP {len(top_items)}",
            "subtitle": f"对照该品类仓库可用库存 {available_stock:,.0f} 单位，判断库存能否快速补齐缺口",
            "type": "hbar",
            "x": [k for k, _ in reversed(top_items)] or ["暂无物资明细"],
            "series": [
                {"name": "已签收", "data": [_num(v["rec"]) for _, v in reversed(top_items)] if top_items else [0], "color": "#176b63"},
                {"name": "剩余缺口", "data": [_num(max(v["req"] - v["rec"], 0)) for _, v in reversed(top_items)] if top_items else [0], "color": "#e9783d"},
            ],
            "stack": True,
        }

    else:  # focus 保障侧重专题
        active_focus = focus if focus in focus_valid else "urgent_gap"
        event_filter_note = ""
        if event_id:
            event_filter_note = f"（限定事件：{event_map[event_id].title if event_id in event_map else event_id}）"
        base_demands = db.query(m.Demand).filter(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES)).all()
        if event_id:
            base_demands = [d for d in base_demands if d.event_id == event_id]
        full_stats = _precompute_demand_stats(db, base_demands)
        all_stats_list = list(full_stats.values())
        sums_all = _sum_stats(all_stats_list)
        funnel_all = _funnel_from_stats(all_stats_list)
        trend = overview_stats(db, event_id)["trend"]
        category_distribution = overview_stats(db, event_id)["category_distribution"]
        cost_bearers = overview_stats(db, event_id)["cost_bearers"]

        if active_focus == "urgent_gap":
            demands = [d for d in base_demands if d.urgency in ("特急", "紧急")]
            sub_map = {d.id: full_stats[d.id] for d in demands}
            sums = _sum_stats(sub_map.values())
            funnel = _funnel_from_stats(list(sub_map.values()))
            urgent_only = [d for d in demands if d.urgency == "特急"]
            board_title = "紧急缺口攻坚专题" + event_filter_note
            board_subtitle = "跨事件聚合全部“特急”与“紧急”公开需求，以最真实的未签收缺口指导资源优先投放。"
            action_tags += ["特急 + 紧急需求", f"{len(demands)} 条紧急行动"]
            kpis = [
                _kpi("urgent_gap", "特急/紧急剩余实物缺口", sums["remaining_gap_qty"], "单位", "批复量扣除已签收实物，认领意向不抵扣", "orange", True),
                _kpi("urgent_rate", "紧急需求实物到位率", sums["fulfillment_rate"], "%", f"批复 {sums['required_qty']:,.0f} / 签收 {sums['received_qty']:,.0f}", "green", True),
                _kpi("top_urgent", "其中“特急”需求数", len(urgent_only), "条", f"特急缺口 {_num(sum(sub_map[d.id]['remaining_gap_qty'] for d in urgent_only)):,.0f} 单位", "orange", False),
                _kpi("in_transit", "紧急需求在途量", sums["in_transit_qty"], "单位", "已在路上，到货签收后转为到位", "blue", False),
                _kpi("distributed", "紧急需求已分发", sums["distributed_qty"], "单位", f"需求口径在库 {sums['stock_qty']:,.0f}", "purple", False),
                _kpi("active", "当前在募紧急需求", sum(1 for d in demands if d.status == "PUBLISHED"), "条", f"累计超时释放意向 {funnel['expired_count']} 笔", "dark", False),
            ]
            _, rankings = _sort_and_build_rows(demands, sub_map, lambda d, s: (URGENCY_WEIGHT.get(d.urgency, 1), s["remaining_gap_qty"]), lambda d, s: f"{d.urgency}缺口", lambda d, s: s["remaining_gap_qty"], event_titles)
            ranking_title = "紧急需求缺口攻坚排行榜"
            ranking_sort_label = "特急优先于紧急，同紧急度按剩余缺口降序"
            urgency_rows = [{"name": u, "value": _num(sum(s["remaining_gap_qty"] for d, s in ((d, full_stats[d.id]) for d in base_demands) if d.urgency == u))} for u in ("特急", "紧急", "高优先级", "常规")]
            extra_chart = {
                "title": "各紧急等级剩余实物缺口分布",
                "subtitle": "对比全平台各优先级需求还有多少实物缺口未到位",
                "type": "pie", "data": urgency_rows,
            }
            alerts = [
                {"level": "warning" if sums["remaining_gap_qty"] > 0 else "info", "title": f"紧急需求尚有 {sums['remaining_gap_qty']:,.0f} 单位实物缺口", "detail": f"在途 {sums['in_transit_qty']:,.0f} 单位尚未签收；请勿用待发货认领意向提前冲抵缺口"},
            ] + alerts[:2]

        elif active_focus == "credit_claim":
            demands = [d for d in base_demands if full_stats[d.id]["unshipped_people"] > 0 or full_stats[d.id]["expired_count"] > 0]
            sub_map = {d.id: full_stats[d.id] for d in demands}
            unshipped_claims = db.query(m.Claim).filter(m.Claim.status == "PENDING_SHIPMENT", m.Claim.demand_id.in_({d.id for d in base_demands} or {0})).all()
            soon_exp = sum(1 for c in unshipped_claims if c.expires_at and (c.expires_at - datetime.now()).total_seconds() < 6 * 3600)
            total_non_cancel = db.query(m.Claim).filter(m.Claim.status != "CANCELLED", m.Claim.demand_id.in_({d.id for d in base_demands} or {0})).count()
            expired_total = funnel_all["expired_count"]
            board_title = "认领信用与超时治理专题" + event_filter_note
            board_subtitle = "认领只是善意承诺，填运单和签收才是履约事实；本专题公开意向占用、超时释放与信用转化。"
            action_tags += ["意向占用公开", "超时自动释放"]
            kpis = [
                _kpi("unshipped_people", "待发货认领人数", funnel_all["unshipped_people"], "人", f"意向占用约 {sums_all['unshipped_claim_qty']:,.0f} 单位实物", "orange", True),
                _kpi("unshipped_qty", "待发货意向占用量", sums_all["unshipped_claim_qty"], "单位", "尚未填运单，不计入发运与到位", "orange", True),
                _kpi("soon_exp", "6 小时内临期超时", soon_exp, "笔", "系统到期自动释放，释放需求名额", "dark", False),
                _kpi("expired", "累计超时释放", expired_total, "笔", f"认领单非取消总量 {total_non_cancel} 笔", "purple", False),
                _kpi("conv_rate", "认领→填单人数转化率", round(funnel_all["waybill_people"] / max(funnel_all["total_claim_people"], 1) * 100, 1), "%", f"认领 {funnel_all['total_claim_people']} 人次，填单 {funnel_all['waybill_people']} 人", "green", False),
                _kpi("waybill_people", "已填运单人数", funnel_all["waybill_people"], "人", f"已到货签收 {funnel_all['received_people']} 人", "blue", False),
            ]
            _, rankings = _sort_and_build_rows(demands, sub_map, lambda d, s: (s["unshipped_claim_qty"], s["expired_count"]), lambda d, s: "意向占用量", lambda d, s: s["unshipped_claim_qty"], event_titles)
            ranking_title = "待发货意向占用与超时释放榜"
            ranking_sort_label = "按尚未填运单的意向占用量从高到低，越靠前越需信用跟催"
            status_counts = {}
            for s_row in db.query(m.Claim.status, func.count(m.Claim.id)).filter(m.Claim.demand_id.in_({d.id for d in base_demands} or {0})).group_by(m.Claim.status).all():
                status_counts[s_row[0]] = s_row[1]
            label_map = {"PENDING_SHIPMENT": "待填运单意向", "SHIPPED": "已填单/发运中", "RECEIVED": "已完成签收", "EXPIRED": "超时释放", "CANCELLED": "主动取消"}
            extra_chart = {
                "title": "全部认领单状态分布（单数）",
                "subtitle": "直观对比承诺认领、实际发运、完成签收与超时释放",
                "type": "pie",
                "data": [{"name": label_map.get(k, k), "value": v} for k, v in status_counts.items()],
            }
            alerts = [
                {"level": "warning" if soon_exp else "info", "title": f"{soon_exp} 笔待发货认领将在 6 小时内超时", "detail": f"当前累计超时释放 {expired_total} 笔；超时释放不影响已签收实物，只回收虚占名额"},
            ] + alerts[:2]

        elif active_focus == "stock_turn":
            demands = base_demands
            sub_map = full_stats
            sr = stock_rows(db)
            warehouses = db.query(m.Warehouse).all()
            inb_pending = db.query(m.InboundOrder).filter(m.InboundOrder.status == "PENDING_CONFIRM").all()
            outb = db.query(m.OutboundOrder).filter(m.OutboundOrder.status.in_(("PENDING_CONFIRM", "SHIPPED"))).all()
            total_qty = _num(sum(r["quantity"] for r in sr))
            avail_qty = _num(sum(r["available_qty"] for r in sr))
            res_qty = _num(sum(r["reserved_qty"] for r in sr))
            warehouse_rows = []
            for w in warehouses:
                w_stocks = [r for r in sr if r["warehouse_id"] == w.id]
                q_sum = sum(r["quantity"] for r in w_stocks)
                warehouse_rows.append({
                    "warehouse_id": w.id, "warehouse_name": w.name, "region": w.region, "type": w.type,
                    "quantity": _num(q_sum), "available_qty": _num(sum(r["available_qty"] for r in w_stocks)),
                    "reserved_qty": _num(sum(r["reserved_qty"] for r in w_stocks)),
                    "capacity_rate": round(min(q_sum / max(float(w.capacity or 1), 1) * 100, 100), 1),
                    "pending_inbound": sum(1 for o in inb_pending if o.warehouse_id == w.id),
                    "open_outbound": sum(1 for o in outb if o.warehouse_id == w.id),
                    "batch_count": len(w_stocks),
                })
            warehouse_rows.sort(key=lambda r: -r["quantity"])
            warehouse_mode = "warehouse_summary"
            warehouse_title = "各仓库库存结存、可用量与待确认单据（实时过账台账）"
            board_title = "仓储周转与出库分发专题" + event_filter_note
            board_subtitle = "库存不是终点，送到需求点才完成闭环；本专题聚焦仓内结存、预占、可用与待确认单据堵点。"
            action_tags += ["责任人确认过账", "预占与可用分离"]
            kpis = [
                _kpi("stock_total", "全库账面结存", total_qty, "单位", f"可用库存 {avail_qty:,.0f}，已预占 {res_qty:,.0f}", "dark", True),
                _kpi("stock_avail", "合格可用库存", avail_qty, "单位", "质量合格且未被预占，可直接调配", "green", True),
                _kpi("stock_reserved", "已预占库存", res_qty, "单位", "已锁定给出库单，尚未确认过账出库", "orange", False),
                _kpi("inb_pending", "待确认入库单", len(inb_pending), "单", "已清点制单，待仓储责任人确认过账", "orange", False),
                _kpi("out_open", "待完结出库单", len(outb), "单", "含已预占待确认与已出库待送达", "blue", False),
                _kpi("demand_stock", "需求口径在库待分发", sums_all["stock_qty"], "单位", f"累计分发 {sums_all['distributed_qty']:,.0f} 单位", "purple", False),
            ]
            _, rankings = _sort_and_build_rows(demands, sub_map, lambda d, s: s["stock_qty"], lambda d, s: "在库待分发", lambda d, s: s["stock_qty"], event_titles)
            ranking_title = "需求关联在库待分发排行"
            ranking_sort_label = "按各需求“累计入库 − 累计分发”结存量从高到低"
            extra_chart = {
                "title": "各仓库账面结存 vs 合格可用库存",
                "subtitle": "结存减去预占与非合格品后，才是可立即调配的可用库存",
                "type": "bar",
                "x": [w["warehouse_name"][:8] for w in warehouse_rows],
                "series": [
                    {"name": "账面结存", "data": [w["quantity"] for w in warehouse_rows], "color": "#9fbcc2"},
                    {"name": "可用库存", "data": [w["available_qty"] for w in warehouse_rows], "color": "#176b63"},
                    {"name": "已预占", "data": [w["reserved_qty"] for w in warehouse_rows], "color": "#e9783d"},
                ],
            }

        else:  # logistics_risk
            demands = base_demands
            sub_map = full_stats
            sq = db.query(m.Shipment).filter(m.Shipment.status.in_(("IN_TRANSIT", "ARRIVED", "EXCEPTION")), m.Shipment.delivery_mode != "REDISTRIBUTE")
            dids = {d.id for d in base_demands}
            sq = sq.filter(m.Shipment.demand_id.in_(dids or {0}))
            open_ships = sq.all()
            ex_open = db.query(m.LogisticsException).filter(m.LogisticsException.status == "OPEN").filter(m.LogisticsException.shipment_id.in_({s.id for s in open_ships} or {0})).count()
            overdue_ships = [s for s in open_ships if s.eta and s.eta < datetime.now()]
            board_title = "在途物流与异常风险专题" + event_filter_note
            board_subtitle = "已填运单、已揽收在途与签收确认严格分层；聚焦在途规模、逾期未达与物流异常闭环。"
            action_tags += ["在途≠已收到", "异常闭环跟踪"]
            in_transit_sum = sums_all["in_transit_qty"]
            kpis = [
                _kpi("in_transit_qty", "当前在途物资数量", in_transit_sum, "单位", "状态为运输中/已到集散点/异常的未签收数量", "blue", True),
                _kpi("in_transit_cnt", "当前在途运单", len(open_ships), "票", f"涉及 {sum(1 for d in demands if full_stats[d.id]['in_transit_qty'] > 0)} 条需求", "dark", False),
                _kpi("ex_open", "在途运单未闭环异常", ex_open, "起", "含破损、短少、受潮或地址协调问题", "orange", True),
                _kpi("overdue", "超预计到达未签收", len(overdue_ships), "票", "已超过运单预计到达时间仍处未签收状态", "orange", True),
                _kpi("shipped_total", "累计已发运量", sums_all["shipped_qty"], "单位", f"签收 {sums_all['received_qty']:,.0f} / 批复 {sums_all['required_qty']:,.0f}", "purple", False),
                _kpi("received", "累计已签收量", sums_all["received_qty"], "单位", "已完成到货签收，进入仓库或需求点", "green", False),
            ]
            _, rankings = _sort_and_build_rows(demands, sub_map, lambda d, s: s["in_transit_qty"], lambda d, s: "在途实物量", lambda d, s: s["in_transit_qty"], event_titles)
            ranking_title = "在途物资规模与履约进度榜"
            ranking_sort_label = "按当前在途实物数量从高到低，同时展示实物到位率"
            ex_rows = db.query(m.LogisticsException.type, func.count(m.LogisticsException.id)).filter(m.LogisticsException.status == "OPEN").group_by(m.LogisticsException.type).all()
            extra_chart = {
                "title": "未闭环物流异常类型分布",
                "subtitle": f"当前共有 {ex_open} 起异常未闭环，需承运方与仓库/需求方协同处理",
                "type": "pie",
                "data": [{"name": r[0] or "其他异常", "value": r[1]} for r in ex_rows] or [{"name": "当前无未闭环异常", "value": 1}],
            }
            alerts = [
                {"level": "danger" if ex_open else "info", "title": f"{ex_open} 起物流异常待闭环，{len(overdue_ships)} 票超预计到达时间未签收", "detail": "异常运单在核实签收前不会计入累计收到；请优先协调破损短少与地址变更"},
            ] + alerts[:2]

        emphasis_title, emphasis_desc = next((o["label"], o["desc"]) for o in FOCUS_OPTIONS["focus"] if o["value"] == active_focus)
        emphasis_title = "当前侧重：" + emphasis_title
        active_focus_for_resp = active_focus
        focus_opts_for_resp = FOCUS_OPTIONS["focus"]
    # 统一收尾变量
    if scope != "focus":
        active_focus_for_resp = active_focus
        focus_opts_for_resp = FOCUS_OPTIONS[scope]

    if scope in ("platform", "event"):
        cards["in_transit_qty"] = sums["in_transit_qty"]
        cards["fulfillment_rate"] = sums["fulfillment_rate"]
    elif scope == "category":
        cards["in_transit_qty"] = sums["in_transit_qty"]
        cards["fulfillment_rate"] = sums["fulfillment_rate"]

    return {
        "scope": scope,
        "scope_label": scope_label,
        "scope_options_meta": SCOPE_META,
        "board_title": board_title,
        "board_subtitle": board_subtitle,
        "action_tags": action_tags,
        "active_focus": active_focus_for_resp,
        "active_category": category if scope == "category" else "",
        "focus_options": focus_opts_for_resp,
        "emphasis_title": emphasis_title if emphasis_title.startswith("当前侧重") else "当前侧重：" + emphasis_title,
        "emphasis_desc": emphasis_desc,
        "caliber_notes": caliber_notes,
        "event_info": event_info,
        "kpis": kpis,
        "cards": cards,
        "funnel": funnel,
        "trend": trend,
        "category_distribution": category_distribution,
        "category_table": category_table if scope in ("platform", "event") else (category_cards if scope == "category" else []),
        "category_cards": category_cards,
        "cost_bearers": cost_bearers,
        "ranking_title": ranking_title,
        "ranking_sort_label": ranking_sort_label,
        "rankings": rankings[:30],
        "demands": rankings,
        "org_rankings": org_rankings,
        "org_rank_title": org_rank_title,
        "warehouse_rows": warehouse_rows,
        "warehouse_mode": warehouse_mode,
        "warehouse_title": warehouse_title,
        "extra_chart": extra_chart,
        "alerts": alerts,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _category_trend(db: Session, demands, cat_item_ids, cat_names):
    """品类专项的 14 日趋势：按认领单和运单明细行中的品类物品数量归集。"""
    today = date.today()
    day_start = datetime.combine(today - timedelta(days=13), datetime.min.time())
    dids = {d.id for d in demands}
    if not dids:
        return [{"date": (today - timedelta(days=i)).strftime("%m-%d"), "claimed": 0, "shipped": 0, "received": 0, "distributed": 0} for i in range(13, -1, -1)]
    claims = db.query(m.Claim.created_at, m.Claim.status, m.Claim.items).filter(m.Claim.demand_id.in_(dids), m.Claim.status != "CANCELLED", m.Claim.created_at >= day_start).all()
    ships = db.query(m.Shipment.created_at, m.Shipment.signed_at, m.Shipment.status, m.Shipment.items).filter(m.Shipment.demand_id.in_(dids), m.Shipment.delivery_mode != "REDISTRIBUTE").all()
    dists = db.query(m.OutboundOrder.shipped_at, m.OutboundOrder.items).filter(m.OutboundOrder.demand_id.in_(dids), m.OutboundOrder.shipped_at >= day_start, m.OutboundOrder.status.in_(("SHIPPED", "SIGNED"))).all()
    buckets = {(today - timedelta(days=i)).isoformat(): {"claimed": 0.0, "shipped": 0.0, "received": 0.0, "distributed": 0.0} for i in range(13, -1, -1)}

    def row_qty(items_list):
        return sum(float(r.get("qty") or 0) for r in (items_list or []) if (r.get("demand_item_id") in cat_item_ids or (not r.get("demand_item_id") and r.get("item_name") in cat_names)))

    for created_at, st, items_list in claims:
        if created_at and created_at.date().isoformat() in buckets:
            buckets[created_at.date().isoformat()]["claimed"] += row_qty(items_list)
    for created_at, signed_at, st, items_list in ships:
        if st in ("IN_TRANSIT", "ARRIVED", "SIGNED", "EXCEPTION") and created_at and created_at.date().isoformat() in buckets:
            buckets[created_at.date().isoformat()]["shipped"] += row_qty(items_list)
        if st == "SIGNED" and signed_at and signed_at.date().isoformat() in buckets:
            buckets[signed_at.date().isoformat()]["received"] += row_qty(items_list)
    for shipped_at, items_list in dists:
        if shipped_at and shipped_at.date().isoformat() in buckets:
            buckets[shipped_at.date().isoformat()]["distributed"] += row_qty(items_list)
    result = []
    for i in range(13, -1, -1):
        dt = today - timedelta(days=i)
        b = buckets[dt.isoformat()]
        result.append({"date": dt.strftime("%m-%d"), **{k: round(b[k]) for k in ("claimed", "shipped", "received", "distributed")}})
    return result
