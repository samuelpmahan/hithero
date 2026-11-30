// SGO home page: counts up the impact numbers when they scroll into view.

// Metrics counter animation matching your existing template
function animateCount(el, target, duration, isDecimal) {
    let start = null;
    const step = (ts) => {
        if (!start) start = ts;
        const progress = Math.min((ts - start) / duration, 1);
        const ease = 1 - Math.pow(1 - progress, 3);
        const val = ease * target;
        el.textContent = isDecimal ? val.toFixed(1) : Math.round(val).toLocaleString();
        if (progress < 1) requestAnimationFrame(step);
        else el.textContent = isDecimal ? target.toFixed(1) : target.toLocaleString();
    };
    requestAnimationFrame(step);
}

function initMetrics() {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                document.querySelectorAll('.metrics-count').forEach(el => {
                    const target = parseFloat(el.dataset.target);
                    const isDecimal = el.dataset.decimal === 'true';
                    animateCount(el, target, 1800, isDecimal);
                });
                observer.disconnect();
            }
        });
    }, { threshold: 0.2 });
    const metricsSection = document.querySelector('.metrics-card');
    if (metricsSection) observer.observe(metricsSection);
}

initMetrics();
