/* Article-only scenario calculator. No network, URL state, storage or analytics events. */
(() => {
    "use strict";
    const root = document.querySelector("[data-electricity-cost]");
    if (!root) return;
    const inputs = [...root.querySelectorAll("[data-cost-input]")];
    const outputs = [...root.querySelectorAll("[data-cost-result]")];
    const error = root.querySelector("#cost-error");
    const copy = root.querySelector("[data-cost-copy]");
    const copyStatus = root.querySelector("[data-copy-status]");
    const fallback = root.querySelector("[data-copy-fallback]");
    const copyText = root.querySelector("#cost-copy-text");
    const bars = [...root.querySelectorAll("[data-cost-bar]")];
    let estimate = "";
    let revision = 0;
    const number = new Intl.NumberFormat("en-NG", {maximumFractionDigits: 2});
    const money = new Intl.NumberFormat("en-NG", {
        style: "currency", currency: "NGN", minimumFractionDigits: 0, maximumFractionDigits: 2
    });

    function update() {
        revision += 1;
        estimate = "";
        copyStatus.textContent = "";
        fallback.hidden = true;
        copyText.value = "";
        let valid = true;
        const values = {};
        inputs.forEach((input) => {
            const value = input.valueAsNumber;
            const accepted = input.validity.valid && Number.isFinite(value);
            input.setAttribute("aria-invalid", String(!accepted));
            valid = valid && accepted;
            values[input.dataset.costInput] = value;
        });
        copy.disabled = !valid;
        if (!valid) {
            error.textContent = "Check highlighted inputs. Enter a number within the allowed range and step.";
            outputs.forEach((output) => { output.textContent = "\u2014"; });
            bars.forEach((bar) => { bar.style.width = "0%"; });
            return;
        }
        error.textContent = "";
        // Tenths of kW and quarter-hours keep the accepted input steps exact.
        // The bounded integer products remain below Number.MAX_SAFE_INTEGER.
        const energyNumerator = Math.round(values.load * 10) * Math.round(values.hours * 4) * values.days;
        const energy = energyNumerator / 40;
        const dieselKobo = Math.round(energyNumerator * Math.round(values.diesel * 100) / 40);
        const gridKobo = Math.round(energyNumerator * Math.round(values.grid * 100) / 40);
        const differenceKobo = dieselKobo - gridKobo;
        const result = {
            energy: number.format(energy),
            diesel: money.format(dieselKobo / 100),
            grid: money.format(gridKobo / 100),
            monthly: money.format(differenceKobo / 100),
            annual: money.format(differenceKobo * 12 / 100)
        };
        outputs.forEach((output) => { output.textContent = result[output.dataset.costResult]; });
        const costs = {diesel: dieselKobo, grid: gridKobo};
        const maximum = Math.max(dieselKobo, gridKobo);
        bars.forEach((bar) => { bar.style.width = (maximum ? 100 * costs[bar.dataset.costBar] / maximum : 0) + "%"; });
        estimate = [
            "Nigeria Power Data electricity cost estimate",
            `Average generator load: ${number.format(values.load)} kW`,
            `Generator operating hours: ${number.format(values.hours)} hours/day`,
            `Operating days: ${number.format(values.days)} days/month`,
            `Diesel electricity rate: ${money.format(values.diesel)}/kWh`,
            `Grid electricity rate: ${money.format(values.grid)}/kWh`,
            `Monthly backup energy: ${result.energy} kWh`,
            `Diesel electricity cost: ${result.diesel}`,
            `Equivalent grid cost: ${result.grid}`,
            `Additional monthly cost: ${result.monthly}`,
            `Annualised additional cost: ${result.annual}`,
            "Annualised results assume 12 months of unchanged operating conditions and rates.",
            "Illustrative scenario, not a facility assessment or guaranteed saving. Indirect losses are excluded.",
            "Default rates are calculated midpoints of model-based Ministry benchmarks, not universal tariffs.",
            "Source: https://www.finance.gov.ng/Nigeria%20Economic%20Update_HMFCME_7%20Dec%202026.pdf#page=43"
        ].join("\n");
    }

    inputs.forEach((input) => input.addEventListener("input", update));
    root.querySelector("[data-cost-reset]").addEventListener("click", () => {
        inputs.forEach((input) => { input.value = input.defaultValue; });
        update();
    });
    copy.addEventListener("click", async () => {
        if (!estimate) return;
        const text = estimate;
        const currentRevision = revision;
        copy.disabled = true;
        try {
            await navigator.clipboard.writeText(text);
            if (currentRevision === revision) copyStatus.textContent = "Estimate copied.";
        } catch {
            if (currentRevision !== revision) return;
            copyStatus.textContent = "Clipboard unavailable. Select and copy the estimate below.";
            copyText.value = text;
            fallback.hidden = false;
            copyText.focus();
            copyText.select();
        } finally {
            if (currentRevision === revision) copy.disabled = false;
        }
    });
    root.querySelector("fieldset").disabled = false;
    update();
})();
