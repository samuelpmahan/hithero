// Forum list: fetches every post once, then sorts, searches and pages
// through them in the browser. Each post is a copy of the page's
// <template id="forum-post-card"> with text filled in (never HTML).

// Store fetched posts globally for client-side sorting and filtering
let allPosts = [];
let currentSort = 'date-newest';
let currentPostDisplayCount = 10;

// Utility function to format dates

/**
 * Renders the list of posts into the DOM, limited by currentPostDisplayCount.
 * @param {Array<Object>} posts - The list of post objects to render.
 */
function renderPosts(posts) {
    const container = document.getElementById('posts-container');
    const loadMoreBtn = document.getElementById('load-more-btn');
    container.replaceChildren();

    // Hide the No Search Results message when rendering posts
    document.getElementById('no-search-results').classList.add('hidden');

    // This check handles the case where the API returns 0 posts initially
    if (posts.length === 0 && document.getElementById('post-search-input').value.trim().length === 0) {
        container.replaceChildren(fromTemplate('forum-no-posts'));
        loadMoreBtn.classList.add('hidden');
        return;
    }

    // Determine how many posts to display (limit to currentPostDisplayCount)
    const limit = Math.min(posts.length, currentPostDisplayCount);

    for (let i = 0; i < limit; i++) {
        const post = posts[i];

        const content = post.content.length > 200 ? post.content.substring(0, 200) + '...' : post.content;
        const card = fromTemplate('forum-post-card', {
            title: post.title, upvotes: post.upvote_count || 0, comments: post.comment_count || 0,
            author: post.user_id, date: formatDate(post.created_at), content,
        });
        card.href = `/forum/posts/${encodeURIComponent(post.id)}`;
        container.appendChild(card);
    }

    // Check if there are more posts to load (only relevant when not actively searching)
    if (posts === allPosts && posts.length > currentPostDisplayCount) {
        loadMoreBtn.classList.remove('hidden');
    } else {
        loadMoreBtn.classList.add('hidden');
    }
}

/**
 * Increases the number of posts to display by 10 and re-renders.
 */
function loadMorePosts() {
    // Increase the display limit by 10
    currentPostDisplayCount += 10;

    // Sort and render the posts again, which will now use the new, higher limit
    sortAndRender(currentSort);
}

// --- Search and Filter Functions (UPDATED) ---

/**
 * Filters the global 'allPosts' array based on the current search term.
 * @param {string} searchTerm - The text to search for (case-insensitive).
 * @returns {Array<Object>} The array of posts matching the search criteria.
 */
function filterPostsBySearchTerm(searchTerm) {
    if (!searchTerm) {
        // If the search term is empty, return all posts.
        return allPosts;
    }

    const lowerCaseSearchTerm = searchTerm.toLowerCase();

    return allPosts.filter(post => {
        const title = post.title ? post.title.toLowerCase() : '';
        const content = post.content ? post.content.toLowerCase() : '';

        // Match if the term is in the title OR the full content.
        return title.includes(lowerCaseSearchTerm) || content.includes(lowerCaseSearchTerm);
    });
}

/**
 * Filters the displayed posts based on the text input value across ALL posts.
 * This is triggered on key up.
 */
function handleSearchFilter(event) {
    const input = document.getElementById('post-search-input');
    const searchTerm = input.value.trim();
    const noResultsMessage = document.getElementById('no-search-results');

    // 1. Get the filtered array from ALL posts
    const filteredPosts = filterPostsBySearchTerm(searchTerm);

    // 2. Temporarily set the display count to show ALL search results
    // Note: We use the length of the filtered list, but cap it at a max number 
    // for search if you want to prevent rendering thousands of posts at once.
    // For now, let's just show all matches.
    currentPostDisplayCount = filteredPosts.length || 1; 

    // 3. Render the filtered results
    // We use the same sorting mechanism to maintain consistency in display order
    sortAndRender(currentSort, filteredPosts); 

    // 4. Update the visibility of the "No Results Found" message
    if (filteredPosts.length === 0 && searchTerm.length > 0) {
        noResultsMessage.classList.remove('hidden');
    } else {
        noResultsMessage.classList.add('hidden');
    }
}

/**
 * Clears the search input and resets all post visibility and message states.
 */
function clearSearchFilter() {
    const input = document.getElementById('post-search-input');
    input.value = ''; // Clear the input field

    // Reset the default display limit to the initial pagination amount
    currentPostDisplayCount = 10;

    // Hide the "No Results" message
    document.getElementById('no-search-results').classList.add('hidden');

    // Re-render the full, sorted list to show the initial 10 posts and Load More button
    sortAndRender(currentSort); 
}

/**
 * Applies client-side sorting to the post array and re-renders.
 * @param {string} sortBy - 'date-newest', 'date-oldest', or 'upvotes'.
 * @param {Array<Object>} [postsArray=allPosts] - The array to sort and render. Defaults to global allPosts.
 */
function sortAndRender(sortBy, postsArray = allPosts) {
    // Update the global state only if we are sorting the main array
    if (postsArray === allPosts) {
        currentSort = sortBy;
    }

    // 1. Reset active class on buttons (only if we're sorting the main array, not a filtered one)
    if (postsArray === allPosts) {
        document.querySelectorAll('.sort-btn').forEach(btn => {
            btn.classList.remove('active-sort');
            btn.classList.remove('bg-green-600', 'hover:bg-green-500');

            if (btn.id !== 'create-post-btn') {
                btn.classList.add('bg-gray-600', 'hover:bg-gray-500');
            }
        });

        // 2. Set active class on the correct button
        const activeBtn = document.querySelector(`[data-sort="${sortBy}"]`);
        if (activeBtn) {
            activeBtn.classList.add('active-sort');
            activeBtn.classList.remove('bg-gray-600', 'hover:bg-gray-500');
            activeBtn.classList.add('bg-green-600', 'hover:bg-green-500');
        }
    }

    // 3. Perform sorting
    const sortedPosts = [...postsArray]; // Clone the provided array

    if (sortBy === 'upvotes') {
        // Sort by upvotes (descending)
        sortedPosts.sort((a, b) => {
            if (b.upvote_count !== a.upvote_count) { 
                return (b.upvote_count || 0) - (a.upvote_count || 0);
            }
            return new Date(b.created_at) - new Date(a.created_at); // Secondary: newest first
        });
    } else if (sortBy === 'date-oldest') { 
        // Sort by date (oldest first / ascending)
        sortedPosts.sort((a, b) => new Date(a.created_at) - new Date(b.created_at));
    } else { // Default to 'date-newest'
        // Sort by date (newest first / descending)
        sortedPosts.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
    }

    // 4. Render the sorted list (which respects the currentPostDisplayCount limit)
    renderPosts(sortedPosts);
}

/**
 * Fetches posts from the API and initializes the display.
 */
async function fetchPosts() {
    const statusBox = document.getElementById('status-box');
    statusBox.classList.remove('hidden', 'bg-red-900', 'text-red-100');
    statusBox.classList.add('bg-blue-900', 'text-blue-100');
    statusBox.textContent = 'Loading discussions...';

    try {
        allPosts = await api.get('/forum/posts');
        statusBox.classList.add('hidden');
        sortAndRender(currentSort);
    } catch (error) {
        statusBox.classList.remove('bg-blue-900', 'text-blue-100');
        statusBox.classList.add('bg-red-900', 'text-red-100');
        statusBox.textContent = `Error loading posts: ${error.message}`;
    }
}

fetchPosts();
document.getElementById('sort-date-newest').addEventListener('click', () => sortAndRender('date-newest'));
document.getElementById('sort-date-oldest').addEventListener('click', () => sortAndRender('date-oldest'));
document.getElementById('sort-upvotes').addEventListener('click', () => sortAndRender('upvotes'));
