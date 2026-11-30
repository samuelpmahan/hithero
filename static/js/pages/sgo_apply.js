// SGO student technology application.
//
// The state list is the states with an SGO bucket (value: its code). County,
// district and school come from the school directory, which names states in
// full, so those lookups use the state's name.

const pickers = ['county', 'district', 'school'].map((id) => document.getElementById(id));
const stateSelect = document.getElementById('state');
const plural = { county: 'counties', district: 'districts', school: 'schools' };

function resetFrom(index) {
    for (const select of pickers.slice(index)) {
        select.length = 1;  // keep the "Choose ..." placeholder
        select.selectedIndex = 0;
    }
}

async function fillPicker(index) {
    resetFrom(index);
    const params = { state: stateSelect.selectedOptions[0].text };
    for (const above of pickers.slice(0, index)) params[above.id] = above.value;
    const select = pickers[index];
    for (const name of await api.get(`/locations/${plural[select.id]}` + apiQuery(params))) {
        select.add(new Option(name, name));
    }
}

stateSelect.addEventListener('change', () => fillPicker(0));
pickers.forEach((select, index) => {
    if (index + 1 < pickers.length) select.addEventListener('change', () => fillPicker(index + 1));
});

async function populateStates() {
    try {
        for (const state of await api.get('/sgo/states')) stateSelect.add(new Option(state.name, state.code));
    } catch (error) {
        console.error('Error retrieving SGO states:', error);
    }
}

populateStates();

document.getElementById('sgo-application-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const recaptchaResponse = grecaptcha.getResponse();
    if (!recaptchaResponse) {
        alert('Please complete the reCAPTCHA verification.');
        return;
    }
    const form = new FormData(event.target);
    form.append('recaptcha_response', recaptchaResponse);
    try {
        const result = await api.post('/sgo/applications', form);
        alert(result.message);
        window.location.href = '/sgo';
    } catch (error) {
        alert(error.message || 'Application submission failed. Please check your inputs and try again.');
        grecaptcha.reset();
    }
});
