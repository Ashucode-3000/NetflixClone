/* ==========================================================================
   StreamFlix — script.js
   Navbar scroll behavior, horizontal row sliders, hover animations,
   flash message fade-out, and live search suggestions.
   ========================================================================== */

document.addEventListener("DOMContentLoaded", function () {
    initNavbarScroll();
    initRowArrows();
    initFlashAutoFade();
    initSearchSuggestions();
    initWatchProgress();
});

/* ---------------------------------------------------------------------- */
/* Navbar hide/show + background on scroll                                */
/* ---------------------------------------------------------------------- */
function initNavbarScroll() {
    const navbar = document.getElementById("sfNavbar");
    if (!navbar) return;

    let lastScrollY = window.scrollY;

    window.addEventListener("scroll", function () {
        const currentScrollY = window.scrollY;

        if (currentScrollY > 80) {
            navbar.classList.add("sf-scrolled");
        } else {
            navbar.classList.remove("sf-scrolled");
        }

        if (currentScrollY > lastScrollY && currentScrollY > 200) {
            navbar.classList.add("sf-hide-nav");
        } else {
            navbar.classList.remove("sf-hide-nav");
        }

        lastScrollY = currentScrollY;
    });
}

/* ---------------------------------------------------------------------- */
/* Horizontal row sliders                                                 */
/* ---------------------------------------------------------------------- */
function initRowArrows() {
    document.querySelectorAll(".sf-row-wrapper").forEach(function (wrapper) {
        const track = wrapper.querySelector(".sf-row-track");
        const leftArrow = wrapper.querySelector(".sf-arrow-left");
        const rightArrow = wrapper.querySelector(".sf-arrow-right");
        if (!track) return;

        const scrollAmount = () => Math.max(track.clientWidth * 0.85, 300);

        if (leftArrow) {
            leftArrow.addEventListener("click", function () {
                track.scrollBy({ left: -scrollAmount(), behavior: "smooth" });
            });
        }
        if (rightArrow) {
            rightArrow.addEventListener("click", function () {
                track.scrollBy({ left: scrollAmount(), behavior: "smooth" });
            });
        }
    });
}

/* ---------------------------------------------------------------------- */
/* Flash message auto fade-out                                            */
/* ---------------------------------------------------------------------- */
function initFlashAutoFade() {
    const alerts = document.querySelectorAll(".sf-alert");
    alerts.forEach(function (alert, index) {
        setTimeout(function () {
            alert.classList.add("sf-fade-out");
            setTimeout(function () {
                if (alert.parentNode) alert.parentNode.removeChild(alert);
            }, 500);
        }, 4500 + index * 300);
    });
}

/* ---------------------------------------------------------------------- */
/* Live search suggestions                                                */
/* ---------------------------------------------------------------------- */
function initSearchSuggestions() {
    const input = document.getElementById("sfSearchInput");
    const box = document.getElementById("sfSuggestions");
    if (!input || !box) return;

    let debounceTimer = null;

    input.addEventListener("input", function () {
        const query = input.value.trim();
        clearTimeout(debounceTimer);

        if (query.length < 2) {
            box.classList.remove("sf-show");
            box.innerHTML = "";
            return;
        }

        debounceTimer = setTimeout(function () {
            fetch("/api/search-suggestions?q=" + encodeURIComponent(query))
                .then(function (res) { return res.json(); })
                .then(function (data) { renderSuggestions(data, box); })
                .catch(function () { box.classList.remove("sf-show"); });
        }, 250);
    });

    document.addEventListener("click", function (e) {
        if (!box.contains(e.target) && e.target !== input) {
            box.classList.remove("sf-show");
        }
    });
}

function renderSuggestions(items, box) {
    if (!items || items.length === 0) {
        box.classList.remove("sf-show");
        box.innerHTML = "";
        return;
    }

    box.innerHTML = items
        .map(function (item) {
            const posterUrl = "/static/posters/" + item.poster;
            return (
                '<a href="/movie/' + item.id + '" class="sf-suggestion-item text-decoration-none">' +
                '<img src="' + posterUrl + '" alt="' + item.title + '" onerror="this.src=\'/static/posters/placeholder_poster.svg\'">' +
                '<div>' +
                '<div class="sf-suggestion-title">' + item.title + '</div>' +
                '<div class="sf-suggestion-meta">' + item.year + '</div>' +
                '</div>' +
                '</a>'
            );
        })
        .join("");

    box.classList.add("sf-show");
}

/* ---------------------------------------------------------------------- */
/* Watch page — periodically report progress to the server                */
/* ---------------------------------------------------------------------- */
function initWatchProgress() {
    const video = document.getElementById("sfPlayer");
    if (!video) return;

    const movieId = video.getAttribute("data-movie-id");
    if (!movieId) return;

    let lastReported = -1;

    video.addEventListener("timeupdate", function () {
        if (!video.duration) return;
        const percent = Math.floor((video.currentTime / video.duration) * 100);

        if (percent !== lastReported && percent % 5 === 0) {
            lastReported = percent;
            fetch("/watch/" + movieId + "/progress", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ progress: percent }),
            }).catch(function () { /* silent fail, non-critical */ });
        }
    });
}
