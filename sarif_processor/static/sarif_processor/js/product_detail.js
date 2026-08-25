// product_detail.js
document.addEventListener('DOMContentLoaded', function() {
    // 1. Активация вкладки по параметру tab в URL
    const urlParams = new URLSearchParams(window.location.search);
    const tab = urlParams.get('tab');
    if (tab === 'findings') {
        const findingsTabButton = document.querySelector('#productTabs button[data-bs-target="#findings"]');
        if (findingsTabButton) {
            const tabInstance = new bootstrap.Tab(findingsTabButton);
            tabInstance.show();
        }
    }

    // 2. Инициализация круговой диаграммы (используем глобальные переменные)
    const canvas = document.getElementById('severityChart');
    if (canvas) {
        const labels = window.chartLabels || [];
        const counts = window.chartCounts || [];
        if (labels.length && counts.length) {
            const ctx = canvas.getContext('2d');
            const colors = {
                'critical': '#8b0000',
                'high': '#dc3545',
                'medium': '#ffc107',
                'low': '#198754',
                'unknown': '#6c757d'
            };
            const backgroundColors = labels.map(label => colors[label] || '#6c757d');
            const legendLabels = labels.map((label, index) => label + ': ' + counts[index]);

            new Chart(ctx, {
                type: 'pie',
                data: {
                    labels: legendLabels,
                    datasets: [{
                        data: counts,
                        backgroundColor: backgroundColors,
                        borderColor: '#fff',
                        borderWidth: 1
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: { position: 'bottom' },
                        tooltip: {
                            callbacks: {
                                label: function(context) {
                                    let label = context.label || '';
                                    let value = context.parsed || 0;
                                    let total = context.dataset.data.reduce((a, b) => a + b, 0);
                                    let percentage = total > 0 ? (value / total * 100).toFixed(1) : 0;
                                    return label + ' (' + percentage + '%)';
                                }
                            }
                        }
                    }
                }
            });
        }
    }
});