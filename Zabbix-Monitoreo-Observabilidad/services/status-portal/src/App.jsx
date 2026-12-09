import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Database,
  FileDown,
  FileSpreadsheet,
  Globe,
  RefreshCw,
  ServerCrash,
  ShieldCheck,
  Wifi,
} from "lucide-react";

const REFRESH_INTERVAL_MS = 30000;

const STATUS_META = {
  operational: {
    label: "Operativo",
    bannerTitle: "Todos los servicios académicos operan con normalidad",
    bannerBg: "bg-unifranz-black border-l-4 border-emerald-500",
    pill: "bg-emerald-100 text-emerald-800 border-emerald-200",
    dot: "bg-emerald-500",
    Icon: CheckCircle2,
  },
  degraded: {
    label: "Degradado",
    bannerTitle: "Degradación parcial detectada en uno o más servicios",
    bannerBg: "bg-unifranz-black border-l-4 border-unifranz-orange",
    pill: "bg-orange-100 text-orange-800 border-orange-200",
    dot: "bg-unifranz-orange",
    Icon: AlertTriangle,
  },
  major_outage: {
    label: "Interrupción Mayor",
    bannerTitle: "Interrupción activa en servicios universitarios críticos",
    bannerBg: "bg-unifranz-black border-l-4 border-red-600",
    pill: "bg-red-100 text-red-800 border-red-200",
    dot: "bg-red-600",
    Icon: ServerCrash,
  },
};

const SEDE_NAMES = {
  lpz: "La Paz",
  cbb: "Cochabamba",
  scz: "Santa Cruz",
  ea: "El Alto",
  cloud: "Cloud / Producción",
  central: "Central",
  general: "General",
};

function formatDuration(seconds) {
  const total = Math.max(0, Number(seconds || 0));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m ${s}s`;
  return `${s}s`;
}

function getServiceIcon(name) {
  const lower = (name || "").toLowerCase();
  if (lower.includes("wi-fi") || lower.includes("wifi") || lower.includes("red") || lower.includes("enlace")) return Wifi;
  if (lower.includes("db") || lower.includes("base") || lower.includes("portal")) return Database;
  if (lower.includes("moodle") || lower.includes("aula")) return Globe;
  return Activity;
}

function AvailabilityBars({ sliPercent, status }) {
  const bars = 24;
  const isOk = status === "operational";
  return (
    <div className="mt-3">
      <div className="flex items-center justify-between text-[11px] text-zinc-500 mb-1">
        <span>Ventana actual</span>
        <span className="font-semibold text-zinc-700">
          SLI {Number(sliPercent).toFixed(2)}%
        </span>
      </div>
      <div className="grid gap-1" style={{ gridTemplateColumns: `repeat(${bars}, minmax(0, 1fr))` }}>
        {Array.from({ length: bars }).map((_, idx) => {
          const isLast = idx === bars - 1;
          let color = "bg-emerald-500/85";
          if (isLast && status === "major_outage") color = "bg-red-500";
          else if (isLast && status === "degraded") color = "bg-unifranz-orange";
          else if (sliPercent < 99.5 && idx === bars - 2 && isOk) color = "bg-amber-400";
          return <span key={idx} className={`h-4 rounded-sm ${color}`} />;
        })}
      </div>
    </div>
  );
}

export default function App() {
  const [snapshot, setSnapshot] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  // Estado del Centro de Reportes Empresariales
  const [reportType, setReportType] = useState("executive_sla");
  const [reportPeriod, setReportPeriod] = useState("30d");
  const [reportSede, setReportSede] = useState("all");

  const loadData = useCallback(async (isManual = false) => {
    if (isManual) setRefreshing(true);
    try {
      const [statusRes, histRes] = await Promise.all([
        fetch("/api/v1/public/status"),
        fetch("/api/v1/webhooks/history?limit=8"),
      ]);
      if (!statusRes.ok) {
        throw new Error(`HTTP ${statusRes.status}`);
      }
      const statusJson = await statusRes.json();
      setSnapshot(statusJson);
      if (histRes.ok) {
        const histJson = await histRes.json();
        setHistory(histJson.items || []);
      }
      setError(null);
    } catch (err) {
      setError(`No se pudo consultar el estado del sistema (${err.message}).`);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadData(false);
    const timer = setInterval(() => loadData(false), REFRESH_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [loadData]);

  const overall = snapshot?.overall_status || "operational";
  const overallMeta = STATUS_META[overall] || STATUS_META.operational;
  const OverallIcon = overallMeta.Icon;

  const reportQuery = `report_type=${encodeURIComponent(reportType)}&period=${encodeURIComponent(reportPeriod)}&sede=${encodeURIComponent(reportSede)}`;

  return (
    <div className="min-h-screen flex flex-col bg-zinc-50 text-zinc-900">
      {/* Barra superior institucional */}
      <header className="bg-white border-b-2 border-unifranz-orange sticky top-0 z-20 shadow-sm">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <img
              src="/unifranz-logo.png"
              alt="UNIFRANZ"
              className="h-10 sm:h-11 w-auto object-contain"
            />
            <div className="border-l border-zinc-200 pl-4">
              <p className="text-xs font-bold uppercase tracking-wider text-unifranz-orange">
                Estado de Servicios TI
              </p>
              <h1 className="text-base sm:text-lg font-bold text-unifranz-black leading-tight">
                Portal Público de Disponibilidad Académica
              </h1>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => loadData(true)}
              disabled={refreshing}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-unifranz-orange text-white hover:bg-unifranz-orangeHover transition disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
              Actualizar Estado
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6">
        {/* Banner Global */}
        <section className={`rounded-xl p-5 sm:p-6 text-white shadow-md ${overallMeta.bannerBg}`}>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-start sm:items-center gap-3.5">
              <OverallIcon className="w-8 h-8 shrink-0 text-unifranz-orange" />
              <div>
                <h2 className="text-lg sm:text-xl font-bold">{overallMeta.bannerTitle}</h2>
                <p className="text-xs sm:text-sm text-zinc-300 mt-1">
                  {snapshot
                    ? `${snapshot.sla_name} · Objetivo institucional ${snapshot.slo_target}%`
                    : "Consultando estado consolidado en Redis BFF..."}
                </p>
              </div>
            </div>

            {snapshot && (
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white/10 text-zinc-200">
                  <ShieldCheck className="w-3.5 h-3.5 text-unifranz-orange" />
                  {snapshot.cache_hit ? "Caché Redis BFF" : "Consulta directa"}
                </span>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white/10 text-zinc-200">
                  <Clock className="w-3.5 h-3.5" />
                  {new Date(snapshot.updated_at).toLocaleTimeString("es-BO")}
                </span>
              </div>
            )}
          </div>
        </section>

        {/* Centro de Reportes Empresariales */}
        <section className="rounded-xl bg-white border border-zinc-200 p-4 sm:p-5 shadow-sm">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 flex-1">
              <div>
                <label className="block text-[11px] font-bold uppercase tracking-wider text-zinc-500 mb-1">
                  Tipo de Reporte
                </label>
                <select
                  value={reportType}
                  onChange={(e) => setReportType(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs sm:text-sm font-medium text-zinc-800 focus:border-unifranz-orange focus:outline-none"
                >
                  <option value="executive_sla">SLA Ejecutivo y Error Budget</option>
                  <option value="incidents">Incidentes, MTTR y Causa Raíz</option>
                  <option value="capacity_health">Salud, Latencias y Certificados SSL</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase tracking-wider text-zinc-500 mb-1">
                  Ventana de Tiempo
                </label>
                <select
                  value={reportPeriod}
                  onChange={(e) => setReportPeriod(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs sm:text-sm font-medium text-zinc-800 focus:border-unifranz-orange focus:outline-none"
                >
                  <option value="24h">Últimas 24 horas (Diario)</option>
                  <option value="7d">Últimos 7 días (Semanal)</option>
                  <option value="30d">Últimos 30 días (Mensual)</option>
                  <option value="90d">Últimos 90 días (Trimestral)</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase tracking-wider text-zinc-500 mb-1">
                  Filtrar por Sede
                </label>
                <select
                  value={reportSede}
                  onChange={(e) => setReportSede(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs sm:text-sm font-medium text-zinc-800 focus:border-unifranz-orange focus:outline-none"
                >
                  <option value="all">Todas las Sedes</option>
                  <option value="lpz">La Paz (LPZ)</option>
                  <option value="cbb">Cochabamba (CBB)</option>
                  <option value="scz">Santa Cruz (SCZ)</option>
                  <option value="cloud">Servicios Cloud Reales</option>
                  <option value="central">Núcleo Central TI</option>
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <a
                href={`/api/v1/reports/sla?format=pdf&${reportQuery}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-unifranz-black text-white hover:bg-zinc-800 transition"
              >
                <FileDown className="w-4 h-4 text-unifranz-orange" />
                Descargar PDF
              </a>
              <a
                href={`/api/v1/reports/sla?format=csv&${reportQuery}`}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold border border-zinc-300 bg-white text-zinc-800 hover:border-unifranz-orange transition"
              >
                <FileSpreadsheet className="w-4 h-4 text-emerald-700" />
                Exportar CSV
              </a>
            </div>
          </div>
        </section>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
            {error}
          </div>
        )}

        {/* Tarjetas de Servicios */}
        <section>
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold uppercase tracking-wider text-zinc-700 border-l-4 border-unifranz-orange pl-2.5">
              Servicios Monitoreados
            </h3>
            <span className="text-xs text-zinc-500">Actualización automática cada 30s</span>
          </div>

          {loading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {[1, 2, 3, 4].map((n) => (
                <div key={n} className="h-32 rounded-xl bg-white border border-zinc-200 animate-pulse" />
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {(snapshot?.services || []).map((svc) => {
                const meta = STATUS_META[svc.status] || STATUS_META.operational;
                const Icon = getServiceIcon(svc.name);
                const cumpleSlo = Number(svc.sli_percent) >= Number(svc.slo_target);

                return (
                  <article
                    key={svc.service_id}
                    className="rounded-xl bg-white border border-zinc-200 p-4 sm:p-5 shadow-sm hover:border-unifranz-orange/60 transition"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <div className="p-2.5 rounded-lg bg-zinc-100 text-unifranz-black">
                          <Icon className="w-5 h-5" />
                        </div>
                        <div>
                          <h4 className="font-bold text-zinc-900 text-sm sm:text-base">
                            {svc.name}
                          </h4>
                          <p className="text-xs text-zinc-500">
                            Uptime: {formatDuration(svc.uptime_seconds)} · Downtime:{" "}
                            {formatDuration(svc.downtime_seconds)}
                          </p>
                        </div>
                      </div>

                      <span
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border ${meta.pill}`}
                      >
                        <span className={`w-2 h-2 rounded-full ${meta.dot}`} />
                        {meta.label}
                      </span>
                    </div>

                    <AvailabilityBars sliPercent={svc.sli_percent} status={svc.status} />

                    <div className="mt-3 pt-2.5 border-t border-zinc-100 flex items-center justify-between text-xs">
                      <span className="text-zinc-500">
                        Objetivo SLA: <strong>{svc.slo_target}%</strong>
                      </span>
                      <span
                        className={`font-bold ${
                          cumpleSlo ? "text-emerald-700" : "text-unifranz-orange"
                        }`}
                      >
                        {cumpleSlo ? "Cumple SLA" : "Bajo objetivo"}
                      </span>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>

        {/* Incidentes Activos + Historial Reciente */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <section className="rounded-xl bg-white border border-zinc-200 p-5 shadow-sm">
            <h3 className="text-sm font-bold uppercase tracking-wider text-zinc-700 border-l-4 border-unifranz-orange pl-2.5 mb-4">
              Incidentes Activos
            </h3>
            {snapshot?.active_incidents?.length ? (
              <ul className="space-y-3">
                {snapshot.active_incidents.map((inc) => (
                  <li
                    key={inc.id}
                    className="p-3.5 rounded-lg border border-red-200 bg-red-50/70"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-sm text-red-900">{inc.title}</span>
                      <span className="text-[11px] font-bold uppercase px-2 py-0.5 rounded bg-red-600 text-white">
                        {SEDE_NAMES[inc.sede] || inc.sede}
                      </span>
                    </div>
                    <p className="text-xs text-red-700 mt-1">
                      Área: {inc.area} · Servicio: {inc.servicio} · Inicio:{" "}
                      {new Date(inc.started_at).toLocaleString("es-BO")}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="flex items-center gap-2.5 p-4 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm">
                <CheckCircle2 className="w-5 h-5 shrink-0" />
                <span>No se registran incidentes activos en este momento.</span>
              </div>
            )}
          </section>

          <section className="rounded-xl bg-white border border-zinc-200 p-5 shadow-sm">
            <h3 className="text-sm font-bold uppercase tracking-wider text-zinc-700 border-l-4 border-unifranz-black pl-2.5 mb-4">
              Historial Reciente de Alertas
            </h3>
            {history.length ? (
              <ul className="divide-y divide-zinc-100">
                {history.map((item, idx) => {
                  const resolved = (item.event_status || "").toUpperCase() === "RESOLVED";
                  return (
                    <li key={`${item.event_id}-${idx}`} className="py-2.5 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-xs sm:text-sm font-semibold text-zinc-800 truncate">
                          {item.event_name}
                        </p>
                        <p className="text-[11px] text-zinc-500">
                          {item.host_name} · {new Date(item.timestamp).toLocaleString("es-BO")}
                        </p>
                      </div>
                      <span
                        className={`shrink-0 px-2 py-0.5 rounded-full text-[11px] font-bold ${
                          resolved
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-orange-100 text-orange-800"
                        }`}
                      >
                        {resolved ? "RESUELTO" : "INCIDENTE"}
                      </span>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="text-sm text-zinc-500">
                Aún no se han registrado eventos recientes en la bitácora del Gateway.
              </p>
            )}
          </section>
        </div>
      </main>

      <footer className="bg-unifranz-black text-zinc-400 border-t-2 border-unifranz-orange py-4 mt-8">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span>
            <strong className="text-white">UNIFRANZ</strong> · Universidad Privada Franz Tamayo (Bolivia)
          </span>
          <span>Motor de monitoreo basado en Zabbix 7.0 LTS · Caché BFF Redis + FastAPI</span>
        </div>
      </footer>
    </div>
  );
}
