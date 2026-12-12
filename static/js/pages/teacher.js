// Teacher page. The content is drawn by the server; this only handles the
// owner's photo upload, the share button and the owner's share kit.

const MAX_FILE_SIZE_MB = 1;

function updateImage() {
    const fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.accept = 'image/jpeg, image/png, image/gif, image/webp';
    fileInput.addEventListener('change', async () => {
        const selectedFile = fileInput.files[0];
        if (!selectedFile) return;
        if (selectedFile.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
            alert(`File size exceeds the allowed limit of ${MAX_FILE_SIZE_MB}MB. Please upload a smaller image.`);
            return;
        }
        const formData = new FormData();
        formData.append('image', selectedFile);
        try {
            await api.put('/me/teacher-profile/image', formData);
            location.reload();
        } catch (error) {
            alert(`Error updating teacher image: ${error.message}`);
        }
    });
    fileInput.click();
}

async function shareTeacherPage(button) {
    // Phones open their own share sheet (Messages, WhatsApp, Facebook...); elsewhere, copy the link.
    if (navigator.share) {
        try {
            await navigator.share({ title: document.title, url: button.dataset.url });
            return;
        } catch (error) {
            if (error.name === 'AbortError') return;
        }
    }
    try {
        await navigator.clipboard.writeText(button.dataset.url);
        alert('Teacher URL has been copied to clipboard!');
    } catch (error) {
        prompt('Copy this link to share the page:', button.dataset.url);
    }
}

// Share kit: copy the link or the family message, and say so on the button.
async function copyField(id, button) {
    const field = document.getElementById(id);
    try {
        await navigator.clipboard.writeText(field.value);
    } catch (error) {
        field.select();
        document.execCommand('copy');
    }
    const label = button.textContent;
    button.textContent = 'Copied!';
    setTimeout(() => { button.textContent = label; }, 2000);
}
