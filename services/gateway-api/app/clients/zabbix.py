"""Cliente asincrono JSON-RPC para Zabbix 7.0 LTS."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.core.config import Settings

PERIOD_SECONDS = {
    "24h": 86400,
    "7d": 7 * 86400,
    "30d": 30 * 86400,
    "90d": 90 * 86400,
}

PERIOD_LABELS = {
    "24h": "Últimas 24 horas",
    "7d": "Últimos 7 días (Semanal)",
    "30d": "Últimos 30 días (Mensual)",
    "90d": "Últimos 90 días (Trimestral)",
}


class ZabbixClientError(RuntimeError):
    """Error al comunicarse con la API JSON-RPC de Zabbix."""


class AsyncZabbixClient:
    """Cliente asincrono con manejo de sesion Bearer para Zabbix 7.0."""

    def __init__(self, settings: Settings) -> None:
        self.url = settings.zabbix_api_url
        self.username = settings.zabbix_api_user
        self.password = settings.zabbix_api_password
        self.tz_name = settings.tz
        self._token: str | None = None
        self._req_id = 0

    async def _rpc(
        self,
        client: httpx.AsyncClient,
        method: str,
        params: Any,
        token: str | None = None,
    ) -> Any:
        self._req_id += 1
        headers = {"Content-Type": "application/json-rpc"}
        if token and method != "user.login":
            headers["Authorization"] = f"Bearer {token}"

        resp = await client.post(
            self.url,
            json={
                "jsonrpc": "2.0",
                "method": method,
                "params": params,
                "id": self._req_id,
            },
            headers=headers,
        )
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            err = data["error"]
            raise ZabbixClientError(
                f"{method}: {err.get('message')} ({err.get('data')})"
            )
        return data.get("result")

    async def _ensure_token(self, client: httpx.AsyncClient) -> str:
        if not self._token:
            self._token = await self._rpc(
                client,
                "user.login",
                {"username": self.username, "password": self.password},
            )
        return str(self._token)

    async def call(self, method: str, params: Any) -> Any:
        async with httpx.AsyncClient(timeout=20.0) as client:
            token = await self._ensure_token(client)
            try:
                return await self._rpc(client, method, params, token=token)
            except ZabbixClientError:
                self._token = None
                token = await self._ensure_token(client)
                return await self._rpc(client, method, params, token=token)

    async def fetch_public_snapshot(self) -> dict[str, Any]:
        """Obtiene estado consolidado de Servicios IT, SLI e incidentes publicos."""
        services = await self.call(
            "service.get",
            {
                "output": ["serviceid", "name", "status"],
                "selectParents": ["serviceid"],
                "selectTags": ["tag", "value"],
                "selectProblemTags": ["tag", "value"],
            },
        )
        slas = await self.call(
            "sla.get",
            {"output": ["slaid", "name", "slo", "period", "status"]},
        )

        sli_by_service: dict[str, dict[str, Any]] = {}
        sla_target = 99.5
        sla_name = "SLA Mensual UNIFRANZ (99.5%)"
        if slas:
            primary_sla = slas[0]
            sla_name = primary_sla.get("name", sla_name)
            sla_target = float(primary_sla.get("slo", 99.5))
            sli_res = await self.call(
                "sla.getsli",
                {"slaid": primary_sla["slaid"], "periods": 1},
            )
            serviceids = sli_res.get("serviceids", [])
            periods_sli = sli_res.get("sli", [])
            latest_row = periods_sli[-1] if periods_sli else []
            for idx, sid in enumerate(serviceids):
                if idx < len(latest_row):
                    sli_by_service[str(sid)] = latest_row[idx]

        problems = await self.call(
            "problem.get",
            {
                "output": ["eventid", "name", "severity", "clock"],
                "selectTags": ["tag", "value"],
                "recent": False,
                "sortfield": ["eventid"],
                "sortorder": "DESC",
                "limit": 15,
            },
        )

        tz = ZoneInfo(self.tz_name)
        service_items: list[dict[str, Any]] = []
        overall_status = "operational"

        for svc in services:
            sid = str(svc["serviceid"])
            raw_status = int(svc.get("status", -1))
            if raw_status == -1:
                state = "operational"
            elif raw_status >= 4:
                state = "major_outage"
                overall_status = "major_outage"
            else:
                state = "degraded"
                if overall_status == "operational":
                    overall_status = "degraded"

            sli_entry = sli_by_service.get(sid, {})
            service_items.append(
                {
                    "service_id": sid,
                    "name": svc["name"],
                    "status": state,
                    "is_root": len(svc.get("parents", [])) == 0,
                    "sli_percent": round(float(sli_entry.get("sli", 100.0)), 3),
                    "uptime_seconds": int(sli_entry.get("uptime", 0)),
                    "downtime_seconds": int(sli_entry.get("downtime", 0)),
                    "error_budget_seconds": int(sli_entry.get("error_budget", 0)),
                    "slo_target": sla_target,
                    "problem_tags": svc.get("problem_tags", []),
                }
            )

        public_incidents: list[dict[str, Any]] = []
        for prob in problems:
            tags_dict = {t["tag"]: t["value"] for t in prob.get("tags", [])}
            clock = int(prob.get("clock", 0))
            started_at = (
                datetime.fromtimestamp(clock, tz=timezone.utc)
                .astimezone(tz)
                .isoformat()
            )
            public_incidents.append(
                {
                    "id": str(prob["eventid"]),
                    "title": prob["name"],
                    "severity": int(prob.get("severity", 0)),
                    "sede": tags_dict.get("sede", "general"),
                    "area": tags_dict.get("area", "infraestructura"),
                    "servicio": tags_dict.get("servicio", "general"),
                    "started_at": started_at,
                }
            )

        return {
            "institution": "UNIFRANZ",
            "sla_name": sla_name,
            "slo_target": sla_target,
            "overall_status": overall_status,
            "updated_at": datetime.now(tz).isoformat(),
            "services": service_items,
            "active_incidents": public_incidents,
        }

    async def fetch_enterprise_report_data(
        self,
        period: str = "30d",
        sede: str = "all",
        area: str = "all",
    ) -> dict[str, Any]:
        """Reune analitica completa de SLA, eventos historicos (MTTR/MTBF), capacidad y SSL."""
        snapshot = await self.fetch_public_snapshot()
        now_ts = int(time.time())
        seconds = PERIOD_SECONDS.get(period, 30 * 86400)
        time_from = now_ts - seconds
        tz = ZoneInfo(self.tz_name)

        # 1. Eventos de trigger historicos en el periodo
        events = await self.call(
            "event.get",
            {
                "source": 0,
                "object": 0,
                "value": 1,
                "time_from": time_from,
                "output": ["eventid", "objectid", "clock", "r_eventid", "name", "severity"],
                "selectHosts": ["hostid", "host", "name"],
                "selectTags": ["tag", "value"],
                "sortfield": ["clock"],
                "sortorder": "DESC",
                "limit": 200,
            },
        )

        recovery_ids = [
            e["r_eventid"]
            for e in events
            if e.get("r_eventid") and str(e["r_eventid"]) != "0"
        ]
        recovery_map: dict[str, int] = {}
        if recovery_ids:
            rec_events = await self.call(
                "event.get",
                {"eventids": recovery_ids, "output": ["eventid", "clock"]},
            )
            recovery_map = {str(r["eventid"]): int(r["clock"]) for r in rec_events}

        # Mapear conteo de caidas por tag "servicio" para cruzar con IT Services
        service_outage_counts: dict[str, int] = {}
        by_sede: dict[str, int] = {}
        by_area: dict[str, int] = {}
        by_host: dict[str, int] = {}
        resolved_durations: list[int] = []
        incident_rows: list[dict[str, Any]] = []

        for ev in events:
            tags_dict = {t["tag"].lower(): t["value"].lower() for t in ev.get("tags", [])}
            ev_sede = tags_dict.get("sede", "central")
            ev_area = tags_dict.get("area", "infraestructura")
            ev_svc = tags_dict.get("servicio", "")

            if sede != "all" and ev_sede != sede.lower():
                continue
            if area != "all" and ev_area != area.lower():
                continue

            start_ts = int(ev.get("clock", now_ts))
            r_id = str(ev.get("r_eventid", "0"))
            is_resolved = r_id != "0" and r_id in recovery_map
            end_ts = recovery_map[r_id] if is_resolved else now_ts
            duration_s = max(0, end_ts - start_ts)

            if is_resolved:
                resolved_durations.append(duration_s)

            host_label = (
                ev["hosts"][0]["name"] if ev.get("hosts") else "desconocido"
            )
            by_sede[ev_sede] = by_sede.get(ev_sede, 0) + 1
            by_area[ev_area] = by_area.get(ev_area, 0) + 1
            by_host[host_label] = by_host.get(host_label, 0) + 1
            if ev_svc:
                service_outage_counts[ev_svc] = service_outage_counts.get(ev_svc, 0) + 1

            incident_rows.append(
                {
                    "event_id": str(ev["eventid"]),
                    "name": ev["name"],
                    "severity": int(ev.get("severity", 0)),
                    "host": host_label,
                    "sede": ev_sede,
                    "area": ev_area,
                    "servicio": ev_svc or "-",
                    "started_at": datetime.fromtimestamp(start_ts, tz=timezone.utc)
                    .astimezone(tz)
                    .strftime("%Y-%m-%d %H:%M:%S"),
                    "recovered_at": (
                        datetime.fromtimestamp(end_ts, tz=timezone.utc)
                        .astimezone(tz)
                        .strftime("%Y-%m-%d %H:%M:%S")
                        if is_resolved
                        else "En curso"
                    ),
                    "duration_seconds": duration_s,
                    "status": "Resuelto" if is_resolved else "Activo",
                }
            )

        # Enriquecer servicios con incidentes del periodo
        enriched_services = []
        for svc in snapshot.get("services", []):
            ptags = [t.get("value", "").lower() for t in svc.get("problem_tags", [])]
            outages = sum(service_outage_counts.get(val, 0) for val in ptags)
            enriched_services.append({**svc, "outage_count": outages})

        total_incidents = len(incident_rows)
        resolved_count = len(resolved_durations)
        mttr_seconds = int(sum(resolved_durations) / resolved_count) if resolved_count else 0
        mtbf_seconds = int(seconds / total_incidents) if total_incidents else seconds

        # 2. Capacidad, Latencias Web y Seguridad SSL desde hosts UNIFRANZ/*
        groups = await self.call(
            "hostgroup.get",
            {
                "output": ["groupid", "name"],
                "search": {"name": "UNIFRANZ/"},
                "startSearch": True,
            },
        )
        gids = [g["groupid"] for g in groups]
        hosts = (
            await self.call(
                "host.get",
                {
                    "groupids": gids,
                    "output": ["hostid", "host", "name", "active_available"],
                    "selectTags": ["tag", "value"],
                    "selectInheritedTags": ["tag", "value"],
                    "filter": {"status": 0},
                },
            )
            if gids
            else []
        )

        host_map = {h["hostid"]: h for h in hosts}
        items = (
            await self.call(
                "item.get",
                {
                    "hostids": list(host_map.keys()),
                    "webitems": True,
                    "output": ["hostid", "key_", "name", "lastvalue", "units"],
                    "filter": {"state": 0},
                },
            )
            if host_map
            else []
        )

        capacity_hosts: dict[str, dict[str, Any]] = {}
        latency_checks: list[dict[str, Any]] = []
        ssl_certs: list[dict[str, Any]] = []
        cert_by_host: dict[str, dict[str, str]] = {}

        for it in items:
            hid = it["hostid"]
            host_obj = host_map.get(hid, {})
            hname = host_obj.get("name", hid)
            key = it["key_"]
            val = str(it.get("lastvalue", ""))

            # Filtrado por sede/area si aplica
            htags = {
                t["tag"].lower(): t["value"].lower()
                for t in [
                    *host_obj.get("inheritedTags", []),
                    *host_obj.get("tags", []),
                ]
            }
            hsede = htags.get("sede", "central")
            harea = htags.get("area", "infraestructura")
            if sede != "all" and hsede != sede.lower():
                continue
            if area != "all" and harea != area.lower():
                continue

            if key in ("system.cpu.util", "vm.memory.util") or key.startswith("vfs.fs.dependent.size[/,pused]") or key.startswith("vfs.fs.size[/,pused]") or key.startswith("vfs.fs.dependent.size[C:,pused]"):
                entry = capacity_hosts.setdefault(
                    hid,
                    {
                        "host": hname,
                        "sede": hsede,
                        "cpu_pct": None,
                        "mem_pct": None,
                        "disk_pct": None,
                    },
                )
                try:
                    num = round(float(val), 1)
                except ValueError:
                    num = None
                if key == "system.cpu.util":
                    entry["cpu_pct"] = num
                elif key == "vm.memory.util":
                    entry["mem_pct"] = num
                else:
                    entry["disk_pct"] = num

            elif (key.startswith("web.test.time[") and ",resp]" in key) or key == "wifi.isp.latency" or key.startswith("net.dns.perf["):
                try:
                    num = float(val)
                except ValueError:
                    continue
                ms_val = round(num if key == "wifi.isp.latency" else num * 1000.0, 1)
                latency_checks.append(
                    {
                        "host": hname,
                        "check": it["name"],
                        "sede": hsede,
                        "latency_ms": ms_val,
                    }
                )

            elif key.startswith("cert."):
                cert_by_host.setdefault(hid, {"host": hname})[key] = val

        for hid, cdata in cert_by_host.items():
            subject = cdata.get("cert.subject", "")
            not_after_raw = cdata.get("cert.not_after", "0")
            days_left: int | None = None
            expires_str = "-"
            try:
                ts = int(float(not_after_raw))
                if ts > 0:
                    days_left = max(0, int((ts - now_ts) / 86400))
                    expires_str = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
            except ValueError:
                pass
            if subject or expires_str != "-":
                ssl_certs.append(
                    {
                        "host": cdata.get("host", hid),
                        "subject": subject or "-",
                        "issuer": cdata.get("cert.issuer", "-"),
                        "validation": cdata.get("cert.validation", "-"),
                        "expires_at": expires_str,
                        "days_left": days_left,
                    }
                )

        top_offenders = sorted(by_host.items(), key=lambda x: x[1], reverse=True)[:8]

        return {
            **snapshot,
            "period": period,
            "period_label": PERIOD_LABELS.get(period, period),
            "filters": {"sede": sede, "area": area},
            "services": enriched_services,
            "kpis": {
                "total_incidents": total_incidents,
                "resolved_incidents": resolved_count,
                "open_incidents": total_incidents - resolved_count,
                "mttr_seconds": mttr_seconds,
                "mtbf_seconds": mtbf_seconds,
            },
            "breakdowns": {
                "by_sede": sorted(by_sede.items(), key=lambda x: x[1], reverse=True),
                "by_area": sorted(by_area.items(), key=lambda x: x[1], reverse=True),
                "top_offenders": top_offenders,
            },
            "incidents_history": incident_rows,
            "capacity": {
                "hosts": sorted(capacity_hosts.values(), key=lambda x: x["host"]),
                "latencies": sorted(latency_checks, key=lambda x: x["latency_ms"], reverse=True),
                "ssl_certs": ssl_certs,
            },
        }
