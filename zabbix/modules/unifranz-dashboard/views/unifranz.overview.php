<?php declare(strict_types = 0);

/**
 * @var CView $this
 * @var array $data
 */

$severity_labels = [
    0 => ['No clasificado', 'unifranz-pill-warn'],
    1 => ['Información', 'unifranz-pill-warn'],
    2 => ['Advertencia', 'unifranz-pill-warn'],
    3 => ['Promedio', 'unifranz-pill-warn'],
    4 => ['Alta', 'unifranz-pill-crit'],
    5 => ['Desastre', 'unifranz-pill-crit']
];

$page = (new CHtmlPage())
    ->setTitle(_('UNIFRANZ TI · Centro de Observabilidad Universitaria'));

// Banner institucional
$banner = (new CDiv([
    new CDiv([
        new CTag('h2', true, 'UNIFRANZ · Plataforma de Monitoreo y Observabilidad TI'),
        new CTag('p', true, 'Vista ejecutiva consolidada por sedes, servicios académicos críticos, proxies remotos e incidentes en tiempo real.')
    ]),
    (new CSpan(
        $data['problems_total'] === 0
            ? 'ESTADO GLOBAL: OPERATIVO'
            : (($data['max_severity'] ?? 0) <= 2
                ? 'ADVERTENCIA: ' . $data['problems_total'] . ' AVISO(S)'
                : 'ATENCIÓN: ' . $data['problems_total'] . ' INCIDENTE(S)')
    ))->addClass('unifranz-pill ' . (
        $data['problems_total'] === 0
            ? 'unifranz-pill-ok'
            : (($data['max_severity'] ?? 0) <= 2 ? 'unifranz-pill-warn' : 'unifranz-pill-crit')
    ))
]))->addClass('unifranz-banner');

$page->addItem($banner);

// KPIs principales
$proxies_online = 0;
foreach ($data['proxies'] as $proxy) {
    if ((int) ($proxy['state'] ?? 0) === 2) {
        $proxies_online++;
    }
}

$kpi_grid = (new CDiv([
    (new CDiv([
        (new CDiv('Hosts Monitoreados'))->addClass('unifranz-kpi-label'),
        (new CDiv((string) $data['hosts_total']))->addClass('unifranz-kpi-value'),
        (new CDiv('Servidores, Demo Lab y VMs'))->addClass('unifranz-kpi-sub')
    ]))->addClass('unifranz-kpi-card'),
    (new CDiv([
        (new CDiv('Incidentes Activos'))->addClass('unifranz-kpi-label'),
        (new CDiv((string) $data['problems_total']))->addClass('unifranz-kpi-value'),
        (new CDiv('Eventos abiertos sin resolver'))->addClass('unifranz-kpi-sub')
    ]))->addClass('unifranz-kpi-card is-accent'),
    (new CDiv([
        (new CDiv('Proxies de Sede'))->addClass('unifranz-kpi-label'),
        (new CDiv($proxies_online . ' / ' . count($data['proxies'])))->addClass('unifranz-kpi-value'),
        (new CDiv('Proxies activos en línea'))->addClass('unifranz-kpi-sub')
    ]))->addClass('unifranz-kpi-card'),
    (new CDiv([
        (new CDiv('Servicios IT / SLAs'))->addClass('unifranz-kpi-label'),
        (new CDiv(count($data['services']) . ' / ' . count($data['slas'])))->addClass('unifranz-kpi-value'),
        (new CDiv('Catálogo académico y acuerdos'))->addClass('unifranz-kpi-sub')
    ]))->addClass('unifranz-kpi-card is-accent')
]))->addClass('unifranz-kpi-grid');

$page->addItem($kpi_grid);

// Tarjetas por Sede / Campus
$sede_cards = [];
foreach ($data['sedes'] as $sede) {
    $host_rows = [];
    foreach ($sede['hosts'] as $h) {
        if ($h['problems'] === 0) {
            $host_pill = (new CSpan('OK'))->addClass('unifranz-pill unifranz-pill-ok');
        } elseif (($h['max_severity'] ?? 0) <= 2) {
            $host_pill = (new CSpan($h['problems'] . ' aviso(s)'))->addClass('unifranz-pill unifranz-pill-warn');
        } else {
            $host_pill = (new CSpan($h['problems'] . ' alerta(s)'))->addClass('unifranz-pill unifranz-pill-crit');
        }

        $host_url = (new CUrl('zabbix.php'))
            ->setArgument('action', 'latest.view')
            ->setArgument('hostids[]', $h['hostid']);

        $host_rows[] = (new CDiv([
            new CLink($h['name'], $host_url),
            $host_pill
        ]))->addClass('unifranz-host-row');
    }

    if ($sede['problems'] === 0) {
        $sede_badge = (new CSpan('Operativa'))->addClass('unifranz-pill unifranz-pill-ok');
    } elseif (($sede['max_severity'] ?? 0) <= 2) {
        $sede_badge = (new CSpan('Con avisos'))->addClass('unifranz-pill unifranz-pill-warn');
    } else {
        $sede_badge = (new CSpan('Con incidentes'))->addClass('unifranz-pill unifranz-pill-crit');
    }

    $sede_cards[] = (new CDiv([
        (new CDiv([
            (new CSpan($sede['label']))->addClass('unifranz-sede-title'),
            $sede_badge
        ]))->addClass('unifranz-sede-header'),
        new CDiv($host_rows)
    ]))->addClass('unifranz-sede-card');
}

if ($sede_cards) {
    $page->addItem((new CDiv($sede_cards))->addClass('unifranz-sedes-grid'));
}

// Panel de Servicios IT y SLAs
$svc_table = (new CTableInfo())
    ->setHeader(['Servicio Académico', 'Estado Actual']);

foreach ($data['services'] as $svc) {
    $is_ok = (int) $svc['status'] === -1;
    $status_pill = $is_ok
        ? (new CSpan('Operativo'))->addClass('unifranz-pill unifranz-pill-ok')
        : (new CSpan('Degradado / Incidente'))->addClass('unifranz-pill unifranz-pill-crit');

    $svc_table->addRow([$svc['name'], $status_pill]);
}

$sla_summary = [];
foreach ($data['slas'] as $sla) {
    $sla_summary[] = $sla['name'] . ' (Objetivo SLO: ' . $sla['slo'] . '%)';
}

$services_panel = (new CDiv([
    new CTag('h3', true, 'Servicios Académicos y Acuerdos SLA'),
    $svc_table,
    $sla_summary
        ? (new CDiv('SLAs activos: ' . implode(' · ', $sla_summary)))->addClass('unifranz-kpi-sub')
        : null
]))->addClass('unifranz-panel');

$page->addItem($services_panel);

// Panel de Incidentes Activos
$prob_table = (new CTableInfo())
    ->setHeader(['Hora', 'Severidad', 'Host(s)', 'Incidente', 'Etiquetas']);

foreach ($data['problems'] as $problem) {
    $sev = (int) $problem['severity'];
    [$sev_name, $sev_class] = $severity_labels[$sev] ?? ['Desconocida', 'unifranz-pill-warn'];

    $host_names = [];
    foreach ($data['trigger_host_map'][$problem['objectid']] ?? [] as $ph) {
        $host_names[] = $ph['name'];
    }

    $tag_strings = [];
    foreach ($problem['tags'] ?? [] as $t) {
        $tag_strings[] = $t['tag'] . ':' . $t['value'];
    }

    $prob_table->addRow([
        date('Y-m-d H:i:s', (int) $problem['clock']),
        (new CSpan($sev_name))->addClass('unifranz-pill ' . $sev_class),
        $host_names ? implode(', ', $host_names) : '-',
        $problem['name'],
        $tag_strings ? implode(' · ', $tag_strings) : '-'
    ]);
}

$problems_panel = (new CDiv([
    new CTag('h3', true, 'Incidentes Activos en Tiempo Real'),
    $data['problems']
        ? $prob_table
        : (new CDiv('Todos los servicios universitarios operan con normalidad (0 incidentes abiertos).'))
            ->addClass('unifranz-pill unifranz-pill-ok')
]))->addClass('unifranz-panel');

$page->addItem($problems_panel);

$page->show();
