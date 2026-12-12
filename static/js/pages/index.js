// Donate page: find teachers by typing (name, school, district, county) or by picking a place,
// and link to their pages and wishlists. Results show as you type or pick; no button needed.

initLocationPicker({ state: '#state', county: '#county', district: '#district', school: '#school' },
                   { onlyWithTeachers: true });

const searchForm = document.getElementById('teacher-search-form');
searchForm.addEventListener('submit', (event) => {
    event.preventDefault();
    fetchTeachers();
});
// Each pick narrows the list at once (the location picker fills the next menu itself).
for (const id of ['state', 'county', 'district', 'school']) {
    document.getElementById(id).addEventListener('change', () => fetchTeachers());
}

let searchTimer;
document.getElementById('teacherSearch').addEventListener('input', (event) => {
    clearTimeout(searchTimer);
    const text = event.target.value.trim();
    if (text.length < 2) return;
    searchTimer = setTimeout(() => searchTeachers(text), 250);
});

async function searchTeachers(text) {
    try {
        showTeachers(await api.get('/teachers/search' + apiQuery({ q: text })), false);
    } catch (error) {
        alert('Search failed. Please try again.');
    }
}

async function fetchTeachers() {
    const form = new FormData(searchForm);
    if (!form.get('state')) return;
    try {
        const teachers = await api.get('/teachers' + apiQuery({
            state: form.get('state'), county: form.get('county'), district: form.get('district'), school: form.get('school'),
        }));
        showTeachers(teachers, true);
    } catch (error) {
        alert('Search failed. Please try again.');
    }
}

function showTeachers(teachers, shuffle) {
    const grid = document.getElementById('teacherListGrid');
    const none = document.getElementById('noTeachersFound');
    grid.replaceChildren();
    none.classList.toggle('hidden', teachers.length > 0);
    // Shuffle a place's list, so no teacher is always first (typed searches stay by name).
    for (let i = shuffle ? teachers.length - 1 : 0; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [teachers[i], teachers[j]] = [teachers[j], teachers[i]];
    }
    for (const teacher of teachers) {
        const where = [teacher.school, teacher.state].filter(Boolean).join(', ');
        const card = fromTemplate('teacher-card', { name: teacher.name, where });
        card.querySelector('[data-link="page"]').href = `/teacher/${encodeURIComponent(teacher.url_id)}`;
        // Only an http(s) address goes in the href: a "javascript:" one would run on click.
        if (/^https?:\/\//i.test(teacher.wishlist_url || '')) {
            const wishlist = card.querySelector('[data-link="wishlist"]');
            wishlist.href = teacher.wishlist_url;
            wishlist.classList.remove('hidden');
        }
        grid.appendChild(card);
    }
}
