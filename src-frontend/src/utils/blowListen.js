/**
 * Listen for a blow. Samples stay in this browser tab.
 * Nothing is recorded, stored, or uploaded.
 */
export async function listenForBlow({onLevel, signal} = {}) {
    const devices = typeof navigator !== "undefined" ? navigator.mediaDevices : null;
    if (!devices?.getUserMedia) {
        throw new Error("no-mic");
    }
    const stream = await devices.getUserMedia({
        audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false},
    });
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) {
        stream.getTracks().forEach((track) => track.stop());
        throw new Error("no-audio");
    }
    const ctx = new AudioCtx();
    if (ctx.state === "suspended") {
        try { await ctx.resume(); } catch { /* the hold button covers a locked context */ }
    }
    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    source.connect(analyser);
    const buf = new Uint8Array(analyser.fftSize);
    let raf = 0;
    const tick = () => {
        analyser.getByteTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i += 1) {
            const sample = (buf[i] - 128) / 128;
            sum += sample * sample;
        }
        if (onLevel) onLevel(Math.sqrt(sum / buf.length));
        raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    let stopped = false;
    const stop = () => {
        if (stopped) return;
        stopped = true;
        cancelAnimationFrame(raf);
        stream.getTracks().forEach((track) => track.stop());
        source.disconnect();
        ctx.close().catch(() => {});
    };
    if (signal) signal.addEventListener("abort", stop, {once: true});
    return stop;
}
