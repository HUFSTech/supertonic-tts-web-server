/**
 * Extracts a filename from the Content-Disposition header.
 * @param {string} disposition The Content-Disposition header string.
 * @returns {string|null} The extracted filename or null.
 */
export function guessFilenameFromDisposition(disposition) {
    // Content-Disposition: attachment; filename="xxx.wav"
    if (!disposition) return null;
    const m = disposition.match(/filename\*=UTF-8''([^;]+)|filename="([^"]+)"|filename=([^;]+)/i);
    const v = m?.[1] || m?.[2] || m?.[3];
    if (!v) return null;
    try {
        return decodeURIComponent(v.trim());
    } catch {
        return v.trim();
    }
}

/**
 * Maps a MIME type to a file extension.
 * @param {string} mime The MIME type.
 * @returns {string} The corresponding file extension.
 */
export function mimeToExt(mime) {
    if (!mime) return "bin";
    if (mime.includes("audio/wav") || mime.includes("audio/x-wav")) return "wav";
    if (mime.includes("audio/mpeg")) return "mp3";
    if (mime.includes("audio/ogg")) return "ogg";
    if (mime.includes("application/json")) return "json";
    return "bin";
}
