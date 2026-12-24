from datetime import datetime, timedelta, date
import random
from sqlalchemy.orm import Session
from sqlalchemy import func
from .database import SessionLocal, Base, engine
from . import models as m
from .auth import hash_password
from .services import COST_BEARERS, ROLE_PACKAGES, sign_shipment, check_badges_for_user

def seed_all(force: bool = False):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(m.User).count() > 0 and not force:
            return False
        if force:
            for table in reversed(Base.metadata.sorted_tables):
                db.execute(table.delete())
            db.commit()
        rng = random.Random(20261223)
        now = datetime.now()
        pw = hash_password("123456")

        orgs = [
            m.Organization(name="云岭县抗震救灾协调中心", type="官方协调机构", credit_code="12100000YLCENT01", region="云岭县", verified=True, contact_name="周主任", contact_phone="13800001001", initiator_user_id=None),
            m.Organization(name="云岭县人民医院", type="医疗机构", credit_code="12531000YLHOSP02", region="云岭县", verified=True, contact_name="李护士长", contact_phone="13800001002"),
            m.Organization(name="青溪镇晨光安置点联合保障组", type="安置点需求方", credit_code="12531000QXSITE3", region="云岭县青溪镇", verified=True, contact_name="陈岚", contact_phone="13800000002"),
            m.Organization(name="蓝盾民间应急救援队", type="救援队", credit_code="51310000LANTEAM4", region="临江市", verified=True, contact_name="赵队长", contact_phone="13800001004"),
            m.Organization(name="临川红十字志愿服务联合会", type="公益组织", credit_code="51310000LCHS015", region="临川市", verified=True, contact_name="孙秘书长", contact_phone="13800001005"),
        ]
        db.add_all(orgs)
        db.flush()

        special_users = [
            ("林澈", "donor", "13800000001", ["donor"], None, "", True, "临川市"),
            ("陈岚", "demand", "13800000002", ["demand"], 3, orgs[2].name, True, "云岭县青溪镇"),
            ("王审核", "reviewer", "13800000003", ["reviewer"], 1, orgs[0].name, True, "云岭县"),
            ("赵仓管", "warehouse", "13800000004", ["warehouse"], 1, orgs[0].name, True, "云岭县"),
            ("周宁", "volunteer", "13800000005", ["volunteer"], None, "", True, "云岭县"),
            ("苏明远", "admin", "13800000000", ["admin"], 1, orgs[0].name, True, "云岭县"),
        ]
        users = []
        for name, account, phone, roles, org_id, org_name, verified, locality in special_users:
            u = m.User(name=name, account=account, phone=phone, password_hash=pw, roles=roles, org_id=org_id, org_name=org_name, verified=verified, locality_region=locality, avatar=name[:1], credit_score=100)
            db.add(u)
            users.append(u)
        donor_u, demand_u, reviewer_u, wh_u, vol_u, admin_u = users

        donor_names = [
            "瀚海物流集团爱心车队", "青山乳业公益部", "星河科技员工公益基金", "林晓梅", "陈嘉树", "南山制造有限公司",
            "清风食品厂", "何静", "北辰药业供应链", "郑一鸣", "远山户外俱乐部", "春雨母婴连锁",
            "刘思远", "临川企业家协会", "百佳商贸", "许安然", "海岳建设集团", "张可欣",
            "同心志愿车队", "罗宇航", "麦田生活超市", "微光公益社群", "顾清", "恒安包装",
        ]
        pool = []
        for idx, nm in enumerate(donor_names):
            u = m.User(name=nm, account=f"u_donor{idx}", phone=f"1391000{idx:04d}"[:11], password_hash=pw, roles=["donor"], verified=True, avatar=nm[0], credit_score=rng.choice([96, 98, 100, 100, 100]))
            db.add(u)
            pool.append(u)
        db.flush()

        events = [
            m.Event(code="EV-2026-YL", title="云岭 7.2 级地震应急物资保障", type="地震", level="Ⅰ级响应", region="西南·云岭县及周边乡镇", occurred_at=now - timedelta(days=3, hours=5), status="ACTIVE", description="震中周边多个乡镇房屋受损，部分村道通行受限。当前重点保障安置点饮水、口粮、防寒与医疗急救物资，优先支持已完成官方核验的需求单。", image="/api/assets/event-earthquake.svg", heat_score=9820, official=True, initiator_org_id=1, initiator_user_id=admin_u.id, tags=["官方协调", "生命通道畅通", "急需安置物资"]),
            m.Event(code="EV-2026-QX", title="青溪流域特大洪涝救援", type="洪涝", level="Ⅱ级响应", region="临川市·青溪流域", occurred_at=now - timedelta(days=8), status="ACTIVE", description="连续强降雨导致青溪流域多个沿河村落进水，部分群众转移至临时安置点。重点需求为折叠床、棉被、消杀用品与应急照明。", image="/api/assets/event-flood.svg", heat_score=8640, official=True, initiator_org_id=1, initiator_user_id=admin_u.id, tags=["洪涝安置", "多接收仓", "防雨后物资受潮"]),
            m.Event(code="EV-2026-HL", title="海岚台风“海鸥”灾后恢复", type="台风", level="Ⅲ级响应", region="东南沿海·海岚市", occurred_at=now - timedelta(days=18), status="ACTIVE", description="台风过境后进入灾后恢复阶段，部分转移群众仍需过渡性安置帐篷、发电设备与家庭清洁物资。", image="/api/assets/event-typhoon.svg", heat_score=5930, official=True, initiator_org_id=5, initiator_user_id=admin_u.id, tags=["灾后恢复", "过渡期安置"]),
            m.Event(code="EV-2025-GY", title="高原雪灾牧区救助专项行动", type="雪灾", level="专项保障", region="西北高原·牧区", occurred_at=now - timedelta(days=52), status="CLOSED", description="冬季极端低温导致牧区道路积雪封阻，已完成主要防寒物资与饲草料配送，历史榜单数据归档展示。", image="/api/assets/event-snow.svg", heat_score=3310, official=True, initiator_org_id=1, initiator_user_id=admin_u.id, tags=["历史事件", "已归档"]),
        ]
        db.add_all(events)
        db.flush()

        warehouses = [
            m.Warehouse(name="云岭县应急物资中心仓", code="WH-YL-01", region="云岭县", type="县级中心仓", capacity=20000, address="云岭县工业园保障路 18 号", manager_name="赵仓管", zones=["待验区", "合格品A区", "冷链区", "隔离冻结区", "残损区"]),
            m.Warehouse(name="青溪镇前置集散仓", code="WH-QX-02", region="云岭县青溪镇", type="前置仓", capacity=9000, address="青溪镇文体中心东侧库房", manager_name="何主管", zones=["待验区", "日用安置区", "消杀专区"]),
            m.Warehouse(name="临川公益枢纽仓", code="WH-LC-03", region="临川市", type="区域枢纽仓", capacity=35000, address="临川市临空物流园 B7 库", manager_name="韩经理", zones=["大宗整托盘区", "零拣区", "快递集货区", "退货区"]),
            m.Warehouse(name="海岚过渡安置物资仓", code="WH-HL-04", region="海岚市", type="临时仓", capacity=12000, address="海岚市会展中心 2 号馆", manager_name="高主管", zones=["帐篷存放区", "通用物资区"]),
        ]
        db.add_all(warehouses)
        db.flush()

        demand_specs = [
            (0, 3, "震区安置点急需饮用水与即食口粮", "特急", "PUBLISHED", "WAREHOUSE", [("瓶装饮用水", "饮水食品", "550ml×24瓶/箱", "箱", 3200, "24瓶/箱"), ("自热米饭/方便面组合", "饮水食品", "清真/普通混合可选", "箱", 1800, "12盒/箱")], "青溪镇第三中学临时安置点", "距震中较近，安置群众约 2600 人，当前瓶装饮水库存仅能支撑约 36 小时。优先整箱未拆封、保质期 6 个月以上产品。", 20),
            (0, 4, "废墟搜救照明与破拆防护物资紧急征集", "特急", "PUBLISHED", "DIRECT", [("强光防爆头灯", "救援装备", "IP68 防水 续航≥12h", "个", 520, "1个/盒"), ("防割耐磨手套", "救援装备", "均码加厚防滑", "双", 1200, "10双/包")], "蓝盾救援队云岭前方指挥部", "前方搜救点位分散，需头灯与防割手套直接送达前方指挥部，不占用后方仓库周转。", 12),
            (0, 2, "县人民医院创伤急救耗材紧急需求", "特急", "PUBLISHED", "DIRECT", [("综合创伤急救包", "医疗防护", "符合 YZB 标准", "套", 480, "1套/包"), ("无菌医用纱布块", "医疗防护", "8cm×8cm 灭菌级", "包", 2600, "5片/包")], "云岭县人民医院急诊物资接收处", "伤员清创与转运消耗量较大，医用物资须随货提供合格证明，仅限正规医药渠道新效期产品。", 8),
            (1, 3, "洪涝安置点折叠床与棉被缺口补充", "特急", "PUBLISHED", "WAREHOUSE", [("加固折叠床", "生活安置", "承重≥150kg 含床垫", "张", 760, "1张/件"), ("加厚保暖棉被", "生活安置", "200×230cm 防潮包装", "床", 1500, "1床/袋")], "青溪镇文体中心安置点", "夜间气温下降，部分转移群众仍睡行军垫，急需加固折叠床与防潮包装棉被。", 26),
            (1, 3, "安置点婴幼儿奶粉与卫生用品", "高优先级", "PUBLISHED", "WAREHOUSE", [("婴幼儿配方奶粉", "母婴关怀", "1-3段 900g罐装", "罐", 420, "6罐/箱"), ("成人纸尿裤", "母婴关怀", "L/XL 码组合", "包", 850, "10片/包")], "青溪镇中心幼儿园临时安置区", "安置点婴幼儿与行动不便老人较多，奶粉请注明段位与保质期，纸尿裤以 L/XL 码为主。", 14),
            (1, 5, "退水区域消杀与基层防护物资", "紧急", "PUBLISHED", "WAREHOUSE", [("含氯消毒片", "医疗防护", "1g/片 100片/瓶", "瓶", 1300, "50瓶/箱"), ("一次性医用防护服", "医疗防护", "连体式 灭菌型", "件", 1800, "50件/箱")], "临川红十字志愿服务联合会物资部", "退水后环境消杀需求上升，消毒液需标注有效氯含量，严禁将未稀释原液直接交群众使用。", 10),
            (2, 5, "台风转移群众过渡期帐篷需求", "紧急", "PUBLISHED", "WAREHOUSE", [("12㎡救灾单帐篷", "生活安置", "符合救灾帐篷标准", "顶", 560, "1顶/件")], "海岚过渡安置物资仓", "沿海村落房屋修缮期间需过渡住宿帐篷，要求结构完整、配件齐全，可接受符合标准的等效替代。", 11),
            (2, 5, "偏远受灾点柴油发电机保障", "常规", "PUBLISHED", "DIRECT", [("静音柴油发电机", "救援装备", "5kW 电启动", "台", 36, "1台/台")], "海岚市沿海镇应急办公室", "部分沿海泵站与临时医疗点市电未完全恢复，优先静音型并附带基础操作说明。", 9),
            (0, 2, "山区失联村卫星电话与户外电源征集", "特急", "PENDING_APPROVAL", "DIRECT", [("卫星电话", "救援装备", "支持北斗短报文优先", "部", 24, "1部/箱"), ("便携储能电源", "救援装备", "≥1000Wh", "台", 40, "1台/箱")], "云岭县应急通信保障组", "北部两个山村公网信号尚未完全恢复，初审已核实设备型号兼容性，待批复最终调拨数量。", 6),
            (1, 3, "临时安置点女性卫生用品补充", "紧急", "PENDING_REVIEW", "WAREHOUSE", [("卫生巾组合装", "生活安置", "日用+夜用组合", "组", 1100, "1组/包")], "青溪镇晨光安置点", "女性受灾群众基础卫生物资消耗较快，申请补充独立包装正规品牌产品。", 4),
            (1, 2, "基层医疗点外伤药品补充申请", "紧急", "RETURNED", "DIRECT", [("碘伏消毒液", "医疗防护", "100ml/瓶", "瓶", 900, "1瓶/瓶")], "青溪镇卫生院临时医疗点", "补充基层清创耗材，随附采购渠道证明。", 3),
            (2, 5, "灾前储备暖贴补充（暂缓募集）", "常规", "PAUSED", "WAREHOUSE", [("自发热暖贴", "生活安置", "持续发热≥8小时", "片", 6000, "100片/箱")], "海岚过渡安置物资仓", "仓库暖贴储备已达到当前短期需求，需求方主动暂停新认领，已发运物资继续接收。", 5),
            (0, 3, "震后首日应急毛毯集中募集", "特急", "COMPLETED", "WAREHOUSE", [("摇粒绒保暖毛毯", "生活安置", "150×200cm", "条", 900, "1条/袋")], "云岭县应急物资中心仓", "首批御寒毛毯已完成募集与分发，归档为已完成需求。", 10),
            (1, 3, "首批净水片募集完成下架", "紧急", "DELISTED", "WAREHOUSE", [("饮用水净水片", "饮水食品", "饮用水专用型", "盒", 500, "1盒/盒")], "青溪镇前置集散仓", "需求目标已达成且多批在途补充充足，主动下架停止新增认领，在途物资继续接收。", 8),
            (0, 3, "东山村临时安置点后续饮水需求", "紧急", "DRAFT", "WAREHOUSE", [("瓶装饮用水", "饮水食品", "550ml×24瓶/箱", "箱", 650, "24瓶/箱")], "东山村小学安置点（待核实）", "志愿者根据村级微信群线索整理代报草稿，等待需求方核实人数与盖章确认单。", 2),
        ]

        demands = []
        carriers = ["顺丰公益专线", "京东物流救灾通道", "中国邮政应急专递", "德邦大件物流", "跨越速运", "爱心车队自送"]
        for idx, (ev_i, org_id, title, urg, status, dmode, lines, region_addr, desc, claim_n) in enumerate(demand_specs):
            org = db.get(m.Organization, org_id)
            deadline_hours = 36 + idx * 7
            d = m.Demand(
                code=f"XQ2026{(idx+1):04d}", title=title, event_id=events[ev_i].id, org_id=org_id, org_name=org.name,
                region=region_addr, address=region_addr + " 应急物资接收点", contact_name=org.contact_name or "陈岚",
                contact_phone=org.contact_phone or "13800000002", status=status, urgency=urg,
                deadline=now + timedelta(hours=deadline_hours), delivery_mode=dmode,
                cost_bearer=COST_BEARERS[idx % len(COST_BEARERS)], description=desc,
                evidence=[{"name": "需求方盖章确认函.pdf", "url": "#evidence-official"}, {"name": "现场安置情况说明.jpg", "url": "#evidence-photo"}] if status not in ("DRAFT",) else [{"name": "村级安置点线索记录（待盖章）.jpg", "url": "#draft-note"}],
                claim_ttl_hours=12 if urg == "特急" else 24, saturation_policy="ALLOW",
                is_proxy=(idx == 14 or idx == 4), proxy_by_id=vol_u.id if idx in (4, 14) else None,
                proxy_by_name="周宁（本地认证志愿者）" if idx in (4, 14) else "", proxy_owner_confirmed=(idx != 14),
                review_comment="请补充药品经营许可证及收货人执业资质证明。" if status == "RETURNED" else ("官方协调中心核验通过，按批复量执行。" if status in ("PUBLISHED", "PAUSED", "COMPLETED", "DELISTED") else ""),
                delist_reason="募集目标已达成，停止新增认领；在途 12 单继续接收。" if status == "DELISTED" else "",
                tags=[urg, "官方核验"] if status != "DRAFT" else ["代报草稿", "待核实"], view_count=rng.randint(300, 8600),
                created_by_id=vol_u.id if idx in (4, 14) else demand_u.id, created_at=now - timedelta(days=max(1, 12 - idx // 2)),
            )
            db.add(d)
            db.flush()
            for iname, cat, spec, unit, qty, pack in lines:
                di = m.DemandItem(demand_id=d.id, item_name=iname, category=cat, spec=spec, unit=unit, requested_qty=qty, approved_qty=qty if status not in ("DRAFT", "PENDING_REVIEW", "RETURNED") else 0, packaging_spec=pack, substitute_allowed=cat not in ("医疗防护",))
                if status in ("DRAFT", "PENDING_REVIEW", "RETURNED"):
                    di.approved_qty = qty
                db.add(di)
            demands.append(d)
        db.flush()

        # 给已完成与部分履约需求填充认领、运单与签收数据
        wh_names = [w.name for w in warehouses]
        shipment_counter = 1000

        def make_claim_for(d, donor, status_mode, item_share, age_hours, ttl=None, force_donor_received=False):
            nonlocal shipment_counter
            created = now - timedelta(hours=age_hours)
            ttl = ttl or d.claim_ttl_hours or 24
            items_payload = []
            total_q = 0
            for di in db.query(m.DemandItem).filter_by(demand_id=d.id).all():
                q = max(1, round(di.approved_qty * item_share))
                items_payload.append({"demand_item_id": di.id, "item_name": di.item_name, "qty": q, "unit": di.unit})
                total_q += q
            c = m.Claim(
                code=f"RL{created.strftime('%m%d')}{shipment_counter:05d}", demand_id=d.id, donor_id=donor.id,
                donor_name=donor.name, anonymous=(rng.random() < 0.12 and donor.id != donor_u.id), message=rng.choice(["愿尽绵薄之力，共渡难关。", "已联系好物流，尽快发车。", "按安置点实际需求定向寄送。", ""]),
                items=items_payload, total_qty=total_q, created_at=created,
                expires_at=(created + timedelta(hours=ttl)) if status_mode != "EXPIRED" else (now - timedelta(hours=rng.randint(2, 40))),
            )
            db.add(c)
            db.flush()
            shipment_counter += 1
            if status_mode in ("SHIPPED", "SIGNED"):
                sh_prefix = rng.choice(["SF", "JD", "YT", "DB", "ZX"])
                tracking = f"{sh_prefix}{created.strftime('%y%m%d')}{shipment_counter:06d}"
                origin_city = rng.choice(["临川市", "锦江市", "南州市", "东源市", "苏港市", "青川市"])
                wh_dest = wh_names[0 if d.event_id == events[0].id else (1 if d.event_id == events[1].id else 3)] if d.delivery_mode == "WAREHOUSE" else d.region
                nodes = [
                    {"time": (created + timedelta(minutes=25)).strftime("%Y-%m-%d %H:%M:%S"), "location": origin_city, "title": "运单信息已录入", "description": f"{donor.name} 提交运单号，等待快递员/司机揽收", "node_type": "transit", "photo": ""},
                    {"time": (created + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"), "location": origin_city + "集散中心", "title": "已揽收并装车", "description": "承运方完成揽收称重与装车扫描", "node_type": "transit", "photo": ""},
                    {"time": (now - timedelta(hours=max(1, age_hours * 0.35))).strftime("%Y-%m-%d %H:%M:%S"), "location": "区域转运干线", "title": "干线运输中", "description": f"车辆正驶往 {wh_dest}，路况正常", "node_type": "transit", "photo": ""},
                ]
                sh_status = "WAYBILL_FILLED" if (status_mode == "SHIPPED" and shipment_counter % 3 == 0) else "IN_TRANSIT"
                if sh_status == "WAYBILL_FILLED":
                    nodes = [nodes[0], {**nodes[1], "title": "运单已填写，等待快递员上门揽收", "description": "仅完成运单号录入，尚未产生承运商揽收扫描，不计入实际在途"}]
                    current_loc = origin_city + "（待揽收）"
                else:
                    current_loc = nodes[-1]["location"]
                if sh_status == "IN_TRANSIT" and age_hours > 30 and rng.random() < 0.35:
                    sh_status = "ARRIVED"
                    nodes.append({"time": (now - timedelta(hours=4)).strftime("%Y-%m-%d %H:%M:%S"), "location": wh_dest, "title": "到达接收城市集散点", "description": "货物到达末端集散点，安排短驳派送", "node_type": "arrived", "photo": ""})
                sh = m.Shipment(
                    tracking_no=tracking, carrier=carriers[shipment_counter % len(carriers)], donor_id=donor.id, donor_name=donor.name,
                    claim_id=c.id, demand_id=d.id, event_id=d.event_id, origin=origin_city + "（捐赠人仓/门店）", destination=wh_dest,
                    delivery_mode=d.delivery_mode, status=sh_status, items=items_payload, total_qty=total_q,
                    current_location=current_loc if sh_status == "WAYBILL_FILLED" else nodes[-1]["location"], eta=now + timedelta(hours=rng.randint(4, 22)), nodes=nodes,
                    waybill_filled_at=created + timedelta(minutes=20), created_at=created + timedelta(minutes=20),
                )
                if status_mode == "SIGNED":
                    sh_status = "SIGNED"
                    sh.created_at = now - timedelta(hours=max(age_hours, 48))
                    sh.nodes = [
                        {"time": fmt_t(sh.created_at), "location": origin_city, "title": "已揽收并装车", "description": "完成出库扫描与干线装车", "node_type": "transit", "photo": ""},
                        {"time": fmt_t(sh.created_at + timedelta(hours=12)), "location": "省际高速干线", "title": "干线运输中", "description": "全程高速优先通行，轨迹正常更新", "node_type": "transit", "photo": ""},
                        {"time": fmt_t(now - timedelta(hours=5)), "location": wh_dest, "title": "派送中", "description": "救援物资专车正在派送，请联系现场接货负责人", "node_type": "delivering", "photo": ""},
                    ]
                db.add(sh)
                db.flush()
                c.status = "SHIPPED"
                c.shipment_id = sh.id
                c.carrier = sh.carrier
                c.waybill_no = tracking
                if status_mode == "SIGNED":
                    sign_shipment(db, sh, receiver_name="陈岚" if d.delivery_mode == "DIRECT" else "赵仓管", note="外包装完好，清点数量与运单一致")
            elif status_mode == "EXPIRED":
                c.status = "EXPIRED"
            elif status_mode == "CANCELLED":
                c.status = "CANCELLED"
            return c

        def fmt_t(dt):
            return dt.strftime("%Y-%m-%d %H:%M:%S")

        # 需求1、4、0、2等构造明显的“认领多、填单少、到货更少”漏斗
        plan_for_demand = {
            0: (["SIGNED"] * 13 + ["SHIPPED"] * 9 + ["PENDING_SHIPMENT"] * 16 + ["EXPIRED"] * 6, donor_u),
            1: (["SIGNED"] * 8 + ["SHIPPED"] * 7 + ["PENDING_SHIPMENT"] * 10 + ["EXPIRED"] * 3, None),
            2: (["SIGNED"] * 11 + ["SHIPPED"] * 5 + ["PENDING_SHIPMENT"] * 7 + ["EXPIRED"] * 4, donor_u),
            3: (["SIGNED"] * 12 + ["SHIPPED"] * 8 + ["PENDING_SHIPMENT"] * 14 + ["EXPIRED"] * 5, donor_u),
            4: (["SIGNED"] * 5 + ["SHIPPED"] * 4 + ["PENDING_SHIPMENT"] * 9 + ["EXPIRED"] * 2, None),
            5: (["SIGNED"] * 7 + ["SHIPPED"] * 5 + ["PENDING_SHIPMENT"] * 6 + ["EXPIRED"] * 3, None),
            6: (["SIGNED"] * 4 + ["SHIPPED"] * 5 + ["PENDING_SHIPMENT"] * 7 + ["EXPIRED"] * 2, None),
            7: (["SIGNED"] * 2 + ["SHIPPED"] * 2 + ["PENDING_SHIPMENT"] * 4 + ["EXPIRED"] * 1, None),
            12: (["SIGNED"] * 14, None),
            13: (["SIGNED"] * 5 + ["SHIPPED"] * 3, None),
        }

        all_created_claims = []
        signed_shipments = []
        for di_idx, (modes, fixed_first) in plan_for_demand.items():
            d = demands[di_idx]
            if di_idx == 13:
                pass
            for idx, mode in enumerate(modes):
                donor = fixed_first if (idx == 0 and fixed_first) else pool[(idx + di_idx * 3) % len(pool)]
                if di_idx == 3 and idx == 1 and fixed_first:
                    donor = pool[5]
                ttl_here = d.claim_ttl_hours or 24
                age = rng.randint(2, max(3, ttl_here - 4)) if mode == "PENDING_SHIPMENT" else rng.randint(26, 90)
                if mode == "EXPIRED":
                    age = rng.randint(48, 120)
                c = make_claim_for(d, donor, mode, item_share=rng.choice([0.025, 0.035, 0.05, 0.07, 0.1]), age_hours=age)
                all_created_claims.append(c)
                if c.shipment_id:
                    sh = db.get(m.Shipment, c.shipment_id)
                    if sh.status == "SIGNED":
                        signed_shipments.append(sh)
        # 确保 demo donor 有一笔待填单、一笔在途、多笔已签收
        make_claim_for(demands[3], donor_u, "PENDING_SHIPMENT", 0.04, age_hours=6)
        make_claim_for(demands[1], donor_u, "SHIPPED", 0.05, age_hours=18)
        for sh in db.query(m.Shipment).filter_by(donor_id=donor_u.id, status="SIGNED").all():
            if not db.query(m.Certificate).filter_by(user_id=donor_u.id, demand_title=db.get(m.Demand, sh.demand_id).title).first():
                # reward_received 已在 sign_shipment 时创建部分证书
                pass

        # 为已签收运单生成约 75% 的确认入库，保持 WMS 与需求入库指标一致
        inbound_seq = 1
        inv_cache = {}
        initial_items = [
            (0, "瓶装饮用水", "饮水食品", "饮用水550ml", 2400, "QUALIFIED", "公共应急池", "A-01-01"),
            (0, "自热米饭/方便面组合", "饮水食品", "即食组合餐", 1650, "QUALIFIED", "公共应急池", "A-02-03"),
            (0, "加固折叠床", "生活安置", "折叠床标准款", 320, "QUALIFIED", "公共应急池", "B-01-02"),
            (1, "加厚保暖棉被", "生活安置", "棉被200×230", 210, "QUALIFIED", "公共应急池", "B-03-04"),
            (0, "无菌医用纱布块", "医疗防护", "医用纱布灭菌", 800, "PENDING", "云岭县人民医院定向", "Q-02-01"),
            (2, "含氯消毒片", "医疗防护", "含氯消毒片", 640, "QUALIFIED", "公共应急池", "C-01-05"),
            (1, "一次性医用防护服", "医疗防护", "医用防护服", 190, "FROZEN", "待质量复核批次", "F-01-02"),
            (0, "强光防爆头灯", "救援装备", "防爆头灯IP68", 140, "QUALIFIED", "救援队公共池", "D-03-02"),
            (0, "卫生巾组合装", "生活安置", "卫生组合装", 260, "QUALIFIED", "女性关怀专区", "A-04-06"),
            (3, "12㎡救灾单帐篷", "生活安置", "救灾帐篷12平", 85, "QUALIFIED", "公共应急池", "T-01-01"),
            (1, "瓶装饮用水", "饮水食品", "饮用水550ml", 110, "DAMAGED", "包装受潮待处理", "F-02-04"),
        ]
        for wid_i, name, cat, sku, qty, qs, desig, loc in initial_items:
            exp = (date.today() + timedelta(days=rng.randint(35, 720))).isoformat()
            if cat in ("生活安置", "救援装备") and "饮水" not in name:
                exp = "长期有效"
            inv = m.Inventory(warehouse_id=warehouses[wid_i].id, item_name=name, sku=sku, category=cat, batch_no=f"B2026{rng.randint(1000,9999)}", expiry_date=exp, quality_status=qs, designation=desig, quantity=qty, reserved_qty=0, unit="件", location_code=loc)
            db.add(inv)
            db.flush()
            inv_cache[(inv.warehouse_id, name)] = inv
            db.add(m.StockLedger(warehouse_id=inv.warehouse_id, type="INITIAL", ref_code="INIT-OPENING", item_name=name, batch_no=inv.batch_no, change_qty=qty, before_qty=0, after_qty=qty, operator_name="期初建账", note="事件前既有储备/历史结余入库", created_at=now - timedelta(days=15)))

        for sh in signed_shipments:
            d = db.get(m.Demand, sh.demand_id)
            if not d or d.delivery_mode == "DIRECT" or sh.id % 4 == 0:
                continue
            wid = warehouses[0].id if sh.event_id == events[0].id else (warehouses[1].id if sh.event_id == events[1].id else warehouses[3].id)
            items_in = []
            for row in sh.items:
                item_name = row["item_name"]
                qty = float(row["qty"])
                items_in.append({"item_name": item_name, "qty": qty, "unit": row.get("unit", "件"), "batch_no": f"RK{sh.id:05d}", "expiry_date": "见包装喷码", "location_code": "A-05-0" + str((sh.id % 8) + 1), "quality_status": "QUALIFIED", "designation": f"{d.org_name}定向" if sh.id % 3 == 0 else "公共应急池", "demand_id": d.id})
            io = m.InboundOrder(code=f"RK2026{inbound_seq:05d}", warehouse_id=wid, shipment_id=sh.id, tracking_no=sh.tracking_no, status="CONFIRMED", items=items_in, notes="验收合格后上架，关联到货运单", created_by_id=wh_u.id, created_by_name="李库员", confirmed_by="赵仓管", confirmed_at=sh.signed_at or now, created_at=sh.signed_at or now, cost_bearer="仓库互助承担")
            db.add(io)
            for item_row in items_in:
                di_list = db.query(m.DemandItem).filter_by(demand_id=d.id, item_name=item_row["item_name"]).all()
                for di in di_list:
                    di.inbound_qty = (di.inbound_qty or 0) + item_row["qty"]
                key = (wid, item_row["item_name"])
                inv = inv_cache.get(key)
                if not inv:
                    inv = m.Inventory(warehouse_id=wid, item_name=item_row["item_name"], sku=f"SKU-{len(inv_cache)+101}", category="入库物资", batch_no=item_row["batch_no"], expiry_date=item_row["expiry_date"], quality_status="QUALIFIED", designation=item_row["designation"], quantity=0, reserved_qty=0, unit=item_row["unit"], location_code=item_row["location_code"])
                    db.add(inv)
                    db.flush()
                    inv_cache[key] = inv
                before = inv.quantity or 0
                inv.quantity = before + item_row["qty"]
                db.add(m.StockLedger(warehouse_id=wid, type="INBOUND", ref_code=io.code, item_name=inv.item_name, batch_no=inv.batch_no, change_qty=item_row["qty"], before_qty=before, after_qty=inv.quantity, operator_name="赵仓管", note="到货签收确认后验收入库", created_at=sh.signed_at or now))
            sh.inbound_qty = sh.total_qty
            inbound_seq += 1

        # 构造已出库与已送达分发的样本，体现累计分发与库存扣减
        out_specs = [
            (0, demands[0].id, "云岭县青溪镇第三中学安置点", "瓶装饮用水", 680, "SIGNED"),
            (0, demands[0].id, "云岭县河湾村安置点", "自热米饭/方便面组合", 360, "SIGNED"),
            (1, demands[3].id, "青溪镇文体中心安置点", "加固折叠床", 95, "SIGNED"),
            (1, demands[0].id, "青溪镇沿河村安置点", "瓶装饮用水", 240, "SHIPPED"),
            (0, None, "县应急通信前方指挥部", "强光防爆头灯", 32, "PENDING_CONFIRM"),
        ]
        for seq, (wi, did, dest, name, qty, st) in enumerate(out_specs, 1):
            wid = warehouses[wi].id
            inv = db.query(m.Inventory).filter_by(warehouse_id=wid, item_name=name, quality_status="QUALIFIED").first()
            if not inv:
                continue
            actual = min(qty, max(0, (inv.quantity or 0) - (inv.reserved_qty or 0)))
            before = inv.quantity or 0
            o = m.OutboundOrder(code=f"CK2026{seq:05d}", warehouse_id=wid, demand_id=did, destination=dest, status=st, items=[{"item_name": name, "qty": actual, "unit": inv.unit, "inventory_id": inv.id, "batch_no": inv.batch_no}], notes="按需求紧急度与批次近效期优先出库", cost_bearer="仓库互助承担", created_by_id=wh_u.id, created_by_name="赵仓管", confirmed_by="赵仓管" if st != "PENDING_CONFIRM" else "", created_at=now - timedelta(hours=10 * seq))
            if st in ("SHIPPED", "SIGNED"):
                inv.quantity = max(0, before - actual)
                o.shipped_at = now - timedelta(hours=8 * seq)
                db.add(m.StockLedger(warehouse_id=wid, type="OUTBOUND", ref_code=o.code, item_name=name, batch_no=inv.batch_no, change_qty=-actual, before_qty=before, after_qty=inv.quantity, operator_name="赵仓管", note="复核出库并交付承运车辆"))
            else:
                inv.reserved_qty = (inv.reserved_qty or 0)
            if st == "SIGNED":
                o.signed_at = now - timedelta(hours=6 * seq)
                if did:
                    for di in db.query(m.DemandItem).filter_by(demand_id=did, item_name=name).all():
                        di.distributed_qty = (di.distributed_qty or 0) + actual
            db.add(o)

        # 异常物流记录
        exceptions_parent = db.query(m.Shipment).filter_by(status="IN_TRANSIT").limit(2).all()
        for idx, sh in enumerate(exceptions_parent):
            sh.has_exception = True
            sh.exception_type = "外包装受潮" if idx == 0 else "道路塌方临时绕行"
            sh.status = "EXCEPTION" if idx == 0 else "IN_TRANSIT"
            db.add(m.LogisticsException(shipment_id=sh.id, type=sh.exception_type, qty=20 if idx == 0 else 0, description="转运点短时降雨导致外箱受潮，已隔离待验收复核。" if idx == 0 else "前方国道临时交通管制，车辆绕行省道，预计延误 6 小时。", status="OPEN", handler="物流协调员", created_at=now - timedelta(hours=3 + idx * 4)))

        # 志愿者档案与双级授权
        p1 = m.VolunteerProfile(user_id=vol_u.id, real_name="周宁", home_region="云岭县青溪镇", service_regions="云岭县青溪镇、河湾镇", local_proof="青溪镇青华社区居住证明（编号 QX-2026-118）", local_status="VERIFIED", official_org="云岭县应急管理局志愿服务协调站", auth_no="云应急志授〔2026〕031号", auth_scope="物资清点协助、物流跟单、需求草稿协助", auth_doc="授权函扫描件_云应急志授031号.pdf", auth_valid_until=(date.today() + timedelta(days=35)).isoformat(), official_status="VERIFIED", verifier="平台资质专员·苏明远", hours=18.5, tasks_done=7)
        p2_user = pool[3]
        p2 = m.VolunteerProfile(user_id=p2_user.id, real_name=p2_user.name, home_region="青溪镇", service_regions="青溪镇", local_proof="青溪镇临时居住证照片", local_status="VERIFIED", official_org="青溪镇人民政府应急办", auth_no="青应急志授〔2026〕019号", auth_scope="现场装卸与秩序引导协助", auth_doc="青政办授权函_019.jpg", auth_valid_until=(date.today() + timedelta(days=20)).isoformat(), official_status="PENDING_OFFICIAL", hours=6, tasks_done=2)
        p3_user = pool[8]
        p3 = m.VolunteerProfile(user_id=p3_user.id, real_name=p3_user.name, home_region="云岭县河湾镇", service_regions="云岭县全县", local_proof="河湾镇村集体工作证明", local_status="VERIFIED", official_org="共青团云岭县委", auth_no="云团志授〔2026〕044号", auth_scope="医疗物资信息核对、非接触式物资登记", auth_doc="团委授权函_044.pdf", auth_valid_until=(date.today() + timedelta(days=45)).isoformat(), official_status="VERIFIED", verifier="平台资质专员·王审核", hours=32, tasks_done=11)
        db.add_all([p1, p2, p3])
        db.flush()
        vol_u.volunteer_hours = 18.5
        p2_user.volunteer_hours = 6
        p3_user.volunteer_hours = 32
        assignments = [
            m.VolunteerAssignment(volunteer_id=p1.id, user_id=vol_u.id, event_id=events[1].id, demand_id=demands[3].id, role_package="LOGISTICS_ASSIST", scope_description="协助核对棉被与折叠床运单轨迹、提醒超时未发运认领人", valid_until=(date.today() + timedelta(days=20)).isoformat(), reason="本人熟悉青溪镇安置点分布，已完成线下授权", event_status="APPROVED", demand_status="APPROVED", hours_logged=12.5, review_comment="同意协助本需求单物流跟单，不含最终签收权限"),
            m.VolunteerAssignment(volunteer_id=p3.id, user_id=p3_user.id, event_id=events[0].id, demand_id=demands[2].id, role_package="ARRIVAL_ASSIST", scope_description="协助医院接收点拍摄外包装与登记清点草稿", valid_until=(date.today() + timedelta(days=25)).isoformat(), reason="有急救培训证书，熟悉物资批次记录", event_status="APPROVED", demand_status="PENDING", hours_logged=0, review_comment="事件准入已通过，待县人民医院确认按单授权"),
            m.VolunteerAssignment(volunteer_id=p2.id, user_id=p2_user.id, event_id=events[1].id, demand_id=demands[4].id, role_package="DEMAND_DRAFT", scope_description="协助录入儿童用品补充需求草稿", valid_until=(date.today() + timedelta(days=15)).isoformat(), reason="协助安置点老师整理需求表格", event_status="PENDING", demand_status="PENDING", hours_logged=0),
            m.VolunteerAssignment(volunteer_id=p1.id, user_id=vol_u.id, event_id=events[0].id, demand_id=demands[0].id, role_package="ARRIVAL_ASSIST", scope_description="协助中心仓核对到达饮用水清点草稿并拍照", valid_until=(date.today() + timedelta(days=20)).isoformat(), reason="经中心仓需求协调组确认需要现场协助", event_status="APPROVED", demand_status="APPROVED", hours_logged=6, review_comment="仅限清点草稿与资料整理，最终入库须由赵仓管确认"),
            m.VolunteerAssignment(volunteer_id=p1.id, user_id=vol_u.id, event_id=events[0].id, demand_id=demands[9].id, role_package="DEMAND_DRAFT", scope_description="协助整理女性卫生用品补充需求草稿", valid_until=(date.today() + timedelta(days=15)).isoformat(), reason="帮助安置点工作人员整理线上表格", event_status="APPROVED", demand_status="APPROVED", hours_logged=0, review_comment="同意代拟草稿，正式提交须需求方确认"),
        ]
        db.add_all(assignments)

        # 初始额外证书（确保演示账号直接有 3 张可查验证书）
        for idx, (title, summary) in enumerate([
            ("云岭地震应急物资捐赠荣誉证书", "已核验签收：瓶装饮用水 180 箱，由云岭县应急物资中心仓接收"),
            ("应急医疗驰援爱心证书", "已核验签收：无菌医用纱布块 120 包，由云岭县人民医院接收"),
            ("防汛安置保障特别致谢证书", "已核验签收：加固折叠床 36 张，由青溪镇晨光安置点接收"),
        ]):
            cert_no = f"RL202612{1000 + idx}"
            if not db.query(m.Certificate).filter_by(cert_no=cert_no).first():
                db.add(m.Certificate(user_id=donor_u.id, cert_no=cert_no, verify_code=f"VERIFY{idx+1}8", demand_title=title, summary=summary))

        check_badges_for_user(db, donor_u)
        db.add_all([
            m.UserBadge(user_id=vol_u.id, code="LOCAL_SPROUT", name="乡土微光", category="志愿同行", icon="pin", description="本地志愿者完成首个官方授权协作岗位"),
            m.UserBadge(user_id=vol_u.id, code="PRECISION_ASSIST", name="精准协办", category="志愿同行", icon="check", description="现场清点与运单核对准确率达 100%"),
        ])
        vol_u.points = 280

        # 通知与审计
        db.add_all([
            m.Notification(user_id=donor_u.id, title="认领将在 5 小时后到期", content="您在“洪涝安置点折叠床与棉被缺口补充”中的认领还未填写运单，请及时填写或申请延期。", type="WARN"),
            m.Notification(user_id=donor_u.id, title="您的捐赠物资已签收", content="感谢您驰援云岭震区，电子捐赠证书已生成。", type="SUCCESS"),
            m.Notification(user_id=demand_u.id, title="有新的认领待跟进", content="本机构需求新增 6 笔认领意向，其中 3 笔尚未填写运单。", type="INFO"),
            m.Notification(user_id=vol_u.id, title="需求方已批准您的按单授权", content="您已获得“洪涝安置点折叠床与棉被缺口补充”的物流跟单协助权限，有效期 20 天。", type="SUCCESS"),
            m.AuditLog(user_name="王审核", action="初审通过", resource="XQ20260004", detail="现场安置照片与机构盖章文件一致，同意提交批复"),
            m.AuditLog(user_name="苏明远", action="需求批复", resource="XQ20260004", detail="批复折叠床 760 张、加厚棉被 1500 床，公开募集"),
            m.AuditLog(user_name="赵仓管", action="确认入库", resource="RK20260001", detail="核对运单与批次数量，验收入库并上架 A 区"),
        ])
        # 计算热度与仓库占用
        for idx, ev in enumerate(events):
            ev.heat_score = round(ev.heat_score + sum((d.view_count or 0) * 0.2 for d in demands if d.event_id == ev.id), 0)
        for w in warehouses:
            total = db.query(func.sum(m.Inventory.quantity)).filter_by(warehouse_id=w.id).scalar() or 0
            w.used_capacity = min(total / 4, w.capacity * 0.85)

        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    import sys
    seed_all(force="--reset" in sys.argv)
