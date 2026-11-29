// One wrapper around fetch for the /api/v1 calls (FE1-2).
//
//   const teacher = await api.get(`/teachers/${urlId}`);
//   await api.patch('/me/teacher-profile', { about_me: text });
//   await api.put('/me/teacher-profile/image', formData);   // FormData is sent as-is
//   await api.delete(`/admin/users/${email}`, { 'X-Admin-Secret': secret });
//
// Answers come back parsed (JSON, or a Blob for files; null for 204).
// A failed call throws ApiError with .status and .message (the server's
// "detail"). A 401 outside /auth/ sends the visitor to the login page.
// Who is logged in needs no call: the page has window.currentUser.

class ApiError extends Error {
    constructor(status, message) {
        super(message);
        this.status = status;
    }
}

async function apiRequest(method, path, body, headers = {}) {
    const options = { method, headers: { ...headers }, credentials: 'same-origin' };
    if (body instanceof FormData) {
        options.body = body;
    } else if (body !== undefined) {
        options.headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(body);
    }
    const response = await fetch('/api/v1' + path, options);
    if (response.status === 401 && !path.startsWith('/auth/')) {
        window.location.href = '/login?next=' + encodeURIComponent(window.location.pathname + window.location.search);
        throw new ApiError(401, 'Please log in.');
    }
    if (response.status === 204) return null;
    const type = response.headers.get('content-type') || '';
    const data = type.includes('application/json') ? await response.json() : await response.blob();
    if (!response.ok) {
        const detail = data && data.detail;
        // A 422 lists each bad field: [{loc, msg}, ...].
        const message = typeof detail === 'string' ? detail
            : Array.isArray(detail) ? detail.map((d) => d.msg).join('; ') : response.statusText;
        throw new ApiError(response.status, message);
    }
    return data;
}

// Builds "?a=1&b=2", leaving out empty values.
function apiQuery(params) {
    const pairs = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '');
    return pairs.length ? '?' + new URLSearchParams(pairs).toString() : '';
}

const api = {
    get: (path) => apiRequest('GET', path),
    post: (path, body) => apiRequest('POST', path, body),
    put: (path, body) => apiRequest('PUT', path, body),
    patch: (path, body) => apiRequest('PATCH', path, body),
    delete: (path, headers) => apiRequest('DELETE', path, undefined, headers),
};
