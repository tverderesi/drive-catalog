import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { analyzeCommits } from '@semantic-release/commit-analyzer';
import semver from 'semver';

const versionTag = /^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(-([0-9A-Za-z-]+\.)*[0-9A-Za-z-]+)?$/;

function git(cwd: string, args: string[]): string {
  return execFileSync('git', args, { cwd, encoding: 'utf8', maxBuffer: 16 * 1024 * 1024 }).trim();
}

export async function nextPreviewTag(cwd: string): Promise<string | null> {
  const previousTag = git(cwd, ['tag', '--merged', 'HEAD', '--list', 'v*']).split('\n')
    .filter(tag => versionTag.test(tag) && semver.valid(tag))
    .sort(semver.rcompare)[0];
  if (!previousTag) throw new Error('No reachable release tag. Create a verified tag before enabling automatic releases.');
  const version = semver.parse(previousTag)!;
  const commits = git(cwd, ['log', '--first-parent', '--format=%B%x00', `${previousTag}..HEAD`])
    .split('\0').map(message => ({ message: message.trim() })).filter(entry => entry.message);
  const bump = await analyzeCommits({ preset: 'conventionalcommits' }, { cwd, commits, logger: { log() {} } });
  if (bump !== 'patch' && bump !== 'minor' && bump !== 'major') return null;
  const core = `${version.major}.${version.minor}.${version.patch}`;
  return `v${semver.inc(core, bump)}-preview.1`;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const tag = await nextPreviewTag(process.cwd());
  if (tag) process.stdout.write(tag + '\n');
}
