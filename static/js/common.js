// Helpers shared by every page. Each lives here once; a page loads this file
// with <script src="/static/js/common.js"></script> before its own script.
// tests/test_structure.py fails the build if a page defines its own copy.

// Text from the server or a user, made safe to put inside innerHTML.
function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, (c) => (
        { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
