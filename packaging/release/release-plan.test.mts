import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { nextPreviewTag } from './release-plan.mts';

function fixture(t: { after: (callback: () => void) => void }, baseline?: string) {
  const cwd = mkdtempSync(join(tmpdir(), 'drive-release-policy-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const git = (...args: string[]) => execFileSync('git', args, { cwd, stdio: 'pipe' });
  const commit = (message: string) => git('commit', '--allow-empty', '--no-gpg-sign', '-qm', message);
  git('init', '-q', '-b', 'main');
  git('config', 'user.email', 'fixture@example.invalid');
  git('config', 'user.name', 'Fixture');
  commit('chore: prepare baseline');
  if (baseline) git('tag', baseline);
  return { cwd, commit, git };
}

test('docs-only changes and no new commits do not publish', async t => {
  const { cwd, commit } = fixture(t, 'v0.1.0-preview.1');
  assert.equal(await nextPreviewTag(cwd), null);
  commit('docs: update the README');
  commit('chore(deps): bump packaging tools');
  assert.equal(await nextPreviewTag(cwd), null);
});

test('fixes bump the prior release core and stay on the preview channel', async t => {
  const { cwd, commit } = fixture(t, 'v0.1.0-preview.2');
  commit('fix: avoid scanning an unavailable directory');
  assert.equal(await nextPreviewTag(cwd), 'v0.1.1-preview.1');
});

test('features take precedence over fixes and ignore tags outside main ancestry', async t => {
  const { cwd, commit, git } = fixture(t, 'v0.1.0');
  git('checkout', '-qb', 'unreleased');
  commit('feat: other branch');
  git('tag', 'v4.0.0');
  git('checkout', '-q', 'main');
  commit('fix: scanning error');
  commit('feat(ui): add filtering');
  assert.equal(await nextPreviewTag(cwd), 'v0.2.0-preview.1');
});

test('Conventional Commits bang and BREAKING CHANGE both bump major', async t => {
  const one = fixture(t, 'v0.1.0-preview.1');
  const two = fixture(t, 'v1.2.3');
  one.commit('feat!: remove old scanner');
  two.commit('feat: revise commands\n\nBREAKING CHANGE: old commands were removed.');
  assert.equal(await nextPreviewTag(one.cwd), 'v1.0.0-preview.1');
  assert.equal(await nextPreviewTag(two.cwd), 'v2.0.0-preview.1');
});

test('the highest reachable valid version wins and an unseeded repo fails closed', async t => {
  const { cwd, commit, git } = fixture(t);
  await assert.rejects(nextPreviewTag(cwd), /No reachable release tag/);
  git('tag', 'v0.1.0-preview.1');
  commit('chore: prebuilt snapshot');
  git('tag', 'v0.2.0-preview.1');
  git('tag', 'v-please-no');
  commit('fix: handle interrupted indexing');
  assert.equal(await nextPreviewTag(cwd), 'v0.2.1-preview.1');
});
