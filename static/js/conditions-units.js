// purpose of this script is to handle to metric/imperial toggles on the conditions page, convert the swell and tide height when the unit is changed and update unit labels

(function () {
  "use strict";

  const CONVERSIONRATIO = 3.28084; // m to ft and vice versa

  const metricRadio = document.getElementById("unit-metric");
  const imperialRadio = document.getElementById("unit-imperial");
  const swellHeightInput = document.getElementById("swellHeight");
  const tideHeightInput = document.getElementById("tideHeight");
  const swellUnitLabel = document.getElementById("swell-unit-label");
  const tideUnitLabel = document.getElementById("tide-unit-label");

  // converts the input field between metric/imperial
  function convertField(inputEl, newUnit) {
    const currentValue = parseFloat(inputEl.value);
    if (isNaN(currentValue)) return; // nothing is typed in so skips conversion

    const convertedValue = newUnit === "imperial"
      ? currentValue * CONVERSIONRATIO
      : currentValue / CONVERSIONRATIO;

    inputEl.value = convertedValue.toFixed(2);
  }

  // calls the convertField when user swaps between the two units
  function handleUnitChange(event) {
    const newUnit = event.target.value;
    const unitText = newUnit === "metric" ? "m" : "ft";

    convertField(swellHeightInput, newUnit);
    convertField(tideHeightInput, newUnit);

    swellUnitLabel.textContent = unitText;
    tideUnitLabel.textContent = unitText;
  }

  metricRadio.addEventListener("change", handleUnitChange);
  imperialRadio.addEventListener("change", handleUnitChange);
})();