// SGO donate page. Checkout (Stripe) isn't built yet: the button posts to
// /sgo/checkout, which answers 404 until it is, and the page says so.

closeInfoModalOnBackdrop();

// Joint filers: two $1,700 receipts, so the cap doubles and the spouse is named.
function toggleJointSplit() {
    const joint = document.getElementById('joint_split_toggle').checked;
    document.getElementById('joint_split_desc').classList.toggle('hidden', !joint);
    document.getElementById('spouse_container').classList.toggle('hidden', !joint);
    const amount = document.getElementById('donation_amount');
    amount.value = joint ? '3400' : '1700';
    amount.max = joint ? '3400' : '1700';
}

async function populateActiveStates() {
    const select = document.getElementById('target_state');
    try {
        for (const state of await api.get('/sgo/states')) select.add(new Option(state.name, state.code));
    } catch (error) {
        console.error('Error retrieving SGO states:', error);
    }
}

populateActiveStates();

document.getElementById('checkoutButton').addEventListener('click', async (event) => {
    event.preventDefault();
    const form = document.getElementById('sgo-donation-form');
    if (!form.checkValidity()) {
        form.reportValidity();
        return;
    }
    try {
        const data = await api.post('/sgo/checkout', new FormData(form));
        if (data && data.checkout_url) window.location.href = data.checkout_url;
        else alert('Could not start checkout. Please try again.');
    } catch (error) {
        alert(error.status === 404 ? 'Online SGO donations are not open yet. Please check back soon.'
            : error.message || 'Could not start checkout. Please try again.');
    }
});
