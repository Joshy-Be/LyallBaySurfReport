// draws and animates the wave for the conditions page
(function () {
    "use strict";

    const dataEl = document.getElementById("wave-data");
    if (!dataEl) {
        // no results loaded so nothing to draw
        return;
    }

    const waveData = JSON.parse(dataEl.textContent);
    const PERSON_HEIGHT_PX = 46; // about the height of the icon height

    // creates the path for one frame of the wave
    function buildWavePath(amp, baseline, phase) {
        const width = 600;
        const step = 20;
        let d = `M 0 ${baseline}`;

        for (let x=0; x <= width; x+= step) {
            const y = baseline - amp * Math.sin((x/width) * Math.PI * 3 + phase);
            d += ` L ${x} ${y.toFixed(1)}`;
        }
        return d;
    }

    function renderScene(heightRatio, waveSpeedMps) {
        const baseline = 195;

        // person is fixed size, wave is scaled based on size of person
        const personIcon = document.getElementById("person-icon");
        if (personIcon) {
            personIcon.style.fontSize = "2.5rem";
        }

        // Instead of a hard clamp (which crushes small AND huge waves into
        // the same narrow visual range), use a square-root curve. This keeps
        // amplitude growing smoothly across the whole range, while still
        // compressing extreme values enough to fit the scene.

        //uses square rot curve to make amp grow smoothly while still making large, probably unrealistic, values fit on screen
        const safeRatio = Math.max(0, heightRatio);
        const amp = Math.sqrt(safeRatio) * (PERSON_HEIGHT_PX / 2);

        const wavePath = document.getElementById("wave-path");

        let phase = 0;

        const phaseSpeedPerSec = waveSpeedMps * 0.15;
        let lastTimestamp = null;

        function tick(timestamp) {
            if (lastTimestamp == null) lastTimestamp = timestamp;
            const deltaSeconds = (timestamp - lastTimestamp) / 1000;
            lastTimestamp = timestamp;

            phase += phaseSpeedPerSec * deltaSeconds;
            wavePath.setAttribute("d", buildWavePath(amp, baseline, phase));

            window.requestAnimationFrame(tick);
        }

        const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (prefersReducedMotion) {
            wavePath.setAttribute("d", buildWavePath(amp, baseline, 0));
        } else {
            window.requestAnimationFrame(tick);
        }
    }

    // renders the wave
    renderScene(waveData.heightRatio, waveData.waveSpeed);
})();