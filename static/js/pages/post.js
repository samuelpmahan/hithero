// One forum post with its comments. The post itself is drawn by the server
// (the post.html template); this votes, edits and deletes it, and draws the
// comments from <template id="comment-card">. Anyone can read; logged-in users
// vote and comment; authors edit their own post or comment; only an admin
// deletes. The server enforces all of this, the buttons only follow it.
//
// User text is only ever set as text (textContent, input values), never as HTML.

const me = window.currentUser;
const postId = Number(document.getElementById('post-detail-card').dataset.postId);

function showFloatingMessage(message, type = 'info') {
    const box = document.getElementById('floating-message');
    box.style.opacity = '1';
    box.classList.remove('bg-green-600', 'bg-red-600', 'bg-blue-600');
    box.classList.add({ success: 'bg-green-600', error: 'bg-red-600' }[type] || 'bg-blue-600');
    box.textContent = message;
    setTimeout(() => { box.style.opacity = '0'; }, 3000);
}

// The page's delete-confirmation box (separate from common.js's modals).
function showConfirmModal(title, message, onConfirm) {
    setText('modal-title', title);
    setText('modal-message', message);
    document.getElementById('modal-confirm-button').onclick = () => { closeConfirmModal(); onConfirm(); };
    document.getElementById('modal-backdrop').classList.remove('hidden');
    document.getElementById('confirmation-modal').classList.remove('hidden');
}

function closeConfirmModal() {
    document.getElementById('modal-backdrop').classList.add('hidden');
    document.getElementById('confirmation-modal').classList.add('hidden');
}

function changeCommentCount(by) {
    const el = document.getElementById('comment-count-display');
    el.textContent = Math.max(0, parseInt(el.textContent, 10) + by);
}

// ---- the post -------------------------------------------------------------

async function vote(voteType) {
    try {
        const post = await api.put(`/forum/posts/${postId}/vote`, { vote_type: voteType });
        setText('upvote-count', post.upvote_count);
        showFloatingMessage('Vote successfully recorded!', 'success');
    } catch (error) {
        showFloatingMessage(`Error: ${error.message}`, 'error');
    }
}

function showPostEditForm() {
    document.getElementById('edit-title').value = document.querySelector('#post-title-display h1').textContent;
    document.getElementById('edit-content').value = document.getElementById('post-content').textContent;
    document.getElementById('post-display-area').classList.add('hidden');
    document.getElementById('edit-post-form').classList.remove('hidden');
}

function hidePostEditForm() {
    document.getElementById('post-display-area').classList.remove('hidden');
    document.getElementById('edit-post-form').classList.add('hidden');
}

async function savePost(event) {
    event.preventDefault();
    const title = document.getElementById('edit-title').value.trim();
    const content = document.getElementById('edit-content').value.trim();
    if (!title || !content) {
        showFloatingMessage('Title and content cannot be empty.', 'error');
        return;
    }
    try {
        const post = await api.patch(`/forum/posts/${postId}`, { title, content });
        document.querySelector('#post-title-display h1').textContent = post.title;
        document.getElementById('post-content').textContent = post.content;
        hidePostEditForm();
        showFloatingMessage('Post updated successfully!', 'success');
    } catch (error) {
        showFloatingMessage(`Error updating post: ${error.message}`, 'error');
    }
}

async function deletePost() {
    try {
        await api.delete(`/forum/posts/${postId}`);
        showFloatingMessage('Post deleted successfully!', 'success');
        setTimeout(() => redirectTo('/forum'), 1500);
    } catch (error) {
        showFloatingMessage(`Error deleting post: ${error.message}`, 'error');
    }
}

// ---- comments -------------------------------------------------------------

function commentCard(comment) {
    const card = fromTemplate('comment-card', {
        content: comment.content, author: comment.user_id, date: formatDate(comment.created_at),
    });
    card.id = `comment-${comment.id}`;
    // Same rules as the server: the author edits, an admin deletes.
    const edit = card.querySelector('[data-edit-comment]');
    const remove = card.querySelector('[data-delete-comment]');
    edit.hidden = !(me && me.id === comment.user_id);
    remove.hidden = !(me && me.role === 'admin');
    edit.addEventListener('click', () => showCommentEditForm(card));
    remove.addEventListener('click', () => showConfirmModal('Confirm Comment Deletion',
        'Are you sure you want to permanently delete this comment? This cannot be undone.',
        () => deleteComment(comment.id, card)));
    const form = card.querySelector('.comment-edit');
    form.querySelector('.cancel').addEventListener('click', () => hideCommentEditForm(card));
    form.addEventListener('submit', (event) => saveComment(event, comment.id, card));
    return card;
}

async function loadComments() {
    const list = document.getElementById('comments-list-container');
    try {
        const comments = await api.get(`/forum/posts/${postId}/comments`);
        list.replaceChildren(...(comments.length ? comments.map(commentCard) : [fromTemplate('no-comments')]));
    } catch (error) {
        list.replaceChildren(fromTemplate('comments-error', { message: error.message }));
    }
}

async function addComment(event) {
    event.preventDefault();
    const box = document.getElementById('comment-content');
    const content = box.value.trim();
    if (!content) {
        showFloatingMessage('Comment content cannot be empty.', 'error');
        return;
    }
    try {
        const comment = await api.post(`/forum/posts/${postId}/comments`, { content });
        box.value = '';
        document.querySelector('#comments-list-container .no-comments')?.remove();
        document.getElementById('comments-list-container').prepend(commentCard(comment));
        changeCommentCount(1);
        showFloatingMessage('Comment posted successfully!', 'success');
    } catch (error) {
        showFloatingMessage(`Error: ${error.message}`, 'error');
    }
}

function showCommentEditForm(card) {
    const form = card.querySelector('.comment-edit');
    form.content.value = card.querySelector('.comment-content').textContent;
    card.querySelector('.comment-display').classList.add('hidden');
    form.classList.remove('hidden');
}

function hideCommentEditForm(card) {
    card.querySelector('.comment-display').classList.remove('hidden');
    card.querySelector('.comment-edit').classList.add('hidden');
}

async function saveComment(event, id, card) {
    event.preventDefault();
    const content = event.target.content.value.trim();
    if (!content) {
        showFloatingMessage('Comment content cannot be empty.', 'error');
        return;
    }
    try {
        const comment = await api.patch(`/forum/comments/${id}`, { content });
        card.querySelector('.comment-content').textContent = comment.content;
        hideCommentEditForm(card);
        showFloatingMessage('Comment updated successfully!', 'success');
    } catch (error) {
        showFloatingMessage(`Error: ${error.message}`, 'error');
    }
}

async function deleteComment(id, card) {
    try {
        await api.delete(`/forum/comments/${id}`);
        card.remove();
        changeCommentCount(-1);
        const list = document.getElementById('comments-list-container');
        if (!list.querySelector('.comment')) list.append(fromTemplate('no-comments'));
        showFloatingMessage('Comment deleted successfully!', 'success');
    } catch (error) {
        showFloatingMessage(`Error deleting comment: ${error.message}`, 'error');
    }
}

for (const b of document.querySelectorAll('[data-vote]')) b.addEventListener('click', () => vote(Number(b.dataset.vote)));
document.getElementById('edit-post-btn')?.addEventListener('click', showPostEditForm);
document.getElementById('delete-post-btn')?.addEventListener('click', () => showConfirmModal(
    'Confirm Post Deletion',
    'This action cannot be undone. Are you absolutely sure you want to permanently delete this discussion?',
    deletePost));
document.getElementById('cancel-edit').addEventListener('click', hidePostEditForm);
document.getElementById('edit-post-form').addEventListener('submit', savePost);
document.getElementById('comment-form').addEventListener('submit', addComment);
loadComments();
