// Homepage. Teacher of the Day and the partner banner are drawn by the
// server; this fetches a random teacher on request and animates the numbers.

async function randomTeacher() {
    const box = document.getElementById('randomTeacherInfo');
    try {
        const t = await api.get('/teachers/random');
        box.innerHTML = `
            <div class="teacher-home">
                <img src="${escapeHtml(t.image_url || '/static/images/apple.jpg')}" alt="Teacher Image" class="w-36 h-36 object-cover rounded-full border-2 border-green-400 mb-4">
                <div class="teacher-details">
                    <h2 class="text-2xl font-semibold text-white">${escapeHtml(t.name || 'Unknown')}</h2>
                    <p class="text-lg text-white"> from ${escapeHtml(t.school || 'Unknown')} in ${escapeHtml(t.county || 'Unknown')}, ${escapeHtml(t.state || 'Unknown')}</p>
                </div>
            </div>
            <a href="/teacher/${encodeURIComponent(t.url_id)}" class="bg-green-600 hover:bg-green-700 text-white font-bold py-3 px-6 rounded-lg transition duration-300 ease-in-out transform hover:scale-105 shadow-md mt-4">View Random Teacher</a>
        `;
    } catch (error) {
        box.innerHTML = "<p class='text-red-500'>Unable to fetch random teacher information. We are sorry.</p>";
    }
}

// ===================== METRICS ANIMATION =====================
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
                    animateCount(el, parseFloat(el.dataset.target), 1800, el.dataset.decimal === 'true');
                });
                observer.disconnect();
            }
        });
    }, { threshold: 0.2 });
    const metricsSection = document.querySelector('.metrics-card');
    if (metricsSection) observer.observe(metricsSection);
}

initMetrics();
