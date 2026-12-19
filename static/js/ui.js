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
    const sortSelect = document.getElementById("productSort");
    const minPriceInput = document.getElementById("minPrice");
    const maxPriceInput = document.getElementById("maxPrice");
    const resetShopFilters = document.getElementById("resetShopFilters");
    const resultCount = document.getElementById("productResultCount");
    const productsGrid = document.getElementById("productsGrid");

    let currentCategory = "all";
    let searchQuery = "";
    let currentSort = "featured";
    let minPrice = "";
    let maxPrice = "";

    const priceFilterNote = document.getElementById("priceFilterNote");
    function updatePriceControlAvailability() {
        const state = window.velloraCurrencyState;
        const ratesReady = Boolean(state && state.rates && state.rates[state.selected]);
        if (minPriceInput) minPriceInput.disabled = !ratesReady;
        if (maxPriceInput) maxPriceInput.disabled = !ratesReady;
        if (sortSelect) {
            const low = sortSelect.querySelector('option[value="price-low"]');
            const high = sortSelect.querySelector('option[value="price-high"]');
            if (low) low.disabled = !ratesReady;
            if (high) high.disabled = !ratesReady;
            if (!ratesReady && (sortSelect.value === "price-low" || sortSelect.value === "price-high")) {
                sortSelect.value = "featured";
                currentSort = "featured";
            }
        }
        if (priceFilterNote) priceFilterNote.hidden = ratesReady;
    }

    function displayPrice(card) {
        const amount = Number(card.dataset.price);
        if (!Number.isFinite(amount) || card.dataset.price === "") return null;
        const state = window.velloraCurrencyState;
        const source = card.dataset.currency || "INR";
        if (!state || !state.rates || !state.rates[source] || !state.rates[state.selected]) return null;
        return (amount / state.rates[source]) * state.rates[state.selected];
    }

    function sortVisibleProducts() {
        if (!productsGrid) return;
        const cards = Array.from(productCards);
        const priceSort = currentSort === "price-low" || currentSort === "price-high";
        cards.sort((a, b) => {
            if (currentSort === "popular") return Number(b.dataset.popularity || 0) - Number(a.dataset.popularity || 0);
            if (priceSort) {
                const aPrice = displayPrice(a);
                const bPrice = displayPrice(b);
                // Affiliate products have no public price; keep them after priced direct products.
                if (aPrice === null && bPrice !== null) return 1;
                if (bPrice === null && aPrice !== null) return -1;
                if (aPrice === null && bPrice === null) return 0;
                return currentSort === "price-low" ? aPrice - bPrice : bPrice - aPrice;
            }
            return 0;
        });
        cards.forEach(card => productsGrid.appendChild(card));
    }

    function filterProducts() {
        let visibleCount = 0;

        productCards.forEach(card => {
            const name = card.getAttribute("data-name") || "";
            const desc = card.getAttribute("data-description") || "";
            const category = card.getAttribute("data-category") || "";

            const matchesCategory = (currentCategory === "all") || (category === currentCategory);
            const matchesSearch = !searchQuery || name.includes(searchQuery) || desc.includes(searchQuery);
            const price = displayPrice(card);
            const matchesMin = !minPrice || (price !== null && price >= Number(minPrice));
            const matchesMax = !maxPrice || (price !== null && price <= Number(maxPrice));

            if (matchesCategory && matchesSearch && matchesMin && matchesMax) {
                card.style.display = "flex";
                visibleCount++;
            } else {
                card.style.display = "none";
            }
        });

        if (noProductsFound) {
            noProductsFound.style.display = visibleCount === 0 ? "block" : "none";
        }
        if (resultCount) resultCount.textContent = visibleCount + (visibleCount === 1 ? " product" : " products");
        sortVisibleProducts();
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

    if (sortSelect) {
        sortSelect.addEventListener("change", () => {
            currentSort = sortSelect.value;
            filterProducts();
        });
    }
    if (minPriceInput) minPriceInput.addEventListener("input", () => {
        minPrice = minPriceInput.value.trim();
        filterProducts();
    });
    if (maxPriceInput) maxPriceInput.addEventListener("input", () => {
        maxPrice = maxPriceInput.value.trim();
        filterProducts();
    });
    if (resetShopFilters) {
        resetShopFilters.addEventListener("click", () => {
            currentCategory = "all";
            searchQuery = "";
            currentSort = "featured";
            minPrice = "";
            maxPrice = "";
            if (searchInput) searchInput.value = "";
            if (clearSearchBtn) clearSearchBtn.style.display = "none";
            if (sortSelect) sortSelect.value = "featured";
            if (minPriceInput) minPriceInput.value = "";
            if (maxPriceInput) maxPriceInput.value = "";
            categoryPills.forEach(pill => {
                const active = pill.dataset.category === "all";
                pill.classList.toggle("active", active);
                pill.setAttribute("aria-pressed", String(active));
            });
            filterProducts();
        });
    }
    window.addEventListener("vellora:currency-updated", () => { updatePriceControlAvailability(); filterProducts(); });

    updatePriceControlAvailability();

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

