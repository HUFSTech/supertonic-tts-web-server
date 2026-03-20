import { Auth } from './auth.js';
import { UrlManager } from './url_manager.js';
import { guessFilenameFromDisposition, mimeToExt } from './utils.js';

/**
 * General-purpose fetch wrapper for API calls with authentication.
 * @param {string} baseUrl The base URL of the API.
 * @param {string} path The endpoint path.
 * @param {Object} options Fetch options (method, headers, query, body, accept, timeoutMs).
 * @returns {Promise<Object>} A promise resolving to an object containing response details.
 */
export async function apiFetch(baseUrl, path, {
    method = "GET",
    headers = {},
    query,
    body,
    accept,        // e.g. "audio/wav" or "application/json"
    timeoutMs = 120000,
} = {}) {
    const url = new URL(path, baseUrl);

    if (query && typeof query === "object") {
        for (const [k, v] of Object.entries(query)) {
            if (v === undefined || v === null) continue;
            url.searchParams.set(k, String(v));
        }
    }

    const auth = Auth.headerValue();
    if (!auth) {
        throw new Error("Basic Auth가 설정되어 있지 않습니다. username/password를 먼저 저장하세요.");
    }

    const h = new Headers(headers);
    h.set("Authorization", auth);
    if (accept) h.set("Accept", accept);

    let finalBody = body;
    if (body && typeof body === "object" && !(body instanceof Blob) && !(body instanceof FormData)) {
        // JSON body
        h.set("Content-Type", "application/json");
        finalBody = JSON.stringify(body);
    }

    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), timeoutMs);

    let res;
    try {
        res = await fetch(url, {method, headers: h, body: finalBody, signal: ctrl.signal});
    } finally {
        clearTimeout(t);
    }

    // 401이면 인증 문제
    if (res.status === 401) {
        throw new Error("401 Authentication failed (username/password 확인 필요)");
    }

    // 204 no content 처리
    if (res.status === 204) {
        return {ok: true, status: res.status, data: null, headers: res.headers};
    }

    // 에러 처리(가능하면 json 메시지까지)
    if (!res.ok) {
        let extra = "";
        try {
            const ct = res.headers.get("content-type") || "";
            if (ct.includes("application/json")) {
                const j = await res.json();
                extra = `\n${JSON.stringify(j, null, 2)}`;
            } else {
                const tx = await res.text();
                if (tx) extra = `\n${tx}`;
            }
        } catch {
        }
        throw new Error(`HTTP ${res.status} ${res.statusText}${extra}`);
    }

    // 성공 응답: content-type 기준으로 자동 파싱
    const ct = (res.headers.get("content-type") || "").toLowerCase();
    if (ct.includes("application/json")) {
        const j = await res.json();
        return {ok: true, status: res.status, data: j, headers: res.headers};
    } else {
        const blob = await res.blob();
        return {ok: true, status: res.status, data: blob, headers: res.headers};
    }
}

/**
 * TTSApi module provides methods to interact with the TTS server endpoints.
 */
export const TTSApi = (() => {
    /**
     * Requests speech synthesis from the server.
     * @param {string} baseUrl
     * @param {Object} payload The synthesis parameters (text, voice, language, etc.).
     * @returns {Promise<Object>} An object containing either audio data or JSON metadata.
     */
    async function synthesize(baseUrl, payload) {
        const res = await apiFetch(baseUrl, "/synthesize", {
            method: "POST",
            body: payload,
            accept: "audio/wav,application/json;q=0.9,*/*;q=0.8",
            timeoutMs: 300000,
        });

        if (res.data instanceof Blob) {
            const disposition = res.headers.get("content-disposition");
            const mime = res.data.type || res.headers.get("content-type");
            const filename =
                guessFilenameFromDisposition(disposition) ||
                `synthesized.${mimeToExt(mime)}`;

            const objectUrl = URL.createObjectURL(res.data);
            UrlManager.register(objectUrl);
            return {kind: "audio", blob: res.data, objectUrl, filename, headers: res.headers};
        }

        return {kind: "json", json: res.data, headers: res.headers};
    }

    /**
     * Fetches the list of temporary TTS files from the server.
     * @param {string} baseUrl
     * @returns {Promise<string[]>} A list of filenames.
     */
    async function listFiles(baseUrl) {
        const res = await apiFetch(baseUrl, "/files", {method: "GET", accept: "application/json"});
        const data = res.data;
        if (Array.isArray(data)) return data.map(String);
        if (data && typeof data === "object") {
            if (Array.isArray(data.files)) return data.files.map(String);
            if (Array.isArray(data.items)) return data.items.map(String);
            const keys = Object.keys(data);
            if (keys.length) return keys;
        }
        return [];
    }

    /**
     * Downloads a specific file from the server.
     * @param {string} baseUrl
     * @param {string} fileName
     * @returns {Promise<Object>} An object containing the file data (Blob) and an object URL.
     */
    async function downloadFile(baseUrl, fileName) {
        const res = await apiFetch(baseUrl, `/file/${encodeURIComponent(fileName)}`, {
            method: "GET",
            accept: "*/*",
            timeoutMs: 300000,
        });

        if (res.data instanceof Blob) {
            const disposition = res.headers.get("content-disposition");
            const mime = res.data.type || res.headers.get("content-type");
            const filename =
                guessFilenameFromDisposition(disposition) ||
                fileName ||
                `file.${mimeToExt(mime)}`;

            const objectUrl = URL.createObjectURL(res.data);
            UrlManager.register(objectUrl);
            return {blob: res.data, objectUrl, filename, headers: res.headers};
        }

        return {json: res.data, headers: res.headers};
    }

    /**
     * Deletes a specific file from the server.
     * @param {string} baseUrl
     * @param {string} fileName
     * @returns {Promise<boolean>}
     */
    async function deleteFile(baseUrl, fileName) {
        await apiFetch(baseUrl, `/file/${encodeURIComponent(fileName)}`, {method: "DELETE"});
        return true;
    }

    /**
     * Deletes all temporary files from the server.
     * @param {string} baseUrl
     * @returns {Promise<boolean>}
     */
    async function cleanAll(baseUrl) {
        await apiFetch(baseUrl, "/files", {method: "DELETE"});
        return true;
    }

    return {synthesize, listFiles, downloadFile, deleteFile, cleanAll};
})();
