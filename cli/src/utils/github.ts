import { writeFile } from 'node:fs/promises';
import type { Release } from '../types/index.js';

const REPO_OWNER = 'nextlevelbuilder';
const REPO_NAME = 'ui-ux-pro-max-skill';
const API_BASE = 'https://api.github.com';
const USER_AGENT = 'ui-ux-pro-max-cli';
const DEFAULT_REQUEST_TIMEOUT_MS = 15_000;

async function runWithTimeout<T>(
  operation: string,
  timeoutMs: number,
  fn: (signal: AbortSignal) => Promise<T>
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fn(controller.signal);
  } catch (error) {
    if (error instanceof Error && (error.name === 'AbortError' || error.name === 'TimeoutError')) {
      throw new GitHubDownloadError(`${operation} timed out after ${timeoutMs}ms`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

export class GitHubRateLimitError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'GitHubRateLimitError';
  }
}

export class GitHubDownloadError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'GitHubDownloadError';
  }
}

export function getGitHubTokenGuidance(): string {
  return (
    'To increase your GitHub API rate limit, set the UI_PRO_MAX_GITHUB_TOKEN environment variable\n' +
    'to a GitHub Personal Access Token (no scopes needed for public repos).\n' +
    'Create one at: https://github.com/settings/tokens\n' +
    'Example: UI_PRO_MAX_GITHUB_TOKEN=ghp_xxx uipro init\n' +
    'Or pass it directly: uipro init --token ghp_xxx'
  );
}

function checkRateLimit(response: Response): void {
  const remaining = response.headers.get('x-ratelimit-remaining');
  if (response.status === 403 && remaining === '0') {
    const resetTime = response.headers.get('x-ratelimit-reset');
    const resetDate = resetTime ? new Date(parseInt(resetTime) * 1000).toLocaleTimeString() : 'unknown';
    throw new GitHubRateLimitError(
      `GitHub API rate limit exceeded. Resets at ${resetDate}.\n${getGitHubTokenGuidance()}`
    );
  }
  if (response.status === 429) {
    throw new GitHubRateLimitError(
      `GitHub API rate limit exceeded (429 Too Many Requests).\n${getGitHubTokenGuidance()}`
    );
  }
}

const GITHUB_AUTH_HOSTS = new Set([
  'api.github.com',
  'github.com',
]);

export function isGitHubAuthHost(url: string): boolean {
  try {
    const host = new URL(url).hostname.toLowerCase().replace(/\.$/, '');
    return (
      GITHUB_AUTH_HOSTS.has(host) ||
      host.endsWith('.githubusercontent.com') ||
      host.endsWith('.github.com')
    );
  } catch {
    return false;
  }
}

function getAuthHeaders(token?: string, url?: string): Record<string, string> {
  // Release asset browser_download_url comes from release metadata. Never send
  // the user's PAT to a non-GitHub host (e.g. a tampered/compromised release).
  if (url && !isGitHubAuthHost(url)) return {};
  const resolved = (token || process.env['UI_PRO_MAX_GITHUB_TOKEN'] || process.env['GITHUB_TOKEN'])?.trim();
  return resolved ? { 'Authorization': `Bearer ${resolved}` } : {};
}

export async function fetchReleases(
  token?: string,
  timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS
): Promise<Release[]> {
  const url = `${API_BASE}/repos/${REPO_OWNER}/${REPO_NAME}/releases`;

  return runWithTimeout('Fetching releases', timeoutMs, async signal => {
    const response = await fetch(url, {
      headers: {
        'Accept': 'application/vnd.github.v3+json',
        'User-Agent': USER_AGENT,
        ...getAuthHeaders(token, url),
      },
      signal,
    });

    checkRateLimit(response);

    if (!response.ok) {
      throw new GitHubDownloadError(`Failed to fetch releases: ${response.status} ${response.statusText}`);
    }

    return response.json();
  });
}

export async function getLatestRelease(
  token?: string,
  timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS
): Promise<Release> {
  const url = `${API_BASE}/repos/${REPO_OWNER}/${REPO_NAME}/releases/latest`;

  return runWithTimeout('Fetching latest release', timeoutMs, async signal => {
    const response = await fetch(url, {
      headers: {
        'Accept': 'application/vnd.github.v3+json',
        'User-Agent': USER_AGENT,
        ...getAuthHeaders(token, url),
      },
      signal,
    });

    checkRateLimit(response);

    if (!response.ok) {
      throw new GitHubDownloadError(`Failed to fetch latest release: ${response.status} ${response.statusText}`);
    }

    return response.json();
  });
}

export async function downloadRelease(
  url: string,
  dest: string,
  token?: string,
  timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS
): Promise<void> {
  const buffer = await runWithTimeout('Downloading release archive', timeoutMs, async signal => {
    const response = await fetch(url, {
      headers: {
        'User-Agent': USER_AGENT,
        'Accept': 'application/octet-stream',
        ...getAuthHeaders(token, url),
      },
      signal,
    });

    checkRateLimit(response);

    if (!response.ok) {
      throw new GitHubDownloadError(`Failed to download: ${response.status} ${response.statusText}`);
    }

    return response.arrayBuffer();
  });

  await writeFile(dest, Buffer.from(buffer));
}

export function getAssetUrl(release: Release): string | null {
  // First try to find an uploaded ZIP asset
  const asset = release.assets.find(a => a.name.endsWith('.zip'));
  if (asset?.browser_download_url) {
    return asset.browser_download_url;
  }

  // Fall back to GitHub's auto-generated archive
  // Format: https://github.com/{owner}/{repo}/archive/refs/tags/{tag}.zip
  if (release.tag_name) {
    return `https://github.com/${REPO_OWNER}/${REPO_NAME}/archive/refs/tags/${release.tag_name}.zip`;
  }

  return null;
}
