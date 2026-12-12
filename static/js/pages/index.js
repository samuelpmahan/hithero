// Donate page: pick a place, list the teachers there, link to their pages and wishlists.

initLocationPicker({ state: '#state', county: '#county', district: '#district', school: '#school' },
                   { onlyWithTeachers: true });

document.getElementById('teacher-search-form').addEventListener('submit', (event) => {
    event.preventDefault();
    fetchTeachers();
});

async function fetchTeachers() {
    const grid = document.getElementById('teacherListGrid');
    const none = document.getElementById('noTeachersFound');
    grid.replaceChildren();
    none.classList.add('hidden');
    const form = new FormData(document.getElementById('teacher-search-form'));
    try {
        const teachers = await api.get('/teachers' + apiQuery({
            state: form.get('state'), county: form.get('county'), district: form.get('district'), school: form.get('school'),
        }));
        // Shuffle, so no teacher is always listed first.
        for (let i = teachers.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [teachers[i], teachers[j]] = [teachers[j], teachers[i]];
        }
        if (!teachers.length) {
            none.classList.remove('hidden');
            return;
        }
        for (const teacher of teachers) {
            const card = fromTemplate('teacher-card', { name: teacher.name });
            card.querySelector('[data-link="page"]').href = `/teacher/${encodeURIComponent(teacher.url_id)}`;
            // Only an http(s) address goes in the href: a "javascript:" one would run on click.
            if (/^https?:\/\//i.test(teacher.wishlist_url || '')) {
                const wishlist = card.querySelector('[data-link="wishlist"]');
                wishlist.href = teacher.wishlist_url;
                wishlist.classList.remove('hidden');
            }
            grid.appendChild(card);
        }
    } catch (error) {
        alert('Search failed. Please try again.');
    }
}
