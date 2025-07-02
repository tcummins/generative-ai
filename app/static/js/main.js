// Main JavaScript file for GCS Media Browser

document.addEventListener('DOMContentLoaded', function() {
    console.log("GCS Media Browser JS loaded.");

    // Example: Add a class to the body to indicate JS is active
    document.body.classList.add('js-active');

    // Smooth scroll for any anchor links (if you were to add them)
    // document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    //     anchor.addEventListener('click', function (e) {
    //         e.preventDefault();
    //         document.querySelector(this.getAttribute('href')).scrollIntoView({
    //             behavior: 'smooth'
    //         });
    //     });
    // });

    // Video.js related JavaScript is primarily in view_item.html
    // This file is for any global JavaScript enhancements.

    // Example: Confirm before clearing search if there's text
    const clearSearchButton = document.querySelector('a[href*="clear_search"]'); // A bit fragile selector
    const searchInput = document.querySelector('input[name="search"]');

    if (clearSearchButton && searchInput) {
        clearSearchButton.addEventListener('click', function(event) {
            if (searchInput.value.trim() !== '') {
                // This is a simple example; a custom modal would be better for UX.
                // For now, we'll let it proceed as the button itself clears the search by navigating.
                // If we wanted to prevent navigation and clear via JS, it'd be different.
                // console.log("Clear search clicked, search input has value:", searchInput.value);
            }
        });
    }

    // Add any other global interactive elements or listeners here.
    // For example, handling clicks on dynamically loaded content if not using event delegation.

});

// Example of a utility function that could be used globally
function showAlert(message, type = 'info') {
    // This is a placeholder. A real implementation would create a styled alert element.
    console.log(`Alert (${type}): ${message}`);
    // alert(`(${type}): ${message}`); // Avoid using browser's default alert for better UX
}

// You could add functions here to interact with the video player if needed globally,
// but most Video.js specific logic is better co-located with its HTML template (view_item.html)
// or in a dedicated video_player.js module if it becomes complex.
console.log("main.js parsed");
