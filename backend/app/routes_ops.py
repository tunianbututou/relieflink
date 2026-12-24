from datetime import datetime, timedelta, date
from fastapi import APIRouter, Depends, HTTPException, Body, UploadFile, File
from sqlalchemy import func, or_
from sqlalchemy.exc import OperationalError, IntegrityError
from sqlalchemy.orm import Session
from pathlib import Path
import uuid
import math
import time

from .database import get_db, UPLOAD_DIR
from . import models as m
from .auth import get_current_user, require_roles, has_role, is_volunteer_only, add_audit, notify, user_to_dict
from .services import (
    BADGE_CATALOG, ROLE_PACKAGES, check_badges_for_user, stock_rows, effective_assignment_status,
    volunteer_has_assignment, fmt_dt, sign_shipment, parse_dt, to_finite_float, to_int_strict, check_str_fields, _credit_demand_items,
    transactional_retry, acquire_write_lock, validate_date_str_prefix,
)
from .models import InboundOrder, OutboundOrder, Shipment, StockLedger, Inventory

router = APIRouter(prefix="/api")

# ---------------- 仓储与库存 ----------------

def wh_name(db, wid):
    w = db.get(m.Warehouse, wid) if wid else None
    return w.name if w else ""

def inbound_dict(db, o):
    return {
        "id": o.id, "code": o.code, "warehouse_id": o.warehouse_id, "warehouse_name": wh_name(db, o.warehouse_id),
        "shipment_id": o.shipment_id, "tracking_no": o.tracking_no or "", "status": o.status,
        "items": o.items or [],
        "notes": o.notes or "", "created_by_name": o.created_by_name, "confirmed_by": o.confirmed_by or "",
        "created_at": fmt_dt(o.created_at), "confirmed_at": fmt_dt(o.confirmed_at), "cost_bearer": o.cost_bearer,
    }

def outbound_dict(db, o):
    sh = db.get(m.Shipment, o.shipment_id) if o.shipment_id else None
    return {
        "id": o.id, "code": o.code, "warehouse_id": o.warehouse_id, "warehouse_name": wh_name(db, o.warehouse_id),
        "demand_id": o.demand_id, "destination": o.destination or "", "status": o.status,
        "items": [r for r in (o.items or []) if not r.get("__meta__")],
        "notes": o.notes or "", "cost_bearer": o.cost_bearer, "created_by_name": o.created_by_name,
        "confirmed_by": o.confirmed_by or "", "created_at": fmt_dt(o.created_at), "shipped_at": fmt_dt(o.shipped_at),
        "signed_at": fmt_dt(o.signed_at), "tracking_no": sh.tracking_no if sh else "",
    }

def refresh_warehouse_usage(db: Session, wid: int):
    w = db.get(m.Warehouse, wid)
    if w:
        total = db.query(func.sum(m.Inventory.quantity)).filter_by(warehouse_id=w.id).scalar() or 0
        w.used_capacity = round(min(total / 3.5, w.capacity * 0.95), 1)

@router.get("/warehouses")
def list_warehouses(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = []
    for w in db.query(m.Warehouse).order_by(m.Warehouse.id).all():
        stock = db.query(func.sum(m.Inventory.quantity)).filter_by(warehouse_id=w.id).scalar() or 0
        rows.append({"id": w.id, "name": w.name, "code": w.code, "region": w.region, "type": w.type, "capacity": w.capacity, "used_capacity": w.used_capacity, "address": w.address, "manager_name": w.manager_name, "zones": w.zones, "stock_total": round(stock)})
    return rows

@router.get("/inventory")
def list_inventory(warehouse_id: int = None, keyword: str = "", quality_status: str = "", user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not has_role(user, "warehouse", "demand", "reviewer"):
        raise HTTPException(status_code=403, detail="库存总账属于核心管理数据，仅限仓储、需求方、审核及管理角色查看")
    rows = stock_rows(db, warehouse_id)
    return [r for r in rows if (not keyword or keyword.lower() in (r["item_name"] + r["sku"] + r["batch_no"] + r["location_code"]).lower()) and (not quality_status or r["quality_status"] == quality_status)]

@router.post("/inventory/{inventory_id}/adjust")
@transactional_retry(attempts=5)
def adjust_inventory(inventory_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "warehouse")
    delta = to_finite_float(body.get("delta", 0) or 0, "调整数量")
    if abs(delta) < 1e-9:
        raise HTTPException(status_code=400, detail="调整数量不能为 0")
    check_str_fields(body, ["reason"])
    reason = body.get("reason", "盘点调整")
    for attempt in range(4):
        try:
            # 事务开头原子 UPDATE 立即获取 SQLite 写锁并持有至 commit/rollback，再 expire_all 读取最新库存，
            # 防止并发调账读改写丢数量，或与并发预占/出入库过账交叉导致击穿预占。
            db.query(m.Inventory).filter(m.Inventory.id == inventory_id).update(
                {"quantity": m.Inventory.quantity}, synchronize_session=False
            )
            db.expire_all()
            inv = db.get(m.Inventory, inventory_id)
            if not inv:
                raise HTTPException(status_code=404, detail="库存记录不存在")
            if (inv.quantity or 0) + delta < (inv.reserved_qty or 0):
                raise HTTPException(status_code=400, detail="调整后库存不能为负数或低于当前已预占数量")
            before = inv.quantity or 0
            inv.quantity = before + delta
            db.add(m.StockLedger(warehouse_id=inv.warehouse_id, type="ADJUST", ref_code=f"TZ{datetime.now().strftime('%m%d%H%M%S')}", item_name=inv.item_name, batch_no=inv.batch_no, change_qty=delta, before_qty=before, after_qty=inv.quantity, operator_name=user.name, note=reason))
            refresh_warehouse_usage(db, inv.warehouse_id)
            add_audit(db, user, "库存调整", inv.batch_no, f"{before} -> {inv.quantity}，{reason}")
            db.commit()
            rows = stock_rows(db, inv.warehouse_id)
            return next(r for r in rows if r["id"] == inv.id)
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            db.expire_all()
            time.sleep(0.05 * (attempt + 1))
    raise HTTPException(status_code=400, detail="库存正在并发调整中，请刷新后重试")

@router.get("/stock-ledger")
def list_ledger(warehouse_id: int = None, user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not has_role(user, "warehouse", "demand", "reviewer"):
        raise HTTPException(status_code=403, detail="库存流水属于核心管理数据，仅限仓储、需求方、审核及管理角色查看")
    q = db.query(m.StockLedger)
    if warehouse_id:
        q = q.filter_by(warehouse_id=warehouse_id)
    return [{"id": r.id, "warehouse_id": r.warehouse_id, "warehouse_name": wh_name(db, r.warehouse_id), "type": r.type, "ref_code": r.ref_code, "item_name": r.item_name, "batch_no": r.batch_no, "change_qty": r.change_qty, "before_qty": r.before_qty, "after_qty": r.after_qty, "operator_name": r.operator_name, "note": r.note, "created_at": fmt_dt(r.created_at)} for r in q.order_by(m.StockLedger.created_at.desc(), m.StockLedger.id.desc()).limit(300).all()]

@router.get("/warehouse/inbound")
def list_inbound(status: str = "", warehouse_id: int = None, user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(m.InboundOrder)
    if is_volunteer_only(user):
        q = q.filter_by(created_by_id=user.id)
    elif not has_role(user, "warehouse", "demand", "reviewer"):
        raise HTTPException(status_code=403, detail="当前角色无权查看入库管理流水")
    if status:
        q = q.filter(m.InboundOrder.status == status)
    if warehouse_id:
        q = q.filter(m.InboundOrder.warehouse_id == int(warehouse_id))

    return [inbound_dict(db, o) for o in q.order_by(m.InboundOrder.created_at.desc()).limit(200).all()]

@router.post("/warehouse/inbound")
@transactional_retry(attempts=5)
def create_inbound(body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not (has_role(user, "warehouse", "demand") or is_volunteer_only(user)):
        raise HTTPException(status_code=403, detail="当前角色不能创建入库预报或清点草稿")
    wid = to_int_strict(body.get("warehouse_id") or 1, "仓库ID")
    if not db.get(m.Warehouse, wid):
        raise HTTPException(status_code=404, detail="仓库不存在")
    sh = db.get(m.Shipment, to_int_strict(body["shipment_id"], "运单ID")) if body.get("shipment_id") else None
    if body.get("shipment_id") and not sh:
        raise HTTPException(status_code=404, detail="关联物流运单不存在")
    if is_volunteer_only(user):
        if not volunteer_has_assignment(db, user, "ARRIVAL_ASSIST", demand_id=sh.demand_id if sh else None):
            raise HTTPException(status_code=403, detail="需要有效的“到货协助员”按单授权才能录入清点草稿，且最终须由仓库责任人确认")
    if sh and sh.delivery_mode == "REDISTRIBUTE":
        raise HTTPException(status_code=400, detail="仓库调拨分发运单不能重复作为到货入库来源")
    for attempt in range(4):
        try:
            # 事务开头自赋值 UPDATE 立即获取 SQLite 写事务锁并持有至 commit/rollback（同库其他写接口亦先写后提交），
            # 串行化同运单建入库单与取消/确认，杜绝并发为同一运单生成多张 PENDING_CONFIRM/CONFIRMED 有效入库单。
            db.query(m.Warehouse).filter(m.Warehouse.id == wid).update(
                {"capacity": m.Warehouse.capacity}, synchronize_session=False
            )
            db.expire_all()
            sh_locked = db.get(m.Shipment, sh.id) if sh else None
            if sh_locked:
                exist_io = db.query(m.InboundOrder).filter(m.InboundOrder.shipment_id == sh_locked.id, m.InboundOrder.status.in_(("PENDING_CONFIRM", "CONFIRMED"))).first()
                if exist_io:
                    raise HTTPException(status_code=400, detail=f"该运单已关联入库单 {exist_io.code}（{ '待确认' if exist_io.status == 'PENDING_CONFIRM' else '已确认' }），请勿重复建单")
            raw_items = body.get("items") or []
            if not raw_items and sh_locked:
                raw_items = [{"item_name": r.get("item_name"), "qty": r.get("qty"), "unit": r.get("unit", "件")} for r in (sh_locked.items or [])]
            if not isinstance(raw_items, list):
                raise HTTPException(status_code=400, detail="物资明细格式不正确")
            norm = []
            ship_rows = [x for x in (sh_locked.items or []) if isinstance(x, dict)] if sh_locked else []
            ship_used = {}
            for r in raw_items:
                if not isinstance(r, dict):
                    raise HTTPException(status_code=400, detail="物资明细格式不正确")
                check_str_fields(r, ["item_name", "unit", "batch_no", "expiry_date", "location_code", "quality_status", "designation"])
                qty = to_finite_float(r.get("qty", 0) or 0, "入库数量")
                if qty <= 0:
                    continue
                if sh_locked:
                    req_di_id = None
                    if r.get("demand_item_id"):
                        try:
                            req_di_id = to_int_strict(r["demand_item_id"], "物资明细ID")
                        except HTTPException:
                            req_di_id = None
                    r_name = r.get("item_name")
                    m_idx = None
                    for idx, srow in enumerate(ship_rows):
                        matched = (srow.get("demand_item_id") is not None and srow.get("demand_item_id") == req_di_id) if req_di_id is not None else (r_name and srow.get("item_name") == r_name)
                        if matched and float(srow.get("qty") or 0) - ship_used.get(idx, 0.0) > 1e-6:
                            m_idx = idx
                            break
                    if m_idx is None:
                        for idx, srow in enumerate(ship_rows):
                            matched = (srow.get("demand_item_id") is not None and srow.get("demand_item_id") == req_di_id) if req_di_id is not None else (r_name and srow.get("item_name") == r_name)
                            if matched:
                                m_idx = idx
                                break
                    if m_idx is None:
                        raise HTTPException(status_code=400, detail=f"入库明细「{r_name or req_di_id or ''}」不在关联运单的到货清单内，请按本运单签收物资填报")
                    srow = ship_rows[m_idx]
                    new_used = ship_used.get(m_idx, 0.0) + qty
                    cap_qty = float(srow.get("qty") or 0)
                    if new_used > cap_qty + 1e-6:
                        raise HTTPException(status_code=400, detail=f"物资「{srow.get('item_name')}」入库数量 {round(new_used, 2)} 超出本运单到货数量 {round(cap_qty, 2)}")
                    ship_used[m_idx] = new_used
                    row_did = sh_locked.demand_id
                    row_item_id = srow.get("demand_item_id")
                    item_name = srow.get("item_name") or "应急物资"
                    unit = r.get("unit") or srow.get("unit") or "件"
                else:
                    row_did = to_int_strict(r["demand_id"], "需求ID") if r.get("demand_id") else None
                    if row_did and not db.get(m.Demand, row_did):
                        row_did = None
                    row_item_id = r.get("demand_item_id")
                    if row_item_id and row_did:
                        try:
                            di_check = db.get(m.DemandItem, to_int_strict(row_item_id, "物资明细ID"))
                        except HTTPException:
                            di_check = None
                        if not di_check or di_check.demand_id != row_did:
                            row_item_id = None
                        else:
                            row_item_id = di_check.id
                    item_name = r.get("item_name") or "应急物资"
                    unit = r.get("unit") or "件"
                norm.append({
                    "item_name": item_name, "qty": qty, "unit": unit,
                    "demand_item_id": row_item_id,
                    "batch_no": r.get("batch_no") or f"B{datetime.now().strftime('%m%d%H%M')}",
                    "expiry_date": r.get("expiry_date") or "见包装喷码", "location_code": r.get("location_code") or "A-01-01",
                    "quality_status": r.get("quality_status", "QUALIFIED"), "designation": r.get("designation", "公共应急池"),
                    "demand_id": row_did,
                })
            if not norm:
                raise HTTPException(status_code=400, detail="请填写有效的入库物资与数量")
            check_str_fields(body, ["notes", "cost_bearer", "tracking_no"])
            io = m.InboundOrder(
                code=f"RK{datetime.now().strftime('%y%m%d')}{uuid.uuid4().hex[:4].upper()}", warehouse_id=wid,
                shipment_id=sh_locked.id if sh_locked else None, tracking_no=(sh_locked.tracking_no if sh_locked else body.get("tracking_no", "")),
                status="PENDING_CONFIRM", items=norm, notes=body.get("notes", ""),
                created_by_id=user.id, created_by_name=user.name, cost_bearer=body.get("cost_bearer", "仓库互助承担"),
            )
            db.add(io)
            add_audit(db, user, "创建入库清点草稿", io.code, "志愿者草稿待责任人确认" if is_volunteer_only(user) else "到货预报/清点后待确认")
            db.commit()
            return inbound_dict(db, io)
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            db.expire_all()
            time.sleep(0.05 * (attempt + 1))
    raise HTTPException(status_code=400, detail="入库单据正在并发创建中，请刷新列表后重试")

@router.post("/warehouse/inbound/{inbound_id}/cancel")
@transactional_retry(attempts=5)
def cancel_inbound(inbound_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "warehouse")
    for attempt in range(3):
        io = db.get(m.InboundOrder, inbound_id)
        if not io:
            raise HTTPException(status_code=404, detail="入库单不存在")
        if io.status == "CANCELLED":
            return inbound_dict(db, io)
        if io.status != "PENDING_CONFIRM":
            raise HTTPException(status_code=400, detail="仅待确认状态的入库草稿可取消，已过账入库单不可取消")
        code_snapshot = io.code
        check_str_fields(body, ["reason", "note"])
        reason = body.get("reason") or body.get("note") or "取消到货预报/清点草稿，释放关联运单以便重新建单"
        try:
            changed = db.query(m.InboundOrder).filter(
                m.InboundOrder.id == inbound_id,
                m.InboundOrder.status == "PENDING_CONFIRM",
            ).update({"status": "CANCELLED"}, synchronize_session=False)
            if not changed:
                db.rollback()
                continue
            add_audit(db, user, "取消入库草稿", code_snapshot, reason)
            db.commit()
            io_after = db.get(m.InboundOrder, inbound_id)
            return inbound_dict(db, io_after)
        except OperationalError:
            db.rollback()
            time.sleep(0.05 * (attempt + 1))
    io_final = db.get(m.InboundOrder, inbound_id)
    if io_final and io_final.status == "CANCELLED":
        return inbound_dict(db, io_final)
    raise HTTPException(status_code=400, detail="入库单已被其他操作处理，请刷新后重试")

@router.post("/warehouse/inbound/{inbound_id}/confirm")
@transactional_retry(attempts=5)
def confirm_inbound(inbound_id: int, user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "warehouse")
    for attempt in range(4):
        try:
            # 原子 CAS 抢占 PENDING_CONFIRM -> CONFIRMED，立即获取 SQLite 写锁并持有到 commit，杜绝并发重复过账
            claimed = db.query(m.InboundOrder).filter(
                m.InboundOrder.id == inbound_id,
                m.InboundOrder.status == "PENDING_CONFIRM",
            ).update({"status": "CONFIRMED"}, synchronize_session=False)
            if not claimed:
                db.rollback()
                if not db.get(m.InboundOrder, inbound_id):
                    raise HTTPException(status_code=404, detail="入库单不存在")
                raise HTTPException(status_code=400, detail="该入库单已处理，不能重复过账")
            db.expire_all()
            io = db.get(m.InboundOrder, inbound_id)
            sh = db.get(m.Shipment, io.shipment_id) if io.shipment_id else None
            if io.shipment_id:
                if not sh:
                    raise HTTPException(status_code=400, detail="关联物流运单不存在，无法过账")
                if sh.status != "SIGNED":
                    raise HTTPException(status_code=400, detail=f"关联运单尚未完成到货签收（当前状态 {sh.status}），请先签收再确认入库过账")
                dup_confirmed = db.query(m.InboundOrder).filter(m.InboundOrder.shipment_id == sh.id, m.InboundOrder.status == "CONFIRMED", m.InboundOrder.id != io.id).first()
                if dup_confirmed:
                    raise HTTPException(status_code=400, detail=f"该运单已通过入库单 {dup_confirmed.code} 确认入库，禁止重复过账")
            for row in io.items or []:
                row_qty = to_finite_float(row.get("qty", 0), "入库数量")
                if row_qty <= 0:
                    raise HTTPException(status_code=400, detail="入库明细数量必须大于 0")
                qs = row.get("quality_status", "QUALIFIED")
                inv = db.query(m.Inventory).filter_by(warehouse_id=io.warehouse_id, item_name=row["item_name"], batch_no=row["batch_no"], quality_status=qs, designation=row.get("designation", "公共应急池")).first()
                if not inv:
                    inv = m.Inventory(warehouse_id=io.warehouse_id, item_name=row["item_name"], sku=f"SKU-{uuid.uuid4().hex[:6].upper()}", category="协同入库物资", batch_no=row["batch_no"], expiry_date=row.get("expiry_date", ""), quality_status=qs, designation=row.get("designation", "公共应急池"), quantity=0, reserved_qty=0, unit=row.get("unit", "件"), location_code=row.get("location_code", "A-01-01"))
                    db.add(inv)
                    db.flush()
                before = inv.quantity or 0
                inv.quantity = before + row_qty
                db.add(m.StockLedger(warehouse_id=io.warehouse_id, type="INBOUND", ref_code=io.code, item_name=inv.item_name, batch_no=inv.batch_no, change_qty=row_qty, before_qty=before, after_qty=inv.quantity, operator_name=user.name, note=f"{io.code} 责任人确认过账"))
            # 需求维度的“已入库”仅按已签收运单的归属需求计入，手工无运单入库只增仓库库存
            did = sh.demand_id if sh else None
            if did:
                _credit_demand_items(db, did, io.items or [], "inbound_qty", cap_received=True)
            if sh:
                sh.inbound_qty = round(sum(to_finite_float(r.get("qty", 0), "入库数量") for r in io.items or []), 2)
            io.status = "CONFIRMED"
            io.confirmed_by = user.name
            io.confirmed_at = datetime.now()
            refresh_warehouse_usage(db, io.warehouse_id)
            add_audit(db, user, "确认入库过账", io.code, f"清点草稿由 {io.created_by_name} 提交，{user.name} 最终确认")
            db.commit()
            io_after = db.get(m.InboundOrder, inbound_id)
            return inbound_dict(db, io_after)
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            time.sleep(0.05 * (attempt + 1))
    io_final = db.get(m.InboundOrder, inbound_id)
    if io_final and io_final.status == "CONFIRMED":
        return inbound_dict(db, io_final)
    raise HTTPException(status_code=400, detail="入库单状态已变更或正在并发处理，请刷新后重试")

@router.get("/warehouse/outbound")
def list_outbound(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(m.OutboundOrder)
    if is_volunteer_only(user):
        q = q.filter_by(created_by_id=user.id)
    elif not has_role(user, "warehouse", "demand", "reviewer"):
        raise HTTPException(status_code=403, detail="当前角色无权查看出库管理流水")
    return [outbound_dict(db, o) for o in q.order_by(m.OutboundOrder.created_at.desc()).limit(200).all()]

def allocate_stock(db: Session, wid: int, raw_items: list, reserve: bool):
    if not isinstance(raw_items, list):
        raise HTTPException(status_code=400, detail="物资明细格式不正确")
    planned = {}
    allocations = []
    for r in raw_items:
        if not isinstance(r, dict):
            raise HTTPException(status_code=400, detail="出库明细格式不正确")
        qty = to_finite_float(r.get("qty", 0) or 0, "出库数量")
        if qty <= 0:
            continue
        check_str_fields(r, ["item_name"])
        name = r.get("item_name", "")
        q = db.query(m.Inventory).filter_by(warehouse_id=wid, quality_status="QUALIFIED")
        if r.get("inventory_id"):
            q = q.filter(m.Inventory.id == to_int_strict(r["inventory_id"], "库存ID"))
        else:
            q = q.filter_by(item_name=name)
        candidates = sorted(q.all(), key=lambda i: (i.expiry_date if i.expiry_date and i.expiry_date != "长期有效" else "9999", i.id))
        need = qty
        for inv in candidates:
            avail = (inv.quantity or 0) - (inv.reserved_qty or 0) - planned.get(inv.id, 0)
            if avail <= 0:
                continue
            take = min(need, avail)
            planned[inv.id] = planned.get(inv.id, 0) + take
            allocations.append({"item_name": inv.item_name, "qty": take, "unit": inv.unit, "inventory_id": inv.id, "batch_no": inv.batch_no, "location_code": inv.location_code})
            need -= take
            if need <= 0.0001:
                break
        if need > 0.0001:
            raise HTTPException(status_code=400, detail=f"「{name or r.get('inventory_id')}」合格可用库存不足，仍缺 {round(need, 1)} 件；请调整数量或启用跨仓调拨")
    for inv_id, q in planned.items():
        if reserve:
            inv = db.get(m.Inventory, inv_id)
            inv.reserved_qty = (inv.reserved_qty or 0) + q
    return allocations

@router.post("/warehouse/outbound")
@transactional_retry(attempts=5)
def create_outbound(body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not (has_role(user, "warehouse", "demand") or is_volunteer_only(user)):
        raise HTTPException(status_code=403, detail="当前角色不能创建出库单")
    wid = to_int_strict(body.get("warehouse_id") or 1, "仓库ID")
    if not db.get(m.Warehouse, wid):
        raise HTTPException(status_code=404, detail="仓库不存在")
    did = body.get("demand_id")
    if did is not None and did != "":
        try:
            did = to_int_strict(did, "demand_id")
        except HTTPException:
            raise HTTPException(status_code=400, detail="demand_id 格式不正确")
        if not db.get(m.Demand, did):
            raise HTTPException(status_code=404, detail="关联需求不存在")
    else:
        did = None
    if not has_role(user, "warehouse") and not is_volunteer_only(user) and did is not None:
        od = db.get(m.Demand, did)
        if not od or od.org_id != user.org_id:
            raise HTTPException(status_code=403, detail="非仓库角色仅能为本机构需求创建出库草稿")
    if is_volunteer_only(user) and not volunteer_has_assignment(db, user, "DISTRIBUTION_ASSIST", demand_id=did):
        raise HTTPException(status_code=403, detail="需要有效的“拣货与分发协助”授权才能提交出库草稿")
    for attempt in range(4):
        try:
            # 事务开头自赋值 UPDATE 立即获取 SQLite 写事务锁并持有至 commit/rollback，
            # 使 allocate_stock 的可用量计算与 reserved_qty 累加在排他写事务内完成，杜绝并发超卖与预占覆盖失真。
            db.query(m.Warehouse).filter(m.Warehouse.id == wid).update(
                {"capacity": m.Warehouse.capacity}, synchronize_session=False
            )
            db.expire_all()
            raw_items = body.get("items") or []
            reserve = not is_volunteer_only(user)
            check_str_fields(body, ["destination", "notes", "cost_bearer"])
            allocations = allocate_stock(db, wid, raw_items, reserve=reserve)
            if not allocations:
                raise HTTPException(status_code=400, detail="请添加有效的出库物资")
            clean_raw = [{"item_name": r.get("item_name", ""), "qty": float(r.get("qty", 0)), "inventory_id": r.get("inventory_id")} for r in raw_items if float(r.get("qty", 0) or 0) > 0]
            items_store = [{"__meta__": True, "reserved": reserve, "requested": clean_raw}] + allocations
            oo = m.OutboundOrder(
                code=f"CK{datetime.now().strftime('%y%m%d')}{uuid.uuid4().hex[:4].upper()}", warehouse_id=wid,
                demand_id=int(did) if did else None, destination=body.get("destination", "前方安置点"), status="PENDING_CONFIRM",
                items=items_store, notes=body.get("notes", ""), cost_bearer=body.get("cost_bearer", "仓库互助承担"),
                created_by_id=user.id, created_by_name=user.name,
            )
            db.add(oo)
            add_audit(db, user, "创建出库单/草稿", oo.code, "已预占库存" if reserve else "志愿草稿未锁定库存，待责任人确认")
            db.commit()
            return outbound_clean(db, oo)
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            db.expire_all()
            time.sleep(0.05 * (attempt + 1))
    raise HTTPException(status_code=400, detail="库存预占正在并发处理中，请刷新库存后重试")

def outbound_clean(db, o, allocations_override=None):
    out = outbound_dict(db, o)
    out["items"] = [r for r in (o.items or []) if not r.get("__meta__")]
    return out

@router.get("/warehouse/outbound-detail/{outbound_id}")
def get_outbound_detail(outbound_id: int, user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    oo = db.get(m.OutboundOrder, outbound_id)
    if not oo:
        raise HTTPException(status_code=404, detail="出库单不存在")
    if is_volunteer_only(user) and oo.created_by_id != user.id:
        raise HTTPException(status_code=403, detail="志愿者仅可查看本人提交的出库草稿")
    if not is_volunteer_only(user) and not has_role(user, "warehouse", "demand", "reviewer"):
        raise HTTPException(status_code=403, detail="当前角色无权查看出库单")
    return outbound_clean(db, oo)

@router.post("/warehouse/outbound/{outbound_id}/confirm")
@transactional_retry(attempts=5)
def confirm_outbound(outbound_id: int, user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "warehouse")
    for attempt in range(4):
        try:
            # 原子 CAS 抢占 PENDING_CONFIRM -> SHIPPED，立即持有写锁至 commit，防止并发重复出库/撞 tracking_no 唯一索引
            claimed = db.query(m.OutboundOrder).filter(
                m.OutboundOrder.id == outbound_id,
                m.OutboundOrder.status == "PENDING_CONFIRM",
            ).update({"status": "SHIPPED"}, synchronize_session=False)
            if not claimed:
                db.rollback()
                raise HTTPException(status_code=400, detail="出库单不存在或已处理")
            db.expire_all()
            oo = db.get(m.OutboundOrder, outbound_id)
            meta_info = next((r for r in (oo.items or []) if r.get("__meta__")), None)
            already_reserved = bool(meta_info and meta_info.get("reserved")) if meta_info else False
            if meta_info and not already_reserved:
                clean_items = allocate_stock(db, oo.warehouse_id, meta_info.get("requested") or [], reserve=False)
            elif already_reserved:
                clean_items = [r for r in (oo.items or []) if not r.get("__meta__")]
            else:
                raw = [{"item_name": r.get("item_name"), "qty": r.get("qty"), "inventory_id": r.get("inventory_id")} for r in (oo.items or [])]
                clean_items = allocate_stock(db, oo.warehouse_id, raw, reserve=False)

            for row in clean_items:
                inv = db.get(m.Inventory, row["inventory_id"])
                if not inv or (inv.quantity or 0) < row["qty"]:
                    raise HTTPException(status_code=400, detail="批次库存结存不足，无法完成出库")
                before = inv.quantity or 0
                inv.quantity = before - row["qty"]
                if already_reserved:
                    inv.reserved_qty = max(0, (inv.reserved_qty or 0) - row["qty"])
                db.add(m.StockLedger(warehouse_id=inv.warehouse_id, type="OUTBOUND", ref_code=oo.code, item_name=inv.item_name, batch_no=inv.batch_no, change_qty=-float(row["qty"]), before_qty=before, after_qty=inv.quantity, operator_name=user.name, note=f"{oo.code} 责任人确认出库"))

            oo.items = clean_items
            oo.status = "SHIPPED"
            oo.confirmed_by = user.name
            oo.shipped_at = datetime.now()
            wid_name = wh_name(db, oo.warehouse_id)
            sh = m.Shipment(
                tracking_no=f"DB{datetime.now().strftime('%m%d')}{oo.id:05d}", carrier="应急物资转运车队", donor_id=None, donor_name="仓库统筹分发",
                claim_id=None, demand_id=oo.demand_id, event_id=db.get(m.Demand, oo.demand_id).event_id if oo.demand_id and db.get(m.Demand, oo.demand_id) else None,
                origin=wid_name, destination=oo.destination, delivery_mode="REDISTRIBUTE", status="IN_TRANSIT",
                items=clean_items, total_qty=sum(float(r["qty"]) for r in clean_items), current_location=f"{wid_name}（已出库发车）",
                eta=datetime.now() + timedelta(hours=12), waybill_filled_at=datetime.now(),
                nodes=[{"time": fmt_dt(datetime.now()), "location": wid_name, "title": "仓库复核出库", "description": f"出库单 {oo.code} 完成复核，交付应急转运车队", "node_type": "transit", "photo": ""}],
            )
            db.add(sh)
            db.flush()
            oo.shipment_id = sh.id
            refresh_warehouse_usage(db, oo.warehouse_id)
            add_audit(db, user, "确认出库过账", oo.code, f"发往 {oo.destination}，生成调拨运单 {sh.tracking_no}")
            db.commit()
            oo_after = db.get(m.OutboundOrder, outbound_id)
            return outbound_clean(db, oo_after)
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            time.sleep(0.05 * (attempt + 1))
    oo_final = db.get(m.OutboundOrder, outbound_id)
    if oo_final and oo_final.status == "SHIPPED":
        return outbound_clean(db, oo_final)
    raise HTTPException(status_code=400, detail="出库单状态已变更或正在并发处理，请刷新后重试")

@router.post("/warehouse/outbound/{outbound_id}/cancel")
@transactional_retry(attempts=5)
def cancel_outbound(outbound_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "warehouse")
    for attempt in range(3):
        oo = db.get(m.OutboundOrder, outbound_id)
        if not oo:
            raise HTTPException(status_code=404, detail="出库单不存在")
        if oo.status == "CANCELLED":
            return outbound_clean(db, oo)
        if oo.status not in ("PENDING_CONFIRM", "DRAFT"):
            raise HTTPException(status_code=400, detail="仅待确认状态的出库单可取消并释放预占，已出库或已签收单据不可取消")
        meta_info = next((r for r in (oo.items or []) if r.get("__meta__")), None)
        already_reserved = bool(meta_info and meta_info.get("reserved"))
        rows_snapshot = [dict(r) for r in (oo.items or []) if not r.get("__meta__")]
        wid_snapshot = oo.warehouse_id
        code_snapshot = oo.code
        check_str_fields(body, ["reason", "note"])
        reason = body.get("reason") or body.get("note") or "取消预占出库草稿"
        try:
            changed = db.query(m.OutboundOrder).filter(
                m.OutboundOrder.id == outbound_id,
                m.OutboundOrder.status.in_(("PENDING_CONFIRM", "DRAFT")),
            ).update({"status": "CANCELLED"}, synchronize_session=False)
            if not changed:
                db.rollback()
                continue
            released = 0.0
            if already_reserved:
                for row in rows_snapshot:
                    inv = db.get(m.Inventory, row.get("inventory_id"))
                    qty = float(row.get("qty") or 0)
                    if inv and qty > 0:
                        before_res = float(inv.reserved_qty or 0)
                        inv.reserved_qty = max(0.0, round(before_res - qty, 2))
                        released += max(0.0, before_res - float(inv.reserved_qty))
            refresh_warehouse_usage(db, wid_snapshot)
            add_audit(db, user, "取消出库预占单", code_snapshot, f"{reason}；释放预占 {round(released, 2)} 件")
            db.commit()
            oo_after = db.get(m.OutboundOrder, outbound_id)
            return outbound_clean(db, oo_after)
        except OperationalError:
            db.rollback()
            time.sleep(0.05 * (attempt + 1))
    oo_final = db.get(m.OutboundOrder, outbound_id)
    if oo_final and oo_final.status == "CANCELLED":
        return outbound_clean(db, oo_final)
    raise HTTPException(status_code=400, detail="出库单已被其他操作处理，请刷新后重试")

@router.post("/warehouse/outbound/{outbound_id}/sign")
@transactional_retry(attempts=5)
def sign_outbound(outbound_id: int, user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "warehouse", "demand")
    oo = db.get(m.OutboundOrder, outbound_id)
    if not oo:
        raise HTTPException(status_code=404, detail="出库单不存在")
    if oo.status == "SIGNED":
        return outbound_clean(db, oo)
    if oo.status != "SHIPPED":
        raise HTTPException(status_code=400, detail="请先完成出库过账再确认送达")
    if not has_role(user, "warehouse"):
        od = db.get(m.Demand, oo.demand_id) if oo.demand_id else None
        if not od or od.org_id != user.org_id:
            raise HTTPException(status_code=403, detail="仅该出库对应需求所属机构或仓库责任人可确认送达")
    for attempt in range(4):
        try:
            # 事务开头自赋值 UPDATE 立即获取 SQLite 写事务锁并持有至 commit/rollback，与 confirm/cancel
            # 及 add_shipment_node 的写锁完全互斥；expire_all 后重读状态，保证同一单重复签收幂等 200 不重复
            # 累加 distributed_qty，不同单并发签收同一需求时 received_qty/distributed_qty 也不互相覆盖丢失。
            db.query(m.OutboundOrder).filter(m.OutboundOrder.id == outbound_id).update(
                {"status": m.OutboundOrder.status}, synchronize_session=False
            )
            db.expire_all()
            oo = db.get(m.OutboundOrder, outbound_id)
            if not oo:
                raise HTTPException(status_code=404, detail="出库单不存在")
            if oo.status == "SIGNED":
                db.rollback()
                return outbound_clean(db, oo)
            if oo.status != "SHIPPED":
                raise HTTPException(status_code=400, detail="请先完成出库过账再确认送达")
            if oo.shipment_id:
                sh = db.get(m.Shipment, oo.shipment_id)
                if sh:
                    sign_shipment(db, sh, receiver_name=user.name, note="安置点接收负责人核对无误，终端签收")
            else:
                oo.signed_at = datetime.now()
                oo.status = "SIGNED"
                if oo.demand_id:
                    _credit_demand_items(db, oo.demand_id, oo.items or [], "distributed_qty")
            oo.status = "SIGNED"
            oo.signed_at = datetime.now()
            add_audit(db, user, "出库终端送达签收", oo.code, oo.destination)
            db.commit()
            db.expire_all()
            oo_after = db.get(m.OutboundOrder, outbound_id)
            return outbound_clean(db, oo_after)
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            db.expire_all()
            time.sleep(0.05 * (attempt + 1))
    oo_final = db.get(m.OutboundOrder, outbound_id)
    if oo_final and oo_final.status == "SIGNED":
        return outbound_clean(db, oo_final)
    raise HTTPException(status_code=400, detail="出库签收正在并发处理中，请刷新后重试")

# ---------------- 志愿者与授权 ----------------

def profile_dict(db, p):
    u = db.get(m.User, p.user_id)
    phone = u.phone if u else ""
    return {
        "id": p.id, "user_id": p.user_id, "user_name": u.name if u else p.real_name,
        "phone_masked": (phone[:3] + "****" + phone[-4:]) if len(phone) >= 7 else phone,
        "home_region": p.home_region, "service_regions": p.service_regions, "local_proof": p.local_proof,
        "local_status": p.local_status, "official_org": p.official_org, "auth_no": p.auth_no,
        "auth_scope": p.auth_scope, "auth_doc": p.auth_doc, "auth_valid_until": p.auth_valid_until,
        "official_status": p.official_status, "verifier": p.verifier or "", "hours": p.hours or 0,
        "tasks_done": p.tasks_done or 0, "created_at": fmt_dt(p.created_at),
    }

def assignment_dict(db, a):
    p = db.get(m.VolunteerProfile, a.volunteer_id)
    u = db.get(m.User, a.user_id)
    ev = db.get(m.Event, a.event_id)
    d = db.get(m.Demand, a.demand_id) if a.demand_id else None
    pkg = next((x for x in ROLE_PACKAGES if x["value"] == a.role_package), None)
    return {
        "id": a.id, "volunteer_id": a.volunteer_id, "user_id": a.user_id,
        "volunteer_name": u.name if u else (p.real_name if p else ""), "event_id": a.event_id,
        "event_title": ev.title if ev else "", "demand_id": a.demand_id, "demand_title": d.title if d else "事件级通用协作（仅资料/排班类）",
        "role_package": a.role_package, "role_package_label": pkg["label"] if pkg else a.role_package,
        "scope_description": a.scope_description, "valid_until": a.valid_until, "reason": a.reason,
        "event_status": a.event_status, "demand_status": a.demand_status,
        "effective_status": effective_assignment_status(a, p), "review_comment": a.review_comment or "",
        "cost_bearer": a.cost_bearer, "hours_logged": a.hours_logged or 0, "created_at": fmt_dt(a.created_at),
    }

@router.get("/volunteers")
def list_volunteers(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(m.VolunteerProfile)
    if is_volunteer_only(user):
        q = q.filter_by(user_id=user.id)
    return [profile_dict(db, p) for p in q.order_by(m.VolunteerProfile.created_at.desc()).all()]

@router.post("/volunteers/apply")
@transactional_retry(attempts=5)
def apply_volunteer(body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_str_fields(body, ["home_region", "local_proof", "official_org", "auth_no", "auth_scope", "auth_doc", "auth_valid_until"])
    if body.get("service_regions") is not None and not isinstance(body.get("service_regions"), (str, list)):
        raise HTTPException(status_code=400, detail="service_regions 格式不正确")
    acquire_write_lock(db)
    p = db.query(m.VolunteerProfile).filter_by(user_id=user.id).first()
    vals = {
        "real_name": user.name, "home_region": body.get("home_region", user.locality_region),
        "service_regions": body.get("service_regions", ""), "local_proof": body.get("local_proof", ""),
        "local_status": "PENDING", "official_org": body.get("official_org", ""), "auth_no": body.get("auth_no", ""),
        "auth_scope": body.get("auth_scope", ""), "auth_doc": body.get("auth_doc", ""),
        "auth_valid_until": validate_date_str_prefix(body.get("auth_valid_until"), "授权函有效期") or (date.today() + timedelta(days=30)).isoformat(),
        "official_status": "PENDING_OFFICIAL", "verifier": "",
    }
    if isinstance(vals["service_regions"], list):
        vals["service_regions"] = "、".join(str(x).strip() for x in vals["service_regions"] if str(x).strip())
    if not vals["local_proof"] or not vals["auth_no"] or not vals["official_org"]:
        raise HTTPException(status_code=400, detail="请完整填写常住证明、线下授权机构与授权函编号")
    if p:
        for k, v in vals.items():
            setattr(p, k, v)
    else:
        p = m.VolunteerProfile(user_id=user.id, **vals)
        db.add(p)
    add_audit(db, user, "提交本地志愿者与线下授权登记", vals["auth_no"], vals["official_org"])
    db.commit()
    return profile_dict(db, p)

@router.post("/volunteers/{profile_id}/verify-official")
@transactional_retry(attempts=5)
def verify_official(profile_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "admin")
    acquire_write_lock(db)
    p = db.get(m.VolunteerProfile, profile_id)
    if not p:
        raise HTTPException(status_code=404, detail="志愿者档案不存在")
    decision = body.get("decision", "approve")
    if not isinstance(decision, str) or decision not in ("approve", "revoke"):
        raise HTTPException(status_code=400, detail="decision 必须为 approve 或 revoke")
    check_str_fields(body, ["note"])
    if decision == "approve":
        if (p.auth_valid_until or "9999")[:10] < date.today().isoformat():
            raise HTTPException(status_code=400, detail="授权函已过有效期，不能核验通过")
        p.official_status = "VERIFIED"
        p.local_status = "VERIFIED"
        p.verifier = user.name
        u = db.get(m.User, p.user_id)
        if u and "volunteer" not in (u.roles or []):
            u.roles = list(u.roles or []) + ["volunteer"]
        notify(db, p.user_id, "线下官方授权已核验登记", "平台已登记核验您的本地身份与官方授权函；后续仍需事件发起方及需求方审批具体协作任务。", "SUCCESS")
    else:
        p.official_status = "REVOKED"
        for a in db.query(m.VolunteerAssignment).filter_by(user_id=p.user_id).all():
            a.event_status = "REVOKED"
            if a.demand_id:
                a.demand_status = "REVOKED"
    add_audit(db, user, "核验志愿者官方线下授权", p.auth_no, decision)
    db.commit()
    return profile_dict(db, p)

@router.get("/volunteer-tasks")
def list_assignments(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(m.VolunteerAssignment).order_by(m.VolunteerAssignment.created_at.desc()).all()
    if is_volunteer_only(user):
        rows = [a for a in rows if a.user_id == user.id]
    elif has_role(user, "demand") and not has_role(user, "admin"):
        my_dids = {d.id for d in db.query(m.Demand).filter_by(org_id=user.org_id).all()}
        rows = [a for a in rows if a.demand_id in my_dids]
    elif not has_role(user, "admin", "reviewer"):
        # 捐赠人/仓储等非审核管理角色仅可见本人提交的协作申请，不暴露他人申请理由与授权范围说明
        rows = [a for a in rows if a.user_id == user.id]
    return [assignment_dict(db, a) for a in rows]

@router.post("/volunteer-tasks")
@transactional_retry(attempts=5)
def create_assignment(body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    acquire_write_lock(db)
    p = db.query(m.VolunteerProfile).filter_by(user_id=user.id).first()
    if not p or p.official_status != "VERIFIED":
        raise HTTPException(status_code=400, detail="请先完成本地身份及当地官方线下授权核验，再申请具体协作任务")
    pkg = body.get("role_package", "LOGISTICS_ASSIST")
    valid_pkg = next((x for x in ROLE_PACKAGES if x["value"] == pkg), None)
    if not valid_pkg:
        raise HTTPException(status_code=400, detail="请选择平台规定的非核心协作岗位包")
    check_str_fields(body, ["scope_description", "valid_until", "reason"])
    event_id = to_int_strict(body.get("event_id") or 1, "事件ID")
    if not db.get(m.Event, event_id):
        raise HTTPException(status_code=404, detail="所属事件不存在")
    demand_id = to_int_strict(body["demand_id"], "需求ID") if body.get("demand_id") else None
    d = db.get(m.Demand, demand_id) if demand_id else None
    if demand_id and (not d or d.event_id != event_id):
        raise HTTPException(status_code=400, detail="所选需求不属于该事件")
    if demand_id:
        d_status = "PENDING"
    else:
        d_status = "NONE"
        if pkg not in ("DATA_CHECK", "PUBLICITY_DRAFT", "LOGISTICS_ASSIST"):
            raise HTTPException(status_code=400, detail="现场/物资类岗位必须选择具体需求单，以便需求方按单审批")
    a = m.VolunteerAssignment(
        volunteer_id=p.id, user_id=user.id, event_id=event_id, demand_id=demand_id, role_package=pkg,
        scope_description=body.get("scope_description") or valid_pkg["description"],
        valid_until=validate_date_str_prefix(body.get("valid_until"), "协作有效期") or (date.today() + timedelta(days=15)).isoformat(),
        reason=body.get("reason", ""), event_status="PENDING", demand_status=d_status, cost_bearer="志愿服务不计费",
    )
    db.add(a)
    add_audit(db, user, "申请志愿协作双级审批", pkg, f"事件 {event_id} / 需求 {demand_id or '-'}")
    db.commit()
    return assignment_dict(db, a)

@router.post("/volunteer-tasks/{task_id}/review")
@transactional_retry(attempts=5)
def review_assignment(task_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    acquire_write_lock(db)
    a = db.get(m.VolunteerAssignment, task_id)
    if not a:
        raise HTTPException(status_code=404, detail="协作申请不存在")
    p = db.get(m.VolunteerProfile, a.volunteer_id)
    if p.official_status != "VERIFIED":
        raise HTTPException(status_code=400, detail="该志愿者尚未完成官方线下授权核验，不能批准任务权限")
    level = body.get("level", "demand")
    decision = body.get("decision", "approve")
    if not isinstance(decision, str) or decision not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="decision 必须为 approve 或 reject")
    if a.event_status == "REVOKED" or a.demand_status == "REVOKED":
        raise HTTPException(status_code=400, detail="该协作授权已被撤销，不可再通过审批恢复权限，请重新提交协作申请")
    target_status = "APPROVED" if decision == "approve" else "REJECTED"
    ev = db.get(m.Event, a.event_id)
    if level == "event":
        if not (has_role(user, "admin") or (ev and ev.initiator_user_id == user.id)):
            raise HTTPException(status_code=403, detail="事件准入级审批须由事件发起方或平台管理员执行")
        if decision == "approve" and a.event_status == "REJECTED":
            raise HTTPException(status_code=400, detail="该申请事件准入级已被驳回，不可直接改批通过，请由志愿者重新提交协作申请")
        a.event_status = target_status
        if decision != "approve" and a.demand_status == "NONE":
            a.demand_status = "NONE"
    elif level == "demand":
        if not a.demand_id:
            raise HTTPException(status_code=400, detail="该申请未绑定具体需求单，无需需求方按单审批")
        d = db.get(m.Demand, a.demand_id)
        if not (has_role(user, "admin") or (d and d.org_id == user.org_id and "demand" in (user.roles or []))):
            raise HTTPException(status_code=403, detail="需求方按单审批只能由该需求所属机构或管理员执行")
        if decision == "approve" and a.event_status in ("REJECTED", "REVOKED"):
            raise HTTPException(status_code=400, detail="该申请事件准入级已被拒绝，不能批准需求方按单权限")
        if decision == "approve" and a.demand_status == "REJECTED":
            raise HTTPException(status_code=400, detail="该申请需求级审批已被驳回，不可直接改批通过，请由志愿者重新提交协作申请")
        a.demand_status = target_status
    else:
        raise HTTPException(status_code=400, detail="level 必须为 event 或 demand")
    check_str_fields(body, ["comment"])
    a.review_comment = body.get("comment", "") or ("同意在所申请岗位包与有效期内协助，不含核心确认权限" if target_status == "APPROVED" else "暂不批准该协作申请")
    notify(db, a.user_id, "志愿协作审批结果更新", f"{a.role_package} 申请：{level}级审批结果为 {target_status}。{a.review_comment}", "INFO" if target_status == "APPROVED" else "WARN")
    add_audit(db, user, f"志愿协作{level}级审批", str(a.id), target_status)
    db.commit()
    return assignment_dict(db, a)

@router.post("/volunteer-tasks/{task_id}/revoke")
@transactional_retry(attempts=5)
def revoke_assignment(task_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    acquire_write_lock(db)
    a = db.get(m.VolunteerAssignment, task_id)
    if not a:
        raise HTTPException(status_code=404, detail="协作申请不存在")
    d = db.get(m.Demand, a.demand_id) if a.demand_id else None
    allowed = has_role(user, "admin") or a.user_id == user.id or (d and d.org_id == user.org_id and "demand" in (user.roles or []))
    if not allowed:
        raise HTTPException(status_code=403, detail="无权撤销该授权")
    a.event_status = "REVOKED"
    if a.demand_id:
        a.demand_status = "REVOKED"
    check_str_fields(body, ["reason"])
    a.review_comment = body.get("reason", "发起方或本人撤回授权，权限立即失效")
    add_audit(db, user, "撤销志愿协作授权", str(a.id), a.review_comment)
    db.commit()
    return assignment_dict(db, a)

@router.post("/volunteer-tasks/{task_id}/log-hours")
@transactional_retry(attempts=5)
def log_volunteer_hours(task_id: int, body: dict = Body(default_factory=dict), user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.get(m.VolunteerAssignment, task_id)
    if not a:
        raise HTTPException(status_code=404, detail="协作任务不存在")
    d = db.get(m.Demand, a.demand_id) if a.demand_id else None
    is_demand_side = bool(d and d.org_id is not None and d.org_id == user.org_id and "demand" in (user.roles or []))
    if not (has_role(user, "admin") or is_demand_side):
        raise HTTPException(status_code=403, detail="志愿工时须由需求方（需求角色）或平台管理员核实确认，不能自行虚报")
    if a.user_id == user.id and not has_role(user, "admin"):
        raise HTTPException(status_code=403, detail="不能自行核验本人志愿工时，请由其他需求方责任人或平台管理员确认")
    check_str_fields(body, ["task_note"])
    hours = to_finite_float(body.get("hours", 0) or 0, "工时")
    if hours <= 0 or hours > 24:
        raise HTTPException(status_code=400, detail="单次核验工时应在 0-24 小时之间")
    for attempt in range(4):
        try:
            # 事务开头自赋值 UPDATE 立即获取 SQLite 写事务锁并持有至 commit/rollback，锁内重新加载
            # Assignment/User/Profile，确保多笔并发核验工时累加（hours_logged/volunteer_hours/points/tasks_done）
            # 不互相覆盖丢失，同时避免并发 check_badges_for_user 重复发徽章。
            db.query(m.VolunteerAssignment).filter(m.VolunteerAssignment.id == task_id).update(
                {"hours_logged": m.VolunteerAssignment.hours_logged}, synchronize_session=False
            )
            db.expire_all()
            a = db.get(m.VolunteerAssignment, task_id)
            if not a:
                raise HTTPException(status_code=404, detail="协作任务不存在")
            u = db.get(m.User, a.user_id)
            p = db.get(m.VolunteerProfile, a.volunteer_id)
            eff_st = effective_assignment_status(a, p)
            if eff_st != "ACTIVE":
                raise HTTPException(status_code=400, detail=f"该协作任务授权当前未生效或已失效（当前状态：{eff_st}），不能确认工时；仅审批通过且在有效期内、官方授权有效的任务可累计工时")
            a.hours_logged = (a.hours_logged or 0) + hours
            if u:
                u.volunteer_hours = round((u.volunteer_hours or 0) + hours, 1)
                u.points = (u.points or 0) + int(hours * 10)
                check_badges_for_user(db, u)
            if p:
                p.hours = round((p.hours or 0) + hours, 1)
                p.tasks_done = (p.tasks_done or 0) + 1
                check_badges_for_user(db, u) if u else None
            add_audit(db, user, "核验志愿工时", str(a.id), f"确认 {hours} 小时：{body.get('task_note', '')}")
            db.commit()
            db.expire_all()
            a_after = db.get(m.VolunteerAssignment, task_id)
            return assignment_dict(db, a_after)
        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError):
            db.rollback()
            db.expire_all()
            time.sleep(0.05 * (attempt + 1))
    raise HTTPException(status_code=400, detail="工时核验正在并发处理中，请刷新后确认记录")

# ---------------- 成就、证书、用户与审计 ----------------

@router.get("/achievements/me")
@transactional_retry(attempts=5)
def my_achievements(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_badges_for_user(db, user)
    db.commit()
    earned_rows = db.query(m.UserBadge).filter_by(user_id=user.id).all()
    earned_map = {b.code: b for b in earned_rows}
    badges = []
    for b in BADGE_CATALOG:
        eb = earned_map.get(b["code"])
        badges.append({**b, "earned": bool(eb), "earned_at": fmt_dt(eb.earned_at) if eb else None})
    for eb in earned_rows:
        if eb.code not in {b["code"] for b in BADGE_CATALOG}:
            badges.append({"code": eb.code, "name": eb.name, "category": eb.category, "icon": eb.icon, "description": eb.description, "earned": True, "earned_at": fmt_dt(eb.earned_at)})
    certs = [{"id": c.id, "cert_no": c.cert_no, "title": c.title, "issued_at": fmt_dt(c.issued_at), "verify_code": c.verify_code, "demand_title": c.demand_title, "summary": c.summary} for c in db.query(m.Certificate).filter_by(user_id=user.id).order_by(m.Certificate.issued_at.desc()).all()]
    pts = user.points or 0
    level = max(1, min(10, pts // 150 + 1))
    level_names = {1: "微光初燃", 2: "热心援手", 3: "可靠伙伴", 4: "驰援先锋", 5: "生命守护者", 6: "公益中坚", 7: "山海同行者", 8: "星火召集人", 9: "大爱灯塔", 10: "时代榜样"}
    return {"points": pts, "level": level, "level_name": level_names[level], "volunteer_hours": user.volunteer_hours or 0, "credit_score": user.credit_score or 100, "badges": badges, "certificates": certs}

@router.get("/achievements/wall")
def achievement_wall(db: Session = Depends(get_db)):
    recent = []
    for b in db.query(m.UserBadge).order_by(m.UserBadge.earned_at.desc()).limit(20).all():
        u = db.get(m.User, b.user_id)
        recent.append({"name": b.name, "category": b.category, "icon": b.icon, "description": b.description, "user_name": (u.name[:1] + "同学/机构") if u else "爱心人士", "earned_at": fmt_dt(b.earned_at)})
    donors = []
    for u in db.query(m.User).filter(m.User.points > 0).order_by(m.User.points.desc()).limit(10).all():
        donors.append({"name": u.name, "value": u.points, "unit": "荣誉积分", "tag": f"信用分 {u.credit_score}"})
    vols = [{"name": db.get(m.User, p.user_id).name if db.get(m.User, p.user_id) else p.real_name, "hours": p.hours or 0, "region": p.service_regions or p.home_region, "badges": [b.name for b in db.query(m.UserBadge).filter_by(user_id=p.user_id).limit(3).all()], "tasks_done": p.tasks_done} for p in db.query(m.VolunteerProfile).filter_by(official_status="VERIFIED").order_by(m.VolunteerProfile.hours.desc()).limit(10).all()]
    return {"recent_badges": recent, "donors": donors, "volunteers": vols}

@router.get("/verify-certificate/{cert_no}")
def verify_cert(cert_no: str, db: Session = Depends(get_db)):
    cert = db.query(m.Certificate).filter(or_(m.Certificate.cert_no == cert_no, m.Certificate.verify_code == cert_no)).first()
    if not cert:
        raise HTTPException(status_code=404, detail="未查询到该编号的有效证书，请核对编号")
    u = db.get(m.User, cert.user_id)
    holder = u.name if u else "爱心人士"
    return {"cert_no": cert.cert_no, "title": cert.title, "holder_name": holder, "donor_name": holder, "user_name": holder, "valid": True, "issued_at": fmt_dt(cert.issued_at), "verify_code": cert.verify_code, "demand_title": cert.demand_title, "summary": cert.summary, "status": "VERIFIED_VALID"}

@router.get("/notifications")
def notifications(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(m.Notification).filter(or_(m.Notification.user_id == user.id, m.Notification.user_id.is_(None))).order_by(m.Notification.created_at.desc()).limit(50).all()
    return [{"id": n.id, "title": n.title, "content": n.content, "type": n.type, "is_read": bool(n.is_read), "created_at": fmt_dt(n.created_at)} for n in rows]

@router.post("/notifications/read")
@transactional_retry(attempts=5)
def read_notifications(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(m.Notification).filter(m.Notification.user_id == user.id).update({"is_read": True}, synchronize_session=False)
    db.commit()
    return {"ok": True}

@router.get("/audit-logs")
def audit_logs(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "admin", "reviewer")
    return [{"id": a.id, "user_name": a.user_name, "action": a.action, "resource": a.resource, "detail": a.detail, "ip": a.ip, "created_at": fmt_dt(a.created_at)} for a in db.query(m.AuditLog).order_by(m.AuditLog.created_at.desc()).limit(300).all()]

@router.get("/users")
def users(user: m.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_roles(user, "admin", "reviewer")
    return [{"id": u.id, "name": u.name, "account": u.account, "phone": u.phone[:3] + "****" + u.phone[-4:] if len(u.phone) >= 7 else u.phone, "roles": u.roles or [], "org_name": u.org_name, "verified": bool(u.verified), "credit_score": u.credit_score, "points": u.points, "created_at": fmt_dt(u.created_at)} for u in db.query(m.User).order_by(m.User.created_at.desc()).limit(300).all()]

ALLOWED_UPLOAD_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".pdf", ".txt", ".csv", ".xlsx", ".xls"}

@router.post("/uploads")
async def upload_file(file: UploadFile = File(...), user: m.User = Depends(get_current_user)):
    # 后缀白名单阻止上传 HTML/SVG 等可在同源执行的脚本文件（防存储型 XSS 窃取 localStorage 令牌）；
    # 文件名仅使用随机 uuid+白名单后缀，天然免疫 ../ 路径穿越；读取上限截断防止超大附件撑爆内存。
    raw_name = (file.filename or "").strip()
    suffix = Path(raw_name).suffix.lower()
    if suffix not in ALLOWED_UPLOAD_EXTS:
        raise HTTPException(status_code=400, detail="不支持该附件类型，仅支持图片、PDF、TXT 或表格文件")
    name = f"{uuid.uuid4().hex}{suffix}"
    target = UPLOAD_DIR / name
    data = await file.read(10 * 1024 * 1024 + 1)
    if not data:
        raise HTTPException(status_code=400, detail="上传文件不能为空")
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="单个附件不能超过 10MB")
    target.write_bytes(data)
    return {"url": f"/api/uploads/{name}", "name": file.filename}
