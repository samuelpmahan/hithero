// SGO tax estimator. All arithmetic stays in the browser; nothing is sent.

closeInfoModalOnBackdrop();

// Toggle itemized input visibility
document.getElementById('deduction_type').addEventListener('change', function() {
    const container = document.getElementById('itemized_container');
    if (this.value === 'itemized') {
        container.classList.remove('hidden');
    } else {
        container.classList.add('hidden');
    }
});

// Simplified 2026/2027 Federal Tax Bracket & Standard Deduction Estimator logic
function calculateTaxCredit() {
    const filingStatus = document.getElementById('filing_status').value;
    const agi = parseFloat(document.getElementById('agi').value) || 0;
    const deductionType = document.getElementById('deduction_type').value;
    const itemizedAmount = parseFloat(document.getElementById('itemized_amount').value) || 0;
    const otherCredits = parseFloat(document.getElementById('other_credits').value) || 0;

    // Standard deductions (approximate 2026 levels)
    let standardDeduction = 15000;
    let sgoCap = 1700;

    if (filingStatus === 'joint') {
        standardDeduction = 30000;
        sgoCap = 3400;
    } else if (filingStatus === 'head') {
        standardDeduction = 22500;
        sgoCap = 1700;
    }

    const deduction = deductionType === 'itemized' ? itemizedAmount : standardDeduction;
    let taxableIncome = Math.max(0, agi - deduction);

    // Simple progressive tax bracket approximation (2026 brackets)
    let taxLiability = 0;
    if (filingStatus === 'joint') {
        if (taxableIncome <= 23200) {
            taxLiability = taxableIncome * 0.10;
        } else if (taxableIncome <= 94300) {
            taxLiability = 2320 + (taxableIncome - 23200) * 0.12;
        } else if (taxableIncome <= 201050) {
            taxLiability = 10852 + (taxableIncome - 94300) * 0.22;
        } else {
            taxLiability = 34336.50 + (taxableIncome - 201050) * 0.24;
        }
    } else {
        if (taxableIncome <= 11600) {
            taxLiability = taxableIncome * 0.10;
        } else if (taxableIncome <= 47150) {
            taxLiability = 1160 + (taxableIncome - 11600) * 0.12;
        } else if (taxableIncome <= 100525) {
            taxLiability = 5426 + (taxableIncome - 47150) * 0.22;
        } else {
            taxLiability = 17168.50 + (taxableIncome - 100525) * 0.24;
        }
    }

    let netTaxLiability = Math.max(0, taxLiability - otherCredits);
    let recommendedDonation = Math.min(netTaxLiability, sgoCap);

    // Update UI results
    document.getElementById('res_taxable_income').textContent = '$' + taxableIncome.toLocaleString(undefined, {minimumFractionDigits: 0, maximumFractionDigits: 0});
    document.getElementById('res_total_tax').textContent = '$' + netTaxLiability.toLocaleString(undefined, {minimumFractionDigits: 0, maximumFractionDigits: 0});
    document.getElementById('res_sgo_cap').textContent = '$' + sgoCap.toLocaleString();
    document.getElementById('res_recommended_donation').textContent = '$' + recommendedDonation.toLocaleString(undefined, {minimumFractionDigits: 0, maximumFractionDigits: 0});
    
    if (recommendedDonation > 0) {
        document.getElementById('res_note').textContent = `You have enough tax liability to fully utilize a $${recommendedDonation.toLocaleString()} SGO credit!`;
        document.getElementById('proceedDonateBtn').classList.remove('hidden');
    } else {
        document.getElementById('res_note').textContent = 'Your estimated tax liability is $0, but remember: unused credits carry forward for up to 5 years if your income changes!';
        document.getElementById('proceedDonateBtn').classList.remove('hidden');
    }
}
