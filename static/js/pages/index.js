// Donate page: pick a place, list the teachers there, link to their pages.

initLocationPicker({ state: '#state', county: '#county', district: '#district', school: '#school' },
                   { onlyWithTeachers: true });

document.getElementById('teacher-search-form').addEventListener('submit', (event) => {
    event.preventDefault();
    fetchTeachers();
});

const CARD_CLASSES = ['block', 'p-4', 'bg-white', 'hover:bg-gray-200', 'text-blue-900', 'font-bold', 'py-2', 'px-4',
    'rounded-lg', 'transition', 'duration-300', 'ease-in-out', 'transform', 'hover:scale-105', 'shadow-md', 'text-center'];

async function fetchTeachers() {
    const grid = document.getElementById('teacherListGrid');
    const none = document.getElementById('noTeachersFound');
    grid.replaceChildren();
    none.classList.add('hidden');
    const form = new FormData(document.getElementById('teacher-search-form'));
    try {
        const teachers = await api.get(`/teachers${apiQuery({
            state: form.get('state'), county: form.get('county'), district: form.get('district'), school: form.get('school'),
        })}`);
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
            const card = document.createElement('a');
            card.href = `/teacher/${encodeURIComponent(teacher.url_id)}`;
            card.classList.add(...CARD_CLASSES);
            const name = document.createElement('span');
            name.textContent = teacher.name;
            card.appendChild(name);
            grid.appendChild(card);
        }
    } catch (error) {
        alert('Search failed. Please try again.');
    }
}
