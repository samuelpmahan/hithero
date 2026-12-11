// One state > county > district > school picker (FE1-3), used by the
// register, create, edit, donate and admin pages.
//
//   initLocationPicker({ state: '#state', county: '#county', district: '#district', school: '#school' },
//                      { onlyWithTeachers: true, selected: {state: 'Illinois', ...} });
//
// Each select is filled from /api/v1/locations when the one above it
// changes. onlyWithTeachers limits the lists to places where a teacher has
// a page (the donate page). selected pre-fills the four values.
// Returns { values() } giving the four chosen values.

async function initLocationPicker(selectors, options = {}) {
    const levels = ['state', 'county', 'district', 'school'];
    const plural = { state: 'states', county: 'counties', district: 'districts', school: 'schools' };
    const els = {};
    for (const level of levels) {
        const sel = selectors[level];
        els[level] = typeof sel === 'string' ? document.querySelector(sel) : sel;
    }
    const placeholder = (level) => `Select ${level === 'state' ? 'a state' : 'a ' + level}`;

    function reset(level) {
        const el = els[level];
        if (!el) return;
        el.replaceChildren();
        const option = new Option(placeholder(level), '');
        option.disabled = true;
        option.selected = true;
        el.appendChild(option);
    }

    async function fill(level) {
        const index = levels.indexOf(level);
        const params = { has_teachers: options.onlyWithTeachers ? 'true' : undefined };
        for (const above of levels.slice(0, index)) params[above] = els[above].value;
        reset(level);
        const names = await api.get(`/locations/${plural[level]}` + apiQuery(params));
        for (const name of names) els[level].appendChild(new Option(name, name));
        const wanted = options.selected && options.selected[level];
        if (wanted && names.includes(wanted)) els[level].value = wanted;
    }

    levels.forEach((level, index) => {
        const below = levels.slice(index + 1);
        if (!els[level] || !below.length) return;
        els[level].addEventListener('change', async () => {
            below.forEach(reset);
            if (els[below[0]]) await fill(below[0]);
            if (options.onChange) options.onChange(level);
        });
    });
    if (options.onChange && els.school) els.school.addEventListener('change', () => options.onChange('school'));

    await fill('state');
    for (const level of levels.slice(1)) {
        if (!els[level]) break;
        if (els[levels[levels.indexOf(level) - 1]].value) await fill(level);
        else reset(level);
    }
    return { values: () => Object.fromEntries(levels.map((l) => [l, els[l] ? els[l].value : ''])) };
}
