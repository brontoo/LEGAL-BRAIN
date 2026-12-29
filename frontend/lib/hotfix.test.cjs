/* Executable tests against the actual TS helpers and gateway, with network mocked. */
/* eslint-disable @typescript-eslint/no-require-imports -- This Node test exercises CommonJS module loading of TS route handlers. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const Module = require('node:module');

function load(file) {
  const filename = path.resolve(__dirname, '..', file);
  const original = require.extensions['.ts'];
  require.extensions['.ts'] = (module, name) => module._compile(ts.transpileModule(fs.readFileSync(name, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText, name);
  const resolve = Module._resolveFilename;
  Module._resolveFilename = function(name, ...args) {
    return resolve.call(this, name.startsWith('@/') ? path.resolve(__dirname, '..', name.slice(2)) : name, ...args);
  };
  try { return require(filename); } finally {
    Module._resolveFilename = resolve;
    require.extensions['.ts'] = original;
  }
}

const { ChatSession } = load('lib/chat-session.ts');
const { upstreamTimeout, gatewayFailure, LEGAL_CLIENT_TIMEOUT_MS } = load('lib/legal-timeouts.ts');
const id = '119c79ea-1126-4c70-a6b6-a400d0e115ad';

test('first conversation omits ID; successful server ID is reused on follow-up', () => {
  const session = new ChatSession();
  assert.deepEqual(session.body('first'), {prompt:'first'});
  session.accept({session_id:id});
  assert.deepEqual(session.body('follow-up'), {prompt:'follow-up',session_id:id});
});
test('stale, expired, denied and conflicted conversations require a new explicit submission', () => {
  for (const status of [401,403,404,409]) {
    const session = new ChatSession(); session.accept({session_id:id}); session.reject(status);
    assert.deepEqual(session.body('new'), {prompt:'new'});
  }
});
test('scope and identity changes discard server ID; a new conversation discards it too', () => {
  const session = new ChatSession();
  session.useContext('a'); session.accept({session_id:id});
  assert.equal(session.useContext('a'), false); assert.equal(session.id,id);
  assert.equal(session.useContext('b'),true); assert.equal(session.id,'');
  session.accept({session_id:id}); session.clear(); assert.equal(session.id,'');
});
test('invalid server IDs and network errors do not create new conversation IDs', () => {
  const session = new ChatSession(); session.accept({session_id:'client-generated'});
  assert.equal(session.id,''); session.accept({session_id:id}); session.reject(502); assert.equal(session.id,id);
});
test('bounded legal timeout fits function and client budgets', () => {
  assert.equal(upstreamTimeout('POST','chat'),270000);
  assert.equal(upstreamTimeout('POST','generate'),270000);
  assert.equal(upstreamTimeout('GET','enterprise/documents'),60000);
  assert.ok(LEGAL_CLIENT_TIMEOUT_MS > 300000);
});
test('timeout, network and cancellation are distinct', () => {
  assert.equal(gatewayFailure(new DOMException('', 'TimeoutError'),false).status,504);
  assert.equal(gatewayFailure(new TypeError('private network text'),false).status,502);
  assert.equal(gatewayFailure(new Error(),true).status,499);
});

process.env.LEGAL_BRAIN_APP_ORIGIN = 'http://localhost:3000';
process.env.LEGAL_BRAIN_PUBLIC_WORKSPACE = 'false';
const { NextRequest } = require('next/server');
const route = load('app/api/[...path]/route.ts');
function request() {
  return new NextRequest('http://localhost:3000/api/chat', {method:'POST',
    headers:{origin:'http://localhost:3000',cookie:`lb_session=${'a'.repeat(43)}; lb_scope=${id}.${id}`,'content-type':'application/json'},
    body:JSON.stringify({prompt:'PRIVATE'})});
}
test('actual gateway reports upstream timeout and network errors without private data', async () => {
  const previous = global.fetch;
  try {
    for (const [error,status,detail] of [[new DOMException('PRIVATE','TimeoutError'),504,'upstream_timeout'],[new TypeError('PRIVATE'),502,'upstream_network_failure']]) {
      global.fetch = async () => { throw error; };
      const response = await route.POST(request(), {params:Promise.resolve({path:['chat']})});
      assert.equal(response.status,status);
      const payload = await response.json(); assert.equal(payload.detail,detail);
      assert.ok(payload.request_id); assert.ok(!JSON.stringify(payload).includes('PRIVATE'));
    }
  } finally { global.fetch = previous; }
});
test('actual gateway preserves backend authorization and generation failures', async () => {
  const previous = global.fetch;
  try {
    for (const [status,detail] of [[401,'session_required'],[403,'permission_denied'],[404,'record_unavailable'],[503,'generation_unavailable']]) {
      global.fetch = async (_url, init) => {
        assert.ok(init.headers.get('x-request-id'));
        return Response.json({detail}, {status});
      };
      const response = await route.POST(request(), {params:Promise.resolve({path:['chat']})});
      assert.equal(response.status,status); assert.equal((await response.json()).detail,detail);
    }
  } finally { global.fetch = previous; }
});
test('gateway body timeout is handled, not just response-header timeout', async () => {
  const previous = global.fetch;
  try {
    global.fetch = async () => new Response(new ReadableStream({start(controller) {
      controller.error(new DOMException('PRIVATE','TimeoutError'));
    }}), {headers:{'content-type':'application/json'}});
    assert.equal((await route.POST(request(), {params:Promise.resolve({path:['chat']})})).status,504);
  } finally { global.fetch = previous; }
});
test('drafting stream interruption uses the existing SSE error contract', async () => {
  const previous = global.fetch;
  try {
    global.fetch = async () => new Response(new ReadableStream({start(controller) {
      controller.error(new DOMException('PRIVATE','TimeoutError'));
    }}), {headers:{'content-type':'text/event-stream'}});
    const response = await route.POST(request(), {params:Promise.resolve({path:['generate']})});
    assert.equal(response.status,200);
    const text = await response.text();
    assert.ok(text.includes('"type":"error"'));
    assert.ok(text.includes('upstream_timeout'));
    assert.ok(!text.includes('PRIVATE'));
  } finally { global.fetch = previous; }
});

test('explicit sign-in never mints a shared session; public library still does', async () => {
  process.env.LEGAL_BRAIN_OPEN_ACCESS = 'true';
  process.env.LEGAL_BRAIN_INGRESS_KEY = 'synthetic-test-ingress-key-not-for-production';
  const { proxy } = load('proxy.ts');
  const previous = global.fetch;
  const calls = [];
  const token = 'b'.repeat(43);
  try {
    global.fetch = async (url, init) => {
      const pathname = new URL(url).pathname;
      calls.push(pathname);
      if (pathname === '/enterprise/open-session') return Response.json({ session: token });
      assert.equal(pathname, '/enterprise/session');
      assert.equal(init.headers.authorization, `Bearer ${token}`);
      return Response.json({ organizations: [{ id, entities: [{id}] }] });
    };
    for (const [url, method] of [['/login?next=%2Flibrary','GET'],['/api/enterprise/login','POST']]) {
      const response = await proxy(new NextRequest('http://localhost:3000'+url,{method}));
      assert.equal(response.status, 200);
      assert.equal(response.headers.get('location'),null);
      assert.equal(response.headers.get('set-cookie'),null);
    }
    assert.deepEqual(calls, []);
    const response = await proxy(new NextRequest('http://localhost:3000/library'));
    assert.deepEqual(calls, ['/enterprise/open-session','/enterprise/session']);
    assert.ok(response.headers.get('set-cookie'));
    calls.length = 0;
    const existingSession = await proxy(new NextRequest('http://localhost:3000/library',{headers:{cookie:`lb_session=${token}`}}));
    assert.equal(existingSession.status, 200);
    assert.deepEqual(calls, ['/enterprise/session']);
  } finally {
    global.fetch = previous;
    delete process.env.LEGAL_BRAIN_OPEN_ACCESS;
    delete process.env.LEGAL_BRAIN_INGRESS_KEY;
  }
});

const { emailLooksValid, loginProblem, ACCOUNT_HINT } = load('lib/login-feedback.ts');
test('sign-in form tells the visitor what actually went wrong', () => {
  assert.equal(emailLooksValid('ahmed'), false);
  assert.equal(emailLooksValid(' ahmed@example.com '), true);
  assert.equal(emailLooksValid('a@b'), false);
  assert.equal(loginProblem(401), 'credentials');
  assert.equal(loginProblem(429), 'rate');
  assert.equal(loginProblem(403), 'service');
  assert.equal(loginProblem(503), 'service');
  assert.equal(loginProblem(504), 'service');
  assert.ok(ACCOUNT_HINT.includes('•'), 'hint hides the local part');
});
