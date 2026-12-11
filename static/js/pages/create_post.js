// New forum post (logged in). On success, opens the new post.

const form = document.getElementById('post-form');
const messageBox = document.getElementById('message-box');

function showMessage(message, type) {
    setText('message-text', message);
    messageBox.classList.remove('hidden', 'bg-red-100', 'text-red-800', 'bg-green-100', 'text-green-800');
    messageBox.classList.add(...(type === 'success' ? ['bg-green-100', 'text-green-800'] : ['bg-red-100', 'text-red-800']));
    setTimeout(() => messageBox.classList.add('hidden'), 5000);
}

function setLoading(isLoading) {
    document.getElementById('submit-button').disabled = isLoading;
    setText('button-text', isLoading ? 'Creating...' : 'Submit New Post');
    document.getElementById('spinner').classList.toggle('hidden', !isLoading);
}

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    setLoading(true);
    const data = new FormData(form);
    try {
        const post = await api.post('/forum/posts', { title: data.get('title'), content: data.get('content') });
        showMessage('Success! Your post has been published.', 'success');
        location.href = `/forum/posts/${post.id}`;
    } catch (error) {
        showMessage(`Failed to create post: ${error.message}`, 'error');
        setLoading(false);
    }
});
