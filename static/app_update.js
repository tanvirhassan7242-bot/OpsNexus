/**
 * OpsNexus In-App Update System
 * Handles version checking, update modal, and APK download/install
 */

(function() {
    'use strict';
    
    // Current app version (updated from server after successful update)
    const CURRENT_APP_VERSION = '1.0.01'; // This gets updated by server
    const LOCAL_STORAGE_VERSION_KEY = 'opsnexus_app_version';
    const LOCAL_STORAGE_LAST_CHECK_KEY = 'opsnexus_last_update_check';
    
    // Check interval (in ms) - check every 4 hours
    const CHECK_INTERVAL = 4 * 60 * 60 * 1000;
    
    // Version comparison helper
    function compareVersions(v1, v2) {
        const parts1 = v1.split('.').map(Number);
        const parts2 = v2.split('.').map(Number);
        const maxLen = Math.max(parts1.length, parts2.length);
        
        for (let i = 0; i < maxLen; i++) {
            const p1 = parts1[i] || 0;
            const p2 = parts2[i] || 0;
            if (p1 < p2) return -1;
            if (p1 > p2) return 1;
        }
        return 0;
    }
    
    // Get stored version or default to current
    function getStoredVersion() {
        return localStorage.getItem(LOCAL_STORAGE_VERSION_KEY) || CURRENT_APP_VERSION;
    }
    
    // Store version
    function setStoredVersion(version) {
        localStorage.setItem(LOCAL_STORAGE_VERSION_KEY, version);
    }
    
    // Create update modal
    function createUpdateModal(updateInfo) {
        // Remove any existing modal
        const existing = document.getElementById('app-update-modal');
        if (existing) existing.remove();
        
        const isForced = updateInfo.force_update === true;
        const version = updateInfo.version || 'latest';
        const notes = updateInfo.release_notes || 'Bug fixes and improvements.';
        const downloadUrl = updateInfo.download_url || '';
        
        const modal = document.createElement('div');
        modal.id = 'app-update-modal';
        modal.className = 'app-update-modal';
        modal.setAttribute('role', 'dialog');
        modal.setAttribute('aria-modal', 'true');
        modal.setAttribute('aria-labelledby', 'app-update-title');
        
        const overlayStyle = `
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0, 0, 0, 0.7);
            backdrop-filter: blur(4px);
            z-index: 10000;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            animation: fadeIn 0.3s ease-out;
        `;
        
        const modalStyle = `
            background: linear-gradient(135deg, #0b1512 0%, #111f1a 100%);
            border: 1px solid rgba(52, 211, 153, 0.3);
            border-radius: 16px;
            box-shadow: 
                0 0 0 1px rgba(52, 211, 153, 0.1),
                0 20px 60px rgba(0, 0, 0, 0.5),
                inset 0 1px 0 rgba(255, 255, 255, 0.05);
            max-width: 480px;
            width: 100%;
            overflow: hidden;
            animation: slideUp 0.4s cubic-bezier(0.16, 1, 0.3, 1);
            color: #f3f7f4;
            font-family: Inter, "Segoe UI", sans-serif;
        `;
        
        modal.innerHTML = `
            <style>
                @keyframes fadeIn {
                    from { opacity: 0; }
                    to { opacity: 1; }
                }
                @keyframes slideUp {
                    from { 
                        opacity: 0; 
                        transform: translateY(20px) scale(0.95); 
                    }
                    to { 
                        opacity: 1; 
                        transform: translateY(0) scale(1); 
                    }
                }
                .app-update-modal .modal-header {
                    padding: 24px 24px 16px;
                    border-bottom: 1px solid rgba(52, 211, 153, 0.2);
                    background: linear-gradient(90deg, rgba(52, 211, 153, 0.08), transparent);
                }
                .app-update-modal .modal-title {
                    display: flex;
                    align-items: center;
                    gap: 12px;
                    margin: 0;
                    font-size: 20px;
                    font-weight: 700;
                    color: #f3f7f4;
                }
                .app-update-modal .version-badge {
                    background: linear-gradient(135deg, #34d399, #10b981);
                    color: #0b1512;
                    padding: 4px 12px;
                    border-radius: 20px;
                    font-size: 12px;
                    font-weight: 700;
                    letter-spacing: 0.5px;
                }
                .app-update-modal .modal-body {
                    padding: 24px;
                }
                .app-update-modal .release-notes {
                    background: rgba(16, 185, 129, 0.05);
                    border: 1px solid rgba(52, 211, 153, 0.15);
                    border-radius: 10px;
                    padding: 16px;
                    margin-bottom: 20px;
                    font-size: 14px;
                    line-height: 1.6;
                    color: #d1e7dd;
                }
                .app-update-modal .release-notes h4 {
                    margin: 0 0 10px;
                    font-size: 13px;
                    font-weight: 600;
                    color: #34d399;
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                }
                .app-update-modal .modal-footer {
                    padding: 16px 24px 24px;
                    display: flex;
                    gap: 12px;
                    justify-content: flex-end;
                }
                .app-update-modal .btn {
                    padding: 12px 24px;
                    border-radius: 10px;
                    font-size: 14px;
                    font-weight: 600;
                    cursor: pointer;
                    transition: all 0.2s ease;
                    border: none;
                    display: inline-flex;
                    align-items: center;
                    gap: 8px;
                }
                .app-update-modal .btn-primary {
                    background: linear-gradient(135deg, #34d399, #10b981);
                    color: #0b1512;
                    box-shadow: 0 4px 14px rgba(52, 211, 153, 0.3);
                }
                .app-update-modal .btn-primary:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 6px 20px rgba(52, 211, 153, 0.4);
                }
                .app-update-modal .btn-primary:active {
                    transform: translateY(1px);
                }
                .app-update-modal .btn-secondary {
                    background: rgba(255, 255, 255, 0.05);
                    color: #f3f7f4;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                }
                .app-update-modal .btn-secondary:hover {
                    background: rgba(255, 255, 255, 0.1);
                    border-color: rgba(255, 255, 255, 0.2);
                }
                .app-update-modal .btn:disabled {
                    opacity: 0.6;
                    cursor: not-allowed;
                    transform: none !important;
                }
                .app-update-modal .spinner {
                    width: 16px;
                    height: 16px;
                    border: 2px solid transparent;
                    border-top-color: currentColor;
                    border-radius: 50%;
                    animation: spin 0.8s linear infinite;
                }
                @keyframes spin {
                    to { transform: rotate(360deg); }
                }
                @media (max-width: 480px) {
                    .app-update-modal .modal-footer {
                        flex-direction: column-reverse;
                    }
                    .app-update-modal .btn {
                        width: 100%;
                        justify-content: center;
                    }
                }
            </style>
            <div class="modal-overlay" style="${overlayStyle}" onclick="window.appUpdate.dismiss()">
                <div class="modal-content" style="${modalStyle}" onclick="event.stopPropagation()">
                    <div class="modal-header">
                        <h2 class="modal-title" id="app-update-title">
                            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color: #34d399;">
                                <path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>
                            </svg>
                            New Update Available
                            <span class="version-badge">v${version}</span>
                        </h2>
                    </div>
                    <div class="modal-body">
                        <div class="release-notes">
                            <h4>What's New</h4>
                            <p>${escapeHtml(notes)}</p>
                        </div>
                        <p style="font-size: 13px; color: #9eafa5; margin: 0;">
                            ${isForced ? 
                                'This is a required update. The app will restart after installation.' :
                                'You can update now or continue with the current version.'}
                        </p>
                    </div>
                    <div class="modal-footer">
                        ${!isForced ? `
                            <button class="btn btn-secondary" onclick="window.appUpdate.dismiss()">
                                <span>Later</span>
                            </button>
                        ` : ''}
                        <button class="btn btn-primary" id="app-update-btn" onclick="window.appUpdate.install('${escapeHtml(downloadUrl)}')">
                            <span class="btn-text">Update Now</span>
                        </button>
                    </div>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // Prevent body scroll
        document.body.style.overflow = 'hidden';
        
        return modal;
    }
    
    // Escape HTML
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    // Check for updates
    async function checkForUpdates(silent = false) {
        const now = Date.now();
        const lastCheck = parseInt(localStorage.getItem(LOCAL_STORAGE_LAST_CHECK_KEY) || '0');
        
        // Skip if checked recently (unless forced)
        if (silent && (now - lastCheck) < CHECK_INTERVAL) {
            return null;
        }
        
        try {
            const response = await fetch('/api/app-version', {
                method: 'GET',
                headers: { 'Accept': 'application/json' },
                credentials: 'same-origin'
            });
            
            if (!response.ok) {
                console.warn('[AppUpdate] Version check failed:', response.status);
                return null;
            }
            
            const data = await response.json();
            localStorage.setItem(LOCAL_STORAGE_LAST_CHECK_KEY, now.toString());
            
            const localVersion = getStoredVersion();
            const serverVersion = data.version;
            
            if (compareVersions(serverVersion, localVersion) > 0) {
                if (!silent) {
                    showUpdateModal(data);
                }
                return data;
            }
            
            // Update local version if server version is older (shouldn't happen)
            if (compareVersions(localVersion, serverVersion) > 0) {
                setStoredVersion(serverVersion);
            }
            
            return null;
        } catch (error) {
            console.warn('[AppUpdate] Version check error:', error);
            return null;
        }
    }
    
    // Show update modal
    function showUpdateModal(updateInfo) {
        // Small delay to ensure DOM is ready
        setTimeout(() => {
            createUpdateModal(updateInfo);
        }, 100);
    }
    
    // Install update
    async function installUpdate(downloadUrl) {
        const btn = document.getElementById('app-update-btn');
        const btnText = btn?.querySelector('.btn-text');
        
        if (!btn || btn.disabled) return;
        
        // Show loading state
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span><span class="btn-text">Downloading...</span>';
        
        try {
            // For Android WebView/Capacitor, trigger native download
            if (window.Android && window.Android.downloadAndInstall) {
                window.Android.downloadAndInstall(downloadUrl);
                return; // Native handler takes over
            }
            
            // For web/PWA, download and redirect
            const response = await fetch(downloadUrl, { 
                method: 'GET',
                credentials: 'same-origin'
            });
            
            if (!response.ok) {
                throw new Error('Download failed');
            }
            
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            
            // Update stored version
            const version = downloadUrl.match(/v([\d.]+)/);
            if (version) {
                setStoredVersion(version[1]);
            }
            
            // Trigger download
            const a = document.createElement('a');
            a.href = url;
            a.download = downloadUrl.split('/').pop();
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
            
            // Show completion
            btn.innerHTML = '<span class="btn-text">✓ Downloaded - Install from file manager</span>';
            btn.style.background = 'linear-gradient(135deg, #34d399, #10b981)';
            
        } catch (error) {
            console.error('[AppUpdate] Install error:', error);
            btn.disabled = false;
            btn.innerHTML = '<span class="btn-text">Update Failed - Retry</span>';
            btn.style.background = 'linear-gradient(135deg, #f87171, #dc2626)';
            
            setTimeout(() => {
                btn.innerHTML = '<span class="btn-text">Update Now</span>';
                btn.style.background = 'linear-gradient(135deg, #34d399, #10b981)';
            }, 3000);
        }
    }
    
    // Dismiss modal
    function dismissModal() {
        const modal = document.getElementById('app-update-modal');
        if (modal) {
            modal.style.animation = 'fadeOut 0.2s ease-out forwards';
            setTimeout(() => modal.remove(), 200);
        }
        document.body.style.overflow = '';
    }
    
    // Public API
    window.appUpdate = {
        check: checkForUpdates,
        checkSilent: () => checkForUpdates(true),
        install: installUpdate,
        dismiss: dismissModal,
        getVersion: () => getStoredVersion(),
        setVersion: setStoredVersion
    };
    
    // Auto-check on page load and visibility change
    document.addEventListener('DOMContentLoaded', () => {
        // Small delay to not block initial render
        setTimeout(() => checkForUpdates(true), 2000);
    });
    
    // Check when app becomes visible (mobile app resume)
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) {
            setTimeout(() => checkForUpdates(true), 1000);
        }
    });
    
    // Also check on focus (for desktop/PWA)
    window.addEventListener('focus', () => {
        setTimeout(() => checkForUpdates(true), 1000);
    });
    
    // Expose version for display
    window.APP_VERSION = CURRENT_APP_VERSION;
    
})();

// Helper to update version badge in sidebar/footer
function updateVersionBadge() {
    const version = localStorage.getItem('opsnexus_app_version') || '1.0.01';
    const badges = document.querySelectorAll('.app-version-badge, [data-app-version]');
    badges.forEach(badge => {
        badge.textContent = 'v' + version;
        badge.setAttribute('data-app-version', version);
    });
}

// Run on load
document.addEventListener('DOMContentLoaded', updateVersionBadge);