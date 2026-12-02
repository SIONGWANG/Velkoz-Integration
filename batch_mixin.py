# batch_mixin.py — 1.26.2 批次任务台 / 编号查询 / 验收统计 / 复制到待终验 / 项目设置
import os
import datetime
import logging

import pandas as pd
import streamlit as st

import ledger
import delivery
from utils import (
    APP_VERSION, IMAGE_EXTENSIONS,
    get_project_tree, set_project_tree, save_categories_config,
    iter_category_leaves,
)

STATUS_ICON = {"未验收": "⚪", "初验中": "🟡", "已验收": "🟢"}


def _fmt_time(ts):
    try:
        return datetime.datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


def _list_images(folder, limit=4):
    try:
        names = [f for f in os.listdir(folder)
                 if f.lower().endswith(IMAGE_EXTENSIONS) and os.path.isfile(os.path.join(folder, f))]
    except OSError:
        return []
    names.sort()
    return [os.path.join(folder, n) for n in names[:limit]]


class BatchMixin:
    """批次台与数据查询界面。"""

    # ── 顶部导航 ──
    def render_top_nav(self):
        page = st.session_state.get("page", "batches")
        c0, c1, c2, c3, c4, c5 = st.columns([2.1, 1.05, 1.05, 1.05, 1.05, 2.0])
        with c0:
            st.markdown(f"**{APP_VERSION}** · 审视之眼pro")
        nav = [
            ("📦 批次台", "batches"),
            ("🔍 编号查询", "query"),
            ("📊 验收统计", "stats"),
            ("⚙️ 设置", "settings"),
        ]
        for col, (label, key) in zip((c1, c2, c3, c4), nav):
            with col:
                if st.button(label, use_container_width=True,
                             type="primary" if page == key else "secondary",
                             key=f"nav_{key}"):
                    self._goto_page(key)
        with c5:
            self.render_verifier_switcher()
        if page in ("accept", "batch_detail"):
            batch_name = st.session_state.get("current_batch_name", "")
            left, mid = st.columns([1, 5])
            with left:
                if st.button("← 返回批次台", use_container_width=True, key="nav_back"):
                    self._goto_page("batches")
            with mid:
                if batch_name:
                    st.caption(f"当前批次：**{batch_name}**")
        if page == "accept":
            current = (st.session_state.get("verifier_name")
                       or st.session_state.get("operator_name") or "").strip()
            if not current:
                st.warning("⚠️ 还没有设置验收员，记录无法归属。请点右上角「👤 验收员」填写姓名。")
        st.divider()

    # ── 验收员（本机绑定，可随时切换）──
    def render_verifier_switcher(self):
        """右上角验收员徽章：本机记住，进入批次时自动写入记录。"""
        current = (st.session_state.get("verifier_name")
                   or st.session_state.get("operator_name") or "").strip()
        label = f"👤 验收员：{current or '未设置'}"
        with st.popover(label, use_container_width=True):
            st.markdown("**当前验收员**")
            st.caption("姓名保存在本机，进入批次时自动写入记录名和「验收员」列。")
            try:
                names = ledger.known_verifiers()
            except Exception:
                names = []
            if current and current not in names:
                names.insert(0, current)
            if names:
                default = names.index(current) if current in names else 0
                pick = st.selectbox("常用验收员", names, index=default,
                                    key="verifier_pick")
                if st.button("切换为这位验收员", use_container_width=True,
                             type="primary", key="verifier_pick_btn"):
                    self._set_verifier(pick)
            manual = st.text_input("或直接输入姓名", value=current,
                                   key="verifier_manual",
                                   placeholder="例如：张三")
            if st.button("保存姓名", use_container_width=True,
                         key="verifier_manual_btn"):
                self._set_verifier(manual)
            st.caption("也可以到「设置 → 项目与类目设置 → 个人设置」修改。")

    def _set_verifier(self, name):
        clean = self._sanitize_operator_name(str(name or "")).strip()
        if not clean:
            st.warning("验收员姓名不能为空。")
            return
        st.session_state.verifier_name = clean
        self._save_settings()
        st.rerun()

    def _goto_page(self, page):
        st.session_state.page = page
        if page in ("batches", "query", "stats", "settings"):
            st.session_state.current_id = None
            st.session_state.data_groups = []
            st.session_state.current_batch_id = None
            st.session_state.current_batch_name = ""
            st.session_state.show_delivery_confirm = False
            st.session_state._delivery_result = None
        st.rerun()

    # ── 批次任务台 ──
    def render_batch_home(self):
        st.markdown("## 📦 批次任务台")
        config = ledger.load_projects_config()
        projects = [p["name"] for p in ledger.enabled_projects(config)]
        if not projects:
            st.warning("还没有启用任何项目，请到「设置」里添加项目。")
            return

        # 启动提示：只提示，不自动导入
        self._render_startup_notice()

        top = st.columns([1.4, 1.4, 1.4, 1.2])
        with top[0]:
            project = st.selectbox("项目", projects, key="batch_project")
        with top[1]:
            side_label = st.selectbox("数据侧", ["全部", "02-待验收", "03-申请终验"], key="batch_side")
            side = {"全部": None, "02-待验收": "02", "03-申请终验": "03"}[side_label]
        with top[2]:
            status_label = st.selectbox("状态", ["全部", "未验收", "初验中", "已验收"], key="batch_status")
            status = None if status_label == "全部" else status_label
        with top[3]:
            st.write("")
            if st.button("🔄 刷新批次", use_container_width=True, type="primary", key="refresh_batches"):
                self._run_refresh([project])

        keyword = st.text_input("搜索批次 / 提交方 / 类目", key="batch_keyword",
                                placeholder="输入批次名、提交方或类目关键词…")
        current_verifier = (st.session_state.get("verifier_name")
                            or st.session_state.get("operator_name") or "").strip()
        st.caption(
            f"当前验收员：**{current_verifier or '未设置'}**　|　"
            f"上次刷新：{ledger.last_scan_text() or '尚未建立索引'}"
        )

        counts = ledger.counts_by_status(project, side="02")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("⚪ 未验收", counts.get("未验收", 0), help="02 待验收中还没有开始验收的批次")
        c2.metric("🟡 初验中", counts.get("初验中", 0), help="已经开始验收、尚未全部完成的批次")
        c3.metric("🟢 已验收", counts.get("已验收", 0), help="本批编号已全部验收完成的批次")
        c4.metric("📦 03 已交付批次", len(ledger.list_batches(project, side="03")),
                  help="03 申请终验中的历史批次（只读）")

        batches = ledger.list_batches(project, side=side, status=status, keyword=keyword)
        if not batches:
            st.info("当前筛选条件下没有批次。首次使用请点击「刷新批次」建立索引。")
            return

        rows = []
        for b in batches:
            total = int(b["total"] or 0)
            done = total if b["side"] == "03" else int(b["done"] or 0)
            rows.append({
                "项目": b["project"],
                "侧": "02 待验收" if b["side"] == "02" else "03 申请终验",
                "类目": b.get("category") or "—",
                "提交方": b.get("submitter") or "—",
                "批次": b["name"],
                "编号数": total,
                "已验": done,
                "进度": (done / total) if total else 0.0,
                "状态": f"{STATUS_ICON.get(b['status'], '')} {b['status']}",
                "验收员": b.get("verifiers") or "—",
                "最近更新": _fmt_time(b.get("mtime")),
            })
        df = pd.DataFrame(rows)
        event = st.dataframe(
            df, use_container_width=True, hide_index=True,
            on_select="rerun", selection_mode="single-row",
            key="batch_table",
            column_config={
                "编号数": st.column_config.NumberColumn("编号数", width="small"),
                "已验": st.column_config.NumberColumn("已验", width="small"),
                "进度": st.column_config.ProgressColumn(
                    "进度", min_value=0.0, max_value=1.0, format="percent", width="small"),
            },
        )
        st.caption("点击任意一行进入批次：02 批次进入验收界面；03 批次为只读历史。")

        selected = getattr(getattr(event, "selection", None), "rows", []) or []
        if selected:
            idx = selected[0]
            if 0 <= idx < len(batches):
                self._open_batch(batches[idx])

    def _render_startup_notice(self):
        if "startup_new_batches" not in st.session_state:
            st.session_state.startup_new_batches = []
            # 只有已经建过索引才提示，避免首次使用把全部批次都算成“新批次”
            if ledger.last_scan_text():
                try:
                    st.session_state.startup_new_batches = ledger.quick_discover()
                except Exception:
                    st.session_state.startup_new_batches = []
        new_batches = st.session_state.get("startup_new_batches") or []
        if new_batches:
            names = "、".join(os.path.basename(x["path"]) for x in new_batches[:5])
            more = f" 等 {len(new_batches)} 个" if len(new_batches) > 5 else ""
            st.info(f"🔔 发现 {len(new_batches)} 个新批次：{names}{more}。点击「刷新批次」后才会纳入。")

    def _run_refresh(self, projects):
        with st.status("正在刷新批次索引…", expanded=True) as status:
            def progress(text, cur, total):
                status.update(label=f"{text}  {cur}/{total}")

            stats = ledger.refresh(projects=projects, progress=progress)
            status.update(label="刷新完成", state="complete", expanded=False)
        st.session_state.startup_new_batches = []
        msg = f"✅ 刷新完成：新增 {stats['new']}，更新 {stats['updated']}，跳过 {stats['skipped']}"
        if stats["errors"]:
            msg += f"，异常 {len(stats['errors'])}"
        st.success(msg)
        if stats["errors"]:
            with st.expander("查看异常"):
                st.code("\n".join(stats["errors"][:50]))
        st.rerun()

    def _open_batch(self, batch):
        st.session_state.current_batch_id = batch["id"]
        st.session_state.current_batch_name = batch["name"]
        st.session_state.current_project = batch["project"]
        if batch["side"] != "02":
            st.session_state.detail_batch_id = batch["id"]
            st.session_state.page = "batch_detail"
            st.rerun()
            return
        self.open_batch_for_acceptance(batch)

    def open_batch_for_acceptance(self, batch):
        path = batch["path"]
        if not os.path.isdir(path):
            st.error(f"批次目录不存在：{path}")
            return
        from disk_io import scan_files_from_disk

        self.reset_task_state()
        st.session_state.root_path = path
        st.session_state.current_project = batch["project"]
        st.session_state.current_batch_id = batch["id"]
        st.session_state.current_batch_name = batch["name"]

        # 本机绑定验收员：进入批次时自动带出；旧配置只有操作员名时自动沿用。
        if (not st.session_state.get("verifier_name")
                and st.session_state.get("operator_name")):
            st.session_state.verifier_name = st.session_state.operator_name
            try:
                self._save_settings()
            except Exception:
                logging.warning("进入批次时自动保存验收员失败", exc_info=True)

        st.session_state.show_delivery_confirm = False
        st.session_state._delivery_result = None
        st.session_state.scan_cache_buster += 1
        scanned = scan_files_from_disk(
            path, st.session_state.scan_cache_buster,
            rules_json=__import__("json").dumps(st.session_state.scan_rules, sort_keys=True, ensure_ascii=False),
        )
        if not scanned:
            st.error("这个批次下没有找到可验收的编号文件夹（可能仍在解压，或编号规则不匹配）。")
            return
        st.session_state.data_groups = scanned
        st.session_state.current_id = scanned[0]["id"]
        st.session_state.page = "accept"
        st.rerun()

    # ── 03 只读批次详情 ──
    def render_batch_detail(self):
        batch = ledger.get_batch(st.session_state.get("detail_batch_id"))
        if not batch:
            st.warning("批次不存在，请返回批次台。")
            return
        st.markdown(f"## 📄 {batch['name']}")
        st.caption(
            f"项目：{batch['project']}　|　侧：03 申请终验（只读）　|　"
            f"状态：{STATUS_ICON.get(batch['status'], '')} {batch['status']}　|　"
            f"编号：{batch['total'] if batch['side'] == '03' else batch['done']}/{batch['total']}"
        )
        if batch["side"] == "03":
            st.info("这是 03 申请终验中的历史批次，只读展示。终验中 / 交付状态由领导维护，平台不改动。")
        c1, c2, c3 = st.columns([1, 1, 3])
        with c1:
            if st.button("📂 打开文件夹", use_container_width=True, key="detail_open"):
                self.open_in_system(batch["path"])
        with c2:
            linked = ledger.get_batch(batch.get("linked_batch_id")) if batch.get("linked_batch_id") else None
            if linked and st.button("↔ 关联的 02 批次", use_container_width=True, key="detail_link"):
                self._open_batch(linked)
        with c3:
            st.caption(batch["path"])

        items = ledger.get_batch_items(batch["id"])
        if not items:
            st.info("没有编号数据。")
            return
        df = pd.DataFrame([{
            "编号": it["image_id"],
            "结果": it.get("result") or "",
            "验收员": it.get("verifier") or "",
            "备注": it.get("note") or "",
            "验收时间": it.get("checked_at") or "",
        } for it in items])
        st.dataframe(df, use_container_width=True, hide_index=True, height=420)

        ids = [it["image_id"] for it in items]
        pick = st.selectbox("查看某个编号的原图", ids, key="detail_pick")
        if st.button("🖼️ 加载原图", key="detail_load_img"):
            it = next((x for x in items if x["image_id"] == pick), None)
            imgs = _list_images(it["folder"]) if it else []
            if not imgs:
                st.warning("该编号文件夹下没有图片。")
            else:
                cols = st.columns(min(2, len(imgs)))
                for col, p in zip(cols, imgs):
                    with col:
                        st.image(p, caption=os.path.basename(p), use_container_width=True)

    # ── 编号查询 ──
    def render_id_query(self):
        st.markdown("## 🔍 编号查询")
        st.caption("输入完整编号，查询它落在哪些批次、由谁验收、结果与错误备注。")
        with st.form("id_query_form", border=False):
            c1, c2 = st.columns([4, 1])
            with c1:
                q = st.text_input("编号", key="id_query_input", placeholder="例如 31124201",
                                  label_visibility="collapsed")
            with c2:
                do_query = st.form_submit_button("查询", use_container_width=True, type="primary")

            if do_query and q.strip():
                st.session_state.id_query_value = q.strip()
        value = st.session_state.get("id_query_value", "").strip()
        if not value:
            return

        records = ledger.query_id(value)
        items = ledger.query_item_anywhere(value)
        if not records and not items:
            st.warning(f"没有找到编号 {value}。请确认编号完整，或先刷新批次索引。")
            return

        head_l, head_r = st.columns([4, 1])
        with head_l:
            st.markdown(f"### 编号 `{value}`")
        with head_r:
            if st.button("清空查询", use_container_width=True, key="id_query_clear"):
                st.session_state.id_query_value = ""
                st.rerun()
        m1, m2, m3 = st.columns(3)
        m1.metric("验收记录", len(records))
        m2.metric("涉及批次", len({r["batch_id"] for r in records}))
        m3.metric("数据落点", len(items))
        if records:
            st.markdown("**验收记录**")
            for r in records:
                icon = STATUS_ICON.get(r.get("batch_status"), "")
                with st.container(border=True):
                    st.markdown(
                        f"**{r['project']} / {r['batch_name']}**　"
                        f"{'02 待验收' if r['side'] == '02' else '03 申请终验'}　{icon} {r.get('batch_status','')}"
                    )
                    cat = r.get("category_path") or " / ".join(
                        x for x in [r.get("l1"), r.get("l2"), r.get("l3"), r.get("l4")] if x)
                    st.caption(
                        f"验收员：{r.get('verifier') or '—'}　|　结果：{r.get('result') or '—'}　|　"
                        f"时间：{r.get('checked_at') or '—'}　|　类目：{cat or '—'}"
                    )
                    if r.get("note"):
                        st.write(f"备注：{r['note']}")
                    if r.get("tags"):
                        st.caption(f"标签：{r['tags']}")
                    if r.get("screenshots"):
                        st.caption(f"错误截图：{r['screenshots']}")
                    b1, b2 = st.columns([1, 1])
                    with b1:
                        if st.button("进入该批次", key=f"q_enter_{r['batch_id']}_{r['id']}",
                                     use_container_width=True):
                            batch = ledger.get_batch(r["batch_id"])
                            if batch:
                                self._open_batch(batch)
                    with b2:
                        if st.button("打开编号文件夹", key=f"q_open_{r['batch_id']}_{r['id']}",
                                     use_container_width=True):
                            it = ledger.get_item(r["batch_id"], value)
                            if it:
                                self.open_in_system(it["folder"])

        if items:
            st.markdown("**数据落点**")
            for it in items:
                st.caption(
                    f"{it['project']} / {it['batch_name']}　"
                    f"（{'02' if it['side']=='02' else '03'}）　{it.get('result') or '未验收'}"
                )

        # 原图
        folder = next((it["folder"] for it in items if it.get("folder")), None)
        if folder:
            st.markdown("**原图**")
            imgs = _list_images(folder, limit=4)
            if not imgs:
                st.caption("编号文件夹下没有图片。")
            else:
                cols = st.columns(min(2, len(imgs)))
                for col, p in zip(cols, imgs):
                    with col:
                        st.image(p, caption=os.path.basename(p), use_container_width=True)
                if st.button("📂 打开编号文件夹", key="query_open_folder"):
                    self.open_in_system(folder)

    # ── 验收员统计 ──
    def render_verifier_stats(self):
        st.markdown("## 📊 验收员统计")
        config = ledger.load_projects_config()
        projects = ["全部"] + [p["name"] for p in ledger.enabled_projects(config)]
        project_label = st.selectbox("项目", projects, key="stats_project")
        project = None if project_label == "全部" else project_label

        stats = ledger.verifier_stats(project)
        if not stats:
            st.info("还没有验收记录。")
            return

        total_images = sum(int(s["images"] or 0) for s in stats)
        latest = max((s["last_at"] or "" for s in stats), default="")
        m1, m2, m3 = st.columns(3)
        m1.metric("验收员人数", len(stats))
        m2.metric("验过编号合计", total_images)
        m3.metric("最近验收", latest[:16] if latest else "—")

        df = pd.DataFrame([{
            "验收员": s["verifier"],
            "验过批次": s["batches"],
            "验过编号": s["images"],
            "最近验收": s["last_at"] or "",
        } for s in stats])
        st.dataframe(
            df, use_container_width=True, hide_index=True,
            column_config={
                "验过批次": st.column_config.NumberColumn("验过批次", width="small"),
                "验过编号": st.column_config.NumberColumn("验过编号", width="small"),
            },
        )
        chart_df = df.set_index("验收员")[["验过编号"]]
        if len(chart_df) > 1:
            st.caption("各验收员验过编号数")
            st.bar_chart(chart_df, height=220)

        verifier_names = [s["verifier"] for s in stats]
        current_verifier = st.session_state.get("verifier_name") or st.session_state.get("operator_name") or ""
        default_idx = verifier_names.index(current_verifier) if current_verifier in verifier_names else 0
        verifier = st.selectbox("查看某位验收员的批次", verifier_names,
                                index=default_idx, key="stats_verifier")
        batches = ledger.verifier_batches(verifier, project)
        if batches:
            rows = [{
                "项目": b["project"],
                "侧": "02" if b["side"] == "02" else "03",
                "批次": b["name"],
                "该员已验": b["verified"],
                "批次总数": b["total"],
                "状态": b["status"],
                "最近验收": b.get("last_at") or "",
            } for b in batches]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # ── 复制到待终验 ──
    def render_delivery_panel(self):
        """02 验收页 A 区：把本批合格编号复制成 03 新批次。"""
        batch_id = st.session_state.get("current_batch_id")
        if not batch_id:
            return
        batch = ledger.get_batch(batch_id)
        if not batch or batch.get("side") != "02":
            return

        st.divider()
        st.caption("📮 复制到待终验")

        result = st.session_state.get("_delivery_result")
        if result:
            if result.get("ok"):
                st.success(
                    f"✅ 已复制 {result['copied']}/{result['total']} 个编号，"
                    f"共 {result['files']} 个文件\n"
                    f"批次：{result['batch_name']}\n{result['batch_dir']}"
                )
                if result.get("duplicates"):
                    st.warning(f"⚠️ 目标中原本已有 {len(result['duplicates'])} 个同编号，"
                               f"已照样复制并覆盖同名文件。")
                if result.get("missing"):
                    st.warning(f"⚠️ {len(result['missing'])} 个编号源文件夹不存在，已跳过。")
                if result.get("errors"):
                    with st.expander(f"⚠️ {len(result['errors'])} 个异常"):
                        st.code("\n".join(result["errors"][:50]))
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("📂 打开 03 批次文件夹", use_container_width=True,
                                 key="delivery_open_target"):
                        self.open_in_system(result["batch_dir"])
                with c2:
                    if st.button("✖ 清除结果", use_container_width=True, key="delivery_clear"):
                        st.session_state._delivery_result = None
                        st.rerun()
            else:
                st.error(result.get("msg") or "复制失败。")
                if st.button("✖ 清除结果", use_container_width=True, key="delivery_clear_err"):
                    st.session_state._delivery_result = None
                    st.rerun()
            return

        items = ledger.get_qualified_items(batch_id)
        if not items:
            st.info("这个批次还没有「合格 / 修改后合格」的编号，暂无可复制的数据。")
            return

        accept_text = ledger.batch_last_checked_at(batch_id)
        accept_date = (delivery.date_from_checked_at(accept_text)
                       or delivery.derive_accept_date([it.get("checked_at") for it in items]))
        plan = delivery.plan_delivery(
            batch, items,
            task_type=st.session_state.get("task_type", "新标"),
            fallback_verifier=self._active_verifier(),
            accept_date=accept_date,
        )
        if not plan.get("ok"):
            st.warning(plan.get("reason") or "无法生成复制计划。")
            return

        st.markdown(f"**目标批次**：`{plan['batch_name']}`")
        st.caption(f"合格编号 {plan['total']} 个　|　目标位置：{plan['qualified_dir']}")
        if plan["existing_batch"]:
            st.info("目标批次已存在，本次会把编号合并进去，不删除原有内容。")
        if plan["duplicates"]:
            preview = "、".join(plan["duplicates"][:8])
            more = " 等" if len(plan["duplicates"]) > 8 else ""
            st.warning(f"⚠️ 目标中已有 {len(plan['duplicates'])} 个同编号（{preview}{more}），"
                       f"将照样复制，同名文件会被覆盖。")
        if plan["missing"]:
            preview = "、".join(plan["missing"][:8])
            more = " 等" if len(plan["missing"]) > 8 else ""
            st.warning(f"⚠️ {len(plan['missing'])} 个编号的源文件夹不存在（{preview}{more}），复制时会跳过。")
        remain = (batch.get("total") or 0) - (batch.get("done") or 0)
        if remain > 0:
            st.caption(f"批次还有 {remain} 个编号没有最终结果；本次只复制已合格的编号。")

        if not st.session_state.get("show_delivery_confirm"):
            if st.button("📮 复制到待终验", type="primary", use_container_width=True,
                         key="btn_delivery_start"):
                st.session_state.show_delivery_confirm = True
                st.rerun()
            return

        st.warning("确认后将创建 03 批次并复制合格编号；不会删除、移动或改名 02 的源数据。")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("❌ 取消", use_container_width=True, key="delivery_cancel"):
                st.session_state.show_delivery_confirm = False
                st.rerun()
        with c2:
            if st.button("✅ 确认复制", use_container_width=True, type="primary",
                         key="delivery_confirm"):
                self._run_delivery(plan)

    def _run_delivery(self, plan):
        with st.status("正在复制到待终验…", expanded=True) as status:
            def progress(cur, total, image_id):
                status.update(label=f"正在复制 {image_id}  ({cur}/{total})")

            result = delivery.execute_plan(plan, progress=progress)
            if result.get("ok"):
                status.update(
                    label=f"✅ 复制完成：{result['copied']}/{result['total']} 个编号",
                    state="complete", expanded=False)
            else:
                status.update(label="❌ 复制失败", state="error")

        st.session_state.show_delivery_confirm = False
        if result.get("ok"):
            try:
                ledger.index_batch_path(result["batch_dir"])
            except Exception:
                import logging
                logging.warning("新 03 批次写入索引失败", exc_info=True)
            st.session_state._delivery_result = result
            st.balloons()
        else:
            st.session_state._delivery_result = {
                "ok": False, "msg": result.get("msg") or "复制失败。"}
        st.rerun()

    # ── 项目与类目设置 ──
    def render_project_settings(self):
        st.markdown("## ⚙️ 项目与类目设置")
        st.caption("本机设置只保存在当前电脑；共享盘只读，平台不会删除或移动源数据。")

        with st.container(border=True):
            st.markdown("### 👤 个人设置")
            st.caption("验收员姓名保存在本机，进入批次时自动写入记录名和「验收员」列。")
            v = st.text_input("验收员姓名", value=st.session_state.get("verifier_name", ""),
                              key="cfg_verifier_name",
                              help="写入验收记录 CSV 的「验收员」列；留空沿用操作员名称。")
            if v != st.session_state.get("verifier_name", ""):
                st.session_state.verifier_name = v.strip()
                self._save_settings()
            if not (st.session_state.get("verifier_name")
                    or st.session_state.get("operator_name")):
                st.warning("建议先填写验收员姓名，否则记录无法归属。")

        config = ledger.load_projects_config()

        with st.container(border=True):
            st.markdown("### 🗂️ 共享盘位置")
            st.caption("只读取 02 批次并写入验收记录；03 只在用户确认后复制新批次。")
            c1, c2 = st.columns(2)
            with c1:
                source_root = st.text_input("02 待验收根目录", value=config.get("source_root", ""), key="cfg_source_root")
            with c2:
                delivery_root = st.text_input("03 申请终验根目录", value=config.get("delivery_root", ""), key="cfg_delivery_root")

        st.markdown("### 项目")
        st.caption("每个项目一套类目；停用的项目不会出现在批次台。")
        projects = config.get("projects", [])
        new_projects = []
        for i, p in enumerate(projects):
            c1, c2, c3 = st.columns([2, 2, 1])
            with c1:
                name = st.text_input(f"项目名 {i+1}", value=p["name"], key=f"cfg_proj_name_{i}",
                                     label_visibility="collapsed")
            with c2:
                enabled = st.checkbox("启用", value=p.get("enabled", True), key=f"cfg_proj_en_{i}")
            with c3:
                st.caption(p["name"])
            if name.strip():
                new_projects.append({
                    "name": name.strip(),
                    "enabled": enabled,
                    "source_dir": name.strip(),
                    "delivery_dir": name.strip(),
                })

        with st.expander("➕ 新增项目"):
            new_name = st.text_input("项目名称", key="cfg_new_project")
            if st.button("添加项目", key="cfg_add_project") and new_name.strip():
                if new_name.strip() not in [p["name"] for p in new_projects]:
                    new_projects.append({"name": new_name.strip(), "enabled": True,
                                         "source_dir": new_name.strip(), "delivery_dir": new_name.strip()})
                    st.rerun()

        if st.button("💾 保存项目设置", type="primary", key="cfg_save_projects"):
            config["source_root"] = source_root.strip()
            config["delivery_root"] = delivery_root.strip()
            config["projects"] = new_projects
            if ledger.save_projects_config(config):
                st.success("✅ 项目设置已保存。")
                st.rerun()
            else:
                st.error("保存失败。")

        st.divider()
        st.markdown("### 分类管理（按项目）")
        st.caption("一级/二级分类按项目独立保存；验收时逐级选择，选到叶子类目为止。")
        enabled_names = [p["name"] for p in new_projects if p.get("enabled")]
        if not enabled_names:
            st.info("请先启用项目。")
            return
        project = st.selectbox("编辑哪个项目的分类", enabled_names, key="cfg_cat_project")
        categories_config = st.session_state.categories_config
        tree = get_project_tree(categories_config, project)
        self._render_category_tree_editor(project, tree, categories_config)

    def _render_category_tree_editor(self, project, tree, categories_config):
        """项目分类编辑：旧版一级/二级界面，另附高级 JSON。"""
        self._render_category_l1l2_editor(project, tree, categories_config,
                                          key_prefix="cfgcat")

        with st.expander("高级：直接编辑 JSON（可选）", expanded=False):
            import json as _json
            fresh_tree = get_project_tree(categories_config, project)
            tree_json = st.text_area(
                "类目树（JSON，可直接编辑）",
                value=_json.dumps(fresh_tree, ensure_ascii=False, indent=2),
                height=240,
                key=f"cfg_cat_json_{project}",
                help='结构示例：{"一级类目": {"二级类目": {"三级类目": {}}}}；空 {} 表示叶子。',
            )
            c1, c2 = st.columns(2)
            with c1:
                if st.button("💾 保存 JSON", type="primary", use_container_width=True,
                             key=f"cfg_cat_save_{project}"):
                    try:
                        parsed = _json.loads(tree_json or "{}")
                        if not isinstance(parsed, dict):
                            raise ValueError("顶层必须是对象")
                        set_project_tree(categories_config, project, parsed)
                        if save_categories_config(categories_config):
                            st.session_state.categories_config = categories_config
                            self._clear_category_work(project)
                            st.success("✅ 类目树已保存。")
                            st.rerun()
                        else:
                            st.error("保存失败。")
                    except Exception as e:
                        st.error(f"JSON 格式错误：{e}")
            with c2:
                if st.button("📋 从默认类目复制", use_container_width=True,
                             key=f"cfg_cat_copy_{project}"):
                    set_project_tree(categories_config, project,
                                     get_project_tree(categories_config, "_默认"))
                    save_categories_config(categories_config)
                    st.session_state.categories_config = categories_config
                    self._clear_category_work(project)
                    st.rerun()

            leaves = iter_category_leaves(fresh_tree)
            if leaves:
                st.caption(f"当前共 {len(leaves)} 条叶子类目：")
                st.code("\n".join(" / ".join(x) for x in leaves[:50]))
