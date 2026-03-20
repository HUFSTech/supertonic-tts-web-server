/**
 * Supertonic TTS Web Client - Main Entry Point
 *
 * This file coordinates the UI and integrates modular components.
 *
 * Author: Junie (Autonomous AI Programmer)
 * Last Updated: 2026-03-20
 */

import { Auth } from './modules/auth.js';
import { UrlManager } from './modules/url_manager.js';
import { TTSApi } from './modules/api.js';

const baseUrl = window.location.origin;

// ---------- UI Elements ----------
const usernameInput = document.getElementById("username");
const passwordInput = document.getElementById("password");
const authStatus = document.getElementById("auth_status");
const synthesizeBtn = document.getElementById("synthesize_btn");
const synthesizeResult = document.getElementById("synthesize_result");
const fileListBody = document.getElementById("file_list_body");
const refreshFilesBtn = document.getElementById("refresh_files_btn");
const cleanAllBtn = document.getElementById("clean_all_btn");
const saveAuthBtn = document.getElementById("save_auth_btn");
const clearAuthBtn = document.getElementById("clear_auth_btn");

/**
 * Prepares the payload for the synthesis request by gathering values from the UI.
 * @returns {Object} The payload object.
 */
function synthesize_prepare() {
    const payload = {};
    payload.text = document.getElementById("input_text").value.trim();
    payload.voice = (() => {
        let a = document.getElementById("voice_select").value;
        return (a === "" ? "F1" : a).trim();
    })();
    payload.lang = (() => {
        let a = document.getElementById("language_select").value;
        return (a === "" ? "en" : a).trim();
    })();

    const totalStepsVal = document.getElementById("total_steps").value;
    if (totalStepsVal !== "") {
        const val = parseInt(totalStepsVal);
        if (val >= 5 && val <= 15) payload.total_steps = val;
    }

    const speedVal = document.getElementById("speed").value;
    if (speedVal !== "") {
        const val = parseFloat(speedVal);
        if (val >= 0.7 && val <= 2.0) payload.speed = val;
    }

    const maxChunkLength = document.getElementById("max_chunk_length").value;
    if (maxChunkLength !== "") payload.max_chunk_length = parseInt(maxChunkLength);

    const silenceDuration = document.getElementById("silence_duration").value;
    if (silenceDuration !== "") payload.silence_duration = parseFloat(silenceDuration);

    return payload;
}

/**
 * Updates the authentication UI based on the saved credentials.
 */
function updateAuthUI() {
    const cred = Auth.get();
    if (cred) {
        usernameInput.value = cred.username;
        passwordInput.value = cred.password;
        authStatus.innerText = `Credentials set for user: ${cred.username}`;
        authStatus.classList.replace("text-info", "text-success");
    } else {
        authStatus.innerText = "Credentials not set.";
        authStatus.classList.replace("text-success", "text-info");
    }
}

/**
 * Handles playing a file by downloading it and using the Audio API.
 * @param {string} fileName
 */
async function handlePlayFile(fileName) {
    try {
        const result = await TTSApi.downloadFile(baseUrl, fileName);
        if (result.objectUrl) {
            const audio = new Audio(result.objectUrl);
            audio.onended = () => {
                UrlManager.revoke(result.objectUrl);
            };
            audio.play();
        } else {
            alert("Could not play file.");
        }
    } catch (e) {
        alert("Error playing file: " + e.message);
    }
}

/**
 * Handles downloading a file by creating a temporary link and clicking it.
 * @param {string} fileName
 */
async function handleDownloadFile(fileName) {
    try {
        const result = await TTSApi.downloadFile(baseUrl, fileName);
        if (result.objectUrl) {
            const a = document.createElement("a");
            a.href = result.objectUrl;
            a.download = result.filename || fileName;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            setTimeout(() => UrlManager.revoke(result.objectUrl), 3000);
        }
    } catch (e) {
        alert("Error downloading file: " + e.message);
    }
}

/**
 * Handles deleting a file with user confirmation.
 * @param {string} fileName
 */
async function handleDeleteFile(fileName) {
    if (!confirm(`Delete ${fileName}?`)) return;
    try {
        await TTSApi.deleteFile(baseUrl, fileName);
        refreshFileList();
    } catch (e) {
        alert("Error deleting file: " + e.message);
    }
}

/**
 * Refreshes the file management list by fetching files from the server.
 */
async function refreshFileList() {
    try {
        fileListBody.innerHTML = `<tr><td colspan="2" class="text-center">Loading...</td></tr>`;
        const files = await TTSApi.listFiles(baseUrl);

        if (files.length === 0) {
            fileListBody.innerHTML = `<tr><td colspan="2" class="text-center text-muted">No files found.</td></tr>`;
            return;
        }

        fileListBody.innerHTML = "";
        files.forEach(fileName => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>${fileName}</td>
                <td>
                    <button class="btn btn-primary btn-sm play-btn" data-filename="${fileName}">Play</button>
                    <button class="btn btn-success btn-sm download-btn" data-filename="${fileName}">Download</button>
                    <button class="btn btn-danger btn-sm delete-btn" data-filename="${fileName}">Delete</button>
                </td>
            `;
            fileListBody.appendChild(tr);
        });

        // Add event listeners to dynamic buttons
        fileListBody.querySelectorAll(".play-btn").forEach(btn => {
            btn.addEventListener("click", () => handlePlayFile(btn.dataset.filename));
        });
        fileListBody.querySelectorAll(".download-btn").forEach(btn => {
            btn.addEventListener("click", () => handleDownloadFile(btn.dataset.filename));
        });
        fileListBody.querySelectorAll(".delete-btn").forEach(btn => {
            btn.addEventListener("click", () => handleDeleteFile(btn.dataset.filename));
        });

    } catch (e) {
        console.error(e);
        fileListBody.innerHTML = `<tr><td colspan="2" class="text-center text-danger">Error: ${e.message}</td></tr>`;
    }
}

// ---------- Event Listeners ----------

saveAuthBtn.addEventListener("click", () => {
    const u = usernameInput.value.trim();
    const p = passwordInput.value.trim();
    if (!u || !p) {
        alert("Username and Password are required.");
        return;
    }
    Auth.set(u, p);
    updateAuthUI();
    alert("Credentials saved.");
});

clearAuthBtn.addEventListener("click", () => {
    if (!confirm("Clear saved credentials?")) return;
    Auth.clear();
    usernameInput.value = "";
    passwordInput.value = "";
    updateAuthUI();
    alert("Credentials cleared.");
});

synthesizeBtn.addEventListener("click", async () => {
    UrlManager.revokeAll();

    const payload = synthesize_prepare();
    if (!payload.text) {
        alert("Please enter text.");
        return;
    }

    synthesizeBtn.disabled = true;
    synthesizeResult.innerHTML = `<div class="alert alert-info mt-2">Synthesizing...</div>`;

    try {
        const result = await TTSApi.synthesize(baseUrl, payload);
        if (result.kind === "audio") {
            synthesizeResult.innerHTML = `
                <div class="card mt-3">
                    <div class="card-body">
                        <h5 class="card-title">Synthesized Successfully</h5>
                        <p class="card-text">File: ${result.filename}</p>
                        <audio controls src="${result.objectUrl}" class="w-100 mb-2"></audio>
                        <a href="${result.objectUrl}" download="${result.filename}" class="btn btn-success btn-sm">Download WAV</a>
                    </div>
                </div>
            `;
        } else {
            synthesizeResult.innerHTML = `
                <div class="alert alert-success mt-2">
                    Synthesis complete. Result: <pre>${JSON.stringify(result.json, null, 2)}</pre>
                </div>
            `;
        }
    } catch (e) {
        console.error(e);
        synthesizeResult.innerHTML = `<div class="alert alert-danger mt-2">Error: ${e.message}</div>`;
    } finally {
        synthesizeBtn.disabled = false;
    }
});

refreshFilesBtn.addEventListener("click", refreshFileList);

cleanAllBtn.addEventListener("click", async () => {
    if (!confirm("Delete all temporary files?")) return;
    try {
        await TTSApi.cleanAll(baseUrl);
        refreshFileList();
    } catch (e) {
        alert("Error cleaning files: " + e.message);
    }
});

// ---------- Initialization ----------
updateAuthUI();