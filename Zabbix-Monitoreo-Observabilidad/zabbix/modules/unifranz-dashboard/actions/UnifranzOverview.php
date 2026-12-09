<?php declare(strict_types = 0);

namespace Modules\UnifranzDashboard\Actions;

use API;
use CController;
use CControllerResponseData;
use CRoleHelper;

class UnifranzOverview extends CController {

    private const SEDE_LABELS = [
        'lpz' => 'Sede La Paz (LPZ)',
        'cbb' => 'Sede Cochabamba (CBB)',
        'scz' => 'Sede Santa Cruz (SCZ)',
        'ea' => 'Sede El Alto (EA)',
        'central' => 'Núcleo Central TI',
        'cloud' => 'Servicios Cloud',
        'general' => 'Otros / Sin Sede Asignada'
    ];

    protected function init(): void {
        $this->disableCsrfValidation();
    }

    protected function checkInput(): bool {
        return true;
    }

    protected function checkPermissions(): bool {
        return $this->checkAccess(CRoleHelper::UI_MONITORING_HOSTS);
    }

    protected function doAction(): void {
        $hosts = API::Host()->get([
            'output' => ['hostid', 'host', 'name', 'status', 'active_available'],
            'selectTags' => ['tag', 'value'],
            'selectInheritedTags' => ['tag', 'value'],
            'selectInterfaces' => ['type', 'available'],
            'filter' => ['status' => HOST_STATUS_MONITORED]
        ]);

        $problems = API::Problem()->get([
            'output' => ['eventid', 'objectid', 'name', 'severity', 'clock'],
            'selectTags' => ['tag', 'value'],
            'recent' => false,
            'sortfield' => ['eventid'],
            'sortorder' => 'DESC',
            'limit' => 25
        ]);

        $trigger_host_map = [];
        $problem_host_counts = [];
        $problem_host_max_sev = [];
        $max_severity = 0;
        if ($problems) {
            $triggerids = array_values(array_unique(array_column($problems, 'objectid')));
            $triggers = API::Trigger()->get([
                'triggerids' => $triggerids,
                'output' => ['triggerid'],
                'selectHosts' => ['hostid', 'host', 'name']
            ]);
            foreach ($triggers as $trigger) {
                $trigger_host_map[$trigger['triggerid']] = $trigger['hosts'] ?? [];
            }
            foreach ($problems as $problem) {
                $p_sev = (int) ($problem['severity'] ?? 0);
                $max_severity = max($max_severity, $p_sev);
                foreach ($trigger_host_map[$problem['objectid']] ?? [] as $phost) {
                    $hid = $phost['hostid'];
                    $problem_host_counts[$hid] = ($problem_host_counts[$hid] ?? 0) + 1;
                    $problem_host_max_sev[$hid] = max($problem_host_max_sev[$hid] ?? 0, $p_sev);
                }
            }
        }

        $sedes = [];
        foreach ($hosts as $host) {
            $sede_code = 'general';
            $area = 'infraestructura';
            $all_tags = array_merge($host['inheritedTags'] ?? [], $host['tags'] ?? []);
            foreach ($all_tags as $tag) {
                if ($tag['tag'] === 'sede' && $tag['value'] !== '') {
                    $sede_code = strtolower($tag['value']);
                }
                if ($tag['tag'] === 'area' && $tag['value'] !== '') {
                    $area = strtolower($tag['value']);
                }
            }

            if (!isset($sedes[$sede_code])) {
                $sedes[$sede_code] = [
                    'code' => $sede_code,
                    'label' => self::SEDE_LABELS[$sede_code] ?? strtoupper($sede_code),
                    'hosts' => [],
                    'problems' => 0,
                    'max_severity' => 0
                ];
            }

            $host_problems = $problem_host_counts[$host['hostid']] ?? 0;
            $host_max_sev = $problem_host_max_sev[$host['hostid']] ?? 0;
            $sedes[$sede_code]['problems'] += $host_problems;
            $sedes[$sede_code]['max_severity'] = max($sedes[$sede_code]['max_severity'], $host_max_sev);
            $sedes[$sede_code]['hosts'][] = [
                'hostid' => $host['hostid'],
                'name' => $host['name'],
                'host' => $host['host'],
                'area' => $area,
                'problems' => $host_problems,
                'max_severity' => $host_max_sev,
                'active_available' => (int) ($host['active_available'] ?? 0)
            ];
        }

        $proxies = API::Proxy()->get([
            'output' => ['proxyid', 'name', 'operating_mode', 'state', 'lastaccess']
        ]);

        $services = $this->checkAccess(CRoleHelper::UI_SERVICES_SERVICES)
            ? API::Service()->get([
                'output' => ['serviceid', 'name', 'status'],
                'selectParents' => ['serviceid']
            ])
            : [];

        $slas = $this->checkAccess(CRoleHelper::UI_SERVICES_SLA)
            ? API::Sla()->get([
                'output' => ['slaid', 'name', 'slo', 'period', 'status']
            ])
            : [];

        $this->setResponse(new CControllerResponseData([
            'hosts_total' => count($hosts),
            'problems_total' => count($problems),
            'max_severity' => $max_severity,
            'problems' => $problems,
            'trigger_host_map' => $trigger_host_map,
            'sedes' => $sedes,
            'proxies' => $proxies,
            'services' => $services,
            'slas' => $slas
        ]));
    }
}
