// Homepage. Teacher of the Day and the partner banner are drawn by the
// server; this fetches a random teacher on request and animates the numbers.

async function randomTeacher() {
    const box = document.getElementById('randomTeacherInfo');
    try {
        const t = await api.get('/teachers/random');
        const card = fromTemplate('random-teacher-card', {
            name: t.name || 'Unknown', school: t.school || 'Unknown', county: t.county || 'Unknown', state: t.state || 'Unknown',
        });
        card.querySelector('img').src = t.image_url || '/static/images/apple.jpg';
        card.querySelector('a').href = `/teacher/${encodeURIComponent(t.url_id)}`;
        box.replaceChildren(card);
    } catch (error) {
        box.replaceChildren(fromTemplate('random-teacher-error'));
    }
}

initMetrics();
