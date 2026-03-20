/**
 * Auth module manages HTTP Basic Authentication credentials.
 * It stores username and password in the browser's localStorage.
 */
export const Auth = (() => {
    const KEY = "tts_basic_auth_v1";

    /**
     * Saves credentials to localStorage.
     * @param {string} username
     * @param {string} password
     * @returns {Object} The saved credentials.
     */
    function set(username, password) {
        const data = {username, password};
        localStorage.setItem(KEY, JSON.stringify(data));
        return data;
    }

    /**
     * Retrieves credentials from localStorage.
     * @returns {Object|null} The saved credentials or null if not found.
     */
    function get() {
        const raw = localStorage.getItem(KEY);
        if (!raw) return null;
        try {
            return JSON.parse(raw);
        } catch {
            return null;
        }
    }

    /**
     * Removes credentials from localStorage.
     */
    function clear() {
        localStorage.removeItem(KEY);
    }

    /**
     * Generates the Basic Authentication header value.
     * @returns {string|null} The Authorization header value (e.g., "Basic ...") or null.
     */
    function headerValue() {
        const cred = get();
        if (!cred?.username || !cred?.password) return null;
        const token = btoa(`${cred.username}:${cred.password}`);
        return `Basic ${token}`;
    }

    return {set, get, clear, headerValue};
})();
