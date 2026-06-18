#!/usr/bin/env node

/**
 * AppSync Chatbot - Node.js 통합 클라이언트
 *
 * WebSocket 구독(응답 수신)과 GraphQL mutation(쿼리 전송)을 단일 프로세스에서 처리합니다.
 * Shell 스크립트(appsync-chatbot.sh)에서 AWS 인증 후 환경변수를 통해 호출됩니다.
 */

const https = require('https');
const http = require('http');
const url = require('url');
const readline = require('readline');
const path = require('path');
const { execSync } = require('child_process');

// ── ws 모듈 로드 (wscat 의존성에서 검색) ─────────────────
let WebSocket;
try {
    WebSocket = require('ws');
} catch (_) {
    try {
        const globalRoot = execSync('npm root -g', { encoding: 'utf8' }).trim();
        WebSocket = require(path.join(globalRoot, 'wscat', 'node_modules', 'ws'));
    } catch (_2) {
        console.error('Error: ws module not found. Install with: npm install -g ws');
        process.exit(1);
    }
}

// ── 설정 읽기 (환경변수) ──────────────────────────────────
const REALTIME_ENDPOINT = process.env.CHATBOT_REALTIME_ENDPOINT;
const API_HOST          = process.env.CHATBOT_API_HOST;
const JWT_TOKEN         = process.env.CHATBOT_JWT_TOKEN;
const GRAPHQL_ENDPOINT  = process.env.CHATBOT_GRAPHQL_ENDPOINT;
const SESSION_ID        = process.env.CHATBOT_SESSION_ID;
const MODEL_NAME        = process.env.CHATBOT_MODEL_NAME;
const PROVIDER          = process.env.CHATBOT_PROVIDER;
const MODEL_INTERFACE   = process.env.CHATBOT_MODEL_INTERFACE;
const WORKSPACE_ID      = process.env.CHATBOT_WORKSPACE_ID || '';
const STREAMING         = process.env.CHATBOT_STREAMING || 'true';
const MAX_TOKENS        = process.env.CHATBOT_MAX_TOKENS || '2000';
const TEMPERATURE       = process.env.CHATBOT_TEMPERATURE || '0.7';
const TOP_P             = process.env.CHATBOT_TOP_P || '0.9';
const USE_SEMANTIC_SEARCH = process.env.CHATBOT_USE_SEMANTIC_SEARCH || 'false';
const APPLY_GUARDRAILS  = process.env.CHATBOT_APPLY_GUARDRAILS || 'false';
const CONTEXT_DOC_LIMIT = process.env.CHATBOT_CONTEXT_DOCUMENT_LIMIT || '3';
const INITIAL_TEXT      = process.env.CHATBOT_INITIAL_TEXT || '';
const DEBUG             = process.env.CHATBOT_DEBUG === '1';

// ── 색상 ───────────────────────────────────────────────────
const GREEN  = '\x1b[0;32m';
const YELLOW = '\x1b[1;33m';
const BLUE   = '\x1b[0;34m';
const CYAN   = '\x1b[0;36m';
const RED    = '\x1b[0;31m';
const DIM    = '\x1b[2m';
const BOLD   = '\x1b[1m';
const NC     = '\x1b[0m';

// ── 유틸리티 ──────────────────────────────────────────────
function decodeDeep(obj) {
    if (typeof obj === 'string') {
        try { return decodeDeep(JSON.parse(obj)); } catch (_) { return obj; }
    }
    if (Array.isArray(obj)) return obj.map(decodeDeep);
    if (obj && typeof obj === 'object') {
        const out = {};
        for (const [k, v] of Object.entries(obj)) out[k] = decodeDeep(v);
        return out;
    }
    return obj;
}

// ── WebSocket 연결 ────────────────────────────────────────
const ws = new WebSocket(REALTIME_ENDPOINT, 'graphql-ws', {
    headers: {
        'host': API_HOST,
        'Authorization': `Bearer ${JWT_TOKEN}`
    }
});

let subscribed = false;

ws.on('open', () => {
    console.log(`${GREEN}[WS] Connected${NC}`);
    // connection_init 전송
    ws.send(JSON.stringify({ type: 'connection_init' }));
});

ws.on('message', (rawData) => {
    let msg;
    try {
        msg = decodeDeep(JSON.parse(rawData.toString()));
    } catch (_) {
        return;
    }

    const msgType = msg.type || '';

    if (msgType === 'connection_ack') {
        console.log(`${GREEN}[WS] Connection acknowledged${NC}`);
        // Subscribe 전송
        const subscribePayload = {
            id: '1',
            type: 'start',
            payload: {
                data: JSON.stringify({
                    query: 'subscription ReceiveMessages($sessionId: String) { receiveMessages(sessionId: $sessionId) { data sessionId userId __typename } }',
                    variables: { sessionId: SESSION_ID }
                }),
                extensions: {
                    authorization: {
                        Authorization: JWT_TOKEN,
                        host: API_HOST
                    }
                }
            }
        };
        ws.send(JSON.stringify(subscribePayload));

    } else if (msgType === 'start_ack') {
        console.log(`${GREEN}[WS] Subscribed to session${NC}`);
        subscribed = true;
        startChat();

    } else if (msgType === 'ka') {
        // keep-alive, 무시

    } else if (msgType === 'data') {
        handleDataMessage(msg);

    } else if (msgType === 'error') {
        const errors = (msg.payload && msg.payload.errors) || [msg];
        for (const e of errors) {
            console.log(`${RED}[WS Error] ${JSON.stringify(e)}${NC}`);
        }
    } else {
        // 기타 메시지
        console.log(`${DIM}[WS] ${JSON.stringify(msg)}${NC}`);
    }
});

ws.on('error', (err) => {
    console.error(`${RED}[WS Error] ${err.message}${NC}`);
});

ws.on('close', () => {
    console.log(`${YELLOW}[WS] Disconnected${NC}`);
    process.exit(0);
});

// ── 데이터 메시지 처리 ───────────────────────────────────
// 스트리밍 토큰 상태 (sequenceNumber 기반 정렬 출력)
let pendingTokens = {};   // sequenceNumber → value
let lastDisplayedSeq = -1;
let tokenBuffer = '';     // 지금까지 화면에 출력된 누적 텍스트
let streamingStarted = false;

function resetTokenState() {
    pendingTokens = {};
    lastDisplayedSeq = -1;
    tokenBuffer = '';
    streamingStarted = false;
}

function flushTokens() {
    // lastDisplayedSeq 다음부터 연속된 토큰들을 순서대로 출력
    while (pendingTokens[lastDisplayedSeq + 1] !== undefined) {
        lastDisplayedSeq++;
        const value = pendingTokens[lastDisplayedSeq];
        delete pendingTokens[lastDisplayedSeq];
        process.stdout.write(value);
        tokenBuffer += value;
    }
}

function handleDataMessage(msg) {
    const payload = msg.payload || {};
    const data = payload.data || {};
    const recv = data.receiveMessages || data;
    let inner = recv.data || '';

    if (typeof inner === 'string' && inner) {
        try { inner = JSON.parse(inner); } catch (_) {}
    }

    if (typeof inner !== 'object' || inner === null) {
        if (typeof inner === 'string' && inner) {
            console.log(`${CYAN}[WS] ${inner}${NC}`);
        }
        return;
    }

    const action = inner.action || '';

    if (action === 'llm_new_token') {
        const token = inner.data && inner.data.token;
        if (!token) return;

        const seq = token.sequenceNumber;
        const value = token.value != null ? String(token.value) : '';

        if (DEBUG) {
            console.log(`${DIM}[token #${seq}] ${JSON.stringify(value)}${NC}`);
        }

        // 첫 토큰 도착 시 초기화
        if (!streamingStarted) {
            streamingStarted = true;
            lastDisplayedSeq = seq - 1;
            process.stdout.write('\n');
        }

        pendingTokens[seq] = value;
        flushTokens();

    } else if (action === 'final_response') {
        const finalContent = (inner.data && inner.data.content) || '';

        // 스트리밍 출력이 있었으면 지우고 Final Response로 치환
        if (streamingStarted) {
            // 커서를 스트리밍 시작 위치로 되돌리기 위해 줄바꿈 후 덮어쓰기
            // 터미널에서 이미 출력된 텍스트를 완전히 지울 수 없으므로,
            // 줄바꿈 + 구분선으로 최종 응답을 표시
            process.stdout.write(`\r\x1b[2K`);
            // 스트리밍된 라인 수만큼 위로 이동하여 지우기
            const streamedLines = tokenBuffer.split('\n');
            for (let i = 0; i < streamedLines.length; i++) {
                process.stdout.write(`\x1b[1A\x1b[2K`);
            }
        }

        if (finalContent) {
            process.stdout.write(`\n${finalContent}\n`);
        }
        process.stdout.write(`${DIM}--- end of response ---${NC}\n\n`);

        resetTokenState();

        // 자동으로 다음 프롬프트 표시
        if (rl) {
            rl.prompt();
        }

    } else {
        // 기타 메시지
        if (DEBUG) {
            console.log(`${CYAN}[WS] ${JSON.stringify(inner)}${NC}`);
        }
    }
}

// ── 쿼리 전송 ────────────────────────────────────────────
function sendQuery(text) {
    const requestData = {
        action: 'run',
        modelInterface: MODEL_INTERFACE,
        data: {
            mode: 'chain',
            text,
            images: [],
            documents: [],
            videos: [],
            modelName: MODEL_NAME,
            provider: PROVIDER,
            sessionId: SESSION_ID,
            workspaceId: WORKSPACE_ID || null,
            useSemanticSearch: USE_SEMANTIC_SEARCH === 'true',
            applyGuardrailsIfConfigured: APPLY_GUARDRAILS === 'true',
            contextDocumentLimit: parseInt(CONTEXT_DOC_LIMIT, 10),
            modelKwargs: {
                streaming: STREAMING === 'true',
                maxTokens: parseInt(MAX_TOKENS, 10),
                temperature: parseFloat(TEMPERATURE),
                topP: parseFloat(TOP_P)
            }
        }
    };

    const graphqlPayload = JSON.stringify({
        query: 'mutation SendQuery($data: String) { sendQuery(data: $data) }',
        variables: { data: JSON.stringify(requestData) }
    });

    console.log(`${BLUE}Sending query...${NC}`);

    const parsed = new URL(GRAPHQL_ENDPOINT);
    const options = {
        hostname: parsed.hostname,
        port: parsed.port || 443,
        path: parsed.pathname,
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${JWT_TOKEN}`,
            'Content-Length': Buffer.byteLength(graphqlPayload)
        }
    };

    const transport = parsed.protocol === 'https:' ? https : http;
    const req = transport.request(options, (res) => {
        let body = '';
        res.on('data', (chunk) => body += chunk);
        res.on('end', () => {
            try {
                const result = JSON.parse(body);
                if (result.errors) {
                    console.log(`${RED}Error:${NC}`);
                    console.log(JSON.stringify(result.errors, null, 2));
                } else {
                    console.log(`${DIM}Query accepted. Waiting for response via WebSocket...${NC}`);
                }
            } catch (_) {
                console.log(`${RED}Failed to parse response: ${body}${NC}`);
            }
        });
    });

    req.on('error', (err) => {
        console.log(`${RED}Request failed: ${err.message}${NC}`);
    });

    req.write(graphqlPayload);
    req.end();
}

// ── 대화형 인터페이스 ────────────────────────────────────
let rl;

function startChat() {
    console.log();
    console.log(`${BOLD}==================================================${NC}`);
    console.log(`${BOLD} AppSync Chatbot (integrated)${NC}`);
    console.log(`${BOLD}==================================================${NC}`);
    console.log();
    console.log(`  Session  : ${CYAN}${SESSION_ID}${NC}`);
    console.log(`  Model    : ${CYAN}${MODEL_NAME}${NC}`);
    console.log(`  Provider : ${CYAN}${PROVIDER}${NC}`);
    if (WORKSPACE_ID) {
        console.log(`  Workspace: ${CYAN}${WORKSPACE_ID}${NC}`);
    }
    console.log();
    console.log(`${YELLOW}Type your message and press Enter to send.${NC}`);
    console.log(`${YELLOW}Press CTRL+C to quit.${NC}`);
    console.log();

    rl = readline.createInterface({
        input: process.stdin,
        output: process.stdout,
        prompt: `${GREEN}You:${NC} `
    });

    rl.on('SIGINT', shutdown);

    rl.on('line', (input) => {
        const trimmed = (input || '').trim();
        if (trimmed) {
            sendQuery(trimmed);
        } else {
            rl.prompt();
        }
    });

    // 초기 텍스트가 있으면 바로 전송
    if (INITIAL_TEXT) {
        console.log(`${GREEN}You:${NC} ${INITIAL_TEXT}`);
        sendQuery(INITIAL_TEXT);
    } else {
        rl.prompt();
    }
}

// ── 종료 처리 ─────────────────────────────────────────────
function shutdown() {
    console.log(`\n${YELLOW}Shutting down...${NC}`);
    if (rl) rl.close();
    ws.close();
    console.log(`${GREEN}Bye!${NC}`);
    process.exit(0);
}

process.on('SIGINT', shutdown);
