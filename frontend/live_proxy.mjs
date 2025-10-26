#!/usr/bin/env node
// Simple WebSocket proxy to Google Gemini Live (native audio)
// Usage:
// 1) npm init -y
// 2) npm install @google/genai ws dotenv
// 3) Set GEMINI_API_KEY in env or create backend/.env
// 4) node live_proxy.mjs

import { WebSocketServer } from 'ws';
import { GoogleGenAI, Modality } from '@google/genai';
import path from 'path';
import fs from 'fs';

// try load dotenv if present
try {
    const dotenvPath = path.join(process.cwd(), '.env');
    if (fs.existsSync(dotenvPath)) {
        // eslint-disable-next-line global-require
        const dotenv = await import('dotenv');
        dotenv.config({ path: dotenvPath });
        console.log('Loaded .env from', dotenvPath);
    }
} catch (e) {
    // ignore
}

const PORT = process.env.LIVE_PROXY_PORT || 8080;
const MODEL_ID = process.env.MODEL_ID || 'models/gemini-2.5-flash-native-audio-preview-09-2025';

if (!process.env.GEMINI_API_KEY) {
    console.error('ERROR: GEMINI_API_KEY not set in environment. Please set it or add backend/.env');
    process.exit(1);
}

const ai = new GoogleGenAI({ apiKey: process.env.GEMINI_API_KEY });

const wss = new WebSocketServer({ port: PORT });
console.log(`Live proxy listening on ws://localhost:${PORT}`);

// Helper: build a 16-bit PCM WAV Buffer from PCM Buffer
function buildWav(pcmBuffer, sampleRate = 24000, numChannels = 1, bitDepth = 16) {
    const bytesPerSample = bitDepth / 8;
    const blockAlign = numChannels * bytesPerSample;
    const byteRate = sampleRate * blockAlign;
    const dataSize = pcmBuffer.length;
    const buffer = Buffer.alloc(44 + dataSize);

    // RIFF header
    buffer.write('RIFF', 0); // ChunkID
    buffer.writeUInt32LE(36 + dataSize, 4); // ChunkSize
    buffer.write('WAVE', 8); // Format

    // fmt subchunk
    buffer.write('fmt ', 12);
    buffer.writeUInt32LE(16, 16); // Subchunk1Size (16 for PCM)
    buffer.writeUInt16LE(1, 20); // AudioFormat (1 = PCM)
    buffer.writeUInt16LE(numChannels, 22); // NumChannels
    buffer.writeUInt32LE(sampleRate, 24); // SampleRate
    buffer.writeUInt32LE(byteRate, 28); // ByteRate
    buffer.writeUInt16LE(blockAlign, 32); // BlockAlign
    buffer.writeUInt16LE(bitDepth, 34); // BitsPerSample

    // data subchunk
    buffer.write('data', 36);
    buffer.writeUInt32LE(dataSize, 40);

    // PCM data
    pcmBuffer.copy(buffer, 44);
    return buffer;
}

wss.on('connection', (ws) => {
    console.log('Client connected');
    let session = null;
    let sessionPromise = null; // guard against concurrent connect() calls
    // buffer audio parts for the current model turn
    let pendingAudioParts = []; // array of {buffer: Buffer, mime: string}

    async function ensureSession() {
        if (session) return session;
        if (sessionPromise) return await sessionPromise;

        const config = {
            responseModalities: [Modality.AUDIO],
            systemInstruction: 'You are a helpful assistant and answer in a friendly tone.'
        };

        console.log('Creating Gemini Live session...');
        sessionPromise = ai.live.connect({
            model: MODEL_ID,
            config,
            callbacks: {
                onopen() {
                    console.debug('Gemini Live session opened');
                },
                onmessage(msg) {
                    try {
                        const hasServerContent = !!msg?.serverContent;
                        const hasData = !!msg?.data;
                        console.log('[proxy] Gemini onmessage - hasServerContent=', hasServerContent, 'hasData=', hasData);

                        // try to extract text parts and inline audio parts
                        if (msg?.serverContent?.model_turn?.parts) {
                            for (const part of msg.serverContent.model_turn.parts) {
                                if (part.text) {
                                    console.log('[proxy] Gemini part.text:', (typeof part.text === 'string' && part.text.length > 120) ? part.text.slice(0, 120) + '...' : part.text);
                                    ws.send(JSON.stringify({ type: 'text', content: part.text }));
                                }
                                if (part.inline_data?.data) {
                                    // inline audio part (base64 or raw) -> buffer and push to pendingAudioParts
                                    try {
                                        let b64 = part.inline_data.data;
                                        let buf = null;
                                        if (typeof b64 === 'string') {
                                            buf = Buffer.from(b64, 'base64');
                                        } else if (b64 && b64.buffer) {
                                            buf = Buffer.from(b64);
                                        }
                                        if (buf) {
                                            pendingAudioParts.push({ buffer: buf, mime: part.inline_data.mime_type || 'audio/pcm;rate=24000' });
                                            console.log('[proxy] buffered inline_data audio, bytes=', buf.length);
                                        }
                                    } catch (e) {
                                        console.error('Error buffering inline_data part:', e);
                                    }
                                }
                            }

                            // If the serverContent indicates the model turn is complete, flush audio
                            if (msg.serverContent && msg.serverContent.turnComplete) {
                                if (pendingAudioParts.length > 0) {
                                    try {
                                        // determine sampleRate from first part mime
                                        let sampleRate = 24000;
                                        try {
                                            const m = String(pendingAudioParts[0].mime).match(/rate=(\d+)/i);
                                            if (m) sampleRate = parseInt(m[1], 10);
                                        } catch (e) { }

                                        const combined = Buffer.concat(pendingAudioParts.map(p => p.buffer));
                                        const wavBuffer = buildWav(combined, sampleRate, 1, 16);
                                        const wavB64 = wavBuffer.toString('base64');
                                        ws.send(JSON.stringify({ type: 'audio', content: wavB64, mime_type: 'audio/wav' }));
                                        console.log('[proxy] flushed combined WAV to client, bytes=', wavBuffer.length);
                                    } catch (e) {
                                        console.error('Error flushing combined WAV:', e);
                                    }
                                }
                                pendingAudioParts = [];
                            }

                            return;
                        }

                        if (msg?.data) {
                            // Buffer raw data chunks for this turn
                            try {
                                const pcmBuffer = Buffer.from(msg.data);
                                const mime = msg.mime_type || 'audio/pcm;rate=24000';
                                pendingAudioParts.push({ buffer: pcmBuffer, mime });
                                console.log('[proxy] buffered raw data chunk, bytes=', pcmBuffer.length);
                            } catch (e) {
                                console.error('Error buffering raw data chunk:', e);
                            }

                            // If serverContent indicates turnComplete and no explicit serverContent.parts were sent, flush
                            if (msg.serverContent && msg.serverContent.turnComplete) {
                                if (pendingAudioParts.length > 0) {
                                    try {
                                        let sampleRate = 24000;
                                        try {
                                            const m = String(pendingAudioParts[0].mime).match(/rate=(\d+)/i);
                                            if (m) sampleRate = parseInt(m[1], 10);
                                        } catch (e) { }
                                        const combined = Buffer.concat(pendingAudioParts.map(p => p.buffer));
                                        const wavBuffer = buildWav(combined, sampleRate, 1, 16);
                                        const wavB64 = wavBuffer.toString('base64');
                                        ws.send(JSON.stringify({ type: 'audio', content: wavB64, mime_type: 'audio/wav' }));
                                        console.log('[proxy] flushed combined WAV to client (from raw data), bytes=', wavBuffer.length);
                                    } catch (e) {
                                        console.error('Error flushing combined WAV (raw data):', e);
                                    }
                                }
                                pendingAudioParts = [];
                            }
                            return;
                        }

                        ws.send(JSON.stringify({ type: 'gemini_message', message: msg }));
                    } catch (e) {
                        console.error('Error forwarding Gemini message:', e);
                    }
                },
                onerror(err) {
                    try { ws.send(JSON.stringify({ type: 'error', message: err?.message || String(err) })); } catch { }
                },
                onclose(info) {
                    try { ws.send(JSON.stringify({ type: 'gemini_close', reason: info?.reason || null })); } catch { }
                }
            }
        });

        try {
            session = await sessionPromise;
            return session;
        } finally {
            sessionPromise = null;
        }
    }

    ws.on('message', async (data, isBinary) => {
        try {
            if (!isBinary) {
                const text = data.toString();
                console.log('[proxy] received text message from client:', text.length > 200 ? text.slice(0, 200) + '...' : text);
                let parsed = null;
                try { parsed = JSON.parse(text); } catch { }

                // Support plain string control messages from the current frontend
                if (text === 'START') {
                    await ensureSession();
                    ws.send(JSON.stringify({ type: 'status', message: 'session_started' }));
                    return;
                }

                if (text === 'END_TURN') {
                    if (!session) { ws.send(JSON.stringify({ type: 'error', message: 'no active session' })); return; }
                    const silence = Buffer.alloc(32000);
                    try {
                        await session.sendRealtimeInput({ audio: { data: silence.toString('base64'), mimeType: 'audio/pcm;rate=16000' } });
                        ws.send(JSON.stringify({ type: 'status', message: 'sent_silence' }));
                    } catch (e) { ws.send(JSON.stringify({ type: 'error', message: String(e) })); }
                    return;
                }

                if (parsed && parsed.type) {
                    if (parsed.type === 'control' && parsed.action === 'START') {
                        await ensureSession();
                        ws.send(JSON.stringify({ type: 'status', message: 'session_started' }));
                        return;
                    }

                    if (parsed.type === 'control' && parsed.action === 'END_TURN') {
                        if (!session) { ws.send(JSON.stringify({ type: 'error', message: 'no active session' })); return; }
                        // send 0.5s silence (16kHz 16-bit => 16000 samples * 2 bytes = 32000 bytes)
                        const silence = Buffer.alloc(32000);
                        try {
                            await session.sendRealtimeInput({ audio: { data: silence.toString('base64'), mimeType: 'audio/pcm;rate=16000' } });
                            ws.send(JSON.stringify({ type: 'status', message: 'sent_silence' }));
                        } catch (e) { ws.send(JSON.stringify({ type: 'error', message: String(e) })); }
                        return;
                    }

                    ws.send(JSON.stringify({ type: 'info', payload: parsed }));
                    return;
                }

                // plaintext -> treat as text prompt
                const txt = text.trim();
                if (txt.length > 0) {
                    const s = await ensureSession();
                    try { await s.send(txt, { end_of_turn: true }); ws.send(JSON.stringify({ type: 'status', message: 'text_sent' })); } catch (e) { ws.send(JSON.stringify({ type: 'error', message: String(e) })); }
                }
                return;
            }

            // binary audio chunk -> forward to Gemini as base64
            const audioBuffer = Buffer.from(data);
            console.log('[proxy] received audio chunk, bytes=', audioBuffer.length);
            const b64 = audioBuffer.toString('base64');
            const s = await ensureSession();
            try {
                await s.sendRealtimeInput({ audio: { data: b64, mimeType: 'audio/pcm;rate=16000' } });
                ws.send(JSON.stringify({ type: 'status', message: 'audio_chunk_sent', bytes: audioBuffer.length }));
            } catch (e) { ws.send(JSON.stringify({ type: 'error', message: String(e) })); }
        } catch (e) {
            console.error('Error handling incoming ws message:', e);
            try { ws.send(JSON.stringify({ type: 'error', message: String(e) })); } catch { }
        }
    });

    ws.on('close', () => {
        console.log('Client disconnected');
        if (session && session.close) {
            try { session.close(); } catch (e) { }
        }
        session = null;
    });

    ws.on('error', (err) => console.error('WS error', err));
});

process.on('SIGINT', () => { console.log('Shutting down'); wss.close(); process.exit(0); });

