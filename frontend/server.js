// server.js
// Custom dev server that runs Next.js and a WebSocket proxy for Gemini Live
// Usage: GEMINI_API_KEY=... node server.js

const next = require('next');
const http = require('http');
const WebSocket = require('ws');
const { GoogleGenAI, Modality } = require('@google/genai');

// Try loading .env automatically if dotenv is installed and a .env file exists.
try {
    // eslint-disable-next-line global-require
    const dotenv = require('dotenv');
    dotenv.config({ path: require('path').join(__dirname, '.env') });
    console.log('Loaded .env from frontend folder (if present)');
} catch (e) {
    // dotenv not installed or .env missing — that's okay
}

const dev = process.env.NODE_ENV !== 'production';
const app = next({ dev });
const handle = app.getRequestHandler();

const PORT = process.env.PORT || 3000;
const MODEL_ID = process.env.MODEL_ID || 'gemini-2.5-flash-native-audio-preview-09-2025';

if (!process.env.GEMINI_API_KEY) {
    console.error('ERROR: GEMINI_API_KEY not set in environment. Exiting.');
    process.exit(1);
}

const ai = new GoogleGenAI({ apiKey: process.env.GEMINI_API_KEY });

app.prepare().then(() => {
    const server = http.createServer((req, res) => {
        return handle(req, res);
    });

    // WebSocket server attached to same HTTP server
    const wss = new WebSocket.Server({ server });

    wss.on('connection', (ws) => {
        console.log('WS client connected to Next proxy');
        let session = null;

        async function ensureSession() {
            if (session) return session;
            const config = {
                responseModalities: [Modality.AUDIO],
                systemInstruction: 'You are a helpful assistant and answer in a friendly tone.'
            };

            session = await ai.live.connect({
                model: MODEL_ID,
                config,
                callbacks: {
                    onopen() { console.debug('Gemini Live opened'); },
                    onmessage(msg) {
                        try {
                            // Normalize: forward text parts and audio parts
                            if (msg && msg.serverContent && msg.serverContent.model_turn && msg.serverContent.model_turn.parts) {
                                for (const part of msg.serverContent.model_turn.parts) {
                                    if (part.text) ws.send(JSON.stringify({ type: 'text', content: part.text }));
                                    if (part.inline_data && part.inline_data.data) {
                                        let b64 = part.inline_data.data;
                                        try { if (typeof b64 !== 'string' && b64.buffer) b64 = Buffer.from(b64).toString('base64'); } catch (e) { }
                                        ws.send(JSON.stringify({ type: 'audio', content: b64, mime_type: part.inline_data.mime_type || 'audio/pcm;rate=24000' }));
                                    }
                                }
                                return;
                            }
                            if (msg && msg.data) {
                                const b64 = Buffer.from(msg.data).toString('base64');
                                ws.send(JSON.stringify({ type: 'audio', content: b64, mime_type: msg.mime_type || 'audio/pcm;rate=24000' }));
                                return;
                            }
                            ws.send(JSON.stringify({ type: 'gemini_message', message: msg }));
                        } catch (e) { console.error('Error forwarding gemini msg', e); }
                    },
                    onerror(e) { try { ws.send(JSON.stringify({ type: 'error', message: e.message || String(e) })); } catch { } },
                    onclose(e) { try { ws.send(JSON.stringify({ type: 'gemini_close', reason: e?.reason || null })); } catch { } }
                }
            });
            return session;
        }

        ws.on('message', async (data, isBinary) => {
            try {
                if (!isBinary) {
                    const text = data.toString();
                    let parsed = null;
                    try { parsed = JSON.parse(text); } catch { }

                    if (parsed && parsed.type) {
                        if (parsed.type === 'control' && parsed.action === 'START') {
                            await ensureSession();
                            ws.send(JSON.stringify({ type: 'status', message: 'session_started' }));
                            return;
                        }
                        if (parsed.type === 'control' && parsed.action === 'END_TURN') {
                            if (!session) { ws.send(JSON.stringify({ type: 'error', message: 'no active session' })); return; }
                            const silence = Buffer.alloc(32000); // 0.5s silence at 16kHz 16-bit
                            try {
                                await session.sendRealtimeInput({ audio: { data: silence.toString('base64'), mimeType: 'audio/pcm;rate=16000' } });
                                ws.send(JSON.stringify({ type: 'status', message: 'sent_silence' }));
                            } catch (e) { ws.send(JSON.stringify({ type: 'error', message: String(e) })); }
                            return;
                        }
                        ws.send(JSON.stringify({ type: 'info', payload: parsed }));
                        return;
                    }

                    // plain text -> send as text prompt
                    const txt = text.trim();
                    if (txt.length > 0) {
                        const s = await ensureSession();
                        try { await s.send(txt, { end_of_turn: true }); ws.send(JSON.stringify({ type: 'status', message: 'text_sent' })); } catch (e) { ws.send(JSON.stringify({ type: 'error', message: String(e) })); }
                    }
                    return;
                }

                // binary audio
                const audioBuffer = Buffer.from(data);
                const b64 = audioBuffer.toString('base64');
                const s = await ensureSession();
                try {
                    await s.sendRealtimeInput({ audio: { data: b64, mimeType: 'audio/pcm;rate=16000' } });
                    ws.send(JSON.stringify({ type: 'status', message: 'audio_chunk_sent', bytes: audioBuffer.length }));
                } catch (e) { ws.send(JSON.stringify({ type: 'error', message: String(e) })); }
            } catch (e) { ws.send(JSON.stringify({ type: 'error', message: String(e) })); }
        });

        ws.on('close', () => { if (session && session.close) try { session.close(); } catch { } session = null; });
        ws.on('error', (err) => console.error('WS error', err));
    });

    server.listen(PORT, () => {
        console.log(`> Ready on http://localhost:${PORT}`);
        console.log(`> WebSocket Live proxy available on same port`);
    });
});
