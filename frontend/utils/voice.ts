export const MAX_RECORDING_MS = 60_000;

export function recordingFileName(mimeType: string): string {
    return mimeType.startsWith('audio/mp4') ? 'voice.mp4' : 'voice.webm';
}

export function microphoneErrorMessage(errorName: string): string {
    if (errorName === 'NotAllowedError') return 'Microphone access is blocked. Allow it in your browser settings.';
    if (errorName === 'NotFoundError') return 'No microphone was found on this device.';
    return `Recording could not start (${errorName}).`;
}
