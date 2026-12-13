// Exchange rates relative to USD. Refresh these rates before production use.
const EXCHANGE_RATES = {
    USD: { rate: 1.0, locale: "en-US" },
    EUR: { rate: 0.86, locale: "de-DE" },
    GBP: { rate: 0.74, locale: "en-GB" },
    INR: { rate: 94.50, locale: "en-IN" }
};

function formatPrice(amount, sourceCurrency, targetCurrency) {
    const source = EXCHANGE_RATES[sourceCurrency] || EXCHANGE_RATES.USD;
    const target = EXCHANGE_RATES[targetCurrency] || EXCHANGE_RATES.USD;
    const amountInUSD = amount / source.rate;
    const converted = amountInUSD * target.rate;

    return new Intl.NumberFormat(target.locale, {
        style: "currency",
        currency: targetCurrency,
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(converted);
}

function applyCurrency(currency) {
    document.querySelectorAll(".money").forEach(el => {
        const amount = parseFloat(el.getAttribute("data-base-price"));
        const sourceCurrency = el.getAttribute("data-base-currency") || "USD";
        if (!isNaN(amount)) {
            el.textContent = formatPrice(amount, sourceCurrency, currency);
        }
    });
}

document.addEventListener("DOMContentLoaded", () => {
    const selector = document.getElementById("currencySelector");
    const savedCurrency = localStorage.getItem("vellora_currency") || "USD";

    if (selector) {
        selector.value = savedCurrency;
        selector.addEventListener("change", event => {
            const selectedCurrency = event.target.value;
            localStorage.setItem("vellora_currency", selectedCurrency);
            applyCurrency(selectedCurrency);
        });
    }
    applyCurrency(savedCurrency);
});
