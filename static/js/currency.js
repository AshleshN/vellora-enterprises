// Exchange rates relative to base currency (1 USD)
const EXCHANGE_RATES = {
    USD: { symbol: "$", rate: 1.0, locale: "en-US" },
    EUR: { symbol: "€", rate: 0.86, locale: "de-DE" },
    GBP: { symbol: "£", rate: 0.74, locale: "en-GB" },
    INR: { symbol: "₹", rate: 94.50, locale: "en-IN" }
};

function formatPrice(amountInUSD, targetCurrency) {
    const config = EXCHANGE_RATES[targetCurrency] || EXCHANGE_RATES.USD;
    const converted = amountInUSD * config.rate;

    return new Intl.NumberFormat(config.locale, {
        style: "currency",
        currency: targetCurrency,
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(converted);
}

function applyCurrency(currency) {
    const priceElements = document.querySelectorAll(".money");
    priceElements.forEach(el => {
        const basePrice = parseFloat(el.getAttribute("data-base-price"));
        if (!isNaN(basePrice)) {
            el.textContent = formatPrice(basePrice, currency);
        }
    });
}

document.addEventListener("DOMContentLoaded", () => {
    const selector = document.getElementById("currencySelector");
    const savedCurrency = localStorage.getItem("vellora_currency") || "USD";

    if (selector) {
        selector.value = savedCurrency;

        selector.addEventListener("change", (e) => {
            const selectedCurrency = e.target.value;
            localStorage.setItem("vellora_currency", selectedCurrency);
            applyCurrency(selectedCurrency);
        });
    }

    applyCurrency(savedCurrency);
});
