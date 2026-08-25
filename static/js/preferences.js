// handles the metric/imperial toggole for the preferences page and converts the height field and updates the unit label

(function () {
    "use strict";

    const CONVERSIONRATIO = 3.28084; // m to ft and vice versa

    const metricRadio = document.getElementById("unit-metric");
    const imperialRadio = document.getElementById("unit-imperial");
    const minHeightInput = document.getElementById("minHeight");
    const maxHeightInput = document.getElementById("maxHeight");
    const unitLabel = document.getElementById("unit-label");

    function convertField(inputEl, newUnit) {
        const currentValue = parseFloat(inputEl.value);
        if (isNaN(currentValue)) return; // nothing typed, skip conversion

        const convertedValue = newUnit === "imperial"
            ? currentValue * CONVERSIONRATIO
            : currentValue / CONVERSIONRATIO;

        inputEl.value = convertedValue.toFixed(2);
    }

    function handleUnitChange(event) {
        const newUnit = event.target.value;

        convertField(minHeightInput, newUnit);
        convertField(maxHeightInput, newUnit);

        unitLabel.textContent = newUnit === "metric" ? "m" : "ft";
    }

    metricRadio.addEventListener("change", handleUnitChange);
    imperialRadio.addEventListener("change", handleUnitChange);
})();