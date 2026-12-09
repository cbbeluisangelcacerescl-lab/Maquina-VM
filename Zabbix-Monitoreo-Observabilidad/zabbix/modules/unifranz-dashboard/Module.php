<?php declare(strict_types = 0);

namespace Modules\UnifranzDashboard;

use APP;
use CMenuItem;
use CWebUser;
use CRoleHelper;
use Zabbix\Core\CModule;

class Module extends CModule {

    public function init(): void {
        if (!CWebUser::checkAccess(CRoleHelper::UI_MONITORING_HOSTS)) {
            return;
        }

        $menu = APP::Component()->get('menu.main');
        if ($menu === null) {
            return;
        }

        $unifranz_menu = (new CMenuItem(_('UNIFRANZ TI')))
            ->setId('unifranz-ti')
            ->setIcon(ZBX_ICON_DASHBOARDS)
            ->setSubMenu(
                new \CMenu([
                    (new CMenuItem(_('Centro de Observabilidad')))
                        ->setAction('unifranz.overview'),
                    (new CMenuItem(_('Servicios IT y SLA')))
                        ->setAction('service.list'),
                    (new CMenuItem(_('Incidentes Activos')))
                        ->setAction('problem.view')
                ])
            );

        if ($menu->find(_('Dashboards')) !== null) {
            $menu->insertAfter(_('Dashboards'), $unifranz_menu);
        } else {
            $menu->add($unifranz_menu);
        }
    }
}
