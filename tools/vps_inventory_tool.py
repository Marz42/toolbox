# tools/vps_inventory_tool.py
# -*- coding: utf-8 -*-

from __future__ import annotations

from copy import deepcopy
from datetime import date
from typing import Any, Dict, List

try:
    import yaml
except Exception:
    yaml = None


# 1. 元数据配置
INFO = {
    "name": "VPS 台账管理器",
    "icon": "🖥️",
    "desc": "用于填写、查看、导入和导出 VPS 台账；页面为中文，YAML 字段为英文。",
    "category": "运维",
}


# 2. 纯业务逻辑，不含 Streamlit 代码

def _today() -> str:
    return date.today().isoformat()


def _empty_inventory() -> Dict[str, Any]:
    return {
        "metadata": {
            "project_name": "VPS Inventory",
            "owner": "",
            "maintainer": "",
            "version": "1.0",
            "last_updated": _today(),
            "description": "VPS 资产、配置、安全、巡检与续费台账",
        },
        "defaults": {
            "currency": "USD",
            "renewal_reminder_days": 15,
            "disk_warning_threshold": 80,
            "memory_warning_threshold": 85,
            "cpu_warning_threshold": 90,
        },
        "vps": [],
    }


def _empty_vps() -> Dict[str, Any]:
    return {
        "id": "",
        "name": "",
        "status": "running",
        "tags": [],

        "basic": {
            "provider": "",
            "provider_account": "",
            "instance_id": "",
            "plan_name": "",
            "created_at": "",
            "purchased_at": "",
            "expired_at": "",
            "auto_renew": False,
        },

        "usage": {
            "business": "",
            "purpose": "",
            "environment": "",
            "importance": "",
            "description": "",
        },

        "location": {
            "country": "",
            "city": "",
            "region": "",
            "datacenter": "",
            "line_type": "",
            "timezone": "",
        },

        "network": {
            "ipv4": {
                "primary": "",
                "additional": [],
            },
            "ipv6": {
                "primary": "",
                "additional": [],
            },
            "domains": [],
            "ports": {
                "ssh": 22,
                "http": 80,
                "https": 443,
                "custom": [],
            },
            "reverse_dns": "",
            "bandwidth": "",
            "monthly_traffic": "",
        },

        "spec": {
            "cpu": {
                "cores": "",
                "model": "",
            },
            "memory": "",
            "disk": {
                "size": "",
                "type": "",
                "mount_points": [],
            },
            "virtualization": "",
        },

        "system": {
            "os": "",
            "os_version": "",
            "kernel_version": "",
            "architecture": "",
            "hostname": "",
            "package_manager": "",
            "last_reboot": "",
            "uptime": "",
        },

        "access": {
            "ssh_user": "",
            "ssh_port": 22,
            "auth_method": "ssh_key",
            "password_login_disabled": True,
            "root_login_disabled": False,
            "sudo_required": False,
            "key_name": "",
            "key_location": "",
            "jump_host": "",
            "access_notes": "",
        },

        "security": {
            "firewall": {
                "enabled": False,
                "type": "",
            },
            "fail2ban": {
                "enabled": False,
            },
            "automatic_updates": {
                "enabled": False,
            },
            "ssh_hardening": {
                "password_login_disabled": True,
                "root_login_disabled": False,
                "permit_empty_passwords": False,
            },
            "exposed_services": [],
            "security_group": "",
            "last_security_check": "",
            "security_status": "unknown",
            "security_notes": "",
        },

        "services": {
            "web_server": "",
            "database": {
                "enabled": False,
                "type": "",
                "version": "",
            },
            "docker": {
                "enabled": False,
                "version": "",
                "compose_projects": [],
            },
            "applications": [],
        },

        "monitoring": {
            "enabled": False,
            "provider": "",
            "monitor_url": "",
            "alert_channel": "",
            "last_check_at": "",
            "check_status": "unknown",
            "metrics": {
                "cpu_usage": "",
                "memory_usage": "",
                "disk_usage": "",
                "load_average": "",
                "network_in": "",
                "network_out": "",
            },
            "notes": "",
        },

        "backup": {
            "enabled": False,
            "backup_type": "",
            "backup_location": "",
            "backup_frequency": "",
            "retention_policy": "",
            "last_backup_at": "",
            "last_restore_test_at": "",
            "backup_status": "unknown",
            "notes": "",
        },

        "billing": {
            "billing_cycle": "",
            "price": "",
            "currency": "USD",
            "monthly_cost": "",
            "yearly_cost": "",
            "payment_method": "",
            "invoice_email": "",
            "renewal_reminder_days": 15,
            "coupon_or_discount": "",
            "notes": "",
        },

        "ip_reputation": {
            "asn": "",
            "isp": "",
            "country": "",
            "region": "",
            "blocked_in_mainland_china": False,
            "dns_polluted": False,
            "blacklist_status": "unknown",
            "last_checked_at": "",
            "notes": "",
        },

        "maintenance": {
            "last_maintenance_at": "",
            "next_maintenance_at": "",
            "patch_status": "unknown",
            "pending_tasks": [],
            "change_log": [],
        },

        "incident_records": [],

        "notes": [],
    }


LABELS = {
    "metadata": "元数据",
    "project_name": "项目名称",
    "owner": "负责人",
    "maintainer": "维护人",
    "version": "版本",
    "last_updated": "最后更新",
    "description": "说明",

    "defaults": "默认设置",
    "currency": "币种",
    "renewal_reminder_days": "续费提醒天数",
    "disk_warning_threshold": "磁盘告警阈值",
    "memory_warning_threshold": "内存告警阈值",
    "cpu_warning_threshold": "CPU 告警阈值",

    "id": "VPS 编号",
    "name": "VPS 名称",
    "status": "状态",
    "tags": "标签",

    "basic": "基础资产",
    "provider": "云服务商",
    "provider_account": "供应商账号",
    "instance_id": "实例 ID",
    "plan_name": "套餐名称",
    "created_at": "创建日期",
    "purchased_at": "购买日期",
    "expired_at": "到期日期",
    "auto_renew": "自动续费",

    "usage": "用途",
    "business": "业务名称",
    "purpose": "用途类型",
    "environment": "环境",
    "importance": "重要程度",

    "location": "地区与线路",
    "country": "国家/地区",
    "city": "城市",
    "region": "区域",
    "datacenter": "机房",
    "line_type": "线路类型",
    "timezone": "时区",

    "network": "网络",
    "ipv4": "IPv4",
    "ipv6": "IPv6",
    "primary": "主地址",
    "additional": "额外地址",
    "domains": "域名",
    "ports": "端口",
    "ssh": "SSH 端口",
    "http": "HTTP 端口",
    "https": "HTTPS 端口",
    "custom": "自定义端口",
    "reverse_dns": "反向 DNS",
    "bandwidth": "带宽",
    "monthly_traffic": "月流量",

    "spec": "配置",
    "cpu": "CPU",
    "cores": "核心数",
    "model": "型号",
    "memory": "内存",
    "disk": "硬盘",
    "size": "大小",
    "type": "类型",
    "mount_points": "挂载点",
    "virtualization": "虚拟化",

    "system": "系统",
    "os": "操作系统",
    "os_version": "系统版本",
    "kernel_version": "内核版本",
    "architecture": "架构",
    "hostname": "主机名",
    "package_manager": "包管理器",
    "last_reboot": "最后重启",
    "uptime": "运行时长",

    "access": "访问",
    "ssh_user": "SSH 用户",
    "ssh_port": "SSH 端口",
    "auth_method": "认证方式",
    "password_login_disabled": "已关闭密码登录",
    "root_login_disabled": "已禁用 root 远程登录",
    "sudo_required": "需要 sudo",
    "key_name": "密钥名称",
    "key_location": "密钥位置",
    "jump_host": "跳板机",
    "access_notes": "访问备注",

    "security": "安全",
    "firewall": "防火墙",
    "enabled": "已启用",
    "fail2ban": "Fail2Ban",
    "automatic_updates": "自动更新",
    "ssh_hardening": "SSH 加固",
    "permit_empty_passwords": "允许空密码",
    "exposed_services": "暴露服务",
    "security_group": "安全组",
    "last_security_check": "最近安全检查",
    "security_status": "安全状态",
    "security_notes": "安全备注",

    "services": "服务",
    "web_server": "Web 服务器",
    "database": "数据库",
    "docker": "Docker",
    "compose_projects": "Compose 项目",
    "applications": "应用",

    "monitoring": "监控",
    "monitor_url": "监控链接",
    "alert_channel": "告警渠道",
    "last_check_at": "最后检查时间",
    "check_status": "检查状态",
    "metrics": "指标",
    "cpu_usage": "CPU 使用率",
    "memory_usage": "内存使用率",
    "disk_usage": "磁盘使用率",
    "load_average": "负载",
    "network_in": "入站流量",
    "network_out": "出站流量",

    "backup": "备份",
    "backup_type": "备份类型",
    "backup_location": "备份位置",
    "backup_frequency": "备份频率",
    "retention_policy": "保留策略",
    "last_backup_at": "最后备份时间",
    "last_restore_test_at": "最后恢复测试时间",
    "backup_status": "备份状态",

    "billing": "费用",
    "billing_cycle": "计费周期",
    "price": "价格",
    "monthly_cost": "月成本",
    "yearly_cost": "年成本",
    "payment_method": "支付方式",
    "invoice_email": "发票邮箱",
    "coupon_or_discount": "优惠信息",

    "ip_reputation": "IP 信誉",
    "asn": "ASN",
    "isp": "ISP",
    "blocked_in_mainland_china": "中国大陆被阻断",
    "dns_polluted": "DNS 污染",
    "blacklist_status": "黑名单状态",
    "last_checked_at": "最后检测时间",

    "maintenance": "维护",
    "last_maintenance_at": "上次维护时间",
    "next_maintenance_at": "下次维护时间",
    "patch_status": "补丁状态",
    "pending_tasks": "待办事项",
    "change_log": "变更日志",

    "incident_records": "故障记录",
    "notes": "备注",
}


STATUS_OPTIONS = {
    "status": ["running", "stopped", "suspended", "expired", "decommissioned"],
    "purpose": ["", "web", "database", "proxy", "monitor", "backup", "dev", "test", "other"],
    "environment": ["", "production", "staging", "development", "testing"],
    "importance": ["", "high", "medium", "low"],
    "auth_method": ["ssh_key", "password", "both"],
    "security_status": ["unknown", "good", "warning", "risky"],
    "check_status": ["unknown", "normal", "warning", "critical"],
    "backup_status": ["unknown", "normal", "failed", "not_configured"],
    "blacklist_status": ["unknown", "clean", "listed"],
    "patch_status": ["unknown", "updated", "pending", "outdated"],
}


LIST_TEMPLATES = {
    "network.domains": ["domain", "purpose", "dns_provider"],
    "network.ports.custom": ["port", "protocol", "service", "exposed_to_public"],
    "spec.disk.mount_points": ["path", "size"],
    "security.exposed_services": ["service", "port", "reason"],
    "services.docker.compose_projects": ["name", "path"],
    "services.applications": ["name", "type", "path", "domain", "port", "status", "notes"],
    "maintenance.change_log": ["date", "operator", "change", "result"],
    "incident_records": [
        "date",
        "title",
        "severity",
        "description",
        "cause",
        "action_taken",
        "resolved",
        "resolved_at",
    ],
}


def _deep_merge(default: Any, data: Any) -> Any:
    if isinstance(default, dict) and isinstance(data, dict):
        result = deepcopy(default)
        for key, value in data.items():
            result[key] = _deep_merge(result.get(key), value) if key in result else value
        return result

    if data is None:
        return deepcopy(default)

    return deepcopy(data)


def _ensure_inventory(data: Dict[str, Any] | None) -> Dict[str, Any]:
    inventory = _deep_merge(_empty_inventory(), data or {})
    inventory["vps"] = [
        _deep_merge(_empty_vps(), item or {})
        for item in inventory.get("vps", [])
    ]
    return inventory


def _parse_yaml(text: str) -> Dict[str, Any]:
    if yaml is None:
        raise RuntimeError("缺少 PyYAML，请安装：pip install pyyaml")

    loaded = yaml.safe_load(text) if text.strip() else {}
    if loaded is None:
        loaded = {}

    if not isinstance(loaded, dict):
        raise ValueError("YAML 顶层必须是对象。")

    return _ensure_inventory(loaded)


def _dump_yaml(data: Dict[str, Any]) -> str:
    if yaml is None:
        raise RuntimeError("缺少 PyYAML，请安装：pip install pyyaml")

    output = deepcopy(data)
    output.setdefault("metadata", {})["last_updated"] = _today()

    return yaml.safe_dump(
        output,
        allow_unicode=True,
        sort_keys=False,
        width=120,
    )


def _label(key: str) -> str:
    return LABELS.get(key, key)


def _help(path: str) -> str:
    return f"YAML 字段：{path}"


def _list_to_text(items: List[Any]) -> str:
    lines = []

    for item in items or []:
        if isinstance(item, dict):
            lines.append(" | ".join(str(value) for value in item.values()))
        else:
            lines.append(str(item))

    return "\n".join(lines)


def _parse_list(text: str, path: str) -> Listlines = [line.strip() for line in text.splitlines() if line.strip()]
    template = LIST_TEMPLATES.get(path)

    if not template:
        return lines

    rows = []
    for line in lines:
        parts = [part.strip() for part in line.split("|")]
        row = {}

        for index, key in enumerate(template):
            value = parts[index] if index < len(parts) else ""

            if key in {"resolved", "exposed_to_public"}:
                row[key] = str(value).lower() in {"true", "1", "yes", "y", "是"}
            else:
                row[key] = value

        rows.append(row)

    return rows


def _render_scalar(st, key: str, value: Any, path: str, widget_key: str) -> Any:
    if isinstance(value, bool):
        return st.checkbox(
            _label(key),
            value=value,
            help=_help(path),
            key=widget_key,
        )

    if isinstance(value, int) and not isinstance(value, bool):
        return int(
            st.number_input(
                _label(key),
                value=value,
                step=1,
                help=_help(path),
                key=widget_key,
            )
        )

    if key in STATUS_OPTIONS:
        options = STATUS_OPTIONS[key]
        index = options.index(value) if value in options else 0

        return st.selectbox(
            _label(key),
            options,
            index=index,
            help=_help(path),
            key=widget_key,
        )

    if key in {
        "description",
        "notes",
        "security_notes",
        "access_notes",
        "retention_policy",
    }:
        return st.text_area(
            _label(key),
            value=str(value or ""),
            help=_help(path),
            key=widget_key,
        )

    return st.text_input(
        _label(key),
        value=str(value or ""),
        help=_help(path),
        key=widget_key,
    )


def _render_value(st, key: str, value: Any, path: str, widget_key: str) -> Any:
    if isinstance(value, dict):
        result = {}

        for child_key, child_value in value.items():
            child_path = f"{path}.{child_key}" if path else child_key

            if isinstance(child_value, dict):
                st.markdown(f"**{_label(child_key)}**")

            result[child_key] = _render_value(
                st,
                child_key,
                child_value,
                child_path,
                f"{widget_key}_{child_key}",
            )

        return result

    if isinstance(value, list):
        template = LIST_TEMPLATES.get(path)

        if template:
            st.caption("每行一条，字段顺序：" + " | ".join(template))
        else:
            st.caption("每行一个")

        text = st.text_area(
            _label(key),
            value=_list_to_text(value),
            help=_help(path),
            key=widget_key,
        )

        return _parse_list(text, path)

    return _render_scalar(st, key, value, path, widget_key)


def _summary_rows(inventory: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = []

    for item in inventory.get("vps", []):
        rows.append(
            {
                "编号": item.get("id", ""),
                "名称": item.get("name", ""),
                "状态": item.get("status", ""),
                "服务商": item.get("basic", {}).get("provider", ""),
                "主 IPv4": item.get("network", {}).get("ipv4", {}).get("primary", ""),
                "用途": item.get("usage", {}).get("purpose", ""),
                "环境": item.get("usage", {}).get("environment", ""),
                "到期日": item.get("basic", {}).get("expired_at", ""),
                "安全状态": item.get("security", {}).get("security_status", ""),
                "监控状态": item.get("monitoring", {}).get("check_status", ""),
            }
        )

    return rows


# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    st.markdown(INFO["desc"])

    if yaml is None:
        st.error("当前环境缺少 PyYAML，请先安装：pip install pyyaml")
        return

    if "vps_inventory" not in st.session_state:
        st.session_state.vps_inventory = _empty_inventory()

    inventory = st.session_state.vps_inventory

    with st.sidebar:
        st.header("📁 文件")

        uploaded = st.file_uploader(
            "导入已有 inventory.yaml",
            type=["yaml", "yml"],
        )

        if uploaded is not None:
            try:
                text = uploaded.read().decode("utf-8")
                st.session_state.vps_inventory = _parse_yaml(text)
                st.success("导入成功")
                st.rerun()
            except Exception as exc:
                st.error(f"导入失败：{exc}")

        st.download_button(
            "导出 inventory.yaml",
            data=_dump_yaml(inventory).encode("utf-8"),
            file_name="inventory.yaml",
            mime="text/yaml",
        )

        st.warning("不要在 YAML 中保存明文密码、私钥、Token 或恢复码。")

    tabs = st.tabs(
        [
            "总览",
            "项目设置",
            "填写 / 编辑 VPS",
            "YAML 预览",
            "字段说明",
        ]
    )

    with tabsst.markdown("### VPS 总览")

        rows = _summary_rows(inventory)
        if rows:
            st.dataframe(rows, use_container_width=True)
        else:
            st.info("当前还没有 VPS 记录，请到“填写 / 编辑 VPS”里添加。")

    with tabsst.markdown("### 项目元数据和默认设置")

        with st.form("project_settings_form"):
            st.markdown("#### 元数据")
            inventory["metadata"] = _render_value(
                st,
                "metadata",
                inventory.get("metadata", {}),
                "metadata",
                "metadata",
            )

            st.markdown("#### 默认设置")
            inventory["defaults"] = _render_value(
                st,
                "defaults",
                inventory.get("defaults", {}),
                "defaults",
                "defaults",
            )

            if st.form_submit_button("保存项目设置"):
                inventory["metadata"]["last_updated"] = _today()
                st.session_state.vps_inventory = inventory
                st.success("项目设置已保存")
                st.rerun()

    with tabslabels = [
            f"{index + 1}. {item.get('id') or '未编号'} - {item.get('name') or '未命名'}"
            for index, item in enumerate(inventory.get("vps", []))
        ]

        choice = st.selectbox("选择记录", ["新增 VPS"] + labels)

        if choice == "新增 VPS":
            edit_index = None
            record = _empty_vps()
        else:
            edit_index = labels.index(choice)
            record = deepcopy(inventory["vps"][edit_index])

        with st.form("vps_form"):
            st.markdown("### 基础标识")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                record["id"] = _render_scalar(
                    st,
                    "id",
                    record.get("id", ""),
                    "id",
                    "vps_id",
                )

            with col2:
                record["name"] = _render_scalar(
                    st,
                    "name",
                    record.get("name", ""),
                    "name",
                    "vps_name",
                )

            with col3:
                record["status"] = _render_scalar(
                    st,
                    "status",
                    record.get("status", "running"),
                    "status",
                    "vps_status",
                )

            with col4:
                record["tags"] = _render_value(
                    st,
                    "tags",
                    record.get("tags", []),
                    "tags",
                    "vps_tags",
                )

            sections = [
                "basic",
                "usage",
                "location",
                "network",
                "spec",
                "system",
                "access",
                "security",
                "services",
                "monitoring",
                "backup",
                "billing",
                "ip_reputation",
                "maintenance",
                "incident_records",
                "notes",
            ]

            for section in sections:
                with st.expander(
                    _label(section),
                    expanded=section in {"basic", "usage", "network"},
                ):
                    record[section] = _render_value(
                        st,
                        section,
                        record.get(section, deepcopy(_empty_vps().get(section))),
                        section,
                        f"vps_{section}",
                    )

            save_col, delete_col = st.columns(2)

            with save_col:
                save_clicked = st.form_submit_button("保存 VPS")

            with delete_col:
                delete_clicked = st.form_submit_button(
                    "删除当前 VPS",
                    disabled=edit_index is None,
                )

        if save_clicked:
            if edit_index is None:
                inventory.setdefault("vps", []).append(record)
            else:
                inventory["vps"][edit_index] = record

            inventory.setdefault("metadata", {})["last_updated"] = _today()
            st.session_state.vps_inventory = inventory
            st.success("已保存")
            st.rerun()

        if delete_clicked and edit_index is not None:
            inventory["vps"].pop(edit_index)
            inventory.setdefault("metadata", {})["last_updated"] = _today()
            st.session_state.vps_inventory = inventory
            st.success("已删除")
            st.rerun()

    with tabsst.markdown("### YAML 预览")
        st.code(_dump_yaml(inventory), language="yaml")

    with tabsst.markdown(
            """
### 使用说明

- 页面字段名和说明为中文，方便手工填写。
- 导入和导出的 YAML 字段名保持英文，方便脚本读取。
- 普通列表字段：每行一个。
- 复杂列表字段：使用 `|` 分隔，页面会提示字段顺序。
- 不建议保存明文密码、私钥、API Token、恢复码等敏感信息。

### 推荐状态值

- `status`: `running`、`stopped`、`suspended`、`expired`、`decommissioned`
- `security_status`: `good`、`warning`、`risky`、`unknown`
- `check_status`: `normal`、`warning`、`critical`、`unknown`
- `backup_status`: `normal`、`failed`、`not_configured`、`unknown`
            """
        )


if __name__ == "__main__":
    import streamlit as st

    main(st)