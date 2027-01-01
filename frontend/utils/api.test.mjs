import assert from 'node:assert/strict';
import { test } from 'node:test';
import { apiBaseUrl } from './api.ts';

test('uses the local backend during development', () => {
    assert.equal(apiBaseUrl('development'), 'http://localhost:8000');
});

test('uses the same domain in production', () => {
    assert.equal(apiBaseUrl('production'), '');
});
