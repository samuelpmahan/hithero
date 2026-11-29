// One forum post with its comments. Anyone can read; logged-in users vote
// and comment; authors edit their own post or comment; only an admin
// deletes a post or a comment. The server enforces
// all of this, the buttons only follow it.
//
// Titles, posts and comments arrive already cleaned by the server (only
// safe tags are kept), so they are drawn as HTML. Buttons find their
// target through data-* attributes, never by pasting text into onclick.

const me = window.currentUser;
// The post id is the last part of the address: /forum/posts/<id>.
const postId = Number(location.pathname.split('/').filter(Boolean).pop());

const ICON = {
    up: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 15l7-7 7 7"></path>',
    down: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"></path>',
    edit: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"></path>',
    trash: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path>',
};
const svg = (name, size = 'w-5 h-5') =>
    `<svg class="${size}" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">${ICON[name]}</svg>`;

function formatDate(dateString) {
    return new Date(dateString).toLocaleDateString(undefined,
        { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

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

function renderPost(post) {
    const canEdit = me && me.id === post.user_id;
    const canDelete = me && me.role === 'admin';
    document.getElementById('post-detail-card').innerHTML = `
        <div class="border-b pb-4 mb-4">
            <div class="flex flex-col md:flex-row md:items-center justify-between text-base text-gray-500">
                <div class="flex items-center space-x-3 mb-3 md:mb-0">
                    <button id="upvote-btn" data-vote="1" title="Upvote"
                            class="text-gray-500 hover:text-green-600 active:text-green-800 transition duration-150 ease-in-out p-2 rounded-full bg-gray-100 hover:bg-green-100 shadow-md">${svg('up', 'w-6 h-6')}</button>
                    <span id="upvote-count" class="text-2xl font-bold text-gray-800">${post.upvote_count}</span>
                    <button id="downvote-btn" data-vote="-1" title="Downvote"
                            class="text-gray-500 hover:text-red-600 active:text-red-800 transition duration-150 ease-in-out p-2 rounded-full bg-gray-100 hover:bg-red-100 shadow-md">${svg('down', 'w-6 h-6')}</button>
                </div>
                <p class="mt-2 md:mt-0">Posted by <span class="font-semibold text-gray-700">${post.user_id}</span> on ${formatDate(post.created_at)}</p>
            </div>
            <div class="flex items-center">
                ${canEdit ? `<button id="edit-post-btn" title="Edit Post" class="mt-4 mr-2 px-4 py-2 bg-blue-600 text-white font-semibold rounded-lg shadow-md hover:bg-blue-700 transition duration-300 ease-in-out flex items-center">${svg('edit')}<span class="ml-1">Edit Post</span></button>` : ''}
                ${canDelete ? `<button id="delete-post-btn" title="Delete Post" class="mt-4 px-4 py-2 bg-red-600 text-white font-semibold rounded-lg shadow-md hover:bg-red-700 transition duration-300 ease-in-out flex items-center">${svg('trash')}<span class="ml-1">Delete Post</span></button>` : ''}
            </div>
        </div>

        <div id="post-display-area">
            <div id="post-title-display" class="pt-4 text-lg">
                <h1 class="text-4xl font-extrabold text-green-800 mb-2">${post.title}</h1>
            </div>
            <div class="pt-4 text-lg">
                <p id="post-content" style="white-space: pre-wrap; overflow-wrap: break-word;">${post.content}</p>
            </div>
        </div>
        <div id="post-edit-area" class="hidden"></div>

        <div class="pt-8 mt-8 border-t border-gray-200">
            <h3 class="text-2xl font-bold text-green-700 mb-4">Leave a Comment</h3>
            <form id="comment-form">
                <textarea id="comment-content" name="content" required placeholder="Share your thoughts..."
                          class="w-full p-4 border border-gray-300 rounded-lg focus:ring-green-500 focus:border-green-500 resize-y min-h-[100px] text-gray-800"></textarea>
                <button type="submit" class="mt-3 px-6 py-3 bg-green-600 text-white font-semibold rounded-lg shadow-md hover:bg-green-700 transition duration-300 ease-in-out">Post Comment</button>
            </form>
            <div id="comments-list" class="mt-8 space-y-4">
                <h3 class="text-2xl font-bold text-green-700 mb-4"><span id="comment-count-display">${post.comment_count || 0}</span> Comments</h3>
                <div id="comments-list-container" class="space-y-4">
                    <p class="text-gray-500 p-4">Loading existing comments...</p>
                </div>
            </div>
        </div>`;

    document.querySelectorAll('[data-vote]').forEach((b) => b.addEventListener('click', () => vote(Number(b.dataset.vote))));
    document.getElementById('edit-post-btn')?.addEventListener('click', showPostEditForm);
    document.getElementById('delete-post-btn')?.addEventListener('click', () => showConfirmModal(
        'Confirm Post Deletion',
        'This action cannot be undone. Are you absolutely sure you want to permanently delete this discussion?',
        deletePost));
    document.getElementById('comment-form').addEventListener('submit', addComment);
    loadComments();
}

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
    const title = document.querySelector('#post-title-display h1').textContent;
    const content = document.getElementById('post-content').textContent;
    document.getElementById('post-display-area').classList.add('hidden');
    const area = document.getElementById('post-edit-area');
    area.classList.remove('hidden');
    area.innerHTML = `
        <form id="edit-post-form">
            <div class="mb-4">
                <label for="edit-title" class="block text-xl font-bold text-green-700 mb-2">Title</label>
                <input type="text" id="edit-title" name="title" required value="${escapeHtml(title)}"
                       class="w-full p-3 border border-gray-300 rounded-lg text-gray-800 focus:ring-green-500 focus:border-green-500">
            </div>
            <div class="mb-6">
                <label for="edit-content" class="block text-xl font-bold text-green-700 mb-2">Content</label>
                <textarea id="edit-content" name="content" required
                          class="w-full p-4 border border-gray-300 rounded-lg text-gray-800 focus:ring-green-500 focus:border-green-500 resize-y min-h-[200px]">${escapeHtml(content)}</textarea>
            </div>
            <div class="flex space-x-4">
                <button type="submit" class="px-6 py-3 bg-green-600 text-white font-semibold rounded-lg shadow-md hover:bg-green-700 transition duration-300">Save Changes</button>
                <button type="button" id="cancel-edit" class="px-6 py-3 bg-gray-500 text-white font-semibold rounded-lg shadow-md hover:bg-gray-600 transition duration-300">Cancel</button>
            </div>
        </form>`;
    document.getElementById('cancel-edit').addEventListener('click', hidePostEditForm);
    document.getElementById('edit-post-form').addEventListener('submit', savePost);
}

function hidePostEditForm() {
    document.getElementById('post-display-area').classList.remove('hidden');
    document.getElementById('post-edit-area').classList.add('hidden');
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
        document.querySelector('#post-title-display h1').innerHTML = post.title;
        document.getElementById('post-content').innerHTML = post.content;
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

const NO_COMMENTS = '<p class="no-comments text-gray-500 p-4">No comments yet. Be the first to start the discussion!</p>';

function commentHtml(comment) {
    // Same rules as the server: the author edits, an admin deletes. (Before,
    // both buttons showed for either, and the wrong one answered 403.)
    const canEdit = me && me.id === comment.user_id;
    const canDelete = me && me.role === 'admin';
    const buttons = (canEdit ? `
        <button data-edit-comment="${comment.id}" title="Edit Comment"
                class="text-blue-500 hover:text-blue-700 transition duration-150 ease-in-out p-1 rounded-full hover:bg-blue-100 mr-2">${svg('edit', 'w-4 h-4')}</button>` : '')
        + (canDelete ? `
        <button data-delete-comment="${comment.id}" title="Delete Comment"
                class="text-red-500 hover:text-red-700 transition duration-150 ease-in-out p-1 rounded-full hover:bg-red-100">${svg('trash', 'w-4 h-4')}</button>` : '');
    return `
        <div id="comment-${comment.id}" class="bg-gray-50 p-4 rounded-lg shadow-inner border-l-4 border-green-500">
            <div id="comment-display-${comment.id}">
                <p class="comment-content text-sm text-gray-700 whitespace-pre-wrap overflow-wrap break-word">${comment.content}</p>
                <div class="text-xs text-gray-500 mt-2 flex justify-between items-center">
                    <span>Comment by User ID: <span class="font-semibold">${comment.user_id}</span></span>
                    <span class="flex items-center"><span>${formatDate(comment.created_at)}</span>${buttons}</span>
                </div>
            </div>
            <div id="comment-edit-${comment.id}" class="hidden"></div>
        </div>`;
}

function adHtml() {
    return `
        <div id="first-comment-ad" class="bg-gray-100 p-4 rounded-lg shadow-md border-2 border-yellow-500 my-4 text-center">
            <p class="text-sm text-gray-700 font-semibold mb-2">Advertisement</p>
            <ins class="adsbygoogle" style="display:block" data-ad-client="ca-pub-2827692846371935"
                 data-ad-slot="YOUR_AD_SLOT_ID" data-ad-format="auto" data-full-width-responsive="true"></ins>
        </div>`;
}

async function loadComments() {
    const list = document.getElementById('comments-list-container');
    try {
        const comments = await api.get(`/forum/posts/${postId}/comments`);
        list.innerHTML = adHtml();
        if (window.adsbygoogle && window.adsbygoogle.push) window.adsbygoogle.push({});
        list.insertAdjacentHTML('beforeend', comments.length ? comments.map(commentHtml).join('') : NO_COMMENTS);
    } catch (error) {
        list.innerHTML = `<p class="text-red-500 p-4">Failed to load comments: ${escapeHtml(error.message)}</p>`;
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
        document.getElementById('first-comment-ad').insertAdjacentHTML('afterend', commentHtml(comment));
        changeCommentCount(1);
        showFloatingMessage('Comment posted successfully!', 'success');
    } catch (error) {
        showFloatingMessage(`Error: ${error.message}`, 'error');
    }
}

function showCommentEditForm(id) {
    const content = document.querySelector(`#comment-display-${id} .comment-content`).textContent;
    document.getElementById(`comment-display-${id}`).classList.add('hidden');
    const area = document.getElementById(`comment-edit-${id}`);
    area.classList.remove('hidden');
    area.innerHTML = `
        <form>
            <textarea name="content" required
                      class="w-full p-2 border border-gray-300 rounded-lg focus:ring-blue-500 focus:border-blue-500 resize-y min-h-[80px] text-gray-800">${escapeHtml(content)}</textarea>
            <div class="flex justify-end space-x-2 mt-2">
                <button type="button" class="cancel px-3 py-1 text-sm bg-gray-300 text-gray-800 rounded-lg hover:bg-gray-400 transition duration-150">Cancel</button>
                <button type="submit" class="px-3 py-1 text-sm bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition duration-150">Save</button>
            </div>
        </form>`;
    const form = area.querySelector('form');
    form.querySelector('.cancel').addEventListener('click', () => hideCommentEditForm(id));
    form.addEventListener('submit', (event) => saveComment(event, id));
}

function hideCommentEditForm(id) {
    document.getElementById(`comment-display-${id}`).classList.remove('hidden');
    document.getElementById(`comment-edit-${id}`).classList.add('hidden');
}

async function saveComment(event, id) {
    event.preventDefault();
    const content = event.target.content.value.trim();
    if (!content) {
        showFloatingMessage('Comment content cannot be empty.', 'error');
        return;
    }
    try {
        const comment = await api.patch(`/forum/comments/${id}`, { content });
        document.querySelector(`#comment-display-${id} .comment-content`).innerHTML = comment.content;
        hideCommentEditForm(id);
        showFloatingMessage('Comment updated successfully!', 'success');
    } catch (error) {
        showFloatingMessage(`Error: ${error.message}`, 'error');
    }
}

async function deleteComment(id) {
    try {
        await api.delete(`/forum/comments/${id}`);
        document.getElementById(`comment-${id}`)?.remove();
        changeCommentCount(-1);
        if (!document.querySelector('#comments-list-container [id^="comment-"]')) {
            document.getElementById('comments-list-container').insertAdjacentHTML('beforeend', NO_COMMENTS);
        }
        showFloatingMessage('Comment deleted successfully!', 'success');
    } catch (error) {
        showFloatingMessage(`Error deleting comment: ${error.message}`, 'error');
    }
}

// One listener for every comment's edit and delete buttons.
document.getElementById('post-detail-card').addEventListener('click', (event) => {
    const edit = event.target.closest('[data-edit-comment]');
    const remove = event.target.closest('[data-delete-comment]');
    if (edit) showCommentEditForm(edit.dataset.editComment);
    if (remove) showConfirmModal('Confirm Comment Deletion',
        'Are you sure you want to permanently delete this comment? This cannot be undone.',
        () => deleteComment(remove.dataset.deleteComment));
});

api.get(`/forum/posts/${postId}`).then(renderPost).catch((error) => {
    const status = document.getElementById('status-message');
    status.classList.replace('text-blue-600', 'text-red-600');
    status.textContent = `Error: Failed to load post ${postId}: ${error.message}`;
});
