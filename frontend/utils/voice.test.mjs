import assert from 'node:assert/strict';
import { test } from 'node:test';
import { microphoneErrorMessage, recordingFileName } from './voice.ts';

test('names the file to match the recording format', () => {
    assert.equal(recordingFileName('audio/webm;codecs=opus'), 'voice.webm');
    assert.equal(recordingFileName('audio/mp4'), 'voice.mp4');
});

test('explains why the microphone could not be used', () => {
    assert.equal(microphoneErrorMessage('NotAllowedError'), 'Microphone access is blocked. Allow it in your browser settings.');
    assert.equal(microphoneErrorMessage('NotFoundError'), 'No microphone was found on this device.');
    assert.equal(microphoneErrorMessage('NotReadableError'), 'Recording could not start (NotReadableError).');
});
