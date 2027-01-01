// The production page and API share one domain, so no host is needed there.
export function apiBaseUrl(environment: string | undefined): string {
    return environment === 'development' ? 'http://localhost:8000' : '';
}
