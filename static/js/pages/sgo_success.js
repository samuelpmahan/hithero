// After checkout: the donor's receipt, from ?session_id=. Checkout and the
// receipt route aren't built yet, so for now the placeholders stay.

async function loadReceiptDetails() {
    const sessionId = new URLSearchParams(window.location.search).get('session_id');
    if (!sessionId) return;
    try {
        const data = await api.get(`/sgo/receipts/${encodeURIComponent(sessionId)}`);
        setText('rec_donor_name', data.donor_name);
        setText('rec_donor_id', data.unique_donor_number);
        setText('rec_state', data.target_state);
        setText('rec_amount', '$' + parseFloat(data.amount).toFixed(2));
        setText('rec_date', data.date);
    } catch (error) {
        console.error('Error loading receipt:', error);
    }
}

loadReceiptDetails();
