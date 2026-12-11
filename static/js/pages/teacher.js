// Teacher page. The content is drawn by the server; this only handles the
// owner's photo upload and the share button.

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
    try {
        await navigator.clipboard.writeText(button.dataset.url);
        alert('Teacher URL has been copied to clipboard!');
    } catch (error) {
        prompt('Copy this link to share the page:', button.dataset.url);
    }
}
