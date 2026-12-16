/**
 * Identidad institucional UNIFRANZ (naranja, negro y blanco) + atribucion ligera a Zabbix en Login.
 */
(function () {
    'use strict';

    var ZABBIX_MINI_SVG =
        '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true" style="flex-shrink:0;border-radius:2px;">' +
        '<rect width="24" height="24" rx="3" fill="#d40000"/>' +
        '<path d="M6.5 6.5h11v2.2l-7.6 8.8h7.6v2H6.5v-2.2l7.6-8.8H6.5z" fill="#ffffff"/>' +
        '</svg>';

    function applyUnifranzBranding() {
        if (window.__unifranzBranded) {
            return;
        }
        window.__unifranzBranded = true;

        if (!document.title.includes('UNIFRANZ')) {
            document.title = document.title + ' | UNIFRANZ TI';
        }

        // Badge en la barra lateral
        var sidebarHeader = document.querySelector('.sidebar .sidebar-header');
        if (sidebarHeader && !document.querySelector('.unifranz-sidebar-badge')) {
            var badge = document.createElement('div');
            badge.className = 'unifranz-sidebar-badge';
            badge.innerHTML = '<span class="unifranz-sidebar-dot"></span><span>UNIFRANZ Observabilidad</span>';
            sidebarHeader.insertAdjacentElement('afterend', badge);
        }

        // Personalizacion del Login (cuando Zabbix muestra .signin-container)
        var serverName = document.querySelector('.server-name');
        if (serverName && serverName.textContent.trim().toLowerCase().includes('zabbix')) {
            serverName.textContent = 'UNIFRANZ · Centro de Observabilidad TI';
        }

        var signInContainer = document.querySelector('.signin-container');
        if (signInContainer && !signInContainer.dataset.unifranzStyled) {
            signInContainer.dataset.unifranzStyled = '1';

            var signInLogo = signInContainer.querySelector('.signin-logo');
            if (signInLogo) {
                var sub = document.createElement('div');
                sub.className = 'unifranz-login-subtitle';
                sub.textContent = 'Plataforma de Monitoreo y Observabilidad TI';
                signInLogo.insertAdjacentElement('afterend', sub);
            }

            var powered = document.createElement('div');
            powered.style.textAlign = 'center';
            powered.innerHTML =
                '<span class="unifranz-powered-by">' +
                ZABBIX_MINI_SVG +
                '<span>Basado en Zabbix 7.0 LTS</span>' +
                '</span>';
            signInContainer.appendChild(powered);
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', applyUnifranzBranding);
    } else {
        applyUnifranzBranding();
    }
})();
