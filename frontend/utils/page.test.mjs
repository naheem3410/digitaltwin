import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const page = readFileSync(new URL('../app/page.tsx', import.meta.url), 'utf8');

test('heading introduces the digital twin', () => {
    assert.match(page, /Meet My Digital Twin/);
    assert.match(page, /Ask me about my experience, projects and skills/);
});

test('course placeholder heading is gone', () => {
    assert.doesNotMatch(page, /AI in Production|Deploy your Digital Twin/);
});
