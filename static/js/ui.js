document.addEventListener("DOMContentLoaded", () => {
    // ==========================================
    // PASSWORD VISIBILITY TOGGLE (LOGIN / SIGNUP)
    // ==========================================
    document.querySelectorAll(".auth-password-toggle").forEach(toggle => {
        const passwordInput = document.getElementById(toggle.getAttribute("aria-controls"));
        if (!passwordInput) return;

        toggle.addEventListener("click", () => {
            const shouldShow = passwordInput.type === "password";
            passwordInput.type = shouldShow ? "text" : "password";
            toggle.textContent = shouldShow ? "Hide" : "Show";
            toggle.setAttribute("aria-pressed", String(shouldShow));
            toggle.setAttribute("aria-label", shouldShow ? "Hide password" : "Show password");
        });
    });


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
    // SETTINGS: HIGHLIGHT THE SECTION IN VIEW
    // ==========================================
    const settingsRail = document.querySelector(".settings-rail");
    if (settingsRail) {
        const railLinks = Array.from(settingsRail.querySelectorAll(".settings-rail-link[href^='#']"));
        const sections = railLinks
            .map(link => document.querySelector(link.getAttribute("href")))
            .filter(Boolean);

        const setActiveSection = (sectionId) => {
            railLinks.forEach(link => {
                const isActive = link.getAttribute("href") === `#${sectionId}`;
                link.classList.toggle("active", isActive);
                if (isActive) link.setAttribute("aria-current", "location");
                else link.removeAttribute("aria-current");
            });
        };

        if ("IntersectionObserver" in window && sections.length) {
            const sectionObserver = new IntersectionObserver((entries) => {
                const visibleSections = sections
                    .map(section => ({ section, rect: section.getBoundingClientRect() }))
                    .filter(item => item.rect.top < window.innerHeight * 0.55 && item.rect.bottom > 110)
                    .sort((a, b) => Math.abs(a.rect.top - 130) - Math.abs(b.rect.top - 130));

                if (visibleSections.length) setActiveSection(visibleSections[0].section.id);
            }, {
                root: null,
                rootMargin: "-110px 0px -45% 0px",
                threshold: [0, 0.1, 0.25, 0.5]
            });

            sections.forEach(section => sectionObserver.observe(section));
        }

        railLinks.forEach(link => {
            link.addEventListener("click", () => {
                const targetId = link.getAttribute("href").slice(1);
                setActiveSection(targetId);
            });
        });

        if (window.location.hash && sections.some(section => `#${section.id}` === window.location.hash)) {
            setActiveSection(window.location.hash.slice(1));
        }
    }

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

