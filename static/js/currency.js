/* Live display-only currency conversion. Checkout totals always use the product's stored currency. */
const CURRENCY_LOCALES = { USD: "en-US", EUR: "de-DE", GBP: "en-GB", INR: "en-IN" };
let liveRates = null;

function formatPrice(amount, sourceCurrency, targetCurrency) {
    if (!liveRates || !liveRates[sourceCurrency] || !liveRates[targetCurrency]) {
        return new Intl.NumberFormat(CURRENCY_LOCALES[sourceCurrency] || "en-US", {
            style: "currency", currency: sourceCurrency
        }).format(amount);
    }
    const converted = (amount / liveRates[sourceCurrency]) * liveRates[targetCurrency];
    return new Intl.NumberFormat(CURRENCY_LOCALES[targetCurrency] || "en-US", {
        style: "currency", currency: targetCurrency,
        minimumFractionDigits: 2, maximumFractionDigits: 2
    }).format(converted);
}

function applyCurrency(currency) {
    window.velloraCurrencyState = { rates: liveRates, selected: currency };
    document.querySelectorAll(".money").forEach(el => {
        const amount = Number(el.dataset.basePrice);
        const source = el.dataset.baseCurrency || "USD";
        if (Number.isFinite(amount)) {
            el.textContent = formatPrice(amount, source, currency);
            el.title = liveRates ? "Indicative converted display price. Checkout uses the original listed currency." :
                "Live exchange rates are unavailable; showing the original listed currency.";
        }
    });
}

document.addEventListener("DOMContentLoaded", async () => {
    const selector = document.getElementById("currencySelector");
    const supported = ["USD", "EUR", "GBP", "INR"];
    let selected = localStorage.getItem("vellora_currency") || "INR";
    if (!supported.includes(selected)) selected = "INR";
    if (selector) {
        selector.value = selected;
        selector.addEventListener("change", event => {
            selected = event.target.value;
            localStorage.setItem("vellora_currency", selected);
            applyCurrency(selected);
            window.dispatchEvent(new Event("vellora:currency-updated"));
        });
    }
    try {
        const response = await fetch("/api/exchange-rates", { headers: { Accept: "application/json" } });
        if (!response.ok) throw new Error("Rates unavailable");
        const payload = await response.json();
        liveRates = payload.rates || null;
        if (!liveRates) throw new Error("Invalid rates payload");
    } catch (error) {
        console.warn("Vellora currency conversion is unavailable; original prices remain visible.", error);
    }
    applyCurrency(selected);
    window.dispatchEvent(new Event("vellora:currency-updated"));
});
