import assert from 'node:assert/strict';
import { test } from 'node:test';
import { chatErrorMessage } from './chatError.ts';

test('shows the rate limit reason from the server', () => {
    const reason = 'You are sending messages too quickly. Please wait a minute.';
    assert.equal(chatErrorMessage(429, reason), reason);
});

test('shows why a message was rejected', () => {
    const detail = [{ msg: 'String should have at most 2000 characters' }];
    assert.equal(
        chatErrorMessage(422, detail),
        'Your message was not sent. String should have at most 2000 characters.',
    );
});

test('shows the reason a recording was refused', () => {
    const reason = 'The recording is too large. Please record a shorter message.';
    assert.equal(chatErrorMessage(413, reason), reason);
});

test('shows the reason when the database is unreachable', () => {
    const reason = 'The chat service cannot reach its database. Please try again shortly.';
    assert.equal(chatErrorMessage(503, reason), reason);
});

test('includes the status code for other failures', () => {
    assert.equal(chatErrorMessage(500, 'boom'), 'The server could not answer (error 500). Please try again.');
});

test('handles a 429 with no reason', () => {
    assert.equal(chatErrorMessage(429, undefined), 'The server could not answer (error 429). Please try again.');
});
