/**
 * UrlManager module tracks and revokes Blob Object URLs to prevent memory leaks.
 */
export const UrlManager = (() => {
    const urls = new Set();

    /**
     * Registers a URL to be tracked.
     * @param {string} url
     */
    function register(url) {
        if (url) urls.add(url);
    }

    /**
     * Revokes a specific URL and removes it from tracking.
     * @param {string} url
     */
    function revoke(url) {
        if (url && urls.has(url)) {
            URL.revokeObjectURL(url);
            urls.delete(url);
        }
    }

    /**
     * Revokes all tracked URLs. Useful for clearing previous results.
     */
    function revokeAll() {
        urls.forEach(url => URL.revokeObjectURL(url));
        urls.clear();
    }

    return {register, revoke, revokeAll};
})();
