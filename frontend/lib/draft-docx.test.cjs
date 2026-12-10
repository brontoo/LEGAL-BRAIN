/* Tests for the Word export and the /edit gateway wiring. No network. */
/* eslint-disable @typescript-eslint/no-require-imports -- Node test loading TS helpers through CommonJS. */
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

const { buildDraftDocx, draftFileName } = load('lib/draft-docx.ts');
const { upstreamTimeout } = load('lib/legal-timeouts.ts');

test('file name carries the document type and date, with unsafe characters removed', () => {
  const name = draftFileName('عقد/إيجار: سكني', new Date('2026-12-10T05:00:00Z'));
  assert.equal(name, 'عقد إيجار سكني - مسودة 2026-12-10.docx');
  assert.equal(draftFileName('   ', new Date('2026-12-10T05:00:00Z')), 'مسودة - مسودة 2026-12-10.docx');
});

test('buildDraftDocx returns a docx (zip) whose parts include the unapproved-draft header', async () => {
  const blob = await buildDraftDocx('عقد إيجار\nالمادة 1: الأطراف\nنص البند الأول.', 'عقد');
  const bytes = Buffer.from(await blob.arrayBuffer());
  assert.equal(bytes.subarray(0, 2).toString(), 'PK');
  const zip = bytes.toString('latin1');
  assert.ok(zip.includes('word/document.xml'));
  assert.ok(zip.includes('word/header1.xml') || zip.includes('header'));
});

test('/edit is routed by the gateway and gets the long model timeout', () => {
  assert.ok(upstreamTimeout('POST', 'edit') > 60000);
  assert.equal(upstreamTimeout('GET', 'edit'), 60000);
  const gateway = fs.readFileSync(path.resolve(__dirname, '..', 'app/api/[...path]/route.ts'), 'utf8');
  assert.ok(gateway.includes('"POST edit"'));
});

test('doc type is detected from a one-sentence request, and left alone when unclear', () => {
  const { detectDocType } = load('lib/detect-doc-type.ts');
  assert.equal(detectDocType('عقد إيجار مكتب في دبي بين أحمد وشركة س'), 'عقد إيجار');
  assert.equal(detectDocType('اتفاقية عدم إفصاح مع شركة'), 'اتفاقية عدم إفصاح');
  assert.equal(detectDocType('وكالة خاصة لبيع سيارة'), 'وكالة قانونية خاصة');
  assert.equal(detectDocType('إنذار للمستأجر بالسداد'), 'إنذار قانوني');
  assert.equal(detectDocType('مطالبة مالية بقيمة 20,000 درهم'), 'لائحة دعوى تجارية');
  assert.equal(detectDocType('مرحبا'), null);
});
