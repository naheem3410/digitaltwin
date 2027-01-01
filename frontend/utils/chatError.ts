export class ChatError extends Error {}

// Builds a message the visitor can act on from a failed /chat response.
export function chatErrorMessage(status: number, detail: unknown): string {
    if ([413, 422, 429, 502, 503].includes(status) && typeof detail === 'string') return detail;
    if (status === 422 && Array.isArray(detail)) return `Your message was not sent. ${detail[0]?.msg}.`;
    return `The server could not answer (error ${status}). Please try again.`;
}
