/**
 * 网络检测应用 JavaScript 交互逻辑
 * 实现检测按钮点击处理、异步API调用、实时进度显示和错误处理
 */

class NetworkDetectionApp {
    constructor() {
        this.detectionInProgress = false;
        this.currentTaskId = null;
        this.statusCheckInterval = null;
        this.maxRetries = 3;
        this.retryCount = 0;
        
        this.initializeElements();
        this.bindEvents();
    }
    
    initializeElements() {
        this.detectBtn = document.getElementById('detectBtn');
        this.loading = document.getElementById('loading');
        this.loadingText = document.getElementById('loadingText');
        this.results = document.getElementById('results');
        
        if (!this.detectBtn || !this.loading || !this.results) {
            console.error('必要的DOM元素未找到');
            this.showError('页面加载错误，请刷新重试');
        }
    }
    
    bindEvents() {
        if (this.detectBtn) {
            this.detectBtn.addEventListener('click', () => this.startDetection());
        }
        
        // 键盘支持
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !this.detectionInProgress) {
                this.startDetection();
            }
        });
        
        // 页面可见性变化处理
        document.addEventListener('visibilitychange', () => {
            if (document.hidden && this.statusCheckInterval) {
                // 页面隐藏时暂停轮询
                clearInterval(this.statusCheckInterval);
                this.statusCheckInterval = null;
            } else if (!document.hidden && this.currentTaskId && this.detectionInProgress) {
                // 页面重新可见时恢复轮询
                this.checkDetectionStatus();
            }
        });
    }
    
    async startDetection() {
        if (this.detectionInProgress) {
            console.log('检测已在进行中');
            return;
        }
        
        try {
            this.setDetectionState(true);
            this.showLoading('正在启动网络检测...');
            
            const response = await this.makeRequest('/api/detect', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            const data = await response.json();
            
            if (data.success && data.task_id) {
                this.currentTaskId = data.task_id;
                this.retryCount = 0;
                this.showLoading('检测已启动，正在获取结果...');
                // 开始轮询检测状态
                setTimeout(() => this.checkDetectionStatus(), 500);
            } else {
                throw new Error(data.message || data.error || '启动检测失败');
            }
        } catch (error) {
            console.error('启动检测失败:', error);
            this.handleError('启动检测失败: ' + error.message);
        }
    }
    
    async checkDetectionStatus() {
        if (!this.currentTaskId || !this.detectionInProgress) {
            return;
        }
        
        try {
            const response = await this.makeRequest(`/api/status/${this.currentTaskId}`);
            const data = await response.json();
            
            if (data.success && data.task) {
                const task = data.task;
                this.updateProgress(task);
                
                switch (task.status) {
                    case 'completed':
                        this.showResults(task.result);
                        this.resetDetectionState();
                        break;
                    case 'failed':
                        throw new Error(task.error || task.message || '检测失败');
                    case 'running':
                        // 继续轮询
                        this.statusCheckInterval = setTimeout(() => this.checkDetectionStatus(), 1000);
                        break;
                    default:
                        // 未知状态，继续轮询
                        this.statusCheckInterval = setTimeout(() => this.checkDetectionStatus(), 2000);
                }
                
                this.retryCount = 0; // 重置重试计数
            } else {
                throw new Error(data.message || data.error || '获取检测状态失败');
            }
        } catch (error) {
            console.error('获取检测状态失败:', error);
            
            // 实现重试机制
            if (this.retryCount < this.maxRetries) {
                this.retryCount++;
                console.log(`重试获取状态 (${this.retryCount}/${this.maxRetries})`);
                this.statusCheckInterval = setTimeout(() => this.checkDetectionStatus(), 2000);
            } else {
                this.handleError('无法获取检测状态: ' + error.message);
            }
        }
    }
    
    async makeRequest(url, options = {}) {
        const defaultOptions = {
            timeout: 10000, // 10秒超时
            ...options
        };
        
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), defaultOptions.timeout);
        
        try {
            const response = await fetch(url, {
                ...defaultOptions,
                signal: controller.signal
            });
            
            clearTimeout(timeoutId);
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            return response;
        } catch (error) {
            clearTimeout(timeoutId);
            
            if (error.name === 'AbortError') {
                throw new Error('请求超时，请检查网络连接');
            }
            
            throw error;
        }
    }
    
    updateProgress(task) {
        if (!this.loadingText) return;
        
        let message = '正在检测网络状况...';
        let progress = 0;
        
        if (task.message) {
            message = task.message;
        }
        
        if (task.progress !== undefined) {
            progress = Math.max(0, Math.min(100, task.progress));
            message += ` (${progress}%)`;
        }
        
        this.loadingText.textContent = message;
        
        // 添加进度条（如果需要）
        this.updateProgressBar(progress);
    }
    
    updateProgressBar(progress) {
        let progressBar = document.querySelector('.progress-bar');
        if (!progressBar) {
            progressBar = document.createElement('div');
            progressBar.className = 'progress-bar';
            progressBar.innerHTML = '<div class="progress-fill"></div>';
            this.loading.appendChild(progressBar);
        }
        
        const fill = progressBar.querySelector('.progress-fill');
        if (fill) {
            fill.style.width = `${progress}%`;
        }
    }
    
    showResults(result) {
        if (!result) {
            this.handleError('检测结果为空');
            return;
        }
        
        this.hideLoading();
        
        try {
            const html = this.generateResultsHTML(result);
            this.results.innerHTML = html;
            this.results.style.display = 'block';
            
            // 添加动画效果
            this.results.classList.add('fade-in');
            
            // 滚动到结果区域
            this.results.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        } catch (error) {
            console.error('显示结果失败:', error);
            this.handleError('显示检测结果时出错');
        }
    }
    
    generateResultsHTML(result) {
        let html = '';
        
        // 网络连通性
        if (result.connectivity) {
            const connectivity = result.connectivity;
            const connectivityClass = connectivity.internet ? 'success' : 'error';
            const internetIcon = connectivity.internet ? '✅' : '❌';
            const dnsIcon = connectivity.dns ? '✅' : '❌';
            
            html += `
                <div class="result-item ${connectivityClass}">
                    <div class="result-label">
                        <span class="status-icon">${internetIcon}</span>网络连通性
                    </div>
                    <div class="result-value">
                        互联网连接: ${internetIcon} ${connectivity.internet ? '正常' : '无法连接'}<br>
                        DNS解析: ${dnsIcon} ${connectivity.dns ? '正常' : '失败'}
                        ${connectivity.status ? `<br>状态: ${connectivity.status}` : ''}
                    </div>
                </div>
            `;
        }
        
        // 本地网络信息
        if (result.network_info) {
            const networkInfo = result.network_info;
            html += `
                <div class="result-item success">
                    <div class="result-label">
                        <span class="status-icon">🏠</span>本地网络信息
                    </div>
                    <div class="result-value">
                        本机IP: ${this.formatValue(networkInfo.local_ip)}<br>
                        网关地址: ${this.formatValue(networkInfo.gateway)}<br>
                        网络接口: ${this.formatValue(networkInfo.interface)}
                    </div>
                </div>
            `;
        }
        
        // 公网网络信息
        if (result.public_network) {
            const publicNetwork = result.public_network;
            const hasPublicIP = publicNetwork.ipv4 && publicNetwork.ipv4 !== 'N/A';
            const publicClass = hasPublicIP ? 'success' : 'warning';
            const ipIcon = hasPublicIP ? '🌐' : '⚠️';
            
            html += `
                <div class="result-item ${publicClass}">
                    <div class="result-label">
                        <span class="status-icon">${ipIcon}</span>公网网络信息
                    </div>
                    <div class="result-value">
                        公网IPv4: ${this.formatValue(publicNetwork.ipv4, '无公网IP')}<br>
                        IPv6支持: ${publicNetwork.ipv6_supported ? '✅ 支持' : '❌ 不支持'}<br>
                        ${publicNetwork.ipv6 ? `IPv6地址: ${publicNetwork.ipv6}<br>` : ''}
                        NAT状态: ${publicNetwork.behind_nat ? '在NAT后面' : '直接连接'}
                    </div>
                </div>
            `;
        }
        
        // DNS服务器信息
        if (result.network_info && result.network_info.dns_servers && result.network_info.dns_servers.length > 0) {
            html += `
                <div class="result-item success">
                    <div class="result-label">
                        <span class="status-icon">🔍</span>DNS服务器
                    </div>
                    <div class="result-value">${result.network_info.dns_servers.join('<br>')}</div>
                </div>
            `;
        }
        
        // 网络延迟信息
        if (result.performance && Object.keys(result.performance).length > 0) {
            html += `
                <div class="result-item success">
                    <div class="result-label">
                        <span class="status-icon">⚡</span>网络延迟
                    </div>
                    <div class="result-value">
            `;
            
            for (const [target, latency] of Object.entries(result.performance)) {
                if (latency !== null && latency !== undefined && latency !== 'N/A') {
                    const latencyClass = this.getLatencyClass(latency);
                    const latencyIcon = this.getLatencyIcon(latency);
                    html += `${latencyIcon} ${this.formatTarget(target)}: ${latency}ms<br>`;
                }
            }
            
            html += `
                    </div>
                </div>
            `;
        }
        
        // 检测时间戳
        if (result.timestamp) {
            const timestamp = new Date(result.timestamp).toLocaleString('zh-CN');
            html += `
                <div class="result-item" style="border-left: 4px solid #95a5a6;">
                    <div class="result-label">
                        <span class="status-icon">🕒</span>检测时间
                    </div>
                    <div class="result-value">${timestamp}</div>
                </div>
            `;
        }
        
        return html;
    }
    
    formatValue(value, defaultText = '未知') {
        return value && value !== 'N/A' ? value : defaultText;
    }
    
    formatTarget(target) {
        const targetMap = {
            'latency_baidu': '百度',
            'latency_google': '谷歌',
            'latency_gateway': '网关',
            'baidu': '百度',
            'google': '谷歌',
            'gateway': '网关'
        };
        return targetMap[target] || target;
    }
    
    getLatencyClass(latency) {
        if (latency < 50) return 'excellent';
        if (latency < 100) return 'good';
        if (latency < 200) return 'fair';
        return 'poor';
    }
    
    getLatencyIcon(latency) {
        if (latency < 50) return '🟢';
        if (latency < 100) return '🟡';
        if (latency < 200) return '🟠';
        return '🔴';
    }
    
    showLoading(message = '正在检测网络状况，请稍候...') {
        if (this.loadingText) {
            this.loadingText.textContent = message;
        }
        if (this.loading) {
            this.loading.style.display = 'block';
        }
        if (this.results) {
            this.results.style.display = 'none';
        }
    }
    
    hideLoading() {
        if (this.loading) {
            this.loading.style.display = 'none';
        }
    }
    
    showError(message) {
        this.hideLoading();
        
        const errorHTML = `
            <div class="result-item error">
                <div class="result-label">
                    <span class="status-icon">❌</span>检测失败
                </div>
                <div class="result-value">${this.escapeHtml(message)}</div>
            </div>
        `;
        
        if (this.results) {
            this.results.innerHTML = errorHTML;
            this.results.style.display = 'block';
        }
    }
    
    handleError(message) {
        console.error('检测错误:', message);
        this.showError(message);
        this.resetDetectionState();
    }
    
    setDetectionState(inProgress) {
        this.detectionInProgress = inProgress;
        
        if (this.detectBtn) {
            this.detectBtn.disabled = inProgress;
            this.detectBtn.textContent = inProgress ? '检测中...' : '开始检测';
        }
    }
    
    resetDetectionState() {
        this.setDetectionState(false);
        this.currentTaskId = null;
        this.retryCount = 0;
        
        if (this.statusCheckInterval) {
            clearTimeout(this.statusCheckInterval);
            this.statusCheckInterval = null;
        }
        
        // 更新按钮文字为重新检测
        if (this.detectBtn && this.results && this.results.style.display === 'block') {
            this.detectBtn.textContent = '重新检测';
        }
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// 页面加载完成后初始化应用
document.addEventListener('DOMContentLoaded', () => {
    try {
        window.networkApp = new NetworkDetectionApp();
        console.log('网络检测应用初始化成功');
    } catch (error) {
        console.error('应用初始化失败:', error);
        
        // 显示初始化错误
        const container = document.querySelector('.container');
        if (container) {
            container.innerHTML += `
                <div style="color: red; margin-top: 20px; padding: 15px; background: #ffe6e6; border-radius: 10px;">
                    <strong>应用初始化失败</strong><br>
                    ${error.message}<br>
                    请刷新页面重试
                </div>
            `;
        }
    }
});

// 兼容旧的全局函数（向后兼容）
function startDetection() {
    if (window.networkApp) {
        window.networkApp.startDetection();
    } else {
        console.error('网络检测应用未初始化');
    }
}