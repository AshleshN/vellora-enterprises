document.addEventListener("DOMContentLoaded", () => {
    // ==========================================
    // 1. PRODUCT SEARCH & CATEGORY FILTER
    // ==========================================
    const searchInput = document.getElementById("searchInput");
    const clearSearchBtn = document.getElementById("clearSearch");
    const categoryPills = document.querySelectorAll(".category-pill");
    const productCards = document.querySelectorAll(".product-card");
    const noProductsFound = document.getElementById("noProductsFound");

    let currentCategory = "all";
    let searchQuery = "";

    function filterProducts() {
        let visibleCount = 0;

        productCards.forEach(card => {
            const name = card.getAttribute("data-name") || "";
            const desc = card.getAttribute("data-description") || "";
            const category = card.getAttribute("data-category") || "";

            const matchesCategory = (currentCategory === "all") || (category === currentCategory);
            const matchesSearch = !searchQuery || name.includes(searchQuery) || desc.includes(searchQuery);

            if (matchesCategory && matchesSearch) {
                card.style.display = "flex";
                visibleCount++;
            } else {
                card.style.display = "none";
            }
        });

        if (noProductsFound) {
            noProductsFound.style.display = visibleCount === 0 ? "block" : "none";
        }
    }

    if (searchInput) {
        searchInput.addEventListener("input", (e) => {
            searchQuery = e.target.value.trim().toLowerCase();
            if (clearSearchBtn) {
                clearSearchBtn.style.display = searchQuery ? "inline-block" : "none";
            }
            filterProducts();
        });

        if (clearSearchBtn) {
            clearSearchBtn.addEventListener("click", () => {
                searchInput.value = "";
                searchQuery = "";
                clearSearchBtn.style.display = "none";
                searchInput.focus();
                filterProducts();
            });
        }
    }

    categoryPills.forEach(pill => {
        pill.addEventListener("click", () => {
            categoryPills.forEach(p => {
                p.classList.remove("active");
                p.setAttribute("aria-pressed", "false");
            });
            pill.classList.add("active");
            pill.setAttribute("aria-pressed", "true");

            currentCategory = pill.getAttribute("data-category") || "all";
            filterProducts();
        });
    });

    // ==========================================
    // 2. 3D CARD TILT EFFECT
    // ==========================================
    document.querySelectorAll(".tilt").forEach(card => {
        card.addEventListener("mousemove", e => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;

            const centerX = rect.width / 2;
            const centerY = rect.height / 2;

            const rotateX = -(y - centerY) / 18;
            const rotateY = (x - centerX) / 18;

            card.style.transform = `rotateX(${rotateX}deg) rotateY(${rotateY}deg)`;
        });

        card.addEventListener("mouseleave", () => {
            card.style.transform = "rotateX(0deg) rotateY(0deg)";
        });
    });

    // ==========================================
    // 3. MULTI-TOAST AUTO DISMISSAL
    // ==========================================
    const toasts = document.querySelectorAll(".toast");
    toasts.forEach((toastItem, idx) => {
        setTimeout(() => {
            toastItem.style.transition = "0.4s ease";
            toastItem.style.opacity = "0";
            toastItem.style.transform = "translateX(120px)";
            setTimeout(() => toastItem.remove(), 400);
        }, 3000 + (idx * 200));
    });

    // ==========================================
    // MOBILE NAV DRAWER TOGGLE
    // ==========================================
    const navToggle = document.getElementById("navToggle");
    const navLinks = document.getElementById("navLinks");
    const navOverlay = document.getElementById("navOverlay");

    function toggleMenu(isOpen) {
        navToggle.classList.toggle("active", isOpen);
        navLinks.classList.toggle("open", isOpen);
        navOverlay.classList.toggle("active", isOpen);
        document.body.style.overflow = isOpen ? "hidden" : "";
    }

    if (navToggle && navLinks && navOverlay) {
        navToggle.addEventListener("click", () => {
            const willOpen = !navLinks.classList.contains("open");
            toggleMenu(willOpen);
        });

        navOverlay.addEventListener("click", () => {
            toggleMenu(false);
        });

        // Close drawer when any navigation link is clicked
        navLinks.querySelectorAll("a").forEach(link => {
            link.addEventListener("click", () => {
                toggleMenu(false);
            });
        });
    }
});

